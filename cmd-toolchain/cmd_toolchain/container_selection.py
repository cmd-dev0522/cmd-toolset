"""Independent Docker, Podman and Kiri installation choices for CachyOS.

Mode selection routes Docker-compatible APIs; it NEVER implicitly selects
packages. Native engines install through the existing pacman confirmation.
Kiri is available through community AUR packages. Use an interactive AUR
review after explicit APPLY; never switch Docker contexts or start Kiri.
"""
from __future__ import annotations

import shutil
import subprocess

ENGINES = ("docker", "podman", "kiri")
NATIVE_PACKAGES = {
    "docker": ("docker", "docker-compose", "docker-buildx"),
    "podman": ("podman", "podman-compose", "slirp4netns", "fuse-overlayfs"),
}
KIRI_BUILD_DOCS = "https://docs.runkiri.com/linux/"
KIRI_AUR_PACKAGE = "kiri-bin"
KIRI_ALTERNATIVE = "kiri-desktop-bin"
KIRI_AUR_URL = "https://aur.archlinux.org/packages/kiri-bin"
KIRI_ALTERNATIVE_URL = "https://aur.archlinux.org/packages/kiri-desktop-bin"

def kiri_aur_command(which=None, package=KIRI_AUR_PACKAGE):
    """An interactive review is mandatory; do not use --noconfirm."""
    which = shutil.which if which is None else which
    if package not in (KIRI_AUR_PACKAGE, KIRI_ALTERNATIVE):
        raise ValueError("Unsupported Kiri AUR package")
    if helper := which("paru"):
        return [helper, "-S", "--aur", "--needed", "--review", package]
    if helper := which("yay"):
        return [helper, "-S", "--aur", "--needed", "--diffmenu", "--editmenu", package]
    return None

def install_kiri_aur(command, *, runner=subprocess.run, which=None):
    """Apply only a reviewed, allowlisted command after explicit confirmation."""
    which = shutil.which if which is None else which
    expected = kiri_aur_command(which=which, package=command[-1])
    if expected is None or command != expected:
        raise ValueError("Kiri AUR install command does not match the reviewed plan")
    result = runner(command, check=False)
    if result.returncode:
        raise RuntimeError(f"Kiri AUR installation returned {result.returncode}")
    executable = which("kiri")
    if not executable:
        raise RuntimeError("Kiri installation did not produce the kiri executable")
    return {"installed": True, "command": executable,
            "next_steps": ["sudo kiri host-access $USER", "Log out and log back in",
                           "cmd-toolset-cli engines doctor"],
            "services_started_by_toolset": False}



def selected_engines(values):
    if not isinstance(values, (tuple, list)):
        raise ValueError("Container engines must be a list")
    if len(values) != len(set(values)) or any(
        not isinstance(name, str) or name not in ENGINES for name in values
    ):
        raise ValueError("Invalid or duplicate container engine selections")
    return [name for name in ENGINES if name in values]


def plan_engines(values, *, installed=None, which=None):
    which = shutil.which if which is None else which
    selected = selected_engines(values)
    known = installed or {}
    packages = []
    already_installed = []
    deferred = {}
    aur = []
    aur_commands = []
    for name in selected:
        if name == "kiri":
            if "kiri-git" in known:
                deferred["kiri"] = "Existing kiri-git may be the unrelated KiCad tool; review and resolve that package conflict manually."
            elif which("kiri"):
                already_installed.append("kiri")
            elif command := kiri_aur_command(which=which):
                aur.append(KIRI_AUR_PACKAGE)
                aur_commands.append(command)
            else:
                deferred["kiri"] = (
                    "Kiri not installed: install/configure paru or yay, then select Kiri and F5. "
                    "Community AUR packages: " + KIRI_AUR_URL + " or " + KIRI_ALTERNATIVE_URL
                )
            continue
        spec = NATIVE_PACKAGES[name]
        missing = [pkg for pkg in spec if pkg not in known]
        if not missing:
            already_installed.append(name)
        packages.extend(missing)
    return {
        "selected": selected,
        "pacman": list(dict.fromkeys(packages)),
        "aur": aur,
        "aur_commands": aur_commands,
        "already_installed": already_installed,
        "deferred": deferred,
        "mode_is_separate_from_installation": True,
        "requires_explicit_apply": True,
    }
