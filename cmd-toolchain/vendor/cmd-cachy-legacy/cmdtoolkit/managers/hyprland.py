from __future__ import annotations

import os
import pwd
import subprocess
import shutil
import tempfile
import tarfile
import time
import urllib.request
from pathlib import Path


class HyprlandManager:
    NOCTALIA_PACKAGES = [
        "cachyos-hypr-noctalia",
        "noctalia",
        "noctalia-shell",
        "noctalia-qs",
    ]

    BASE_PACKAGES = [
        "hyprland",
        "xdg-desktop-portal-hyprland",
        "hyprpolkitagent",
        "uwsm",
        "grim",
        "slurp",
        "wl-clipboard",
        "hyprpicker",
        "xorg-xhost",
    ]

    def __init__(self, context, repositories, packages):
        self.context = context
        self.repositories = repositories
        self.packages = packages
        self.runner = context.runner

    def remove_noctalia(self):
        installed = [name for name in self.NOCTALIA_PACKAGES if self.repositories.installed(name)]
        if not installed:
            self.runner.log("No Noctalia desktop packages are installed")
            return 0
        names = ", ".join(installed)
        self.runner.log(f"Removing CachyOS Noctalia desktop packages before Hyprland rice setup: {names}")
        process = self.runner.run(
            ["pacman", "-R", "--noconfirm", *installed],
            check=False,
        )
        if process.returncode:
            raise RuntimeError(f"Could not remove Noctalia packages: {names}")
        return 0

    def clean_noctalia_themes(self):
        """Run user-scoped exact-path cleanup with a mandatory archive backup."""
        script = Path(__file__).with_name("noctalia_cleanup.py")
        self.runner.run(
            ["/usr/bin/python3", str(script), str(self.context.user_home()), "--apply"],
            user=self.context.user,
        )

    def prepare_rice(self, name: str):
        """Reuse system packages. Never remove another rice's shared libraries.

        Upstream installation scripts may still be system-wide; the supported
        user-profile installation path does not invoke this method.
        """
        self.backup_rice_config(name)
        self.runner.log(
            "Preserving Noctalia, Quickshell, Qt and existing rice dependencies; "
            "only missing Hyprland base packages may be installed"
        )
        self.ensure_base()

    def existing_status(self):
        """Read-only inventory. Presence of rice files is not proof of a working session."""
        installed = {name for name in self.BASE_PACKAGES if self.repositories.installed(name, quiet=True)}
        noctalia = [
            name for name in self.NOCTALIA_PACKAGES if self.repositories.installed(name, quiet=True)
        ]
        home = self.context.user_home()
        markers = {
            "Hyprland config": home / ".config/hypr",
            "Quickshell config": home / ".config/quickshell",
            "Caelestia config": home / ".config/quickshell/caelestia",
        }
        from .noctalia_cleanup import audit
        legacy_files, legacy_refs = audit(home)
        return {
            "installed": "hyprland" in installed,
            "missing": [name for name in self.BASE_PACKAGES if name not in installed],
            "conflicts": noctalia,
            "noctalia_legacy_files": legacy_files,
            "noctalia_legacy_references": sorted(legacy_refs),
            "config_paths": [str(path) for path in markers.values() if path.exists()],
        }

    def install_base(self):
        """Install a fresh base, or safely adopt an existing Hyprland installation."""
        status = self.existing_status()
        if status["installed"]:
            if status["conflicts"]:
                names = ", ".join(status["conflicts"])
                self.runner.log(
                    "Existing Hyprland has Noctalia packages (" + names + "). "
                    "They will be preserved during base installation; only the "
                    "explicit final rice stage may clean them up."
                )
            missing = status["missing"]
            if not missing:
                self.runner.log("Existing Hyprland detected; base ready (no changes)")
                return 0
            self.runner.log(
                "Reusing existing Hyprland; installing only missing support packages: "
                + ", ".join(missing)
            )
            self.runner.run(["pacman", "-S", "--needed", "--noconfirm", *missing])
            return 0
        self.runner.log(
            "Hyprland not found; installing base without removing desktop "
            "packages, greeter services, or user configuration"
        )
        self.runner.run([
            "pacman", "-S", "--needed", "--noconfirm", *self.BASE_PACKAGES,
        ])
        return 0

    def ensure_base(self):
        """Idempotent: skip installed Hyprland; never remove it or user config."""
        return self.install_base()

    def backup_rice_config(self, rice_name: str):
        """Snapshot existing user rice configs before any upstream installer runs."""
        home = self.context.user_home()
        candidates = (
            ".config/hypr", ".config/quickshell",
            ".config/waybar", ".config/rofi", ".config/wofi",
            ".config/hyprlock", ".config/hypridle", ".config/caelestia",
        )
        paths = [home / name for name in candidates if (home / name).exists() or (home / name).is_symlink()]
        if not paths:
            self.runner.log("No existing Hyprland user config to back up")
            return None
        backup_dir = home / ".local/state/cmd-cachyos-stack/rice-backups"
        backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        user_info = pwd.getpwnam(self.context.user)
        if os.geteuid() == 0 and self.context.user != "root":
            for node in (backup_dir.parent, backup_dir):
                os.chown(node, user_info.pw_uid, user_info.pw_gid)
        filename = tempfile.NamedTemporaryFile(
            mode="wb", suffix=f"-{rice_name}.tar.gz",
            prefix=time.strftime("%Y%m%d-%H%M%S-"),
            dir=backup_dir, delete=False,
        )
        destination = Path(filename.name)
        try:
            filename.close()
            destination.chmod(0o600)
            with tarfile.open(destination, "w:gz", dereference=False) as archive:
                for path in paths:
                    archive.add(path, arcname=str(path.relative_to(home)), recursive=True)
            if os.geteuid() == 0 and self.context.user != "root":
                os.chown(destination, user_info.pw_uid, user_info.pw_gid)
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
        self.runner.log(f"Rice config backup created: {destination}")
        return destination

    def workspace(self, name: str):
        path = self.context.user_home() / ".local/share/cmd-cachyos-stack/rices" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if os.geteuid() == 0 and self.context.user != "root":
            user_info = pwd.getpwnam(self.context.user)
            os.chown(path.parent.parent, user_info.pw_uid, user_info.pw_gid)
            os.chown(path.parent, user_info.pw_uid, user_info.pw_gid)
        return path

    def clone_or_update(self, name: str, url: str):
        target = self.workspace(name)
        if (target / ".git").exists():
            self.runner.run(["git", "-C", str(target), "pull", "--ff-only"], user=self.context.user)
            return target
        if target.exists():
            raise RuntimeError(f"Rice workspace exists but is not a Git repository: {target}")
        self.runner.run(["git", "clone", url, str(target)], user=self.context.user)
        return target

    def download_script(self, url: str, filename: str):
        directory = tempfile.mkdtemp(prefix="cmd-hyprland-")
        path = Path(directory) / filename
        request = urllib.request.Request(url, headers={"User-Agent": "cmd-cachyos-stack"})
        with urllib.request.urlopen(request, timeout=60) as response:
            path.write_bytes(response.read())
        path.chmod(0o755)
        if os.geteuid() == 0 and self.context.user != "root":
            user_info = pwd.getpwnam(self.context.user)
            os.chown(directory, user_info.pw_uid, user_info.pw_gid)
            os.chown(path, user_info.pw_uid, user_info.pw_gid)
        return Path(directory), path

    def install_illogical_impulse(self):
        target = self.clone_or_update(
            "illogical-impulse",
            "https://github.com/end-4/dots-hyprland.git",
        )
        setup = target / "setup"
        if not setup.exists():
            raise RuntimeError(f"Illogical Impulse setup entrypoint was not found: {setup}")
        self.prepare_rice("illogical-impulse")
        setup.chmod(0o755)
        return self.runner.run([str(setup), "install"], user=self.context.user).returncode

    def install_ryoku(self):
        directory, installer = self.download_script(
            "https://raw.githubusercontent.com/ryoku-dev/ryoku-arch/main/ryoku-shell-installer/install.sh",
            "ryoku-install.sh",
        )
        try:
            self.prepare_rice("ryoku")
            return self.runner.run(["bash", str(installer)], user=self.context.user).returncode
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    CAELESTIA_CLI_REPO = "https://github.com/caelestia-dots/cli.git"
    CAELESTIA_CLI_REF = "v1.1.3"
    CAELESTIA_BUILD_PYTHON = (
        ("build", "python-build"),
        ("hatchling", "python-hatch"),
        ("hatch_vcs", "python-hatch-vcs"),
        ("PIL", "python-pillow"),
        ("materialyoucolor", "python-materialyoucolor"),
    )

    def _caelestia_build_requirements(self, python):
        """Repair isolated CLI environment, never the distro-managed Python."""
        dependencies = (
            "build", "hatchling", "hatch-vcs", "pillow", "materialyoucolor",
        )
        self.runner.run(
            [str(python), "-m", "pip", "install", "--disable-pip-version-check",
             *dependencies],
            user=self.context.user,
        )

    def build_caelestia_cli(self, force=False):
        """Build CLI Python wheel from upstream Git and install in a private venv.

        Never overwrite ~/.local/bin/caelestia, /usr/lib/caelestia or existing
        Hyprland/Quickshell configurations. System-wide packages are unchanged.
        """
        base = self.context.user_home() / ".local/share/cmd-cachyos-stack/rices"
        source = base / "caelestia-cli-src"
        venv = base / "caelestia-cli-venv"
        wheels = base / "caelestia-cli-wheels"
        binary = venv / "bin/caelestia"
        if binary.is_file() and not force:
            result = self.runner.run(
                [str(binary), "install", "--help"], check=False,
                capture=True, user=self.context.user,
            )
            if result.returncode == 0:
                self.runner.log(f"Using verified source-built Caelestia CLI: {binary}")
                return binary

        base.mkdir(parents=True, exist_ok=True)
        wheels.mkdir(parents=True, exist_ok=True)
        if os.geteuid() == 0 and self.context.user != "root":
            account = pwd.getpwnam(self.context.user)
            for path in (base, wheels):
                os.chown(path, account.pw_uid, account.pw_gid)

        if not (source / ".git").is_dir():
            if source.exists():
                raise RuntimeError(f"Caelestia CLI source path is not a Git repository: {source}")
            self.runner.run(
                ["git", "clone", self.CAELESTIA_CLI_REPO, str(source)],
                user=self.context.user,
            )
        self.runner.run(
            ["git", "-C", str(source), "fetch", "--tags", "origin"],
            user=self.context.user,
        )
        self.runner.run(
            ["git", "-C", str(source), "checkout", "--detach", self.CAELESTIA_CLI_REF],
            user=self.context.user,
        )

        revision = self.runner.run(
            ["git", "-C", str(source), "rev-parse", "HEAD"],
            user=self.context.user, capture=True,
        ).stdout.strip()
        self.runner.log(f"Building Caelestia CLI source revision {revision}")
        if not (venv / "bin/python").is_file():
            self.runner.run(
                ["python3", "-m", "venv", "--system-site-packages", str(venv)],
                user=self.context.user,
            )
        self._caelestia_build_requirements(venv / "bin/python")
        self.runner.run(
            [str(venv / "bin/python"), "-m", "build", "--wheel", "--no-isolation",
             "--outdir", str(wheels), str(source)],
            user=self.context.user,
        )
        built = sorted(wheels.glob("caelestia-*.whl"), key=lambda f: f.stat().st_mtime)
        if not built:
            raise RuntimeError("Caelestia CLI wheel was not produced")
        self.runner.run(
            [str(venv / "bin/python"), "-m", "pip", "install",
             "--no-deps", "--force-reinstall", str(built[-1])],
            user=self.context.user,
        )
        verified = self.runner.run(
            [str(binary), "install", "--help"], check=False,
            capture=True, user=self.context.user,
        )
        if verified.returncode:
            raise RuntimeError("Built Caelestia CLI failed its install --help validation")
        self.runner.log(f"Caelestia CLI built and verified (no rice installed): {binary}")
        return binary

    def caelestia_source_status(self):
        """Read-only information about the source-installed CLI and dependencies."""
        base = self.context.user_home() / ".local/share/cmd-cachyos-stack/rices"
        binary = base / "caelestia-cli-venv/bin/caelestia"
        old = self.context.user_home() / ".local/bin/caelestia"
        shell_dir = Path("/usr/lib/caelestia")
        version = shell_dir / "version"
        return {
            "source_cli": str(binary) if binary.is_file() else "",
            "legacy_cli": str(old) if old.exists() else "",
            "quickshell": shutil.which("qs") or "",
            "shell_helper": str(version) if version.is_file() and os.access(version, os.X_OK) else "",
            "inaccessible_shell_dir": shell_dir.exists() and not os.access(shell_dir, os.X_OK),
        }

    def install_caelestia(self):
        cli = self.build_caelestia_cli()
        self.prepare_rice("caelestia")
        status = self.caelestia_source_status()
        if status["inaccessible_shell_dir"]:
            self.runner.log(
                "WARNING: /usr/lib/caelestia is inaccessible to the target user. "
                "An old root-only shell installation may need repair."
            )
        self.runner.log(
            "Caelestia installer will fetch dotfiles and may install AUR dependencies. "
            "Existing configurations were backed up."
        )
        return self.runner.run(
            [str(cli), "install", "--aur-helper", self.packages.aur_helper(), "--noconfirm"],
            user=self.context.user,
        ).returncode

    def install_ambxst(self):
        directory, installer = self.download_script(
            "https://get.axeni.de/ambxst",
            "ambxst-install.sh",
        )
        try:
            self.prepare_rice("ambxst")
            result = self.runner.run(["sh", str(installer)], user=self.context.user)
            if result.returncode:
                return result.returncode
        finally:
            shutil.rmtree(directory, ignore_errors=True)
        command = shutil.which("ambxst")
        if not command:
            local = self.context.user_home() / ".local/bin/ambxst"
            if local.exists():
                command = str(local)
        if not command:
            raise RuntimeError("Ambxst command was not found after installation")
        return self.runner.run([command, "install", "hyprland"], user=self.context.user).returncode

    def install_custom_rice(self):
        commands = self.context.config.custom_rice_commands
        if not commands.strip():
            raise ValueError("Custom Rice is enabled but no installation commands were supplied")
        if len(commands.encode("utf-8")) > 32768:
            raise ValueError("Custom Rice commands exceed 32 KiB")
        self.runner.run(["bash", "-n"], input_text=commands)
        self.prepare_rice("custom-rice")
        self.runner.log("Executing configured custom rice commands as the target user")
        return self.runner.run(
            ["bash", "-e", "-s"],
            input_text=commands,
            user=self.context.user,
        ).returncode

    def verify_base(self):
        base_ok = shutil.which("Hyprland") is not None or shutil.which("hyprland") is not None
        noctalia_absent = not any(self.repositories.installed(name) for name in self.NOCTALIA_PACKAGES)
        return base_ok, noctalia_absent
