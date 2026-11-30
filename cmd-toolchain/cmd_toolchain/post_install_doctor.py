"""Read-only post-install diagnostics for explicitly chosen CMD Toolset components."""
# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

from .package_inventory import installed_packages
from .repository_setup import pacman_sections, validate


def report(*, selected_packages=(), repository_enabled=False,
           repository_sources=(), configure_flatpak=False,
           nix_scope="single-user", inventory=None, conf=Path("/etc/pacman.conf"),
           which=shutil.which, runner=subprocess.run):
    """Inspect actual host state. A saved checkbox is not evidence of setup."""
    sources = list(repository_sources)
    validate(sources, repository_enabled, configure_flatpak, nix_scope)
    installed = installed_packages() if inventory is None else inventory
    sections = set(pacman_sections(conf))
    checks = []
    def check(name, ok, description):
        checks.append({"name": name, "status": "PASS" if ok else "MISSING",
                       "description": description})
    names = list(dict.fromkeys(selected_packages))
    pkg_missing = [name for name in names if name not in installed]
    check("Selected native packages", not pkg_missing,
          f"{len(names)-len(pkg_missing)}/{len(names)} installed; "
          + (", ".join(pkg_missing[:12]) if pkg_missing else "all present")
          + (" ..." if len(pkg_missing)>12 else ""))
    if repository_enabled:
        for source in sources:
            if source == "athena_blackarch":
                present = {"athena","blackarch"} <= sections
                mirrors = (Path("/etc/pacman.d/athena-mirrorlist").is_file()
                           and Path("/etc/pacman.d/blackarch-mirrorlist").is_file())
                check("Athena + BlackArch", present and mirrors,
                      "Both signed repositories and mirrorlists required")
            elif source == "chaotic_aur":
                check("Chaotic-AUR", "chaotic-aur" in sections
                      and Path("/etc/pacman.d/chaotic-mirrorlist").is_file(),
                      "Signed repository and mirrorlist required")
            elif source == "garuda":
                try:
                    import re
                    data = Path(conf).read_text(encoding="utf-8")
                    match = re.search(r"(?ms)^\[garuda\]\s*$(.*?)(?=^\[|\Z)", data)
                    safe = bool(match and re.search(
                        r"(?m)^Usage\s*=\s*Sync\s+Search\s*$", match.group(1)))
                except OSError:
                    safe = False
                check("Garuda", safe, "Search-only; never a default upgrade source")
            elif source in {"paru", "yay", "flatpak", "nix"}:
                check(source, which(source) is not None,
                      "Executable available on PATH")
        if "flatpak" in sources and configure_flatpak:
            ok = False
            if which("flatpak"):
                try:
                    done = runner(["flatpak", "remotes", "--user", "--columns=name"],
                                  capture_output=True, text=True, timeout=8,
                                  check=False)
                    ok = done.returncode == 0 and "flathub" in done.stdout.splitlines()
                except (OSError, subprocess.TimeoutExpired):
                    pass
            check("Flathub", ok, "User remote configured")
        if "nix" in sources and nix_scope == "multi-user":
            ok = False
            if which("systemctl"):
                try:
                    done = runner(["systemctl", "is-active", "nix-daemon.socket"],
                                  capture_output=True, text=True, timeout=8,
                                  check=False)
                    ok = done.returncode == 0 and done.stdout.strip() == "active"
                except (OSError, subprocess.TimeoutExpired):
                    pass
            check("Nix daemon", ok, "Multi-user socket active")
    return {"checks": checks, "passed": sum(c["status"] == "PASS" for c in checks),
            "missing": sum(c["status"] != "PASS" for c in checks),
            "all_pass": all(c["status"] == "PASS" for c in checks),
            "read_only": True}


def print_report(data):
    print("\n" + "=" * 60)
    print("CMD TOOLSET  |  POST-INSTALL DOCTOR")
    print("=" * 60)
    for item in data["checks"]:
        print(f"[{item['status']}] {item['name']}: {item['description']}")
    print(f"DOCTOR RESULT: {data['passed']} passed / {data['missing']} missing")
    if data["missing"]:
        print("Missing components remain selected but are NOT verified as installed.")
    print("=" * 60)
