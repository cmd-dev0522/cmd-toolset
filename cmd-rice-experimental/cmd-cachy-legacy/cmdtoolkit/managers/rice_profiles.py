"""User-owned, non-destructive Hyprland rice configuration profiles.

System packages and display managers are deliberately outside this manager.
One named profile can be active for each UNIX user; inactive profiles remain
on disk. All filesystem mutations are limited to the target user's home.
"""
from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import pwd
import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .rice_lifecycle import RiceSafetyError

RICE_STAGES = {
    "hyprland_caelestia": "caelestia",
    "hyprland_illogical_impulse": "end4",
    "hyprland_ryoku": "ryoku",
    "hyprland_ambxst": "ambxst",
    "hyprland_custom_rice": "custom",
}
# Only rice-owned desktop paths. Never touch COSMIC, general autostart,
# fish/zsh, user systemd services, or the user's other application settings.
CONFIG_PATHS = (
    "hypr", "quickshell", "caelestia", "waybar", "rofi",
    "wofi", "hyprlock", "hypridle",
)
# Packages are machine-global. This is an advisory minimum, not permission
# to remove conflicting packages or downgrade another user's dependencies.
# Shared CachyOS / Arch packages. Existing versions are retained if usable.
# User-scoped files and binaries are supplied by the source adapters.
HYPRLAND_BASE = (
    "hyprland", "xdg-desktop-portal-hyprland", "hyprpolkitagent", "uwsm",
)
PACKAGE_REQUIREMENTS = {
    "caelestia": HYPRLAND_BASE + (
        "quickshell-git", "qt6-base", "qt6-declarative", "qt6-imageformats",
        "qt6-multimedia", "qt6-shadertools", "qt6-m3shapes-git",
        "cmake", "ninja", "ddcutil", "brightnessctl", "libcava",
        "networkmanager", "lm_sensors", "aubio", "libpipewire",
        "libqalculate", "power-profiles-daemon", "swappy",
        "ttf-material-symbols-variable", "ttf-rubik-vf",
        "ttf-cascadia-code-nerd", "fish",
    ),
    "end4": HYPRLAND_BASE + (
        "quickshell-git", "hypridle", "hyprlock", "foot",
        "fuzzel", "brightnessctl", "playerctl", "ddcutil",
        "pipewire", "wireplumber", "matugen",
    ),
    "ambxst": HYPRLAND_BASE + (
        "quickshell", "go", "qt6-base", "qt6-declarative",
        "qt6-multimedia", "qt6-svg", "qt6-imageformats",
        "qt6-shadertools", "fuzzel", "brightnessctl", "ddcutil",
        "jq", "playerctl", "wtype", "power-profiles-daemon",
    ),
    # Ryoku's actual desktop runtime is provided by a signed repository;
    # installing Hyprland alone cannot make a Ryoku session work.
    "ryoku": HYPRLAND_BASE,
    "custom": HYPRLAND_BASE,
}
NAME = re.compile(r"^[a-z][a-z0-9_-]{1,39}$")


def normalized(name):
    value = RICE_STAGES.get(str(name), str(name))
    if not NAME.fullmatch(value):
        raise RiceSafetyError(f"Invalid rice profile name: {name}")
    return value


def copy_entry(source: Path, target: Path):
    """Copy a path without following user symlinks."""
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if source.is_symlink():
        target.symlink_to(os.readlink(source))
    elif source.is_dir():
        shutil.copytree(source, target, symlinks=True)
    else:
        shutil.copy2(source, target)


def remove_entry(path: Path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


class UserRiceProfiles:
    """Profile state belongs to exactly one user; shared packages never do."""

    def __init__(self, app):
        self.app = app
        self.user = app.context.user
        account = pwd.getpwnam(self.user)
        self.uid = account.pw_uid
        self.home = Path(account.pw_dir).resolve(strict=True)
        self.config = self.home / ".config"
        self.base = self.home / ".local/share/cmd-cachyos-stack/rice-profiles"
        self.runtime = self.home / ".local/state/cmd-cachyos-stack/rice-profiles"
        self.state_file = self.runtime / "state.json"

    def _owned(self):
        if os.geteuid() != self.uid:
            raise RiceSafetyError(
                f"Rice profiles belong to {self.user}; run as that user "
                "(without sudo), or use sudo -u " + self.user
            )
        if self.home.stat().st_uid != self.uid:
            raise RiceSafetyError("User home ownership does not match the selected user")

    def _guard(self, path):
        """Refuse symlinked ancestors, including profile and state roots."""
        path = Path(path)
        if not path.is_relative_to(self.home):
            raise RiceSafetyError("Rice profile path escapes the user's home")
        for parent in (path, *path.parents):
            if parent == self.home:
                break
            if parent.is_symlink():
                raise RiceSafetyError("Symlinked profile path: " + str(parent))

    def _mkdir(self, path):
        self._guard(path)
        path.mkdir(parents=True, exist_ok=True, mode=0o700)

    def _state(self):
        if not self.state_file.exists():
            return {"version": 1, "active": "", "profiles": {}}
        self._guard(self.state_file)
        raw = json.loads(self.state_file.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or raw.get("version") != 1:
            raise RiceSafetyError("Unsupported user rice profile state")
        if not isinstance(raw.get("profiles"), dict):
            raise RiceSafetyError("Invalid rice profile index")
        return raw

    def _save(self, state):
        self._mkdir(self.runtime)
        fd, temporary = tempfile.mkstemp(dir=self.runtime, prefix=".state-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(state, stream, indent=2, sort_keys=True)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, self.state_file)
        finally:
            Path(temporary).unlink(missing_ok=True)

    @contextmanager
    def _lock(self):
        self._owned()
        self._mkdir(self.runtime)
        lock = self.runtime / ".lock"
        self._guard(lock)
        with lock.open("a+") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            yield

    def _profile(self, name):
        value = normalized(name)
        path = self.base / value
        self._guard(path)
        return value, path

    def _live_paths(self):
        if self.config.is_symlink():
            raise RiceSafetyError("Refusing to switch through a symlinked ~/.config")
        result = []
        for name in CONFIG_PATHS:
            path = self.config / name
            if path.exists() or path.is_symlink():
                result.append(name)
        return result

    def _capture(self, destination):
        """Prepare a complete independent snapshot before publishing it."""
        destination = Path(destination)
        self._mkdir(destination)
        for name in self._live_paths():
            copy_entry(self.config / name, destination / name)
        return sorted(self._live_paths())

    def _publish(self, staging, destination):
        """An existing saved profile is never discarded; retain a backup."""
        self._mkdir(destination.parent)
        old = None
        if destination.exists():
            old = destination.with_name(destination.name + ".prior-" + dt.datetime.now(
                dt.timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + os.urandom(3).hex())
            os.replace(destination, old)
        try:
            os.replace(staging, destination)
        except BaseException:
            if old is not None:
                os.replace(old, destination)
            raise
        return old

    def list(self):
        state = self._state()
        profiles = []
        if self.base.exists():
            profiles = sorted(
                path.name for path in self.base.iterdir()
                if path.is_dir() and not path.is_symlink() and NAME.fullmatch(path.name)
            )
        return {
            "user": self.user, "active": state.get("active") or "untracked",
            "profiles": profiles, "storage": str(self.base),
            "system_packages": "shared; not removed on switch",
        }

    def _hyprland_session_running(self):
        process = subprocess.run(
            ["ps", "-eo", "uid=,comm="], capture_output=True, text=True, check=False
        )
        return any(
            parts[0].isdigit() and int(parts[0]) == self.uid
            and parts[1].lower() in ("hyprland", "hyprland.bin")
            for line in process.stdout.splitlines()
            if len(parts := line.split()) == 2
        )

    def requirements(self, name):
        name = normalized(name)
        packages = {}
        for package in PACKAGE_REQUIREMENTS.get(name, ("hyprland",)):
            p = subprocess.run(
                ["pacman", "-Q", package], check=False, capture_output=True, text=True
            )
            installed = p.stdout.strip() if p.returncode == 0 else ""
            # pacman -Q may resolve a requested virtual package to an
            # entirely different provider. Caelestia/End-4 need the actual
            # quickshell-git build, not noctalia-qs or ordinary quickshell.
            actual = installed.split(maxsplit=1)[0] if installed else ""
            if package == "quickshell-git" and actual != package:
                installed = ""
            packages[package] = installed or None
        # Quickshell-git fulfills Ambxst's regular Quickshell requirement.
        # Do not replace the Git package and break an installed Caelestia rice.
        if name == "ambxst" and not packages.get("quickshell"):
            git_variant = subprocess.run(
                ["pacman", "-Q", "quickshell-git"], check=False,
                capture_output=True, text=True,
            )
            if git_variant.returncode == 0:
                packages["quickshell"] = git_variant.stdout.strip()
        # A command named quickshell is not necessarily the required git package.
        minimum = {"hyprland": "0.55.0"} if name in ("caelestia", "end4") else {}
        upgrades = []
        for package, required in minimum.items():
            if packages.get(package):
                current = packages[package].split(maxsplit=1)[-1]
                check = subprocess.run(
                    ["vercmp", current, required],
                    check=False, capture_output=True, text=True,
                )
                if check.returncode == 0 and check.stdout.strip() == "-1":
                    upgrades.append({"package": package, "installed": current,
                                     "minimum": required})
        return {
            "rice": name,
            "installed": {k: v for k, v in packages.items() if v},
            "missing": [k for k, v in packages.items() if not v],
            "upgrade": upgrades,
            "downgrade": "never automatic; shared packages require administrator review",
        }

    def install_shared_dependencies(self, name, *, confirmed=False):
        """Install only missing packages with an interactive AUR helper.

        No removals, noninteractive flags, version downgrades or automatic
        replacement of conflicting packages. The helper still shows the
        complete proposed transaction for user approval.
        """
        if not confirmed:
            raise RiceSafetyError("Shared package installation needs --confirm")
        self._owned()
        name = normalized(name)
        if name == "ryoku":
            raise RiceSafetyError(
                "Ryoku is a full packaged desktop conversion, not individual "
                "AUR dependencies. Its official dry-run and signed repository "
                "installation must be reviewed separately. No packages changed."
            )
        report = self.requirements(name)
        missing = report["missing"]
        upgrades = [item["package"] for item in report["upgrade"]]
        if not missing and not upgrades:
            return "Required shared packages already installed; nothing changed."
        if "quickshell-git" in missing:
            competing = ("quickshell", "noctalia-qs", "quickshell-bin")
            installed_conflicts = []
            for candidate in competing:
                state = subprocess.run(
                    ["pacman", "-Q", candidate], check=False,
                    capture_output=True, text=True,
                )
                if state.returncode == 0:
                    installed_conflicts.append(candidate)
            if installed_conflicts:
                raise RiceSafetyError(
                    "Installing quickshell-git may replace shared Quickshell "
                    "providers already used by other rice/users: "
                    + ", ".join(installed_conflicts)
                    + ". Refusing automatic replacement. Review a per-rice "
                    "isolated runtime or explicitly migrate these packages."
                )
        helper = shutil.which("paru") or shutil.which("yay")
        if not helper:
            raise RiceSafetyError(
                "paru/yay missing; configure an AUR helper first. "
                "System packages were not modified."
            )
        print("Shared packages missing for", name + ":", ", ".join(missing) or "none")
        print("Shared packages needing upgrade:", ", ".join(upgrades) or "none")
        print("AUR helper will show the proposed transaction and request approval.")
        print("No automatic downgrades, removals or --noconfirm are requested.")
        result = subprocess.run([helper, "-S", "--needed", *sorted(set(missing + upgrades))], check=False)
        if result.returncode:
            raise RiceSafetyError(
                "Package installation failed or was declined, exit "
                + str(result.returncode)
            )
        updated = self.requirements(name)
        remaining = updated["missing"] + [item["package"] for item in updated["upgrade"]]
        if remaining:
            raise RiceSafetyError("Required packages still missing: " + ", ".join(remaining))
        return f"Shared dependencies for {name} are installed; other rices retained."

    def readiness(self, name):
        name, folder = self._profile(name)
        issues = []
        if not folder.is_dir():
            issues.append("Profile not imported or installed: " + name)
        elif not ((folder / "hypr/hyprland.lua").is_file()
                  or (folder / "hypr/hyprland.conf").is_file()):
            issues.append("No Hyprland configuration found in the saved profile")
        if name == "caelestia":
            if not self.requirements(name)["installed"].get("quickshell-git"):
                issues.append("Caelestia requires the quickshell-git package")
            if not (folder / "quickshell/caelestia").is_dir():
                issues.append("Missing Caelestia Quickshell configuration")
            if not shutil.which("qs"):
                issues.append("Quickshell (qs) executable missing")
            isolated_cli = self.home / ".local/share/cmd-cachyos-stack/rices/caelestia-cli-venv/bin/caelestia"
            if not isolated_cli.is_file() and not Path("/usr/bin/caelestia").is_file():
                issues.append("Caelestia CLI unavailable; run caelestia-build-cli")
            local_helper = folder / "runtime/lib/caelestia/version"
            system_helper = Path("/usr/lib/caelestia/version")
            if not (
                (local_helper.is_file() and os.access(local_helper, os.X_OK))
                or (system_helper.is_file() and os.access(system_helper, os.X_OK))
            ):
                issues.append(
                    "Caelestia native shell is not built or version helper is inaccessible; "
                    "run 'rice build --to caelestia --confirm' after installing dependencies"
                )
        elif name == "end4":
            shell = folder / "quickshell/ii"
            shapes = shell / "modules/common/widgets/shapes"
            if not (shell / "shell.qml").is_file():
                issues.append("End-4 Quickshell UI missing from profile")
            if not shapes.is_dir() or not any(shapes.iterdir()):
                issues.append("End-4 rounded polygon QML submodule missing")
            if not shutil.which("qs"):
                issues.append("End-4 requires the Quickshell qs executable")
        elif name == "ambxst":
            if not (self.home / ".local/bin/ambxst").is_file() and not shutil.which("ambxst"):
                issues.append("Ambxst Go backend not built: rice build --to ambxst")
            if not shutil.which("axctl") and not (
                self.home / ".local/bin/axctl"
            ).is_file():
                issues.append("Ambxst requires the axctl IPC daemon")
            if not shutil.which("qs"):
                issues.append("Ambxst requires the Quickshell qs executable")
            if not (self.home / ".local/share/ambxst/shell_repo").is_file():
                issues.append("Ambxst user runtime shell_repo marker missing")
        elif name == "ryoku":
            if not shutil.which("ryoku"):
                issues.append("Ryoku packaged CLI is not installed")
            if not Path("/usr/share/ryoku/config/hypr/hyprland.lua").is_file():
                issues.append("Ryoku signed desktop package assets are missing")
        if not shutil.which("Hyprland"):
            issues.append("Hyprland executable missing")
        requirements = self.requirements(name)
        if requirements["missing"]:
            issues.append("Missing shared dependencies: " + ", ".join(requirements["missing"]))
        if requirements["upgrade"]:
            issues.append("Outdated shared dependencies: " +
                          ", ".join(item["package"] for item in requirements["upgrade"]))
        return {"rice": name, "ready": not issues, "issues": issues,
                "requirements": requirements}

    def import_current(self, name, *, confirmed=False):
        """Adopt an existing user's desktop without running an upstream installer."""
        if not confirmed:
            raise RiceSafetyError("Import needs --confirm; no files were changed")
        name, destination = self._profile(name)
        with self._lock():
            state = self._state()
            if destination.exists():
                raise RiceSafetyError("Profile already exists; refusing to overwrite: " + name)
            if state.get("active") and state["active"] != name:
                raise RiceSafetyError(
                    "Switch to an untracked desktop before importing another rice"
                )
            if not (self.config / "hypr").is_dir():
                raise RiceSafetyError("No ~/.config/hypr to import for this user")
            self._mkdir(self.base)
            staging = Path(tempfile.mkdtemp(prefix=".import-", dir=self.base))
            try:
                self._capture(staging)
                self._publish(staging, destination)
            except BaseException:
                shutil.rmtree(staging, ignore_errors=True)
                raise
            state.setdefault("profiles", {})[name] = {"source": "existing-user-config"}
            state["active"] = name
            self._save(state)
        return f"Imported {name} for {self.user}; current session was not altered."

    def _update_runtime_environment(self, name):
        """Set only the one user-owned environment.d file reserved by cmd-cachy."""
        env_file = self.config / "environment.d/90-cmd-cachy-rice.conf"
        self._guard(env_file)
        if env_file.exists() and (
            not env_file.is_file() or
            not env_file.read_text(encoding="utf-8").startswith(
                "# Managed by cmd-cachy rice profiles"
            )
        ):
            raise RiceSafetyError(
                "Refusing to replace an environment file not owned by cmd-cachy"
            )
        if env_file.exists():
            env_file.unlink()
        if name not in ("caelestia", "ambxst"):
            return
        values = ["# Managed by cmd-cachy rice profiles"]
        if name == "caelestia":
            runtime = self._profile(name)[1] / "runtime"
            native = runtime / "lib/caelestia/version"
            cli_bin = self.home / ".local/share/cmd-cachyos-stack/rices/caelestia-cli-venv/bin"
            if native.is_file():
                values.append("CAELESTIA_LIB_DIR=" + str(native.parent))
                values.append("QML_IMPORT_PATH=" + str(runtime / "lib/qt6/qml"))
            if (cli_bin / "caelestia").is_file():
                values.append("PATH=" + str(cli_bin) + ":${PATH}")
        elif name == "ambxst":
            private_bin = self.home / ".local/bin"
            if (private_bin / "ambxst").is_file():
                values.append("PATH=" + str(private_bin) + ":${PATH}")
        if len(values) > 1:
            self._mkdir(env_file.parent)
            env_file.write_text("\n".join(values) + "\n", encoding="utf-8")
            env_file.chmod(0o600)

    def activate(self, name, *, confirmed=False):
        """Switch only user-owned configs; never run pacman or an uninstaller."""
        if not confirmed:
            raise RiceSafetyError("Activation needs --confirm; no files were changed")
        name, destination = self._profile(name)
        with self._lock():
            state = self._state()
            if not destination.is_dir():
                raise RiceSafetyError(
                    f"Rice {name} is not installed for {self.user}; import/install it first"
                )
            if state.get("active") == name:
                if self._hyprland_session_running():
                    raise RiceSafetyError("Log out of Hyprland before applying rice runtime changes")
                check = self.readiness(name)
                if not check["ready"]:
                    raise RiceSafetyError("; ".join(check["issues"]))
                self._update_runtime_environment(name)
                return f"{name} already active; user runtime environment verified"
            self._guard(self.config)
            if self.config.is_symlink():
                raise RiceSafetyError("Cannot switch a symlinked ~/.config directory")
            env_file = self.config / "environment.d/90-cmd-cachy-rice.conf"
            self._guard(env_file)
            if env_file.exists() and (
                not env_file.is_file() or
                not env_file.read_text(encoding="utf-8").startswith(
                    "# Managed by cmd-cachy rice profiles"
                )
            ):
                raise RiceSafetyError(
                    "Refusing to replace an environment file not owned by cmd-cachy"
                )
            if self._hyprland_session_running():
                raise RiceSafetyError(
                    "Log out of Hyprland before changing rice configurations; "
                    "switch from COSMIC or a TTY instead"
                )
            readiness = self.readiness(name)
            if not readiness["ready"]:
                raise RiceSafetyError("; ".join(readiness["issues"]))
            self._mkdir(self.runtime)
            self._mkdir(self.base)
            rescue = self.runtime / ("switch-" + dt.datetime.now(
                dt.timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + os.urandom(4).hex())
            self._mkdir(rescue)
            old_state = state.get("active", "")
            previously_present = []
            switched = False
            move_complete = False
            env_previous = False
            try:
                # Copy the old live configuration first. All previous edits survive.
                if old_state and old_state != name:
                    active = self._profile(old_state)[1]
                    staging = Path(tempfile.mkdtemp(prefix=".save-", dir=self.base))
                    try:
                        self._capture(staging)
                        # Preserve compiled runtimes and other profile metadata;
                        # only replace the saved desktop configuration paths.
                        if active.exists():
                            for saved in active.iterdir():
                                if saved.name not in CONFIG_PATHS:
                                    copy_entry(saved, staging / saved.name)
                        self._publish(staging, active)
                    except BaseException:
                        shutil.rmtree(staging, ignore_errors=True)
                        raise
                for entry in CONFIG_PATHS:
                    current = self.config / entry
                    if current.exists() or current.is_symlink():
                        self._mkdir(rescue / "previous")
                        os.replace(current, rescue / "previous" / entry)
                        previously_present.append(entry)
                move_complete = True
                if env_file.exists():
                    self._mkdir(rescue / "previous_env")
                    os.replace(env_file, rescue / "previous_env/rice.conf")
                    env_previous = True
                for entry in CONFIG_PATHS:
                    saved = destination / entry
                    if saved.exists() or saved.is_symlink():
                        copy_entry(saved, self.config / entry)
                self._update_runtime_environment(name)
                state["active"] = name
                state["previous"] = old_state
                state.setdefault("profiles", {}).setdefault(name, {})
                state["last_switch_backup"] = str(rescue)
                self._save(state)
                switched = True
            finally:
                if not switched:
                    if env_file.exists() and env_file.is_file():
                        if env_file.read_text(encoding="utf-8").startswith(
                            "# Managed by cmd-cachy rice profiles"
                        ):
                            env_file.unlink()
                    if env_previous:
                        os.replace(rescue / "previous_env/rice.conf", env_file)
                    if move_complete:
                        for entry in CONFIG_PATHS:
                            current = self.config / entry
                            if current.exists() or current.is_symlink():
                                remove_entry(current)
                    for entry in previously_present:
                        current = self.config / entry
                        if current.exists() or current.is_symlink():
                            remove_entry(current)
                        os.replace(rescue / "previous" / entry, current)
            return (
                f"Activated {name} for {self.user}. Previous config retained at {rescue}. "
                "Log into Hyprland to test; system packages and greeter unchanged."
            )

    def install_from_directory(self, name, directory, *, confirmed=False):
        """Stage user config in a named profile; never run an untrusted setup script.

        Source accepts a tree with either config/hypr, .config/hypr, or hypr
        at its top level. Existing profiles are preserved.
        """
        if not confirmed:
            raise RiceSafetyError("Installing a user rice profile requires --confirm")
        name, destination = self._profile(name)
        source = Path(directory).expanduser().resolve(strict=True)
        if not source.is_dir():
            raise RiceSafetyError("Rice source is not a directory")
        config_source = next(
            (entry for entry in (
                source / "dots/.config", source / "config",
                source / ".config", source,
            ) if (entry / "hypr").is_dir()), None
        )
        if config_source is None:
            raise RiceSafetyError(
                "Rice source must contain hypr/ or .config/hypr/; refusing unsafe installer"
            )
        with self._lock():
            if destination.exists():
                raise RiceSafetyError(
                    "Rice profile already exists; use switch, not a reinstall: " + name
                )
            self._mkdir(self.base)
            staging = Path(tempfile.mkdtemp(prefix=".install-", dir=self.base))
            try:
                for entry in CONFIG_PATHS:
                    current = config_source / entry
                    if current.is_symlink():
                        raise RiceSafetyError("Symlinked source top-level directory: " + entry)
                    if current.exists():
                        copy_entry(current, staging / entry)
                hypr = staging / "hypr"
                if not (hypr / "hyprland.lua").is_file() and not (
                    hypr / "hyprland.conf").is_file():
                    raise RiceSafetyError(
                        "Source has no valid Hyprland entrypoint; profile not installed"
                    )
                self._publish(staging, destination)
                state = self._state()
                state.setdefault("profiles", {})[name] = {
                    "source": str(source), "installation": "user-config-only",
                }
                self._save(state)
            finally:
                if staging.exists():
                    shutil.rmtree(staging)
        return (
            f"Saved {name} configuration for {self.user}. No existing desktop or "
            "system package was modified. Check 'rice dependencies --to " + name
            + "' before activating."
        )

    def install_catalog(self, name, *, confirmed=False):
        """Stage official rice sources without invoking upstream system installers."""
        if not confirmed:
            raise RiceSafetyError("Installing built-in rice sources needs --confirm")
        self._owned()
        name, destination = self._profile(name)
        if destination.exists():
            raise RiceSafetyError(
                "Rice profile already exists; use it without reinstalling: " + name
            )
        from .rice_builtin_installers import stage_source
        staging = stage_source(self, name)
        try:
            return self.install_from_directory(name, staging, confirmed=True)
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def build_ambxst_runtime(self, *, confirmed=False):
        """Build Ambxst and axctl in this user's home, not /usr/local/bin."""
        if not confirmed:
            raise RiceSafetyError("Ambxst user runtime build requires --confirm")
        from .rice_builtin_installers import build_ambxst
        return build_ambxst(self)

    def build_caelestia_runtime(self, *, confirmed=False):
        """CMake-build native Caelestia components under this user's profile.

        Uses existing shared Qt/build libraries. Does not install system
        packages or use sudo. A failed build leaves the live desktop intact.
        """
        if not confirmed:
            raise RiceSafetyError("Native shell build requires --confirm")
        self._owned()
        _, profile = self._profile("caelestia")
        if not (profile / "quickshell/caelestia/shell.qml").is_file():
            raise RiceSafetyError(
                "Caelestia profile missing shell sources; install the profile first"
            )
        shared = self.requirements("caelestia")
        if shared["missing"] or shared["upgrade"]:
            raise RiceSafetyError(
                "Install/update shared dependencies before building: "
                + ", ".join(shared["missing"] + [
                    entry["package"] for entry in shared["upgrade"]])
            )
        source = self.home / "Projects/myk-caelestia/shell"
        if not (source / ".git").exists():
            source = self.home / ".local/share/cmd-cachyos-stack/rices/caelestia-shell-source"
        if not (source / ".git").exists():
            raise RiceSafetyError(
                "No Caelestia shell Git checkout; prepare profile from official sources"
            )
        version = subprocess.run(
            ["git", "-C", str(source), "describe", "--tags", "--abbrev=0"],
            text=True, capture_output=True, check=False,
        )
        revision = subprocess.run(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            text=True, capture_output=True, check=False,
        )
        if version.returncode or revision.returncode:
            raise RiceSafetyError("Cannot determine Caelestia shell revision")
        self._mkdir(self.runtime)
        build = self.runtime / "caelestia-cmake-build"
        runtime = profile / "runtime"
        cmake = shutil.which("cmake")
        ninja = shutil.which("ninja")
        if not cmake or not ninja:
            raise RiceSafetyError("cmake and ninja are required to build Caelestia")
        args = [
            cmake, "-S", str(source), "-B", str(build), "-G", "Ninja",
            "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_INSTALL_PREFIX=" + str(runtime),
            "-DINSTALL_QSCONFDIR=" + str(profile / "quickshell/caelestia"),
            "-DVERSION=" + version.stdout.strip(),
            "-DGIT_REVISION=" + revision.stdout.strip(),
        ]
        for command in (args, [cmake, "--build", str(build)],
                        [cmake, "--install", str(build)]):
            outcome = subprocess.run(command, check=False)
            if outcome.returncode:
                raise RiceSafetyError(
                    f"Caelestia native build failed with {outcome.returncode}; "
                    "no desktop or system packages were changed"
                )
        helper = runtime / "lib/caelestia/version"
        if not helper.is_file() or not os.access(helper, os.X_OK):
            raise RiceSafetyError(
                "Caelestia native build did not produce an executable version helper"
            )
        if self._state().get("active") == "caelestia":
            self._update_runtime_environment("caelestia")
        return f"Caelestia compiled for {self.user} at {runtime}; no system libraries replaced."

    def rollback(self, *, confirmed=False):
        """Re-select the previously active rice, if it has a saved profile."""
        prior = self._state().get("previous")
        if not prior:
            raise RiceSafetyError(
                "No previous user rice profile; inspect rice profile backups instead"
            )
        return self.activate(prior, confirmed=confirmed)

    def remove(self, name, *, confirmed=False):
        """Remove a saved inactive profile only; never uninstall packages."""
        if not confirmed:
            raise RiceSafetyError("Removing a profile needs --confirm")
        name, destination = self._profile(name)
        with self._lock():
            state = self._state()
            if state.get("active") == name:
                raise RiceSafetyError("Cannot remove the active rice profile")
            if not destination.is_dir():
                raise RiceSafetyError("No saved rice profile: " + name)
            self._mkdir(self.runtime)
            archive = self.runtime / ("removed-" + name + "-" + os.urandom(4).hex())
            os.replace(destination, archive)
            state.setdefault("profiles", {}).pop(name, None)
            self._save(state)
        return f"Archived inactive profile {name} at {archive}; packages retained."
