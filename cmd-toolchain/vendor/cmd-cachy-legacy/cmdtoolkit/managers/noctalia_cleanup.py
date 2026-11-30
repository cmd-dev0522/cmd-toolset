"""Safe user-only Noctalia cosmetic cleanup for alternate Hyprland rices.

No system packages are modified. Moves only exact legacy theme files after a
verified timestamped backup; preserves user settings and desktop sessions.
"""
from __future__ import annotations

import os
import tarfile
import tempfile
from pathlib import Path

LEGACY_FILES = (
    ".config/alacritty/themes/noctalia.toml",
    ".config/btop/themes/noctalia.theme",
    ".config/gtk-3.0/noctalia.css",
    ".config/gtk-3.0/noctalia-extensions.css",
    ".config/gtk-4.0/noctalia.css",
    ".config/gtk-4.0/noctalia-extensions.css",
    ".config/kitty/themes/noctalia.conf",
    ".config/qt6ct/colors/noctalia.conf",
    ".config/qt5ct/colors/noctalia.conf",
    ".local/share/color-schemes/noctalia.colors",
)

REFERENCE_FILES = (
    ".config/gtk-3.0/gtk.css",
    ".config/gtk-4.0/gtk.css",
    ".config/kitty/kitty.conf",
    ".config/qt6ct/qt6ct.conf",
)


def sanitize_refs(name: str, content: str) -> str:
    """Change only known Noctalia imports. Never rewrite unrelated settings."""
    lines = content.splitlines(keepends=True)
    result = []
    had_palette = False
    for line in lines:
        simple = line.strip().lower()
        if name.endswith("/gtk.css") and simple in (
            "@import url(\"noctalia.css\");",
            "@import url('noctalia.css');",
        ):
            continue
        if name.endswith("/kitty.conf") and simple == "include themes/noctalia.conf":
            continue
        if name.endswith("/qt6ct.conf") and simple.startswith("color_scheme_path=") and "noctalia.conf" in simple:
            result.append("color_scheme_path=\n")
            had_palette = True
            continue
        result.append(line)
    if had_palette:
        result = [
            "custom_palette=false\n" if line.strip().lower()=="custom_palette=true" else line
            for line in result
        ]
    return "".join(result)


def audit(home: Path):
    home = Path(home)
    existing = [
        name for name in LEGACY_FILES
        if (home / name).exists() or (home / name).is_symlink()
    ]
    changed = {}
    for name in REFERENCE_FILES:
        target = home / name
        if target.is_file() and not target.is_symlink():
            current=target.read_text(encoding="utf-8")
            modified=sanitize_refs(name,current)
            if modified!=current:
                changed[name]=modified
    return existing,changed


def clean(home: Path, *, dry_run: bool = True, backup_root: Path | None = None):
    """Returns audit without mutations unless dry_run=False."""
    home = Path(home)
    existing, changed = audit(home)
    if dry_run or not existing and not changed:
        return {
            "removed": existing,
            "edited": list(changed),
            "backup": None,
            "dry_run": dry_run,
        }
    root = backup_root or home / ".local/state/cmd-cachyos-stack/noctalia-cleanup"
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    f=tempfile.NamedTemporaryFile(
        dir=root,prefix="before-noctalia-clean-",suffix=".tar.gz",delete=False
    )
    path=Path(f.name)
    f.close()
    path.chmod(0o600)
    try:
        with tarfile.open(path,"w:gz",dereference=False) as arc:
            for name in (*existing,*changed):
                arc.add(home/name,arcname=name,recursive=False)
        with tarfile.open(path,"r:gz") as verify:
            archive=set(verify.getnames())
            if archive!=set((*existing,*changed)):
                raise RuntimeError("Incomplete Noctalia backup archive; abort cleanup")
        for name, replacement in changed.items():
            target=home/name
            temporary=target.with_name(target.name+".cmd-noctalia-tmp")
            if temporary.exists():
                raise RuntimeError(f"Refusing to overwrite {temporary}")
            try:
                temporary.write_text(replacement,encoding="utf-8")
                os.chmod(temporary,target.stat().st_mode & 0o777)
                os.replace(temporary,target)
            finally:
                temporary.unlink(missing_ok=True)
        for name in existing:
            target=home/name
            if target.is_file() or target.is_symlink():
                target.unlink()
        return {"removed":existing,"edited":list(changed),"backup":str(path),"dry_run":False}
    except BaseException:
        raise


if __name__ == "__main__":
    import argparse
    import json
    parser = argparse.ArgumentParser(description="Backup and remove known leftover Noctalia user themes")
    parser.add_argument("home",type=Path)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    result=clean(args.home,dry_run=not args.apply)
    print(json.dumps(result,indent=2))
