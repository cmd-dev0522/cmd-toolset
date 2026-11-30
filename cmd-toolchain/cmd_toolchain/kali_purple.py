"""Kali Purple inventory, provider resolution and guarded source fallback."""
from __future__ import annotations
import json,os,re,shutil,subprocess,sys,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
MANIFEST=Path(__file__).resolve().parent/"data/kali_purple_tools.json"
STATE=Path.home()/".local/share/cmd-toolset/kali-purple"
ID=re.compile(r"^[a-z0-9][a-z0-9-]{0,90}$")
PKG=re.compile(r"^[A-Za-z0-9][A-Za-z0-9+._-]{0,119}$")
SHA=re.compile(r"^[0-9a-f]{40}$")
GROUPS=("identify","protect","detect","respond","recover","forensics","featured")
RECIPE_ALLOWLIST={
 "python3-dfdatetime":"log2timeline/dfdatetime",
 "python3-dfvfs":"log2timeline/dfvfs",
 "python3-dfwinreg":"log2timeline/dfwinreg",
}

def load_manifest(path=MANIFEST):
    path=Path(path)
    if path.is_symlink():raise ValueError("Symlinked Kali Purple manifest refused")
    data=json.loads(path.read_text(encoding="utf-8"))
    if (data.get("schema_version")!=1 or not isinstance(data.get("tools"),list)
            or not 141<=len(data["tools"])<=500):
        raise ValueError("Incomplete Kali Purple tool manifest")
    ids=set()
    for row in data["tools"]:
        key=row.get("id")
        if not isinstance(key,str) or not ID.fullmatch(key) or key in ids:
            raise ValueError("Invalid/duplicate Kali Purple ID")
        ids.add(key)
        if not isinstance(row.get("groups"),list) or any(
            g not in GROUPS for g in row["groups"]
        ):
            raise ValueError("Unknown Kali Purple category")
        providers=row.get("providers")
        if not isinstance(providers,dict) or any(
            provider not in ("arch","blackarch","chaotic","nix") or
            (value is not None and
             (not isinstance(value,str) or not PKG.fullmatch(value)))
            for provider,value in providers.items()
        ):
            raise ValueError("Invalid provider/package mapping")
        recipe=row.get("recipe")
        if recipe:
            repo=RECIPE_ALLOWLIST.get(key)
            if not repo or recipe.get("kind")!="python-venv" or (
                recipe.get("git_url")!="https://github.com/"+repo+".git"
            ) or not isinstance(recipe.get("commit"),str) or not SHA.fullmatch(
                recipe["commit"]
            ) or recipe.get("reviewed") is not True or not re.fullmatch(
                r"[a-z_][a-z0-9_]*",recipe.get("module","")
            ):
                raise ValueError("Source recipe not approved/pinned")
    return data

def tool_lookup(doc=None):
    return {t["id"]:t for t in (doc or load_manifest())["tools"]}

def validate_selection(selected,doc=None):
    if not isinstance(selected,(tuple,list)) or len(selected)>len(tool_lookup(doc)):
        raise ValueError("Kali Purple selections must be a list")
    known=tool_lookup(doc)
    if any(not isinstance(x,str) or x not in known for x in selected):
        raise ValueError("Unknown Kali Purple selection")
    if len(set(selected))!=len(selected):
        raise ValueError("Repeated Kali Purple selection")
    return list(selected)

def inventory(group=None,source=None):
    if group and group not in GROUPS:raise ValueError("Unknown Kali Purple group")
    if source and source not in ("arch","blackarch","chaotic","nix","unverified"):
        raise ValueError("Unknown Kali Purple package provider")
    doc=load_manifest()
    rows=[x for x in doc["tools"] if
          (not group or group in x["groups"]) and
          (not source or x["preferred"]==source)]
    return {"count":len(rows),"checked_on":doc["inventory_checked"],
            "priority":doc["repo_priority"],"tools":rows,"executed":False}

def installed_packages():
    from .package_inventory import installed_packages as get
    return get()

def configured_repos(path=Path("/etc/pacman.conf")):
    try: config=Path(path).read_text(encoding="utf-8")
    except OSError:return set()
    return set(re.findall(r"^\s*\[([A-Za-z0-9_-]+)\]\s*$",
                          config,re.MULTILINE))

def private_path(tool,root=STATE):
    if not ID.fullmatch(tool):raise ValueError("Invalid tool directory")
    root=Path(root).expanduser()
    if root.is_symlink() or root.exists() and not root.is_dir():
        raise ValueError("Unsafe managed source root")
    path=root/tool
    if path.is_symlink():raise ValueError("Refusing symlinked source installation")
    return path

def source_installed(tool,root=STATE):
    if not tool.get("recipe"):return False
    dest=private_path(tool["id"],root)
    receipt=dest/"receipt.json"
    if not receipt.is_file() or receipt.is_symlink():return False
    try:
        data=json.loads(receipt.read_text(encoding="utf-8"))
    except (ValueError,OSError):
        return False
    return data.get("id")==tool["id"] and data.get("commit")==(
        tool.get("recipe") or {}
    ).get("commit")

def plan(selected,*,doc=None,installed=None,repos=None,which=shutil.which,root=STATE):
    doc=doc or load_manifest()
    selected=validate_selection(selected,doc)
    known=tool_lookup(doc)
    installed=installed if installed is not None else installed_packages()
    repos=repos if repos is not None else configured_repos()
    out={"selected":selected,"actions":[],"ready":[],"installed":[],
         "deferred":{},"executed":False,"requires_explicit_apply":True}
    dedup=set()
    for ident in selected:
        tool=known[ident]
        chosen=next(((p,tool["providers"][p])
                     for p in ("arch","blackarch","chaotic","nix")
                     if tool["providers"].get(p)),None)
        if chosen:
            provider,pkg=chosen
            if provider!="nix" and pkg in installed:
                out["installed"].append(ident);continue
            if provider=="blackarch" and "blackarch" not in repos:
                out["deferred"][ident]="BlackArch repo not enabled";continue
            if provider=="chaotic" and "chaotic-aur" not in repos:
                out["deferred"][ident]="Chaotic-AUR repo not enabled";continue
            if provider=="nix" and not which("nix"):
                out["deferred"][ident]="Nix not installed/configured";continue
            argv=(["nix","--extra-experimental-features","nix-command flakes",
                   "profile","install","nixpkgs#"+pkg] if provider=="nix"
                  else ["sudo","pacman","-S","--needed","--",pkg])
            if (provider,pkg) not in dedup:
                out["actions"].append({"tool":ident,"provider":provider,
                                       "package":pkg,"command":argv})
                dedup.add((provider,pkg))
            out["ready"].append(ident);continue
        if source_installed(tool,root):
            out["installed"].append(ident);continue
        recipe=tool.get("recipe")
        if recipe:
            if not which("git") or not which("python3"):
                out["deferred"][ident]="git or Python 3 not installed";continue
            out["actions"].append({"tool":ident,"provider":"source",
                                   "method":"python-venv",
                                   "git_url":recipe["git_url"],
                                   "commit":recipe["commit"],
                                   "destination":str(private_path(ident,root)),
                                   "review_required":True})
            out["ready"].append(ident)
        else:
            strategy=tool.get("strategy","review")
            prefix={"service":"Multi-service platform deployment requires review: ",
                    "special":"Kali/Debian-specific; do not auto port: ",
                    "alias":"Package alias equivalence not reviewed: ",
                    "source":"Source build recipe not reviewed: ",
                    "python":"Python dependency recipe not reviewed: "}.get(
                        strategy,"Unreviewed installer: ")
            out["deferred"][ident]=prefix+(
                tool.get("review_note") or "no safe recipe")
    out["can_apply"]=bool(out["actions"])
    out["action_count"]=len(out["actions"])
    return out

def _run(args,*,cwd=None):
    environment={**os.environ,"GIT_TERMINAL_PROMPT":"0",
                 "GIT_CONFIG_GLOBAL":os.devnull,"PIP_NO_INPUT":"1"}
    subprocess.run(args,cwd=cwd,env=environment,check=True,timeout=1200)

def build_python(tool,*,root=STATE,run=_run,verify_commit=None):
    """Isolated per-user build of an immutable reviewed Python source revision."""
    if os.geteuid()==0:raise RuntimeError("Do not build source as root")
    ident=tool["id"];r=tool.get("recipe") or {}
    if RECIPE_ALLOWLIST.get(ident) is None or (
        r.get("git_url")!="https://github.com/"+RECIPE_ALLOWLIST[ident]+".git"
    ) or not SHA.fullmatch(r.get("commit","")):
        raise ValueError("Unreviewed source recipe")
    dest=private_path(ident,root)
    if dest.exists():
        if source_installed(tool,root):return {"tool":ident,"already_installed":True}
        raise RuntimeError("Unmanaged destination exists; refusing overwrite")
    dest.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    if dest.parent.is_symlink():raise RuntimeError("Unsafe source directory")
    # A virtualenv must be created at its FINAL path: moving it later breaks
    # pip-generated console entrypoint shebangs and some compiled resources.
    # A failed build is rolled back before any managed receipt is published.
    dest.mkdir(mode=0o700)
    try:
        with tempfile.TemporaryDirectory(dir=dest.parent,
                                         prefix=".source-stage-") as td:
            source=Path(td)/"src"
            run(["git","init","-q",str(source)])
            run(["git","-C",str(source),"remote","add","origin",r["git_url"]])
            run(["git","-C",str(source),"-c","protocol.file.allow=never",
                 "-c","core.hooksPath=/dev/null","fetch","--depth","1",
                 "--no-tags","origin",r["commit"]])
            run(["git","-C",str(source),"-c","core.hooksPath=/dev/null",
                 "checkout","--detach","FETCH_HEAD"])
            if verify_commit is None:
                actual=subprocess.run(["git","-C",str(source),"rev-parse","HEAD"],
                                      capture_output=True,text=True,check=True,
                                      timeout=15).stdout.strip()
            else:actual=verify_commit(source)
            if actual!=r["commit"]:
                raise RuntimeError("Source HEAD differs from pinned Git commit")
            venv=dest/"venv"
            run([sys.executable,"-m","venv",str(venv)])
            python=venv/"bin/python"
            run([str(python),"-m","pip","install","--no-input",
                 "--disable-pip-version-check",str(source)])
            run([str(python),"-c",
                 "import importlib;importlib.import_module("+repr(r["module"])+")"])
        (dest/"receipt.json").write_text(json.dumps({
            "schema":1,"id":ident,"commit":r["commit"],
            "source_url":r["git_url"],"method":"python-venv",
        },indent=2)+"\n",encoding="utf-8")
    except BaseException:
        if dest.exists() and not dest.is_symlink():
            shutil.rmtree(dest)
        raise
    return {"tool":ident,"provider":"source","installed":True,
            "destination":str(dest),"commit":r["commit"]}

def uninstall(ident,*,doc=None,root=STATE,apply=False):
    known=tool_lookup(doc)
    if ident not in known:raise ValueError("Unknown Kali Purple tool")
    if not source_installed(known[ident],root):
        raise RuntimeError("No matching managed source receipt; refusing removal")
    dest=private_path(ident,root)
    if not apply:
        return {"executed":False,"path":str(dest),"action":"uninstall private source"}
    if os.geteuid()==0:raise RuntimeError("Refusing to remove source as root")
    shutil.rmtree(dest)
    return {"executed":True,"removed":str(dest)}

def install(selected,*,apply=False,allow_source=False,doc=None,installed=None,
            repos=None,which=shutil.which,root=STATE,run=_run):
    doc=doc or load_manifest()
    preview=plan(selected,doc=doc,installed=installed,repos=repos,which=which,root=root)
    if not apply or not preview["can_apply"]:
        return preview
    if any(x["provider"]=="source" for x in preview["actions"]) and not allow_source:
        raise ValueError("Source build execution requires explicit --review-sources")
    done=[]
    for action in preview["actions"]:
        if action["provider"]=="source":
            done.append(build_python(tool_lookup(doc)[action["tool"]],root=root,run=run))
        else:
            run(action["command"])
            done.append({"tool":action["tool"],"provider":action["provider"],
                         "package":action["package"],"installed":True})
    return {**preview,"executed":bool(done),"results":done}
