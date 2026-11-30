"""Reproducible bulk staging, notice preservation and per-user skill inventory."""
from __future__ import annotations
import collections
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile

from . import skill_manager as m

BUNDLE = m.CATALOG.with_name("default-bundle.json")
NOTICE_DIR = "_cmd_toolset_notices"
PROVENANCE = ".cmd-toolset-provenance.json"
CODE_EXT = {".py", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".ts", ".ps1",
            ".rb", ".rs", ".go", ".so", ".dll", ".exe", ".html", ".wasm"}
EXTERNAL = {"rea", "safe-anything", "find-skills", "cli-anything", "understand-anything",
            "handoff-tracking", "skill-creator"}
def bundle(path=BUNDLE):
    sources = m.catalog()
    rows = json.loads(Path(path).read_text())
    seen = set()
    for row in rows:
        if row["source"] not in sources or not m.NAME.fullmatch(row["name"]) or row["name"] in seen:
            raise ValueError("Invalid or duplicate bundle skill")
        m.safe_path(row["path"])
        seen.add(row["name"])
    return rows

def stage_id(row, source):
    return source["name"] + "-" + hashlib.sha256(
        (source["commit"] + ":" + row["path"]).encode()).hexdigest()[:16]

def check_stage(home, row, source):
    root = home / ".local/share/cmd-toolset/skills/staged"
    stage = root / stage_id(row, source)
    if stage.is_symlink() or root.is_symlink():
        raise ValueError("Refusing symlinked stage")
    if not stage.exists():
        return None
    if any(p.is_symlink() for p in (stage, stage / "receipt.json", root)):
        raise ValueError("Refusing symlinked stage")
    receipt = json.loads((stage / "receipt.json").read_text())
    if any(receipt.get(k) != v for k,v in {
        "name":source["name"], "repository":source["repository"], "commit":source["commit"],
        "path":row["path"]}.items()):
        raise ValueError("Stage provenance differs from pinned catalog")
    if m.manifest_for(stage/"content") != receipt["files"]:
        raise ValueError("Staged content changed")
    return stage

def notice_candidates(rows, skill_path, source_name):
    path = m.safe_path(skill_path)
    ancestors = {path, *path.parents}
    result = []
    for mode, kind, oid, raw in rows:
        p = m.safe_path(raw)
        if kind != "blob" or mode not in ("100644","100755") or p.parent not in ancestors:
            continue
        if p.name.upper().startswith(("LICENSE", "LICENSING", "COPYING", "NOTICE")):
            result.append((oid, p))
        elif source_name == "karpathy-skills" and p == PurePosixPath("README.md"):
            # README explicitly declares MIT; retain its exact license declaration as evidence.
            result.append((oid,p))
    return result

def prepare_notices(repo, rows, stage, row, source):
    target = stage / "notices"
    if target.exists() or target.is_symlink():
        if target.is_symlink():
            raise ValueError("Refusing symlinked notices")
        return notice_status(stage)
    with tempfile.TemporaryDirectory(dir=stage) as tmp:
        dest=Path(tmp)/"notices"
        dest.mkdir(mode=0o700)
        files={}
        total=0
        for oid,p in notice_candidates(rows,row["path"],source["name"]):
            size=int(m.git(repo,"cat-file","-s",oid))
            total+=size
            if size>m.MAX_FILE or total>m.MAX_TOTAL:
                raise ValueError("License evidence exceeds size limit")
            data=m.git(repo,"cat-file","blob",oid)
            out=dest.joinpath(*p.parts)
            out.parent.mkdir(parents=True,exist_ok=True)
            out.write_bytes(data)
            files[p.as_posix()]=hashlib.sha256(data).hexdigest()
        (dest/".manifest.json").write_text(json.dumps(files,indent=2)+"\n")
        dest.rename(target)
    return notice_status(stage)

def notice_status(stage):
    target=stage/"notices"
    if not target.exists():
        return {"state":"not-prepared","files":[]}
    if target.is_symlink():
        raise ValueError("Refusing symlinked notices")
    manifest=target/".manifest.json"
    if manifest.is_symlink():
        raise ValueError("Refusing symlinked notice manifest")
    expected=json.loads(manifest.read_text())
    actual=m.manifest_for(target)
    actual.pop(".manifest.json",None)
    if expected!=actual:
        raise ValueError("License evidence changed")
    return {"state":"present" if expected else "unresolved","files":sorted(expected)}

def prepare(home, selected=None):
    sources=m.catalog()
    groups=collections.defaultdict(list)
    for row in bundle():
        if selected is None or row["name"] in selected:
            groups[row["source"]].append(row)
    results=[]
    for name, items in groups.items():
        src=sources[name]
        with tempfile.TemporaryDirectory(prefix="cmd-skill-bundle-") as temp:
            repo=Path(temp)
            m.fetch(repo,src["repository"],src["commit"])
            rows=m.tree(repo,src["commit"])
            for row in items:
                stage=check_stage(home,row,src)
                if stage is None:
                    m.store_stage(repo,src["commit"],rows,src,row["path"],home)
                    stage=check_stage(home,row,src)
                notices=prepare_notices(repo,rows,stage,row,src)
                results.append({"name":row["name"],"stage_id":stage.name,"notices":notices})
    return results

def adapted_skill(content, row):
    """Make a deterministic, limited local alias, keeping upstream stage intact."""
    raw = (content/"SKILL.md").read_bytes()
    old = row.get("alias_from")
    note = row.get("runtime_note")
    if not old and not note: return raw
    pattern = rb"(?m)^name:[ \t]*" + re.escape((old or "").encode()) + rb"[ \t]*$"
    header, front, body = raw.split(b"---", 2)
    if header != b"": raise ValueError("Missing skill frontmatter")
    if old:
        front, count = re.subn(pattern, b"name: " + row["name"].encode(), front)
        if count != 1: raise ValueError("Cannot apply declared skill alias")
    if note:
        body = b"\n\n" + note.encode() + b"\n" + body
    return b"---" + front + b"---" + body


def adapted_files(content, row):
    result = {}
    if row.get("alias_from") or row.get("runtime_note"):
        result["SKILL.md"] = adapted_skill(content, row)
    old = row.get("alias_from")
    metadata = content/"agents/openai.yaml"
    if old and metadata.is_file():
        raw = metadata.read_bytes()
        raw = re.sub(rb"\$" + re.escape(old.encode()) + rb"(?![a-zA-Z0-9_-])",
                     b"$" + row["name"].encode(), raw)
        raw = re.sub(rb'(?m)^([ \t]*display_name:[ \t]*)"Handoff"[ \t]*$',
                     rb'\1"Handoff Tracking"', raw)
        result["agents/openai.yaml"] = raw
    return result


def entry_status(home,row,source,agent):
    stage=check_stage(home,row,source)
    dest=home/m.AGENTS[agent]/row["name"]
    status={"name":row["name"],"source":row["source"],"stage_id":stage_id(row,source),
            "path":row["path"],"commit":source["commit"],"staged":bool(stage),
            "destination":str(dest),"installed":False,"review_flags":[]}
    if not stage:
        return status
    receipt=json.loads((stage/"receipt.json").read_text())
    status["notice_evidence"]=notice_status(stage)
    content=stage/"content"
    txt=(content/"SKILL.md").read_text(encoding="utf-8")
    front=txt.split("---",2)[1] if txt.startswith("---") and txt.count("---")>=2 else ""
    match=re.search(r"^name:\s*(.+?)\s*$",front,re.M)
    status["declared_name"]=match.group(1).strip("'\042") if match else None
    flags=status["review_flags"]
    if not match: flags.append("missing-skill-name")
    if status["declared_name"]!=row["name"] and status["declared_name"]!=row.get("alias_from"): flags.append("declared-name-conflict")
    if row.get("alias_from")==status["declared_name"]: flags.append("local-name-alias")
    if status["notice_evidence"]["state"]!="present": flags.append("missing-license-evidence")
    if source["name"]=="karpathy-skills": flags.append("README-license-declaration-only")
    if any(Path(f).suffix.lower() in CODE_EXT for f in receipt["files"]): flags.append("contains-code-or-active-content")
    if row["source"] in EXTERNAL: flags.append("external-tool-prerequisites")
    status["file_count"]=len(receipt["files"])
    if dest.is_symlink():
        status["installation_state"]="unmanaged-symlink"
    elif dest.exists():
        try:
            manifest=dest/PROVENANCE
            if manifest.is_symlink(): raise ValueError("symlinked provenance")
            saved=json.loads(manifest.read_text())
            expected=dict(receipt["files"])
            expected.update({k:hashlib.sha256(v).hexdigest() for k,v in adapted_files(content,row).items()})
            expected.update({NOTICE_DIR + "/" + k: v for k,v in m.manifest_for(stage/"notices").items()})
            actual=m.manifest_for(dest)
            actual.pop(PROVENANCE,None)
            status["installed"]=saved["commit"]==source["commit"] and saved["stage_id"]==stage.name and saved["files"]==expected and actual==expected
            status["installation_state"]="verified" if status["installed"] else "modified-or-different-version"
        except (OSError,ValueError,KeyError,TypeError):
            status["installation_state"]="unmanaged-or-modified"
    else:
        status["installation_state"]="not-installed"
    return status

def status(home,agent):
    sources=m.catalog()
    result=[]
    for row in bundle():
        try:
            result.append(entry_status(home,row,sources[row["source"]],agent))
        except (OSError,ValueError,KeyError,TypeError) as exc:
            result.append({"name":row["name"],"source":row["source"],"error":str(exc),"installed":False})
    return result

def activate(home,agent,selected,documentation_only=False):
    sources=m.catalog()
    result=[]
    for row in bundle():
        if row["name"] not in selected:continue
        src=sources[row["source"]]
        try:
            current=entry_status(home,row,src,agent)
            if current["installed"]:
                result.append({"name":row["name"],"status":"already-verified"})
                continue
            flags=current["review_flags"]
            if not current["staged"] or not current.get("notice_evidence",{}).get("state")=="present":
                raise ValueError("Stage and upstream license evidence are required")
            if "declared-name-conflict" in flags or "missing-skill-name" in flags:
                raise ValueError("Conflicting or missing declared skill name")
            if documentation_only and any(f in flags for f in (
                "contains-code-or-active-content","external-tool-prerequisites")):
                result.append({"name":row["name"],"status":"deferred","reason":flags})
                continue
            stage=check_stage(home,row,src)
            # Install the exact reviewed staged bytes, never overwrite existing files.
            installed=m.install_stage(home,stage.name,agent,row["name"])
            dest=Path(installed["installed"])
            try:
                if (dest/NOTICE_DIR).exists() or (dest/PROVENANCE).exists():
                    raise ValueError("Reserved provenance path in upstream skill")
                for path,data in adapted_files(stage/"content",row).items():
                    (dest/path).write_bytes(data)
                shutil.copytree(stage/"notices",dest/NOTICE_DIR)
                metadata={"name":row["name"],"commit":src["commit"],"repository":src["repository"],
                          "stage_id":stage.name,"alias_from":row.get("alias_from"),"files":m.manifest_for(dest)}
                (dest/PROVENANCE).write_text(json.dumps(metadata,indent=2)+"\n")
            except BaseException:
                shutil.rmtree(dest)
                raise
            result.append({"name":row["name"],"status":"installed","path":str(dest),"executed_upstream_code":False})
        except (OSError,ValueError,KeyError,TypeError) as exc:
            result.append({"name":row["name"],"status":"deferred","reason":str(exc)})
    return result
