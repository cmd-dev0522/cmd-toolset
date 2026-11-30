"""Local-only package inventory and safe Arch package actions.

No network calls, sudo invocations, repository changes or installs occur here.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass

VALID_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_-]*$")

def installed_packages(*, runner=subprocess.run, which=shutil.which) -> dict[str, str]:
    """Read only the local pacman package DB; return package -> installed version."""
    if not which("pacman"):
        return {}
    try:
        run = runner(["pacman", "-Q"], capture_output=True, text=True, timeout=8, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if run.returncode:
        return {}
    found = {}
    for line in run.stdout.splitlines():
        fields = line.split(maxsplit=1)
        if len(fields) == 2 and VALID_NAME.fullmatch(fields[0]):
            found[fields[0]] = fields[1]
    return found


def available_sync_packages(*, runner=subprocess.run,
                            which=shutil.which) -> set[str] | None:
    """Read enabled pacman sync repositories without refresh or privileges.

    Return None if their local database cannot be inspected. An empty or
    failed query is *not* evidence that every package is unavailable.
    AUR packages are deliberately excluded: they require a separate review.
    """
    if not which("pacman"):
        return None
    try:
        result = runner(["pacman", "-Slq"], capture_output=True, text=True,
                        timeout=12, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    names = {name for name in result.stdout.splitlines()
             if VALID_NAME.fullmatch(name)}
    return names or None


@dataclass
class PackagePlan:
    missing: list[str]
    installed: dict[str,str]
    def as_dict(self):
        return {
            "not_installed": self.missing,
            "installed": self.installed,
            "already_installed": len(self.installed),
            "not_installed_count": len(self.missing),
        }

def classify(packages, inventory):
    names = list(dict.fromkeys(packages))
    if len(names) > 128 or any(not isinstance(name, str) or not VALID_NAME.fullmatch(name) for name in names):
        raise ValueError("Invalid or excessive package selection")
    return PackagePlan(
        [name for name in names if name not in inventory],
        {name: inventory[name] for name in names if name in inventory},
    )

def pacman_upgrade_command(packages):
    """Full Arch system upgrade + selected packages (no partial upgrades)."""
    names = list(dict.fromkeys(packages))
    if len(names) > 48 or any(not isinstance(name, str) or not VALID_NAME.fullmatch(name) for name in names):
        raise ValueError("Provide up to 48 valid package names")
    return ["sudo", "pacman", "-Syu", "--needed", *names]
