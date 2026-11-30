"""Independent optional containers/VMs installation planning and approved actions.

Installed state is inspected read-only. AUR and Docker deployments are distinct
from pacman and require the same explicit typed APPLY as ordinary packages.
No container engine modes, existing containers, or systemd services are changed.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
from .package_inventory import installed_packages, classify, VALID_NAME

ADDONS = ("incus", "distrobox", "vmware", "dockhand")
PACMAN_ADDONS = {"incus": ("incus",), "distrobox": ("distrobox",)}
VMWARE_PACKAGE = "vmware-workstation"
DOCKHAND_IMAGE = "fnsys/dockhand:v1.0.43"  # fixed version, not floating latest
COMPOSE = """services:
  dockhand:
    image: fnsys/dockhand:v1.0.43
    container_name: cmd-toolset-dockhand
    restart: unless-stopped
    ports:
      - "127.0.0.1:3000:3000"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - cmd_toolset_dockhand_data:/app/data

volumes:
  cmd_toolset_dockhand_data:
"""

@dataclass
class AddonPlan:
    selected: list[str]
    pacman: list[str]
    aur: list[str]
    compose: bool
    blocked: dict[str, str]
    already_installed: list[str]

    def to_dict(self):
        return {
            "selected": self.selected,
            "pacman": self.pacman,
            "aur": self.aur,
            "dockhand_compose": self.compose,
            "blocked": self.blocked,
            "already_installed": self.already_installed,
        }


def _has_compose(*, which=shutil.which, runner=subprocess.run):
    if not which("docker"):
        return False
    try:
        result = runner(["docker", "compose", "version"], capture_output=True,
                        timeout=5, text=True, check=False)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _docker_running(*, which=shutil.which, runner=subprocess.run):
    if not which("docker"):
        return False
    try:
        result = runner(["docker", "info", "--format", "{{.ServerVersion}}"],
                        capture_output=True, timeout=5, text=True, check=False)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def plan_addons(names, *, inventory=None, which=shutil.which, runner=subprocess.run):
    selected = list(dict.fromkeys(names))
    if any(name not in ADDONS for name in selected):
        raise ValueError("Invalid container or VM addon")
    versions = inventory if inventory is not None else installed_packages()
    pacman = []
    aur = []
    compose = False
    blocked = {}
    installed = []

    for name in selected:
        if name in PACMAN_ADDONS:
            packages = PACMAN_ADDONS[name]
            missing = classify(packages, versions).missing
            if missing:
                pacman.extend(missing)
            else:
                installed.append(name)
        elif name == "vmware":
            if VMWARE_PACKAGE in versions:
                installed.append(name)
            elif which("paru") or which("yay"):
                aur.append(VMWARE_PACKAGE)
            else:
                blocked[name] = (
                    "VMware Workstation requires a configured AUR helper "
                    "(paru or yay) and an interactive PKGBUILD review."
                )
        elif name == "dockhand":
            if not _has_compose(which=which, runner=runner):
                blocked[name] = "Dockhand requires Docker CLI with Compose V2."
            elif not _docker_running(which=which, runner=runner):
                from .container_engines import docker_access_plan
                access = docker_access_plan()
                blocked[name] = ("Dockhand requires access to an active Docker API. "
                                 + "; ".join(access["recovery_steps"])
                                 + " Run cmd-toolset-cli engines docker-access for diagnostics.")
            else:
                compose = True
    return AddonPlan(selected, pacman, aur, compose, blocked, installed)


def _compose_path(home):
    return Path(home) / ".local" / "share" / "cmd-toolset" / "dockhand" / "compose.yaml"


def execute_addon_plan(addons, packages=(), *, home=None, runner=subprocess.run):
    """Called ONLY after the Textual typed APPLY confirmation completed."""
    if len(packages) > 48 or any(
        not isinstance(pkg, str) or not VALID_NAME.fullmatch(pkg) for pkg in packages
    ):
        raise ValueError("Invalid package list for container installation")
    selected = list(dict.fromkeys(addons))
    versions = installed_packages()
    plan = plan_addons(selected, inventory=versions)
    if plan.blocked:
        raise RuntimeError("Cannot install selected addons: " + str(plan.blocked))
    # Stage all prerequisites before any package-manager or Docker write.
    # This prevents a failed Dockhand prerequisites check from leaving a
    # partially applied pacman package installation.
    all_pacman = list(dict.fromkeys(list(packages) + plan.pacman))
    commands = []
    if all_pacman:
        commands.append(["sudo", "pacman", "-S", "--needed", *all_pacman])
    if plan.aur:
        helper = shutil.which("paru") or shutil.which("yay")
        if not helper:
            raise RuntimeError("AUR helper not available")
        commands.append([helper, "-S", "--needed", *plan.aur])
    path = _compose_path(home or Path.home())
    if plan.compose:
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("Refusing symlinked Dockhand Compose path")
        if path.exists() and path.read_text(encoding="utf-8") != COMPOSE:
            raise FileExistsError(
                "Dockhand Compose file was customized; refusing to replace " + str(path)
            )
        commands.append(["docker", "compose", "-f", str(path), "up", "-d"])
    for argv in commands:
        if argv[0] == "docker":
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not path.exists():
                path.write_text(COMPOSE, encoding="utf-8")
                path.chmod(0o600)
        result = runner(argv, check=False)
        if result.returncode:
            raise RuntimeError(f"Installer failed ({argv[0]}) code {result.returncode}")
    return {"executed": bool(commands), "commands": commands,
            "already_installed": plan.already_installed}
