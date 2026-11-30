#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cmdtoolkit.cli import ToolkitParser
from cmdtoolkit.core import ManifestManager, SimpleYaml, ToolkitApplication, ToolkitConfig
from cmdtoolkit.stages import Stage


class StaticSelfTest:
    def __init__(self):
        self.root = ROOT

    def test_tui_prerequisites(self):
        import cmd_cachy

        with patch("cmd_cachy.os.geteuid", return_value=0):
            assert cmd_cachy.ensure_sudo_privilege()

        with patch("cmd_cachy.os.geteuid", return_value=1000), patch("cmd_cachy.shutil.which", return_value=None):
            assert not cmd_cachy.ensure_sudo_privilege()

        with patch("cmd_cachy.os.geteuid", return_value=1000), patch("cmd_cachy.shutil.which", return_value="/usr/bin/sudo"), patch(
            "cmd_cachy.subprocess.run", return_value=SimpleNamespace(returncode=0)
        ) as sudo_run:
            assert cmd_cachy.ensure_sudo_privilege()
            sudo_run.assert_called_once_with(["/usr/bin/sudo", "-v"], check=False)

        with patch("cmd_cachy.textual_available", return_value=True), patch("cmd_cachy.subprocess.call") as package_call:
            assert cmd_cachy.ensure_textual()
            package_call.assert_not_called()

        with patch("cmd_cachy.textual_available", side_effect=[False, True]), patch("cmd_cachy.shutil.which", return_value="/usr/bin/pacman"), patch(
            "cmd_cachy.os.geteuid", return_value=0
        ), patch("cmd_cachy.subprocess.call", return_value=0) as package_call:
            assert cmd_cachy.ensure_textual()
            package_call.assert_called_once_with(["/usr/bin/pacman", "-S", "--needed", "--noconfirm", "python-textual"])

        assert (self.root / "cmd_cachy.py").read_text().startswith("#!/usr/bin/python3\n")
        assert (self.root / "cmd_cachy_cli.py").read_text().startswith("#!/usr/bin/python3\n")

    def test_manifest(self):
        data = json.loads((self.root / "config/packages.json").read_text())
        assert data["native"] and data["extended"] and data["security"]
        names = {entry["name"]: entry for section in ("native", "extended", "security") for entry in data[section]}
        for entries in data["virtualization"].values():
            names.update({entry["name"]: entry for entry in entries})
        required = {
            "Textual TUI framework",
            "Yazi",
            "Helix",
            "mise",
            "Pixi",
            "Nix",
            "paru",
            "yay",
            "Docker Engine",
            "Docker Compose",
            "Docker Buildx",
            "Podman",
            "Podman Compose",
            "Podman Docker compatibility",
            "WinBoat",
            "ReDroid Android 16",
            "code-server",
            "FFmpeg",
        }
        assert required <= set(names)
        assert "Docker Desktop" not in names
        assert "Go toolchain" not in names
        assert "Rust toolchain" not in names
        assert names["mise"]["feature"] == "mise"
        assert names["Pixi"]["feature"] == "pixi"
        assert names["Nix"]["feature"] == "nix"
        assert names["WinBoat"]["profiles"] == ["desktop"]
        assert all(entry.get("security_source") for entry in data["security"])

    def test_config(self):
        config = ToolkitConfig.load(self.root)
        assert config.command_prefix == "cmd"
        assert config.command_phrase == ""
        assert config.command("cachy") == "cmd-cachy"
        assert config.command("cachy-cli") == "cmd-cachy-cli"
        assert config.profile == "desktop"
        assert config.desktop_components == ["cosmic", "hyprland"]
        assert config.server_wayland_components == ["sway", "labwc"]
        assert config.server_x11_components == ["lxqt", "i3"]
        assert config.container_mode == "docker+podman"
        assert all(config.features.values())
        assert all(config.server_categories.values())
        rendered = config.render()
        assert "profile: \"desktop\"" in rendered
        assert "command_phrase: \"\"" in rendered
        assert "chaotic_aur: true" in rendered
        assert "server_categories:" in rendered
        assert "office_cli: true" in rendered

    def test_simple_yaml(self):
        parsed = SimpleYaml.load("""version: 3
prefix: \"myk\"
desktop_components: [cosmic, hyprland]
features:
  athena: true
  garuda: false
stages:
  repositories: true
""")
        assert parsed["prefix"] == "myk"
        assert parsed["desktop_components"] == ["cosmic", "hyprland"]
        assert parsed["features"]["athena"] is True
        assert parsed["features"]["garuda"] is False

    def test_command_customization(self):
        assert ToolkitConfig.normalize_prefix("mdc") == "mdc"
        assert ToolkitConfig.normalize_command_phrase("qwe-rty") == "qwe-rty"
        assert ToolkitConfig.normalize_command_phrase("") == ""
        for bad in ("bad phrase", "bad/path", "qwe-cli", "cmd-cachy"):
            try:
                ToolkitConfig.normalize_command_phrase(bad)
            except ValueError:
                pass
            else:
                raise AssertionError(bad)
        application = ToolkitApplication(self.root, prefix="mdc", command_phrase="mdc-set")
        assert application.integrations.prefixed_aliases() == [
            "mdc-cachy",
            "mdc-cachy-cli",
            "mdc-motd",
            "mdc-role",
            "mdc-tui-init",
        ]
        assert application.integrations.custom_tui_aliases() == ["mdc-set"]
        assert application.integrations.custom_cli_aliases() == ["mdc-set-cli"]

    def test_feature_dependencies(self):
        garuda = ToolkitApplication(self.root, feature_overrides={"garuda": True, "chaotic_aur": False})
        assert garuda.context.config.feature_enabled("garuda")
        assert garuda.context.config.feature_enabled("chaotic_aur")
        minimal = ToolkitApplication(
            self.root,
            feature_overrides={"athena": False, "garuda": False, "chaotic_aur": False, "paru": False, "yay": False},
        )
        assert not minimal.context.config.feature_enabled("athena")
        assert not minimal.context.config.feature_enabled("garuda")
        assert not minimal.context.config.feature_enabled("chaotic_aur")
        assert minimal.packages.enabled_aur_helpers() == []

    def test_profiles(self):
        desktop = ToolkitApplication(self.root)
        desktop_map = desktop.stage_map()
        assert desktop_map["cosmic"] is True
        assert desktop_map["hyprland"] is True
        assert desktop_map["sway"] is False
        assert desktop_map["labwc"] is False
        assert desktop_map["lxqt"] is False
        assert desktop_map["i3"] is False
        assert desktop_map["extended_apps"] is True
        headless = ToolkitApplication(self.root, profile="server", display_mode="headless")
        headless_map = headless.stage_map()
        for name in ("cosmic", "hyprland", "sway", "labwc", "lxqt", "i3", "extended_apps"):
            assert headless_map[name] is False
        wayland = ToolkitApplication(self.root, profile="server", display_mode="wayland")
        assert wayland.stage_map()["sway"] is True
        assert wayland.stage_map()["labwc"] is True
        assert wayland.stage_map()["lxqt"] is False
        x11 = ToolkitApplication(self.root, profile="server", display_mode="x11")
        assert x11.stage_map()["lxqt"] is True
        assert x11.stage_map()["i3"] is True
        assert x11.stage_map()["sway"] is False

    def test_profile_package_filtering(self):
        desktop = ToolkitApplication(self.root)
        server = ToolkitApplication(self.root, profile="server", display_mode="headless")
        manifest = desktop.packages.manifest()
        ghostty = next(entry for entry in manifest["native"] if entry["name"] == "Ghostty")
        textual = next(entry for entry in manifest["native"] if entry["name"] == "Textual TUI framework")
        winboat = next(entry for entry in manifest["extended"] if entry["name"] == "WinBoat")
        assert desktop.packages.entry_allowed(ghostty)
        assert not server.packages.entry_allowed(ghostty)
        assert desktop.packages.entry_allowed(winboat)
        assert not server.packages.entry_allowed(winboat)
        assert server.packages.entry_allowed(textual)


    def test_server_categories(self):
        server = ToolkitApplication(self.root, profile="server", display_mode="headless")
        config = server.context.config
        assert all(config.server_categories.values())
        manifest = server.packages.manifest()
        native = {entry["name"]: entry for entry in manifest["native"]}
        assert server.packages.entry_allowed(native["code-server"])
        assert server.packages.entry_allowed(native["FFmpeg"])
        assert server.packages.entry_allowed(native["LibreOffice Fresh"])
        assert not server.packages.entry_allowed(native["VLC"])
        assert native["LibreOffice Fresh"]["headless"] is True
        assert config.is_enabled("security_packages")
        assert config.is_enabled("containers")
        minimal = ToolkitApplication(
            self.root,
            profile="server",
            display_mode="headless",
            server_category_overrides={
                "development": False,
                "media": False,
                "office_cli": False,
                "security": False,
                "containers": False,
            },
        )
        minimal_native = {entry["name"]: entry for entry in minimal.packages.manifest()["native"]}
        assert not minimal.packages.entry_allowed(minimal_native["code-server"])
        assert not minimal.packages.entry_allowed(minimal_native["FFmpeg"])
        assert not minimal.packages.entry_allowed(minimal_native["LibreOffice Fresh"])
        assert not minimal.context.config.is_enabled("security_packages")
        for stage in ("containers", "incus", "distrobox", "dockhand", "vmware"):
            assert not minimal.context.config.is_enabled(stage)

    def test_parser(self):
        parser = ToolkitParser()
        assert parser.normalize_command_aliases(["--install", "all"]) == ["install"]
        assert parser.normalize_command_aliases(["--install", "native_packages,services"]) == [
            "install",
            "--stage",
            "native_packages",
            "--stage",
            "services",
        ]
        args = parser.build().parse_args([
            "--profile",
            "server",
            "--display-mode",
            "wayland",
            "--no-athena",
            "--container-mode",
            "docker=podman",
            "--no-server-media",
            "--no-server-office-cli",
            "config",
            "show",
        ])
        assert args.profile == "server"
        assert args.display_mode == "wayland"
        assert args.athena is False
        assert args.container_mode == "docker=podman"
        assert args.server_media is False
        assert args.server_office_cli is False

    def test_stage_architecture(self):
        application = ToolkitApplication(self.root)
        names = application.registry.names()
        expected = {
            "repositories",
            "native_packages",
            "containers",
            "incus",
            "distrobox",
            "dockhand",
            "vmware",
            "cosmic",
            "hyprland",
            "sway",
            "labwc",
            "lxqt",
            "i3",
            "extended_apps",
            "security_packages",
            "integrations",
        }
        assert expected <= set(names)
        for name in expected:
            assert isinstance(application.registry.get(name), Stage)
            assert (self.root / f"cmdtoolkit/stages/{name}.py").exists()

    def test_virtualization_stack(self):
        application = ToolkitApplication(self.root)
        manifest = application.virtualization.manifest()
        docker = {candidate for entry in manifest["docker"] for candidate in entry["candidates"]}
        podman = {candidate for entry in manifest["podman"] for candidate in entry["candidates"]}
        takeover = {candidate for entry in manifest["podman_docker"] for candidate in entry["candidates"]}
        distrobox = {candidate for entry in manifest["distrobox"] for candidate in entry["candidates"]}
        assert "docker" in docker
        assert "podman" in podman
        assert "podman-docker" not in podman
        assert takeover == {"podman-docker"}
        assert "podman-docker" not in distrobox
        assert application.context.config.container_mode == "docker+podman"
        takeover_app = ToolkitApplication(self.root, container_mode="docker=podman")
        assert takeover_app.context.config.container_mode == "docker=podman"
        assert (self.root / "dockhand/compose.yaml").exists()
        assert application.context.config.is_enabled("dockhand") is True

    def test_repository_policy(self):
        application = ToolkitApplication(self.root)
        for package in ("linux-cachyos", "garuda-hooks", "performance-tweaks", "garuda-common-settings"):
            assert application.repositories.garuda_blocked(package)
        for package in ("brave-bin", "zen-browser-bin", "onlyoffice-bin"):
            assert not application.repositories.garuda_blocked(package)
        security = application.packages.manifest()["security"]
        assert all(entry["security_source"] for entry in security)

    def test_external_stage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stages = root / "stages"
            stages.mkdir()
            (stages / "hello.py").write_text("""from cmdtoolkit import Stage


class HelloStage(Stage):
    name = \"hello\"
    label = \"Hello External Stage\"
    order = 75

    def run(self):
        return 0
""")
            config = root / "config.yaml"
            motd = root / "motd"
            config.write_text(f"""version: 3
prefix: \"myk\"
profile: \"server\"
display_mode: \"headless\"
external_stage_path: \"{stages}\"
motd_user_override: \"{motd}\"
stages:
  hello: false
""")
            application = ToolkitApplication(self.root, config_path=config)
            assert "hello" in application.registry.names()
            assert application.stage_map()["hello"] is False

    def test_shells_and_motd(self):
        application = ToolkitApplication(self.root, prefix="mdc")
        for shell in ("bash", "zsh", "fish"):
            text = application.integrations.shells.render(shell)
            assert "starship" in text
            assert "atuin" in text
            assert "mdc-motd" in text
        assert (self.root / "extras/custom-msg").exists()

    def test_package_layout(self):
        packages = [
            "cmdtoolkit",
            "cmdtoolkit/core",
            "cmdtoolkit/cli",
            "cmdtoolkit/tui",
            "cmdtoolkit/stages",
            "cmdtoolkit/managers",
            "cmdtoolkit/integrations",
            "cmdtoolkit/shells",
            "cmdtoolkit/plugins",
        ]
        for relative in packages:
            assert (self.root / relative / "__init__.py").exists(), relative
        required = [
            "cmd_cachy.py",
            "cmd_cachy_cli.py",
            "cmdtoolkit/tui/app.py",
            "cmdtoolkit/managers/display.py",
            "dockhand/compose.yaml",
            "config/stages.yaml",
        ]
        for relative in required:
            assert (self.root / relative).exists(), relative
        assert not (self.root / "cmd_toolkit.py").exists()

    def test_python_style(self):
        files = [
            self.root / "cmd_cachy.py",
            self.root / "cmd_cachy_cli.py",
            *sorted((self.root / "cmdtoolkit").rglob("*.py")),
            self.root / "tests/static_selftest.py",
        ]
        for path in files:
            with path.open("rb") as handle:
                for token in tokenize.tokenize(handle.readline):
                    if token.type == tokenize.COMMENT:
                        allowed = token.start[0] == 1 and token.string.startswith("#!")
                        assert allowed, f"Code comment found in {path}:{token.start[0]}"
                    if token.type == tokenize.STRING:
                        value = token.string.lstrip("rubfRUBF")
                        assert not value.startswith("'"), f"Single-quoted string found in {path}:{token.start[0]}"

    def test_help_system(self):
        commands = [
            ([sys.executable, "cmd_cachy.py", "--help"], "Textual"),
            ([sys.executable, "cmd_cachy_cli.py", "--help", "install"], "Command: install"),
            ([sys.executable, "cmd_cachy_cli.py", "--help", "native_packages"], "Stage: native_packages"),
            ([sys.executable, "cmd_cachy_cli.py", "--prefix", "mdc", "--help", "install"], "mdc-cachy-cli --install all"),
        ]
        for command, expected in commands:
            process = subprocess.run(command, cwd=self.root, text=True, capture_output=True)
            assert process.returncode == 0, process.stdout + process.stderr
            assert expected in process.stdout
        unknown = subprocess.run(
            [sys.executable, "cmd_cachy_cli.py", "--help", "does_not_exist"],
            cwd=self.root,
            text=True,
            capture_output=True,
        )
        assert unknown.returncode == 2
        assert "Unknown help target" in unknown.stderr

    def test_project_manifest_generation(self):
        manager = ManifestManager(self.root)
        parser = ToolkitParser()
        data = manager.generated(parser.help_catalog(), parser.global_help_catalog())
        assert data["manifest"]["auto_update"] is True
        assert data["help"]["global_options"]["--command-phrase NAME"]
        assert data["help"]["stages"]["cosmic"]["module"] == "cmdtoolkit.stages.cosmic"
        assert "cmdtoolkit/tui/app.py" in data["toolkit_files"]
        assert "cmdtoolkit.tui" in data["packages"]
        before = manager.path.read_text()
        manager.synchronize(parser.help_catalog(), parser.global_help_catalog())
        after = manager.path.read_text()
        assert before == after

    def test_repo_contract(self):
        required = [
            ".gitignore",
            ".gitattributes",
            ".editorconfig",
            "CONTRIBUTING.md",
            "LICENSE",
            "CREDITS.md",
            ".github/workflows/validate.yml",
            ".forgejo/workflows/validate.yml",
            "__manifest__.py",
            "config/stages.yaml",
            "extras/custom-msg",
            "dockhand/README.md",
        ]
        for relative in required:
            assert (self.root / relative).exists(), relative
        assert not (self.root / "install.sh").exists()

    def test_cli(self):
        commands = [
            [sys.executable, "cmd_cachy_cli.py", "stages"],
            [sys.executable, "cmd_cachy_cli.py", "plan"],
            [sys.executable, "cmd_cachy_cli.py", "shell-init", "bash"],
            [sys.executable, "cmd_cachy_cli.py", "config", "show"],
            [sys.executable, "cmd_cachy_cli.py", "--profile", "server", "--display-mode", "headless", "plan"],
            [sys.executable, "cmd_cachy_cli.py", "--profile", "server", "--no-server-development", "--no-server-media", "--no-server-office-cli", "--no-server-security", "--no-server-containers", "plan"],
            [sys.executable, "cmd_cachy_cli.py", "--container-mode", "docker=podman", "config", "show"],
            [sys.executable, "cmd_cachy_cli.py", "--no-athena", "--no-garuda", "--no-chaotic-aur", "config", "show"],
        ]
        for command in commands:
            process = subprocess.run(command, cwd=self.root, text=True, capture_output=True)
            assert process.returncode == 0, process.stdout + process.stderr

    def run(self):
        methods = [name for name in dir(self) if name.startswith("test_")]
        for name in sorted(methods):
            getattr(self, name)()
        print(f"static_selftest: PASS ({len(methods)} checks)")


if __name__ == "__main__":
    StaticSelfTest().run()
