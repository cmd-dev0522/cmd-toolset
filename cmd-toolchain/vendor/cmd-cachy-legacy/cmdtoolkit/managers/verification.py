from __future__ import annotations

import os
import pwd
import re
import shlex
import shutil
import tempfile
from pathlib import Path


class VerificationManager:
    def __init__(self, context, repositories, packages, integrations, hyprland, virtualization):
        self.context = context
        self.repositories = repositories
        self.packages = packages
        self.integrations = integrations
        self.hyprland = hyprland
        self.virtualization = virtualization
        self.runner = context.runner

    def enabled(self, stages, name: str):
        return stages is None or stages.get(name, True)

    def validate(self, stages=None):
        arch_ok, description = self.repositories.arch_like()
        status = "PASS" if arch_ok else "FAIL"
        print(f"{status}  platform     {description}")
        if not arch_ok:
            return 1
        problems = 0
        repo_checks = self.enabled(stages, "repositories")
        if not repo_checks:
            print("SKIP  repository   repository validation disabled by stage config")
        repositories = []
        if repo_checks and self.context.config.feature_enabled("athena"):
            repositories.extend(["athena", "blackarch"])
        if repo_checks and self.context.config.feature_enabled("garuda"):
            repositories.append("garuda")
        if repo_checks and self.context.config.feature_enabled("chaotic_aur"):
            repositories.append("chaotic-aur")
        for repo in repositories:
            ok = self.repositories.section_exists(repo)
            status = "PASS" if ok else "FAIL"
            print(f"{status}  repository   [{repo}]")
            problems += int(not ok)
        if repo_checks and self.context.config.feature_enabled("garuda") and self.repositories.section_exists("garuda"):
            text = self.context.pacman_conf.read_text(errors="ignore")
            match = re.search(r"(?ms)^\[garuda\]\s*$(.*?)(?=^\[|\Z)", text)
            safe = bool(match and re.search(r"(?m)^Usage\s*=\s*(?:Sync\s+Search|Search\s+Sync)\s*$", match.group(1)))
            status = "PASS" if safe else "FAIL"
            print(f"{status}  policy       Garuda is Sync/Search-only globally")
            problems += int(not safe)
            garuda_match = re.search(r"(?m)^\[garuda\]\s*$", text)
            chaotic_match = re.search(r"(?m)^\[chaotic-aur\]\s*$", text)
            order_ok = bool(garuda_match and chaotic_match and garuda_match.start() < chaotic_match.start())
            for base_name in ("core", "extra", "multilib"):
                base_match = re.search(rf"(?m)^\[{base_name}\]\s*$", text)
                if base_match and garuda_match and base_match.start() > garuda_match.start():
                    order_ok = False
            for base_match in re.finditer(r"(?m)^\[(cachyos[^]]*)\]\s*$", text):
                if garuda_match and base_match.start() > garuda_match.start():
                    order_ok = False
            status = "PASS" if order_ok else "FAIL"
            print(f"{status}  policy       repo order CachyOS/Arch -> Garuda -> Chaotic-AUR")
            problems += int(not order_ok)
        if repo_checks:
            paths = []
            if self.context.config.feature_enabled("athena"):
                paths.extend([
                    ("Athena mirrorlist", Path("/etc/pacman.d/athena-mirrorlist")),
                    ("BlackArch mirrorlist", Path("/etc/pacman.d/blackarch-mirrorlist")),
                ])
            if self.context.config.feature_enabled("chaotic_aur"):
                paths.append(("Chaotic/Garuda mirrorlist", Path("/etc/pacman.d/chaotic-mirrorlist")))
            for label, path in paths:
                ok = path.exists() and path.stat().st_size > 0
                status = "PASS" if ok else "FAIL"
                print(f"{status}  repository   {label}")
                problems += int(not ok)
        for executable in ("pacman", "python3"):
            ok = shutil.which(executable) is not None
            status = "PASS" if ok else "FAIL"
            print(f"{status}  executable   {executable}")
            problems += int(not ok)
        return 1 if problems else 0

    def special_checks(self, stages=None):
        checks = list(self.virtualization.special_checks(stages))
        if self.enabled(stages, "nerd_fonts"):
            members = []
            process = self.runner.run(["pacman", "-Sg", "nerd-fonts"], check=False, capture=True)
            if process.returncode == 0:
                for line in (process.stdout or "").splitlines():
                    parts = line.split()
                    if parts:
                        members.append(parts[-1])
            ok = bool(members) and all(self.repositories.installed(package) for package in members)
            checks.append((f"Nerd Fonts group ({len(members)} members)", ok, True))
        if self.enabled(stages, "flathub"):
            ok = False
            if shutil.which("flatpak"):
                process = self.runner.run(["flatpak", "remotes"], check=False, capture=True)
                ok = process.returncode == 0 and "flathub" in (process.stdout or "")
            checks.append(("Flathub remote", ok, True))
        if self.enabled(stages, "surrealdb"):
            checks.append(("SurrealDB", shutil.which("surreal") is not None, True))
        if self.enabled(stages, "herdr"):
            local = self.context.user_home() / ".local/bin/herdr"
            checks.append(("Herdr", shutil.which("herdr") is not None or local.exists(), True))
        if self.enabled(stages, "omniget"):
            applications = self.context.user_home() / "Applications"
            ok = shutil.which("omniget") is not None or any(applications.glob("*OmniGet*.AppImage"))
            checks.append(("OmniGet", ok, True))
        if self.enabled(stages, "integrations"):
            toolkit = self.context.command("cachy")
            cli = self.context.command("cachy-cli")
            motd = self.context.command("motd")
            role = self.context.command("role")
            checks.extend([
                ("cmd-cachy canonical TUI", shutil.which("cmd-cachy") is not None, True),
                ("cmd-cachy-cli canonical CLI", shutil.which("cmd-cachy-cli") is not None, True),
                (f"{toolkit} command", shutil.which(toolkit) is not None, True),
                (f"{cli} command", shutil.which(cli) is not None, True),
                (f"{motd} command", shutil.which(motd) is not None, True),
                (f"{role} command", shutil.which(role) is not None, True),
                ("Bash global hook", Path("/etc/profile.d/cmd-cachyos-stack.sh").exists(), True),
                ("Zsh global hook", Path("/etc/zsh/cmd-cachyos-stack.zsh").exists(), True),
                ("Fish global hook", Path("/etc/fish/conf.d/cmd-cachyos-stack.fish").exists(), True),
                ("No default per-user Zsh config", not Path("/etc/skel/.zshrc").exists(), False),
            ])
            shell_tests = [
                ("Bash hook syntax", ["bash", "-n", "/etc/profile.d/cmd-cachyos-stack.sh"]),
                ("Zsh hook syntax", ["zsh", "-n", "/etc/zsh/cmd-cachyos-stack.zsh"]),
                ("Fish hook syntax", ["fish", "-n", "/etc/fish/conf.d/cmd-cachyos-stack.fish"]),
            ]
            for label, command in shell_tests:
                ok = shutil.which(command[0]) is not None and Path(command[-1]).exists()
                if ok:
                    ok = self.runner.run(command, check=False, capture=True).returncode == 0
                checks.append((label, ok, True))
            default_motd = self.context.default_motd_path
            checks.append(("Default MOTD extras file", default_motd.exists(), True))
        if self.enabled(stages, "services") and self.context.config.feature_enabled("nix"):
            nix_ok = False
            if shutil.which("systemctl"):
                for unit in ("nix-daemon.socket", "nix-daemon.service"):
                    process = self.runner.run(["systemctl", "is-enabled", unit], check=False, capture=True)
                    if process.returncode == 0:
                        nix_ok = True
                        break
            checks.append(("Nix daemon enabled", nix_ok, True))
        if self.enabled(stages, "hyprland"):
            hyprland_ok, noctalia_absent = self.hyprland.verify_base()
            checks.append(("Hyprland base", hyprland_ok, True))
            configured = self.context.config.stages
            selected_names = getattr(self, "rice_stage_names", ())
            pending_rice = any(configured.get(name, False) for name in selected_names)
            checks.append((
                "Noctalia status (base preserved)"
                if not pending_rice else "Noctalia cleanup pending final rice",
                noctalia_absent,
                False,
            ))
        if self.enabled(stages, "vmware"):
            build = Path(f"/usr/lib/modules/{os.uname().release}/build")
            checks.append(("VMware running-kernel headers", build.exists(), False))
        return checks

    def framework_smoke_tests(self):
        print("\nFramework smoke tests:")
        process = self.runner.run(["python3", "-c", "import textual; print(textual.__version__)"], check=False, capture=True)
        ok = process.returncode == 0
        status = "PASS" if ok else "FAIL"
        print(f"{status}  framework    Textual")
        return int(not ok)

    def verify(self, stages=None, full=False, run_validation=True):
        validation = self.validate(stages) if run_validation else 0
        print("\nPackage verification:")
        results = self.packages.verify_packages(stages=stages)
        print("\nSpecial/integration verification:")
        special_failures = 0
        for name, ok, critical in self.special_checks(stages):
            status = "PASS" if ok else ("FAIL" if critical else "WARN")
            print(f"{status:4}  special      {name}")
            if critical and not ok:
                special_failures += 1
        if full and self.enabled(stages, "native_packages"):
            special_failures += self.framework_smoke_tests()
        package_failures = sum(int(not result[0]) for result in results)
        passed = len(results) - package_failures
        print(f"\nSummary: {passed}/{len(results)} manifest entries passed; {package_failures} package entries and {special_failures} critical integration checks need attention.")
        return 1 if validation or package_failures or special_failures else 0
