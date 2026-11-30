"""Reviewed built-in rice source adapters.

No upstream install scripts run here. Sources are cloned/reused as user data,
then assembled in a private staging directory. Shared packages are managed
separately and never removed when switching rice profiles.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .rice_lifecycle import RiceSafetyError


SOURCES = {
    "caelestia": "https://github.com/caelestia-dots/caelestia.git",
    "end4": "https://github.com/end-4/dots-hyprland.git",
    "ambxst": "https://github.com/Axenide/Ambxst.git",
}
CAELESTIA_SHELL = "https://github.com/caelestia-dots/shell.git"


def git_checkout(owner, name, url, *, prefer=None, submodules=False):
    """Reuse an existing Git checkout or fetch a verified repository URL."""
    if prefer is not None and (prefer / ".git").exists():
        source = prefer
    else:
        base = owner.home / ".local/share/cmd-cachyos-stack/rices"
        owner._mkdir(base)
        source = base / (name + "-source")
        owner._guard(source)
        if not source.exists():
            command = ["git", "clone", "--depth", "1"]
            if submodules:
                command.append("--recurse-submodules")
            command.extend([url, str(source)])
            result = subprocess.run(command, text=True, capture_output=True, check=False)
            if result.returncode:
                raise RiceSafetyError(
                    f"Cannot fetch {name} sources: " + (result.stderr or "")[-700:]
                )
    if not (source / ".git").exists():
        raise RiceSafetyError(f"{source} exists but is not a Git checkout")
    # A shallow clone may have empty submodule directories.
    if submodules:
        result = subprocess.run(
            ["git", "-C", str(source), "submodule", "update",
             "--init", "--recursive", "--depth", "1"],
            text=True, capture_output=True, check=False,
        )
        if result.returncode:
            raise RiceSafetyError(
                "Could not initialize End-4 shell submodules: "
                + (result.stderr or "")[-700:]
            )
    return source


def stage_source(owner, name):
    """Prepare one private, complete directory for install_from_directory."""
    sources = owner.home / ".local/share/cmd-cachyos-stack/rices"
    owner._mkdir(sources)
    staging = Path(tempfile.mkdtemp(prefix=".builtin-rice-", dir=sources))
    try:
        if name == "caelestia":
            prefer = owner.home / "Projects/myk-caelestia/dots"
            dots = git_checkout(
                owner, "caelestia-dots", SOURCES[name],
                prefer=prefer if (prefer / "hypr").is_dir() else None
            )
            shell_prefer = owner.home / "Projects/myk-caelestia/shell"
            shell = git_checkout(
                owner, "caelestia-shell", CAELESTIA_SHELL,
                prefer=shell_prefer if (shell_prefer / "shell.qml").is_file() else None
            )
            if not (dots / "hypr/hyprland.lua").is_file():
                raise RiceSafetyError("Caelestia dots missing hypr/hyprland.lua")
            if not (shell / "shell.qml").is_file():
                raise RiceSafetyError("Caelestia shell sources missing shell.qml")
            shutil.copytree(dots / "hypr", staging / "hypr", symlinks=True)
            (staging / "quickshell").mkdir()
            shutil.copytree(
                shell, staging / "quickshell/caelestia", symlinks=True,
                ignore=shutil.ignore_patterns(".git", "build", ".cache")
            )
            # Include rice-owned overrides, not the user's unrelated dotfiles.
            overrides = dots / "caelestia"
            if overrides.is_dir():
                shutil.copytree(overrides, staging / "caelestia", symlinks=True)
        elif name == "end4":
            checkout = git_checkout(
                owner, "end4-dots", SOURCES[name], submodules=True
            )
            layout = checkout / "dots/.config"
            if not (layout / "hypr/hyprland.lua").is_file():
                raise RiceSafetyError(
                    "End-4 checkout lacks dots/.config/hypr/hyprland.lua"
                )
            shapes = layout / "quickshell/ii/modules/common/widgets/shapes"
            if not shapes.is_dir() or not any(shapes.iterdir()):
                raise RiceSafetyError(
                    "End-4 rounded-polygon shell submodule was not populated"
                )
            # Stage only rice-owned directories, not fish or other apps.
            for path in owner_config_paths():
                source = layout / path
                if source.exists() and not source.is_symlink():
                    shutil.copytree(source, staging / path, symlinks=True)
        elif name == "ambxst":
            checkout = git_checkout(owner, "ambxst", SOURCES[name])
            if not (checkout / "shell.qml").is_file():
                raise RiceSafetyError("Ambxst checkout missing shell.qml")
            (staging / "hypr").mkdir()
            (staging / "hypr/hyprland.lua").write_text(
                '-- Ambxst: generated IPC configuration, safe during first login\n'
                'local path = os.getenv("HOME") .. "/.local/share/ambxst/hyprland.lua"\n'
                'local generated = loadfile(path)\n'
                'if generated then generated() end\n'
            )
        elif name == "ryoku":
            # Ryoku is a packaged desktop, not standalone Hyprland dots.
            # The distro package owns its full runtime; its materialization
            # tree can then be imported without executing the converter.
            layout = Path("/usr/share/ryoku/config")
            if not (layout / "hypr/hyprland.lua").is_file():
                raise RiceSafetyError(
                    "Ryoku desktop runtime is not installed. Its upstream "
                    "installer converts the *entire system*, modifying repos, "
                    "services and other rices. Run the upstream --dry-run on a "
                    "disposable CachyOS install first; do not run it through "
                    "a per-user rice switch. When installed, use "
                    "'rice install --to ryoku --from /usr/share/ryoku/config'."
                )
            for path in owner_config_paths():
                source = layout / path
                if source.exists() and not source.is_symlink():
                    shutil.copytree(source, staging / path, symlinks=True)
        else:
            raise RiceSafetyError(f"Unsupported built-in rice: {name}")
        return staging
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def owner_config_paths():
    from .rice_profiles import CONFIG_PATHS
    return CONFIG_PATHS


def build_ambxst(owner):
    """Compile Ambxst's Go CLI into the user's private bin, without sudo."""
    owner._owned()
    _, profile = owner._profile("ambxst")
    if not (profile / "hypr/hyprland.lua").is_file():
        raise RiceSafetyError("Prepare the Ambxst profile before building")
    source = git_checkout(owner, "ambxst", SOURCES["ambxst"])
    if not (source / "backend/go.mod").is_file():
        raise RiceSafetyError("Ambxst Go backend unavailable in source checkout")
    go = shutil.which("go")
    if not go:
        raise RiceSafetyError("Go is required for the Ambxst source build")
    bin_path = owner.home / ".local/bin/ambxst"
    owner._mkdir(bin_path.parent)
    if not bin_path.exists():
        with tempfile.TemporaryDirectory(prefix=".ambxst-build-", dir=bin_path.parent) as td:
            temporary = Path(td) / "ambxst"
            result = subprocess.run(
                [go, "build", "-o", str(temporary), "./cmd/ambxst"],
                cwd=source / "backend", check=False,
            )
            if result.returncode or not temporary.is_file():
                raise RiceSafetyError("Ambxst Go backend failed to compile")
            temporary.chmod(0o755)
            os.replace(temporary, bin_path)
    # Build the separate axctl IPC client from source in user space. The
    # official one-line axctl installer modifies /usr/local/bin and groups.
    if not (owner.home / ".local/bin/axctl").is_file() and not shutil.which("axctl"):
        axctl = git_checkout(
            owner, "axctl", "https://github.com/Axenide/axctl.git"
        )
        if not (axctl / "go.mod").is_file():
            raise RiceSafetyError("axctl source checkout lacks go.mod")
        with tempfile.TemporaryDirectory(prefix=".axctl-build-", dir=bin_path.parent) as td:
            temporary = Path(td) / "axctl"
            result = subprocess.run(
                [go, "build", "-o", str(temporary), "."],
                cwd=axctl, check=False,
            )
            if result.returncode or not temporary.is_file():
                raise RiceSafetyError("axctl Go IPC daemon failed to compile")
            temporary.chmod(0o755)
            os.replace(temporary, owner.home / ".local/bin/axctl")
    shared = owner.home / ".local/share/ambxst"
    owner._mkdir(shared)
    marker = shared / "shell_repo"
    if marker.exists() and marker.read_text(encoding="utf-8").strip() != str(source):
        raise RiceSafetyError("Existing Ambxst shell_repo marker belongs to another install")
    marker.write_text(str(source) + "\n", encoding="utf-8")
    return (
        "Ambxst CLI built for this user. Verify Quickshell and axctl before "
        "activating; no global services or package settings were modified."
    )
