#!/usr/bin/env python3
"""Source-only classic CMD-Cachy Textual TUI release builder.

Produces an independently extractable cmd-toolset workspace with:
- one TUI + one CLI entrypoint;
- Cachy/Athena extensions;
- ORIGINAL CMD-Cachy UI sources in separate cmd-rice-experimental;
- safety adapter; no private files, databases, user virtualenvs, or caches.
"""
from __future__ import annotations

from datetime import date
from hashlib import sha256
from pathlib import Path
import os
import re
import zipfile

ROOT = Path(__file__).resolve().parents[2]
DESTINATION = Path.home() / "Projects" / "Releases"
PROJECTS = (
    "cmd-toolchain",
    "cmd-toolchain-cachy",
    "cmd-toolchain-athena",
)
ORIGINAL = ROOT / "cmd-rice-experimental" / "cmd-cachy-legacy"
SKIP_DIRS = {
    ".git", "__pycache__", ".pytest_cache", ".pixi", ".venv", "node_modules",
    "backups", "instances", "secrets", "target", "dist", "build", ".cache",
}
SKIP_EXT = {".pyc", ".pem", ".key", ".log", ".zip", ".sqlite", ".db", ".bak"}
ORIGINAL_HASH = {
    "app.py": "12c59c8bec3ff0b9b603b3758df80761a06a3fa474ff6da998b5fb553d42faec",
    "themes.py": "178f77fa50b818652ca04af1af9a61b4bdc9c412e880796938a078c9e9929afd",
    "color_picker.py": "f7fc7194e0ba54c6f1582b936238ed8b51ec27103707f0c0662aafbfddbb91ef",
    "branding.py": "718b5caefe89863342a99e99b4940d00670b67956358449811321c882abd3c69",
}

def include(file: Path) -> bool:
    if file.is_symlink() or not file.is_file():
        return False
    relative = file.relative_to(ROOT)
    if set(relative.parts).intersection(SKIP_DIRS):
        return False
    if any(part == ".env" or part.startswith(".env.") and part != ".env.example"
           for part in relative.parts):
        return False
    if file.suffix in SKIP_EXT:
        return False
    if file.stat().st_size > 4 * 1024 * 1024:
        raise RuntimeError("Unexpected oversized source file: " + str(file))
    contents = file.read_bytes()
    for secret in (
        rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----",
        rb"ghp_[A-Za-z0-9]{35,}",
        rb"github_pat_[A-Za-z0-9_]{65,}",
    ):
        if re.search(secret, contents):
            raise RuntimeError("Suspected secret in " + str(file))
    return True

def build():
    if not ORIGINAL.is_dir():
        raise RuntimeError("Original CMD-Cachy source archive must be extracted separately")
    for name, expected in ORIGINAL_HASH.items():
        file = ORIGINAL / "cmdtoolkit" / "tui" / name
        if sha256(file.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Original UI source hash differs from latest archive: " + name)
    entries = [ROOT / "README.md"]
    # Ship the exact audited package/source availability data alongside the
    # production source catalog so offline reviews remain reproducible.
    report_files = (
        "kali-purple-repository-audit-20261122.md",
        "kali-purple-repository-audit-20261122.csv",
        "kali-purple-repository-audit-20261122.json",
        "kali-purple-source-build-fallback-20261122.md",
        "kali-purple-source-build-fallback-20261122.csv",
        "kali-purple-source-build-fallback-20261122.json",
    )
    entries.extend(ROOT / "cmd-toolchain/research" / name for name in report_files)
    entries.append(ROOT / "cmd-toolchain/scripts/generate_kali_purple_manifest.py")
    entries.append(ROOT / "cmd-toolchain/scripts/update_kali_purple_descriptions.py")
    entries.append(ROOT / "cmd-toolchain/scripts/refine_kali_purple_descriptions.py")
    for project in PROJECTS:
        folder = ROOT / project
        if not folder.is_dir():
            raise RuntimeError("Missing source extension: " + project)
        entries.extend(
            file for file in sorted(folder.rglob("*"))
            if include(file)
        )
    entries.extend(
        file for file in sorted(ORIGINAL.rglob("*"))
        if include(file)
    )
    today = date.today().strftime("%Y%m%d")
    path = DESTINATION / f"cmd-toolset-classic-textual-v0.2.22-{today}.zip"
    if path.exists():
        raise RuntimeError("Refusing to overwrite existing release " + str(path))
    DESTINATION.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=8) as bundle:
        for file in entries:
            bundle.write(file, str(Path("cmd-toolset") / file.relative_to(ROOT)))
    with zipfile.ZipFile(path) as bundle:
        assert bundle.testzip() is None
        names = set(bundle.namelist())
        for name in (
            "cmd-toolset/cmd-toolchain/cmd-toolset",
            "cmd-toolset/cmd-toolchain/cmd-toolset-cli",
            "cmd-toolset/cmd-toolchain-cachy/classic_ui.py",
            "cmd-toolset/cmd-rice-experimental/cmd-cachy-legacy/cmdtoolkit/tui/app.py",
            "cmd-toolset/cmd-rice-experimental/cmd-cachy-legacy/cmdtoolkit/tui/color_picker.py",
        ):
            if name not in names:
                raise RuntimeError("Incomplete classic UI release: " + name)
    digest = sha256(path.read_bytes()).hexdigest()
    sums = DESTINATION / (path.name + ".sha256")
    sums.write_text(f"{digest}  {path.name}\n", encoding="utf-8")
    print("Release:", path)
    print("Source files:", len(entries))
    print("Size:", path.stat().st_size)
    print("SHA256:", digest)
    print("Checksums:", sums)

if __name__ == "__main__":
    build()
