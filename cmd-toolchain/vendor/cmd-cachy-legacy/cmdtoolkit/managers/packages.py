from __future__ import annotations

import json
import os
import pwd
import shlex
import shutil
import tempfile
import urllib.request
from pathlib import Path

from cmdtoolkit.plugins.catalog import load_package_catalog


class PackageManager:
    def __init__(self, context, repositories):
        self.context = context
        self.repositories = repositories
        self.runner = context.runner

    def manifest(self):
        return load_package_catalog(self.context.manifest_path, self.context.root, self.context.config)

    def enabled_aur_helpers(self):
        return [helper for helper in ("paru", "yay") if self.context.config.feature_enabled(helper)]

    def aur_helper(self):
        helpers = self.enabled_aur_helpers()
        if not helpers:
            raise RuntimeError("AUR fallback requested but both paru and yay are disabled")
        for helper in helpers:
            if shutil.which(helper):
                return helper
        for helper in helpers:
            with tempfile.TemporaryDirectory(prefix=f"cmd-{helper}-") as directory:
                if os.geteuid() == 0 and self.context.user != "root":
                    user_info = pwd.getpwnam(self.context.user)
                    os.chown(directory, user_info.pw_uid, user_info.pw_gid)
                    os.chmod(directory, 0o755)
                path = Path(directory) / helper
                process = self.runner.run(
                    ["git", "clone", f"https://aur.archlinux.org/{helper}.git", str(path)],
                    check=False,
                    user=self.context.user,
                )
                if process.returncode == 0:
                    quoted = shlex.quote(str(path))
                    self.runner.run(
                        ["bash", "-lc", f"cd {quoted} && makepkg -si --noconfirm --needed"],
                        user=self.context.user,
                    )
                    if shutil.which(helper):
                        return helper
        raise RuntimeError("Could not install paru or yay")

    def install_docker_image(self, entry):
        name = entry["name"]
        image = entry["image"]
        if not shutil.which("docker"):
            self.runner.log(f"WARN {name}: docker command is not available")
            return "missing"
        inspect = self.runner.run(
            ["docker", "image", "inspect", image],
            check=False,
            capture=True,
            user=self.context.user,
        )
        if inspect.returncode == 0:
            self.runner.log(f"SKIP {name}: Docker image already present ({image})")
            return f"docker:{image}"
        self.runner.log(f"{name}: pulling Docker image {image}")
        process = self.runner.run(
            ["docker", "pull", image],
            check=False,
            user=self.context.user,
        )
        if process.returncode == 0:
            return f"docker:{image}"
        self.runner.log(f"WARN {name}: Docker image pull failed ({image})")
        return "missing"

    def entry_allowed(self, entry, section=None):
        if section is not None and not self.context.config.package_enabled(section, entry):
            return False
        feature = entry.get("feature")
        if feature and not self.context.config.feature_enabled(feature):
            return False
        profiles = entry.get("profiles")
        if profiles and self.context.config.profile != "custom" and self.context.config.profile not in profiles:
            return False
        server_category = entry.get("server_category")
        if self.context.config.profile == "server" and server_category and not self.context.config.server_category_enabled(server_category):
            return False
        capabilities = set(entry.get("capabilities", []))
        if "graphical" in capabilities and not self.context.config.has_graphical_session():
            return False
        return True

    def install_from_repo(self, repo, candidate, name):
        if not self.repositories.repo_has(repo, candidate):
            return None
        self.runner.log(f"{name}: selecting {repo}/{candidate}")
        self.runner.run(["pacman", "-S", "--needed", "--noconfirm", f"{repo}/{candidate}"])
        return f"{repo}/{candidate}"

    def install_entry(self, entry):
        if not self.entry_allowed(entry):
            entry_name = entry["name"]
            self.runner.log(f"SKIP {entry_name}: disabled by profile or feature selection")
            return "disabled"
        if entry.get("kind") == "docker_image":
            return self.install_docker_image(entry)
        name = entry["name"]
        candidates = entry["candidates"]
        if any(self.repositories.installed(candidate) for candidate in candidates):
            self.runner.log(f"SKIP {name}: already installed")
            return "installed"
        if entry.get("security_source") and self.context.config.feature_enabled("athena"):
            for repo in ("athena", "blackarch"):
                for candidate in candidates:
                    result = self.install_from_repo(repo, candidate, name)
                    if result:
                        return result
        specialized = {"garuda", "chaotic-aur", "athena", "blackarch"}
        for candidate in candidates:
            repo = self.repositories.preferred_repo(candidate)
            if repo and repo not in specialized:
                self.runner.log(f"{name}: selecting base/official {repo}/{candidate}")
                self.runner.run(["pacman", "-S", "--needed", "--noconfirm", candidate])
                return f"{repo}/{candidate}"
        if entry.get("garuda_ok") and self.context.config.feature_enabled("garuda"):
            for candidate in candidates:
                if self.repositories.garuda_blocked(candidate):
                    continue
                if self.repositories.repo_has("garuda", candidate):
                    self.runner.log(f"{name}: selecting curated garuda/{candidate}")
                    self.repositories.install_garuda_package(candidate)
                    return f"garuda/{candidate}"
        if self.context.config.feature_enabled("chaotic_aur"):
            for candidate in candidates:
                result = self.install_from_repo("chaotic-aur", candidate, name)
                if result:
                    return result
        helper = self.aur_helper()
        for candidate in candidates:
            process = self.runner.run(
                [helper, "-S", "--needed", "--noconfirm", candidate],
                check=False,
                user=self.context.user,
            )
            if process.returncode == 0:
                return f"AUR:{candidate}"
        self.runner.log(f"WARN {name}: no candidate could be installed")
        return "missing"

    def ensure_current_kernel_headers(self):
        build = Path(f"/usr/lib/modules/{os.uname().release}/build")
        if build.exists():
            self.runner.log("Running-kernel headers already present")
            return True
        pkgbase_file = Path(f"/usr/lib/modules/{os.uname().release}/pkgbase")
        if not pkgbase_file.exists():
            self.runner.log("WARN Cannot determine running kernel pkgbase; VMware module headers not auto-installed")
            return False
        pkgbase = pkgbase_file.read_text().strip()
        header = f"{pkgbase}-headers"
        repo = self.repositories.preferred_repo(header)
        if not repo or repo in {"garuda", "chaotic-aur", "athena", "blackarch"}:
            self.runner.log(f"WARN Refusing non-base source for running-kernel headers: {header} ({repo})")
            return False
        self.runner.log(f"Installing headers for existing running kernel only: {repo}/{header}")
        self.runner.run(["pacman", "-S", "--needed", "--noconfirm", header])
        return build.exists()

    def install_section(self, section: str):
        manifest = self.manifest()
        if section not in {"native", "extended", "security"}:
            raise ValueError(f"Unknown manifest section: {section}")
        self.runner.log(f"Installing {section} packages")
        for entry in manifest[section]:
            if not self.entry_allowed(entry, section):
                entry_name = entry["name"]
                self.runner.log(f"SKIP {entry_name}: disabled by profile or feature selection")
                continue
            try:
                self.install_entry(entry)
            except Exception as error:
                entry_name = entry["name"]
                self.runner.log(f"WARN {entry_name}: {error}")

    def install_nerd_fonts(self):
        self.runner.run(["pacman", "-S", "--needed", "--noconfirm", "nerd-fonts"])

    def command_available(self, names):
        return any(shutil.which(name) for name in names)

    def verify_packages(self, stages=None, verbose=True):
        manifest = self.manifest()
        results = []
        stage_for_section = {
            "native": "native_packages",
            "extended": "extended_apps",
            "security": "security_packages",
        }
        for section in ("native", "extended", "security"):
            stage_name = stage_for_section[section]
            if stages is not None and not stages.get(stage_name, True):
                if verbose:
                    print(f"SKIP  {section:8}  disabled by stage config ({stage_name})")
                continue
            for entry in manifest[section]:
                if not self.entry_allowed(entry, section):
                    if verbose:
                        entry_name = entry["name"]
                        print(f"SKIP  {section:8}  {entry_name:<34} disabled by profile or feature")
                    continue
                if entry.get("kind") == "docker_image":
                    image = entry["image"]
                    docker_ok = shutil.which("docker") is not None
                    inspect = None
                    if docker_ok:
                        inspect = self.runner.run(
                            ["docker", "image", "inspect", image],
                            check=False,
                            capture=True,
                            user=self.context.user,
                        )
                    package_ok = docker_ok and inspect is not None and inspect.returncode == 0
                    command_ok = docker_ok
                    package_status = f"image {image}" if package_ok else f"image missing {image}"
                    command_status = "docker command" if command_ok else "docker command missing"
                else:
                    package_ok = any(self.repositories.installed(candidate) for candidate in entry["candidates"])
                    commands = entry.get("verify", [])
                    command_ok = True if not commands else self.command_available(commands)
                    package_status = "package" if package_ok else "not installed"
                    command_status = "command" if command_ok else "command missing"
                ok = package_ok and command_ok
                results.append((ok, section, entry["name"], package_status, command_status))
                if verbose:
                    status = "PASS" if ok else "FAIL"
                    entry_name = entry["name"]
                    print(f"{status:4}  {section:8}  {entry_name:<34} {package_status}, {command_status}")
        return results


class SpecialInstaller:
    def __init__(self, context, repositories, packages):
        self.context = context
        self.repositories = repositories
        self.packages = packages
        self.runner = context.runner

    def install_flathub(self):
        self.runner.run([
            "flatpak",
            "remote-add",
            "--system",
            "--if-not-exists",
            "flathub",
            "https://flathub.org/repo/flathub.flatpakrepo",
        ])

    def install_surrealdb(self):
        with tempfile.TemporaryDirectory() as directory:
            installer = Path(directory) / "surreal-install.sh"
            self.runner.run([
                "curl",
                "--proto",
                "=https",
                "--tlsv1.2",
                "-sSf",
                "https://install.surrealdb.com",
                "-o",
                str(installer),
            ])
            installer.chmod(0o755)
            self.runner.run([str(installer)])

    def install_herdr(self):
        if shutil.which("herdr"):
            return
        with tempfile.TemporaryDirectory() as directory:
            if os.geteuid() == 0 and self.context.user != "root":
                user_info = pwd.getpwnam(self.context.user)
                os.chown(directory, user_info.pw_uid, user_info.pw_gid)
                os.chmod(directory, 0o755)
            installer = Path(directory) / "herdr-install.sh"
            self.runner.run([
                "curl",
                "--proto",
                "=https",
                "--tlsv1.2",
                "-fsSL",
                "https://herdr.dev/install.sh",
                "-o",
                str(installer),
            ])
            installer.chmod(0o755)
            if os.geteuid() == 0 and self.context.user != "root":
                user_info = pwd.getpwnam(self.context.user)
                os.chown(installer, user_info.pw_uid, user_info.pw_gid)
            self.runner.run([str(installer)], user=self.context.user)

    def install_omniget(self):
        for candidate in ("omniget-bin", "omniget"):
            if self.repositories.any_repo_has(candidate):
                self.runner.run(["pacman", "-S", "--needed", "--noconfirm", candidate])
                return
        helper = None
        try:
            helper = self.packages.aur_helper()
        except Exception:
            helper = None
        if helper:
            for candidate in ("omniget-bin", "omniget"):
                process = self.runner.run(
                    [helper, "-S", "--needed", "--noconfirm", candidate],
                    check=False,
                    user=self.context.user,
                )
                if process.returncode == 0:
                    return
        request = urllib.request.Request(
            "https://api.github.com/repos/tonhowtf/omniget/releases/latest",
            headers={"Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        assets = data.get("assets", [])
        asset = next(
            (
                item
                for item in assets
                if item["name"].lower().endswith(".appimage") and "linux" in item["name"].lower()
            ),
            None,
        )
        if asset is None:
            asset = next((item for item in assets if item["name"].lower().endswith(".appimage")), None)
        if asset is None:
            raise RuntimeError("No OmniGet AppImage asset found in latest release")
        home = self.context.user_home()
        applications = home / "Applications"
        applications.mkdir(parents=True, exist_ok=True)
        user_info = pwd.getpwnam(self.context.user)
        os.chown(applications, user_info.pw_uid, user_info.pw_gid)
        output = applications / "OmniGet.AppImage"
        urllib.request.urlretrieve(asset["browser_download_url"], output)
        output.chmod(0o755)
        os.chown(output, user_info.pw_uid, user_info.pw_gid)
