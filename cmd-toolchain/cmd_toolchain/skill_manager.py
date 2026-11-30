"""Pin, stage, and explicitly activate agent skills without executing upstream code."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tempfile

CATALOG = Path(__file__).resolve().parents[1] / "skills/catalog.json"
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
AGENTS = {"agents": ".agents/skills", "claude": ".claude/skills", "codex": ".codex/skills"}
MAX_FILE = 8 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024

def catalog(path=CATALOG):
    result = {}
    for row in json.loads(Path(path).read_text()):
        name, repo, pin = row["name"], row.get("repository"), row.get("commit")
        if not NAME.fullmatch(name) or name in result:
            raise ValueError("Invalid or duplicate skill name")
        if repo and (not REPO.fullmatch(repo) or any(x in (".", "..") for x in repo.split("/"))):
            raise ValueError("Invalid GitHub source")
        if pin and not SHA.fullmatch(pin):
            raise ValueError("Invalid commit pin")
        result[name] = row
    return result

def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    return subprocess.run(["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null",
                           "-c", "credential.helper=", "-c", "protocol.file.allow=never",
                           *args], check=True, stdout=subprocess.PIPE,
                          env=env, timeout=180).stdout

def fetch(directory, repository, commit):
    if not REPO.fullmatch(repository) or not SHA.fullmatch(commit):
        raise ValueError("A catalog source and full commit pin are required")
    git(directory, "init", "--bare", "--quiet")
    git(directory, "fetch", "--quiet", "--no-tags", "--depth=1",
        f"https://github.com/{repository}.git", commit)
    actual = git(directory, "rev-parse", "FETCH_HEAD^{commit}").decode().strip()
    if actual != commit:
        raise ValueError("Fetched revision does not match pin")

def tree(repo, commit):
    rows = []
    for entry in git(repo, "ls-tree", "-r", "-z", commit).split(b"\0"):
        if entry:
            meta, path = entry.split(b"\t", 1)
            mode, kind, oid = meta.decode().split()
            rows.append((mode, kind, oid, path.decode("utf-8")))
    return rows

def safe_path(value):
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or "\\" in value or any(ord(c) < 32 for c in value):
        raise ValueError(f"Unsafe path: {value!r}")
    return path

def skill_paths(rows):
    return sorted(str(safe_path(path).parent) for mode, kind, _, path in rows
                  if mode in ("100644", "100755") and kind == "blob"
                  and PurePosixPath(path).name == "SKILL.md")

def manifest_for(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid skill directory")
    files, total = {}, 0
    for p in sorted(root.rglob("*")):
        if p.is_symlink() or not (p.is_dir() or p.is_file()):
            raise ValueError(f"Unexpected file: {p}")
        if p.is_file():
            size = p.stat().st_size
            total += size
            if size > MAX_FILE or total > MAX_TOTAL:
                raise ValueError("Skill exceeds size limit")
            files[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return files

def stage_tree(repo, rows, skill_path, dest):
    path = safe_path(skill_path)
    if str(path) not in skill_paths(rows):
        raise ValueError("Choose an exact directory containing SKILL.md from discover")
    total = 0
    for mode, kind, oid, raw in rows:
        item = safe_path(raw)
        if not item.is_relative_to(path):
            continue
        relative = item.relative_to(path)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if mode not in ("100644", "100755") or kind != "blob":
            raise ValueError(f"Unsupported object or symlink: {raw}")
        size = int(git(repo, "cat-file", "-s", oid))
        total += size
        if size > MAX_FILE or total > MAX_TOTAL:
            raise ValueError("Skill exceeds size limit")
        target = dest.joinpath(*relative.parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(git(repo, "cat-file", "blob", oid))
        target.chmod(0o644)
    if not (dest / "SKILL.md").is_file():
        raise ValueError("Missing SKILL.md")
    return manifest_for(dest)

def vendor_cli_anything(repo, rows, dest):
    """Copy the upstream Codex installer's documented methodology resources.
    Do not execute its installer or copy plugin hooks.
    """
    mappings = {
        "cli-anything-plugin/HARNESS.md": "references/HARNESS.md",
        "docs/PREVIEW_PROTOCOL.md": "references/docs/PREVIEW_PROTOCOL.md",
        **{"cli-anything-plugin/" + n: "scripts/" + n for n in
           ("repl_skin.py", "preview_bundle.py", "skill_generator.py")},
    }
    prefixes = {"cli-anything-plugin/commands/": "references/commands/",
                "cli-anything-plugin/guides/": "references/guides/",
                "cli-anything-plugin/templates/": "scripts/templates/"}
    for mode, kind, oid, raw in rows:
        target = mappings.get(raw)
        for prefix, new in prefixes.items():
            if raw.startswith(prefix):
                target = new + raw[len(prefix):]
        if target is None: continue
        if mode not in ("100644", "100755") or kind != "blob":
            raise ValueError("Unsupported CLI Anything resource")
        if int(git(repo, "cat-file", "-s", oid)) > MAX_FILE:
            raise ValueError("CLI Anything resource exceeds size limit")
        out = dest.joinpath(*safe_path(target).parts)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(git(repo, "cat-file", "blob", oid))
        out.chmod(0o644)
    for required in mappings.values():
        if not (dest / required).is_file():
            raise ValueError("Missing canonical resource: " + required)
    return manifest_for(dest)


def private_path(home, relative):
    path = home
    for part in relative.split("/"):
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Refusing symlinked directory: {path}")
        path.mkdir(exist_ok=True, mode=0o700)
        if not path.is_dir() or path.stat().st_uid != os.getuid():
            raise ValueError(f"Not a user-owned directory: {path}")
    return path

def stage_root(home):
    return private_path(home, ".local/share/cmd-toolset/skills/staged")

def store_stage(repo, commit, rows, row, path, home):
    root = stage_root(home)
    key = row["name"] + "-" + hashlib.sha256((commit + ":" + path).encode()).hexdigest()[:16]
    final = root / key
    if final.exists() or final.is_symlink():
        raise FileExistsError(f"Stage already exists: {key}")
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        temp = Path(tmp) / "stage"
        temp.mkdir(mode=0o700)
        content = temp / "content"
        content.mkdir()
        files = stage_tree(repo, rows, path, content)
        if row["name"] == "cli-anything" and path == "codex-skill":
            files = vendor_cli_anything(repo, rows, content)
        receipt = {"name": row["name"], "repository": row["repository"], "commit": commit,
                   "path": path, "files": files, "license_review_required": True}
        (temp / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        temp.rename(final)
    return {"stage_id": key, "path": str(final), "file_count": len(files),
            "activated": False, "review_required": True}

def install_stage(home, stage_id, agent, name):
    if not NAME.fullmatch(stage_id) or not NAME.fullmatch(name) or agent not in AGENTS:
        raise ValueError("Invalid stage, skill name or agent")
    stage = stage_root(home) / stage_id
    if stage.is_symlink() or (stage / "receipt.json").is_symlink():
        raise ValueError("Refusing symlinked stage")
    receipt = json.loads((stage / "receipt.json").read_text())
    source = stage / "content"
    if manifest_for(source) != receipt["files"] or not (source / "SKILL.md").is_file():
        raise ValueError("Staged files changed or are incomplete")
    parent = private_path(home, AGENTS[agent])
    dest = parent / name
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(f"Refusing to overwrite existing skill: {dest}")
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        copied = Path(tmp) / "skill"
        shutil.copytree(source, copied)
        if manifest_for(copied) != receipt["files"]:
            raise ValueError("Copied files changed")
        dest.mkdir(mode=0o700)
        try:
            for entry in copied.iterdir():
                entry.rename(dest / entry.name)
        except BaseException:
            shutil.rmtree(dest)
            raise
    return {"installed": str(dest), "commit": receipt["commit"], "agent": agent,
            "executed_upstream_code": False}

def register(parser):
    sub = parser.add_subparsers(dest="skill_action", required=True)
    sub.add_parser("list")
    bundle = sub.add_parser("bundle", help="Prepare, inspect or activate the default skill bundle")
    actions = bundle.add_subparsers(dest="bundle_action", required=True)
    prepare = actions.add_parser("prepare", help="Stage pinned bundle and preserve upstream notices")
    prepare.add_argument("--name", action="append")
    status = actions.add_parser("status", help="Inspect staged and installed bundle entries")
    status.add_argument("--agent", choices=AGENTS, default="agents")
    activate = actions.add_parser("activate", help="Explicitly activate reviewed bundle entries")
    activate.add_argument("--agent", choices=AGENTS, default="agents")
    activate.add_argument("--name", action="append")
    activate.add_argument("--documentation-only", action="store_true")
    activate.add_argument("--reviewed", action="store_true", required=True)
    discover = sub.add_parser("discover", help="Inspect pinned source and skill directories")
    discover.add_argument("name")
    stage = sub.add_parser("stage", help="Stage a pinned skill for review")
    stage.add_argument("name")
    stage.add_argument("--path", required=True)
    install = sub.add_parser("install", help="Install a reviewed skill into the current user account")
    install.add_argument("stage_id")
    install.add_argument("--agent", choices=AGENTS, required=True)
    install.add_argument("--name", required=True)
    install.add_argument("--reviewed", action="store_true", required=True)

def run(args):
    action = args.skill_action
    if action == "list":
        return list(catalog().values())
    if os.getuid() == 0:
        raise ValueError("Run skill management as the intended ordinary user, not root")
    if action == "bundle":
        from . import skill_bundle as b
        if args.bundle_action == "status":
            return b.status(Path.home(), args.agent)
        names = set(args.name) if args.name else {r["name"] for r in b.bundle()}
        if names - {r["name"] for r in b.bundle()}:
            raise ValueError("Unknown bundle skill name")
        if args.bundle_action == "prepare":
            return b.prepare(Path.home(), names)
        return b.activate(Path.home(), args.agent, names, args.documentation_only)
    if action == "install":
        if not args.reviewed:
            raise ValueError("Explicit skill review is required")
        return install_stage(Path.home(), args.stage_id, args.agent, args.name)
    row = catalog().get(args.name)
    if not row or not row.get("repository") or not row.get("commit"):
        raise ValueError("Unresolved source or commit")
    try:
        with tempfile.TemporaryDirectory(prefix="cmd-skill-") as temp:
            repo, commit = Path(temp), row["commit"]
            fetch(repo, row["repository"], commit)
            rows = tree(repo, commit)
            if action == "discover":
                return {"name": args.name, "repository": row["repository"], "commit": commit,
                        "paths": skill_paths(rows),
                        "license_candidates": [p for _, _, _, p in rows if "/" not in p and p.upper().startswith(("LICENSE", "COPYING", "NOTICE"))]}
            return store_stage(repo, commit, rows, row, args.path, Path.home())
    except subprocess.SubprocessError as exc:
        raise ValueError("Unable to fetch pinned skill source: " + str(exc)) from exc
