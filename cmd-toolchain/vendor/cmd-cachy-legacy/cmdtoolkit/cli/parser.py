from __future__ import annotations

import argparse


class ToolkitParser:
    GLOBAL_HELP = {
        "--config PATH": "Use another toolkit YAML configuration",
        "--prefix PREFIX": "Set the configurable command-family prefix",
        "--command-phrase NAME": "Add an arbitrary TUI alias NAME and CLI alias NAME-cli",
        "--profile PROFILE": "Use desktop, server, or custom profile",
        "--display-mode MODE": "Server display mode: headless, wayland, or x11",
        "--desktop-components LIST": "Desktop sessions: cosmic,hyprland",
        "--server-wayland-components LIST": "Server Wayland sessions: sway,labwc",
        "--server-x11-components LIST": "Server X11 sessions: lxqt,i3",
        "--container-mode MODE": "Use docker+podman or explicit docker=podman takeover",
        "--[no-]athena": "Enable/disable Athena with required BlackArch setup",
        "--[no-]chaotic-aur": "Enable/disable Chaotic-AUR",
        "--[no-]garuda": "Enable/disable curated Garuda repository access",
        "--[no-]paru": "Enable/disable paru",
        "--[no-]yay": "Enable/disable yay",
        "--[no-]flatpak": "Enable/disable Flatpak/Flathub",
        "--[no-]nix": "Enable/disable Nix compatibility layer",
        "--[no-]pixi": "Enable/disable Pixi project environments",
        "--[no-]mise": "Enable/disable mise runtime management",
        "--[no-]server-development": "Enable/disable Server development/CLI tools",
        "--[no-]server-media": "Enable/disable Server media CLI tools such as FFmpeg",
        "--[no-]server-office-cli": "Enable/disable Server headless office tools",
        "--[no-]server-security": "Enable/disable Server security tooling",
        "--[no-]server-containers": "Enable/disable Server container/virtualization tooling",
        "--stage-path PATH": "Add an external stage directory; repeat as needed",
        "--user USER": "Select the target user",
        "--debug": "Raise failures with full Python tracebacks",
    }

    COMMAND_HELP = {
        "stages": {
            "summary": "Show profile-filtered built-in and external stages",
            "usage": "<prefix>-cachy-cli stages",
            "examples": ["<prefix>-cachy-cli stages"],
        },
        "caelestia-build-cli": {
            "summary": "Build and verify Caelestia CLI from source (no dotfiles install)",
            "usage": "<prefix>-cachy-cli caelestia-build-cli [--force]",
            "examples": ["<prefix>-cachy-cli caelestia-build-cli"],
        },
        "caelestia-status": {
            "summary": "Inspect source-built CLI, Quickshell, and shell helper (read-only)",
            "usage": "<prefix>-cachy-cli caelestia-status",
            "examples": ["<prefix>-cachy-cli caelestia-status"],
        },
        "rice": {
            "summary": "Per-user rice profiles: import/install, switch, verify, remove, rollback and shared dependency inspection",
            "usage": "<prefix>-cachy-cli rice ACTION [--to STAGE] [--from DIR] [--confirm]",
            "examples": [
                "<prefix>-cachy-cli rice status",
                "<prefix>-cachy-cli rice preview",
                "<prefix>-cachy-cli rice switch --to hyprland_caelestia --confirm",
                "<prefix>-cachy-cli rice verify",
            ],
        },
        "rice-preview": {
            "summary": "Preview final-phase rice dependencies and cleanup (read-only)",
            "usage": "<prefix>-cachy-cli rice-preview",
            "examples": ["<prefix>-cachy-cli rice-preview"],
        },
        "hyprland-status": {
            "summary": "Inspect existing Hyprland packages and rice configurations (read-only)",
            "usage": "<prefix>-cachy-cli hyprland-status",
            "examples": ["<prefix>-cachy-cli hyprland-status"],
        },
        "plan": {
            "summary": "Show the effective installation plan",
            "usage": "<prefix>-cachy-cli plan",
            "examples": [
                "<prefix>-cachy-cli plan",
                "<prefix>-cachy-cli --profile server --display-mode headless plan",
            ],
        },
        "install": {
            "summary": "Run enabled installation stages",
            "usage": "<prefix>-cachy-cli --install all | <prefix>-cachy-cli --install STAGE [STAGE ...]",
            "options": {
                "all": "Run every stage enabled by the selected profile and YAML",
                "STAGE [STAGE ...]": "Run only named enabled stages",
                "install --stage STAGE": "Explicit form; repeat --stage for multiple stages",
            },
            "examples": [
                "sudo <prefix>-cachy-cli --install all",
                "sudo <prefix>-cachy-cli --profile desktop --install all",
                "sudo <prefix>-cachy-cli --profile server --display-mode headless --install all",
            ],
        },
        "validate": {
            "summary": "Validate repository and policy state",
            "usage": "<prefix>-cachy-cli validate",
            "examples": ["<prefix>-cachy-cli validate"],
        },
        "verify": {
            "summary": "Verify enabled package and integration stages",
            "usage": "<prefix>-cachy-cli verify [--full]",
            "options": {"--full": "Run extended framework smoke tests"},
            "examples": ["<prefix>-cachy-cli verify", "<prefix>-cachy-cli verify --full"],
        },
        "update-garuda": {
            "summary": "Update Garuda apps recorded by cmd-cachy",
            "usage": "<prefix>-cachy-cli update-garuda",
            "examples": ["sudo <prefix>-cachy-cli update-garuda"],
        },
        "shell-init": {
            "summary": "Render an integration snippet for Bash, Zsh, or Fish",
            "usage": "<prefix>-cachy-cli shell-init {bash,zsh,fish}",
            "examples": ["<prefix>-cachy-cli shell-init bash"],
        },
        "config": {
            "summary": "Show the effective toolkit configuration",
            "usage": "<prefix>-cachy-cli config show",
            "examples": ["<prefix>-cachy-cli config show"],
        },
        "stage-template": {
            "summary": "Create an external Stage class file",
            "usage": "<prefix>-cachy-cli stage-template NAME [--label LABEL] [--category CATEGORY] [--tui-kind hyprland_rice] [--order ORDER] [--path PATH]",
            "examples": ["<prefix>-cachy-cli stage-template my_stage"],
        },
    }

    def help_catalog(self):
        return {name: dict(value) for name, value in self.COMMAND_HELP.items()}

    def global_help_catalog(self):
        return dict(self.GLOBAL_HELP)

    def help_request(self, argv):
        arguments = list(argv)
        if "--help" not in arguments:
            return None
        index = arguments.index("--help")
        if index + 1 < len(arguments) and not arguments[index + 1].startswith("-"):
            return arguments[index + 1]
        for item in reversed(arguments[:index]):
            if not item.startswith("-"):
                return item
        return ""

    def normalize_command_aliases(self, argv):
        arguments = list(argv)
        if "--install" not in arguments:
            return arguments
        if "install" in arguments:
            raise ValueError("Use either install or --install, not both")
        index = arguments.index("--install")
        targets = []
        cursor = index + 1
        while cursor < len(arguments) and not arguments[cursor].startswith("--"):
            targets.extend(part for part in arguments[cursor].split(",") if part)
            cursor += 1
        remaining = [*arguments[:index], *arguments[cursor:]]
        if not targets or targets == ["all"]:
            return [*remaining, "install"]
        if "all" in targets:
            raise ValueError("Install target all cannot be combined with individual stages")
        stage_arguments = []
        for target in targets:
            stage_arguments.extend(["--stage", target])
        return [*remaining, "install", *stage_arguments]

    def add_boolean_option(self, parser, name, dest, help_text):
        parser.add_argument(
            f"--{name}",
            dest=dest,
            action=argparse.BooleanOptionalAction,
            default=None,
            help=help_text,
        )

    def build(self):
        parser = argparse.ArgumentParser(
            description="Scriptable CLI for the cmd-cachy CachyOS installer",
            epilog="Run cmd-cachy for the Textual TUI.",
        )
        parser.add_argument("--config", help="toolkit YAML configuration file")
        parser.add_argument("--prefix", help="set or override the command-family prefix")
        parser.add_argument("--command-phrase", help="set an arbitrary alias for cmd-cachy; NAME-cli maps to the CLI")
        parser.add_argument("--profile", choices=["desktop", "server", "custom"])
        parser.add_argument("--display-mode", choices=["headless", "wayland", "x11"])
        parser.add_argument("--desktop-components", help="comma-separated: cosmic,hyprland")
        parser.add_argument("--server-wayland-components", help="comma-separated: sway,labwc")
        parser.add_argument("--server-x11-components", help="comma-separated: lxqt,i3")
        parser.add_argument(
            "--stage-path",
            action="append",
            default=[],
            help="additional directory containing external Stage subclasses",
        )
        parser.add_argument("--user", help="target user")
        parser.add_argument(
            "--container-mode",
            "--docker-podman",
            dest="container_mode",
            choices=["docker+podman", "docker=podman"],
            help="docker+podman keeps separate CLIs; docker=podman installs podman-docker",
        )
        self.add_boolean_option(parser, "athena", "athena", "Athena plus required BlackArch repository")
        self.add_boolean_option(parser, "chaotic-aur", "chaotic_aur", "Chaotic-AUR binary repository")
        self.add_boolean_option(parser, "garuda", "garuda", "curated Garuda package access")
        self.add_boolean_option(parser, "paru", "paru", "paru AUR helper")
        self.add_boolean_option(parser, "yay", "yay", "yay AUR helper")
        self.add_boolean_option(parser, "flatpak", "flatpak", "Flatpak and Flathub")
        self.add_boolean_option(parser, "nix", "nix", "Nix compatibility layer")
        self.add_boolean_option(parser, "pixi", "pixi", "Pixi project environments")
        self.add_boolean_option(parser, "mise", "mise", "mise runtime manager")
        self.add_boolean_option(parser, "server-development", "server_development", "Server development and CLI tools")
        self.add_boolean_option(parser, "server-media", "server_media", "Server media CLI tools")
        self.add_boolean_option(parser, "server-office-cli", "server_office_cli", "Server headless office tools")
        self.add_boolean_option(parser, "server-security", "server_security", "Server security tools")
        self.add_boolean_option(parser, "server-containers", "server_containers", "Server containers and virtualization tools")
        parser.add_argument("--debug", action="store_true", help="raise stage exceptions with a full Python traceback")
        subparsers = parser.add_subparsers(dest="command", required=False)
        subparsers.add_parser("stages", help="show discovered stages")
        subparsers.add_parser("hyprland-status", help="show existing Hyprland detection and missing support packages")
        subparsers.add_parser("rice-preview", help="preview selected final-phase rice, changes and safety notes")
        rice_parser = subparsers.add_parser("rice", help="guarded rice lifecycle")
        rice_parser.add_argument("rice_action", choices=("status", "preview", "profiles", "dependencies", "deps-install", "build", "setup", "import", "install", "switch", "remove", "uninstall", "verify", "rollback"))
        rice_parser.add_argument("--to", dest="rice_target", help="per-user profile or built-in rice stage")
        rice_parser.add_argument("--from", dest="rice_source", help="source directory for installing a user-owned configuration profile")
        rice_parser.add_argument("--confirm", action="store_true", help="confirm user configuration changes; no system package removals")
        source_cli = subparsers.add_parser("caelestia-build-cli", help="build Caelestia CLI from source without installing dotfiles")
        source_cli.add_argument("--force", action="store_true", help="rebuild from the upstream Git source")
        subparsers.add_parser("caelestia-status", help="inspect Caelestia CLI and shell setup without changing files")
        subparsers.add_parser("plan", help="show effective installation plan")
        install = subparsers.add_parser("install", help="run enabled installation stages")
        install.add_argument("--stage", action="append", help="run only this enabled stage; repeat for more")
        subparsers.add_parser("validate", help="validate repository and policy state")
        verify = subparsers.add_parser("verify", help="verify enabled packages and integrations")
        verify.add_argument("--full", action="store_true")
        subparsers.add_parser("update-garuda", help="update cmd-cachy-managed Garuda apps")
        shell = subparsers.add_parser("shell-init", help="render an integration snippet for a shell")
        shell.add_argument("shell", choices=["bash", "zsh", "fish"])
        config = subparsers.add_parser("config", help="show effective configuration")
        config.add_argument("action", choices=["show"])
        template = subparsers.add_parser("stage-template", help="create an external Stage class file")
        template.add_argument("name")
        template.add_argument("--label")
        template.add_argument("--category", default="Extensions")
        template.add_argument("--tui-kind", choices=["hyprland_rice"])
        template.add_argument("--order", type=int, default=500)
        template.add_argument("--path")
        return parser
