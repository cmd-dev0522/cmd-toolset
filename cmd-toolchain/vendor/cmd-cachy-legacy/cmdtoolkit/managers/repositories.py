from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path


class RepositoryManager:
    blackarch_strap_sha1 = "00688950aaf5e5804d2abebb8d3d3ea1d28525ed"
    blocked_garuda_patterns = [
        r"^linux($|[-0-9])",
        r"^linux-.*",
        r"^garuda-.*-settings$",
        r"^garuda-common-settings$",
        r"^garuda-hooks",
        r"^garuda-update$",
        r"^garuda-migrations$",
        r"^garuda-dracut-support$",
        r"^garuda-secureboot",
        r"^garuda-boot-options$",
        r"^garuda-live",
        r"^grub-garuda$",
        r"^performance-tweaks$",
        r"^garuda-hardware-profiles$",
        r"^garuda-systemd-lock-check$",
        r"^garuda-update-remote-fix$",
    ]
    garuda_ignore_globs = [
        "linux*",
        "garuda-*-settings",
        "garuda-common-settings",
        "garuda-hooks*",
        "garuda-update",
        "garuda-migrations",
        "garuda-dracut-support",
        "garuda-secureboot*",
        "garuda-boot-options",
        "garuda-live*",
        "grub-garuda",
        "performance-tweaks",
        "garuda-hardware-profiles",
        "garuda-systemd-lock-check",
        "garuda-update-remote-fix",
    ]

    def __init__(self, context):
        self.context = context
        self.runner = context.runner

    @property
    def pacman_conf(self):
        return self.context.pacman_conf

    def arch_like(self):
        if not shutil.which("pacman"):
            return False, "pacman is not installed"
        os_release = Path("/etc/os-release")
        data = os_release.read_text(errors="ignore") if os_release.exists() else ""
        if re.search(r"^ID=cachyos$", data, re.M) or re.search(r"^ID_LIKE=.*arch", data, re.M):
            return True, "Arch-family system detected"
        return True, "pacman detected; distro identity could not be confirmed as CachyOS/Arch"

    def section_exists(self, name: str):
        if not self.pacman_conf.exists():
            return False
        pattern = rf"(?m)^\[{re.escape(name)}\]\s*$"
        return bool(re.search(pattern, self.pacman_conf.read_text(errors="ignore")))

    def backup_pacman_conf(self):
        self.context.state_dir.mkdir(parents=True, exist_ok=True)
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        destination = self.context.state_dir / f"pacman.conf.before.{timestamp}"
        shutil.copy2(self.pacman_conf, destination)
        self.runner.log(f"Backed up pacman.conf to {destination}")

    def append_section(self, name: str, body: str):
        if self.section_exists(name):
            self.runner.log(f"[{name}] already exists; leaving it in place")
            return
        with self.pacman_conf.open("a") as handle:
            handle.write(f"\n[{name}]\n{body.rstrip()}\n")
        self.runner.log(f"Added [{name}] to pacman.conf")

    def move_section_before(self, name: str, before: str):
        text = self.pacman_conf.read_text(errors="ignore")
        source_match = re.search(rf"(?ms)^\[{re.escape(name)}\]\s*$.*?(?=^\[|\Z)", text)
        before_match = re.search(rf"(?m)^\[{re.escape(before)}\]\s*$", text)
        if not source_match or not before_match:
            return
        block = f"{text[source_match.start():source_match.end()].rstrip()}\n\n"
        text = f"{text[:source_match.start()]}{text[source_match.end():]}"
        before_match = re.search(rf"(?m)^\[{re.escape(before)}\]\s*$", text)
        text = f"{text[:before_match.start()]}{block}{text[before_match.start():]}"
        self.pacman_conf.write_text(text)

    def setup_chaotic(self):
        mirrorlist = Path("/etc/pacman.d/chaotic-mirrorlist")
        if self.section_exists("chaotic-aur") and mirrorlist.exists():
            self.runner.log("Chaotic-AUR already configured")
            return
        self.runner.run(["pacman-key", "--recv-key", "3056513887B78AEB", "--keyserver", "keyserver.ubuntu.com"])
        self.runner.run(["pacman-key", "--lsign-key", "3056513887B78AEB"])
        self.runner.run(["pacman", "-U", "--needed", "--noconfirm", "https://cdn-mirror.chaotic.cx/chaotic-aur/chaotic-keyring.pkg.tar.zst"])
        self.runner.run(["pacman", "-U", "--needed", "--noconfirm", "https://cdn-mirror.chaotic.cx/chaotic-aur/chaotic-mirrorlist.pkg.tar.zst"])
        self.append_section("chaotic-aur", "Include = /etc/pacman.d/chaotic-mirrorlist")

    def setup_garuda_search_only(self):
        if self.section_exists("garuda"):
            text = self.pacman_conf.read_text(errors="ignore")
            match = re.search(r"(?ms)^\[garuda\]\s*$(.*?)(?=^\[|\Z)", text)
            if match and "Usage" not in match.group(1):
                body = f"Usage = Sync Search\n{match.group(1).lstrip()}"
                text = f"{text[:match.start(1)]}{body}{text[match.end(1):]}"
                self.pacman_conf.write_text(text)
                self.runner.log("Restricted existing [garuda] repo to Usage = Sync Search")
            elif match:
                body = re.sub(r"(?m)^Usage\s*=.*$", "Usage = Sync Search", match.group(1))
                text = f"{text[:match.start(1)]}{body}{text[match.end(1):]}"
                self.pacman_conf.write_text(text)
                self.runner.log("Ensured [garuda] is Sync/Search-only")
            self.move_section_before("garuda", "chaotic-aur")
            return
        self.append_section("garuda", "Usage = Sync Search\nInclude = /etc/pacman.d/chaotic-mirrorlist")
        self.move_section_before("garuda", "chaotic-aur")

    def setup_athena(self):
        mirror = Path("/etc/pacman.d/athena-mirrorlist")
        if not mirror.exists():
            urllib.request.urlretrieve(
                "https://raw.githubusercontent.com/Athena-OS/athena/main/src/os-specific/system/athena-mirrorlist/athena-mirrorlist",
                mirror,
            )
            self.runner.log("Installed Athena mirrorlist")
        probe = self.runner.run(["pacman-key", "--list-keys", "A3F78B994C2171D5"], check=False, capture=True)
        if probe.returncode:
            self.runner.run(["pacman-key", "--recv-key", "A3F78B994C2171D5", "--keyserver", "keyserver.ubuntu.com"])
            self.runner.run(["pacman-key", "--lsign-key", "A3F78B994C2171D5"])
        self.append_section("athena", "SigLevel = Optional TrustedOnly\nInclude = /etc/pacman.d/athena-mirrorlist")

    def setup_blackarch(self):
        mirror = Path("/etc/pacman.d/blackarch-mirrorlist")
        if self.section_exists("blackarch") and mirror.exists():
            self.runner.log("BlackArch already configured")
            return
        with tempfile.TemporaryDirectory() as directory:
            strap = Path(directory) / "strap.sh"
            urllib.request.urlretrieve("https://blackarch.org/strap.sh", strap)
            digest = hashlib.sha1(strap.read_bytes()).hexdigest()
            if digest != self.blackarch_strap_sha1:
                raise RuntimeError(f"BlackArch strap checksum changed: got {digest}, expected {self.blackarch_strap_sha1}")
            strap.chmod(0o755)
            self.runner.run([str(strap)])

    def setup(self):
        self.backup_pacman_conf()
        configured = False
        if self.context.config.feature_enabled("chaotic_aur"):
            self.setup_chaotic()
            configured = True
        if self.context.config.feature_enabled("garuda"):
            self.setup_garuda_search_only()
            configured = True
        if self.context.config.feature_enabled("athena"):
            self.setup_athena()
            self.setup_blackarch()
            configured = True
        if configured:
            self.runner.run(["pacman", "-Syy", "--noconfirm"])
        else:
            self.runner.log("No additional pacman repositories selected")

    def garuda_blocked(self, package: str):
        return any(re.search(pattern, package) for pattern in self.blocked_garuda_patterns)

    def make_garuda_install_conf(self):
        text = self.pacman_conf.read_text()
        match = re.search(r"(?ms)^\[garuda\]\s*$(.*?)(?=^\[|\Z)", text)
        if not match:
            raise RuntimeError("[garuda] is not configured")
        body = match.group(1)
        if re.search(r"(?m)^Usage\s*=", body):
            body = re.sub(r"(?m)^Usage\s*=.*$", "Usage = All", body)
        else:
            body = f"Usage = All\n{body}"
        text = f"{text[:match.start(1)]}{body}{text[match.end(1):]}"
        garuda_match = re.search(r"(?ms)^\[garuda\]\s*$.*?(?=^\[|\Z)", text)
        chaotic_match = re.search(r"(?m)^\[chaotic-aur\]\s*$", text)
        if not garuda_match or not chaotic_match:
            raise RuntimeError("Garuda and Chaotic repository sections are required")
        for base_name in ("core", "extra", "multilib"):
            base_match = re.search(rf"(?m)^\[{base_name}\]\s*$", text)
            if base_match and base_match.start() > chaotic_match.start():
                raise RuntimeError(f"Unsafe pacman order: [{base_name}] appears after [chaotic-aur]")
        for base_match in re.finditer(r"(?m)^\[(cachyos[^]]*)\]\s*$", text):
            if base_match.start() > chaotic_match.start():
                raise RuntimeError(f"Unsafe pacman order: [{base_match.group(1)}] appears after [chaotic-aur]")
        garuda_block = f"{text[garuda_match.start():garuda_match.end()].rstrip()}\n\n"
        text = f"{text[:garuda_match.start()]}{text[garuda_match.end():]}"
        chaotic_match = re.search(r"(?m)^\[chaotic-aur\]\s*$", text)
        text = f"{text[:chaotic_match.start()]}{garuda_block}{text[chaotic_match.start():]}"
        ignored_packages = " ".join(self.garuda_ignore_globs)
        ignore = f"IgnorePkg = {ignored_packages}"
        if "[options]" not in text:
            raise RuntimeError("pacman.conf has no [options] section")
        text = text.replace("[options]", f"[options]\n{ignore}", 1)
        descriptor, name = tempfile.mkstemp(prefix="cmd-pacman-garuda-", suffix=".conf")
        os.close(descriptor)
        Path(name).write_text(text)
        return Path(name)

    def repo_has(self, repo: str, package: str):
        process = self.runner.run(["pacman", "-Si", f"{repo}/{package}"], check=False, capture=True)
        return process.returncode == 0

    def any_repo_has(self, package: str):
        process = self.runner.run(["pacman", "-Si", package], check=False, capture=True)
        return process.returncode == 0

    def installed(self, package: str, quiet=False):
        if quiet:
            process = subprocess.run(
                ["pacman", "-Qq", package],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            process = self.runner.run(["pacman", "-Q", package], check=False, capture=True)
        return process.returncode == 0

    def preferred_repo(self, package: str, config: Path | None = None):
        command = ["pacman"]
        if config is not None:
            command.extend(["--config", str(config)])
        command.extend(["-Si", package])
        env = os.environ.copy()
        env["LC_ALL"] = "C"
        process = self.runner.run(command, check=False, capture=True, env=env)
        if process.returncode:
            return None
        match = re.search(r"(?m)^Repository\s*:\s*(\S+)", process.stdout or "")
        return match.group(1) if match else None

    def local_packages(self):
        process = self.runner.run(["pacman", "-Qq"], check=False, capture=True)
        return set((process.stdout or "").split()) if process.returncode == 0 else set()

    def read_garuda_state(self):
        state = self.context.state_dir / "garuda-apps.json"
        if not state.exists():
            return {"top_level": [], "managed_packages": []}
        raw = json.loads(state.read_text())
        if isinstance(raw, list):
            return {"top_level": raw, "managed_packages": raw}
        return {
            "top_level": list(raw.get("top_level", [])),
            "managed_packages": list(raw.get("managed_packages", [])),
        }

    def write_garuda_state(self, data):
        self.context.state_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "top_level": sorted(set(data["top_level"])),
            "managed_packages": sorted(set(data["managed_packages"])),
        }
        state = self.context.state_dir / "garuda-apps.json"
        state.write_text(f"{json.dumps(payload, indent=2)}\n")

    def install_garuda_package(self, package: str):
        if self.garuda_blocked(package):
            raise RuntimeError(f"Garuda system package is blocked by policy: {package}")
        before = self.local_packages()
        config = self.make_garuda_install_conf()
        try:
            self.runner.run(["pacman", "--config", str(config), "-S", "--needed", "--noconfirm", f"garuda/{package}"])
            after = self.local_packages()
            state = self.read_garuda_state()
            state["top_level"].append(package)
            state["managed_packages"].append(package)
            for dependency in after - before:
                if not self.garuda_blocked(dependency) and self.preferred_repo(dependency, config) == "garuda":
                    state["managed_packages"].append(dependency)
            self.write_garuda_state(state)
        finally:
            config.unlink(missing_ok=True)

    def update_garuda(self):
        state_path = self.context.state_dir / "garuda-apps.json"
        if not state_path.exists():
            toolkit = self.context.command("cachy")
            print(f"No {toolkit}-managed Garuda apps recorded.")
            return 0
        state = self.read_garuda_state()
        config = self.make_garuda_install_conf()
        try:
            for package in state["managed_packages"]:
                if self.garuda_blocked(package):
                    self.runner.log(f"BLOCKED recorded Garuda package: {package}")
                    continue
                self.runner.run(["pacman", "--config", str(config), "-S", "--needed", "--noconfirm", f"garuda/{package}"])
        finally:
            config.unlink(missing_ok=True)
        return 0
