"""Athena cyber-role selection and guarded auto-provisioning.

Both CLI and TUI use the same installer: after explicit APPLY it configures
Athena + BlackArch, installs cyber-toolkit and then installs requested roles.
Saving configuration or previewing plans never modifies the operating system.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROLE_LABELS = {
    "blue": "Blue Teamer",
    "bountyhunter": "Bug Bounty Hunter",
    "cracker": "Cracker Specialist",
    "dos": "DoS Tester",
    "student": "Enthusiast Student",
    "forensic": "Forensic Analyst",
    "malware": "Malware Analyst",
    "mobile": "Mobile Analyst",
    "network": "Network Analyst",
    "osint": "OSINT Specialist",
    "red": "Red Teamer",
    "web": "Web Pentester",
}
ROLE_IDS = tuple(ROLE_LABELS)
ROLE_DOCS = "https://athenaos.org/en/resources/pentesting-tools/"
ROLE_DIR = Path.home() / ".config" / "cyber-toolkit" / "roles"


def check_roles(names):
    if not isinstance(names, (list, tuple)) or len(names) > len(ROLE_IDS):
        raise ValueError("Invalid Athena role selection")
    if any(not isinstance(name, str) or name not in ROLE_IDS for name in names):
        raise ValueError("Unsupported Athena cyber role")
    if len(set(names)) != len(names):
        raise ValueError("Duplicate Athena roles")
    return list(names)


def role_file(role, directory=None):
    """Locate upstream's existing user role file without guessing its format."""
    check_roles([role])
    root = Path(directory) if directory is not None else ROLE_DIR
    if root.is_symlink() or not root.is_dir():
        return None
    for suffix in ("", ".txt", ".conf", ".list", ".packages"):
        p = root / (role + suffix)
        if p.is_file() and not p.is_symlink():
            return p
    return None


def role_file_info(role, directory=None):
    path = role_file(role, directory)
    return {"path": str(path) if path else None,
            "editable_by_user": bool(path and path.stat().st_mode & 0o200),
            "source": "upstream cyber-toolkit user config (not managed by CMD Toolset)"}


def configured_repo_names(path=Path("/etc/pacman.conf")):
    """Read pacman repository section headers, not a repository allowlist."""
    try:
        contents = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []
    return [line.strip()[1:-1].lower() for line in contents.splitlines()
            if line.strip().startswith("[") and line.strip().endswith("]")
            and not line.lstrip().startswith("#")]


def plan_roles(names, *, which=shutil.which, repo_path=Path("/etc/pacman.conf"),
               role_directory=None):
    selected = check_roles(names)
    present = configured_repo_names(repo_path)
    cli = which("cyber-toolkit")
    blocked = []
    # A missing cyber-toolkit is installed automatically in approved runs.
    if not which("sudo"):
        blocked.append("sudo is unavailable.")
    if not which("pacman"):
        blocked.append("Arch pacman is unavailable.")
    if not which("pacman-key"):
        blocked.append("pacman-key is unavailable.")
    if not which("bash"):
        blocked.append("bash is unavailable.")
    needed = [name for name in ("athena", "blackarch") if name not in present]
    return {
        "backend": "Athena OS cyber-toolkit",
        "roles": [{"id": role, "name": ROLE_LABELS[role],
                   "definition": role_file_info(role, role_directory)}
                  for role in selected],
        "selected_count": len(selected),
        "repository_sections": present,
        "cyber_toolkit_installed": bool(cli),
        "commands": [["sudo", "cyber-toolkit", role] for role in selected],
        "prerequisites": {
            "repositories_to_configure": needed,
            "install_cyber_toolkit": not bool(cli),
            "system_upgrade_required": bool(selected) and (bool(needed) or not bool(cli)),
        },
        "steps": (
            ["Fetch and checksum-verify the official BlackArch bootstrap, validate Athena mirrors"]
            if needed else []
        ) + (["Backup pacman.conf; configure Athena and BlackArch signing keys/repositories"]
             if needed else []) + (
            ["sudo pacman -Syu --needed cyber-toolkit (full Arch system upgrade)"]
            if selected and (needed or not cli) else []
        ) + [f"sudo cyber-toolkit {name}" for name in selected],
        "blockers": blocked,
        "can_apply": bool(selected) and not blocked,
        "automatically_enables_repositories": bool(needed),
        "requires_explicit_apply": True,
        "documentation": ROLE_DOCS,
    }


def install_roles(names, *, apply=False):
    """Never call sudo or change system configuration during a preview."""
    plan = plan_roles(names)
    plan["executed"] = False
    if not apply:
        return plan
    if not plan["can_apply"]:
        raise RuntimeError("Installation blocked: " + "; ".join(plan["blockers"] or ["No roles selected"]))
    from .athena_provision import apply_athena_roles
    result = apply_athena_roles(check_roles(names))
    return {**plan, "executed": True, "result": result}


def inventory(selected=(), *, which=shutil.which, repo_path=Path("/etc/pacman.conf"),
              role_directory=None):
    chosen = check_roles(selected)
    plan = plan_roles(chosen, which=which, repo_path=repo_path,
                      role_directory=role_directory)
    plan["catalog"] = [{"id": role, "name": name,
                         "selected": role in chosen,
                         "definition": role_file_info(role, role_directory)}
                        for role, name in ROLE_LABELS.items()]
    return plan
