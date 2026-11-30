from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from cmdtoolkit.core import ManifestManager, ToolkitApplication, ToolkitContext
from cmdtoolkit.integrations import CyberToolkitProxy, MirrorCommandManager, MotdManager, RoleManager, TuiProjectManager

from .parser import ToolkitParser


class ToolkitCLI:
    FEATURE_NAMES = ("athena", "chaotic_aur", "garuda", "paru", "yay", "flatpak", "nix", "pixi", "mise")
    SERVER_CATEGORY_NAMES = ("development", "media", "office_cli", "security", "containers")

    def __init__(self, root: Path):
        self.root = root
        self.parser_factory = ToolkitParser()
        self.manifest = ManifestManager(root)

    def bootstrap_context(self):
        return ToolkitContext.create(self.root)

    def alias_dispatch(self, executable: str, argv):
        context = self.bootstrap_context()
        if executable == "cyber-toolkit":
            return CyberToolkitProxy(context).execute(argv)
        if executable == "mirrorxx":
            return MirrorCommandManager(context).mirrorxx()
        if executable == "rbm":
            return MirrorCommandManager(context).rbm()
        if executable == "rcm":
            return MirrorCommandManager(context).rcm()
        if executable == "init-keys":
            return MirrorCommandManager(context).init_keys()
        if executable.endswith("-motd"):
            return MotdManager(context).execute(argv)
        if executable.endswith("-role"):
            return RoleManager(context).execute(argv)
        if executable.endswith("-tui-init"):
            return TuiProjectManager(context).execute(argv)
        return None

    def create_stage_template(self, application, name: str, label=None, order=500, path=None, category="Extensions", tui_kind=None):
        normalized = name.strip().replace("-", "_")
        if not normalized or not normalized.replace("_", "").isalnum():
            raise ValueError(f"Invalid stage name: {name}")
        destination_dir = Path(path).expanduser() if path else application.context.config.external_stage_path
        destination_dir.mkdir(parents=True, exist_ok=True)
        class_name = "".join(part.capitalize() for part in normalized.split("_"))
        display = label or normalized.replace("_", " ").title()
        category = str(category).strip() or "Extensions"
        if tui_kind not in {None, "hyprland_rice"}:
            raise ValueError("Unsupported TUI kind; expected hyprland_rice")
        if tui_kind == "hyprland_rice" and category == "Extensions":
            category = "Hyprland Shells"
        if any(character in category for character in ("\\n", "\\r")):
            raise ValueError("Stage category must be one line")
        code = f"""from cmdtoolkit import Stage


class {class_name}Stage(Stage):
    name = {json.dumps(normalized)}
    label = {json.dumps(display)}
    tui_category = {json.dumps(category)}
    tui_kind = {repr(tui_kind)}
    order = {order}

    def run(self):
        self.context.runner.log(f\"Running external stage: {{self.name}}\")
        return 0
"""
        destination = destination_dir / f"{normalized}.py"
        if destination.exists():
            raise FileExistsError(f"Stage file already exists: {destination}")
        destination.write_text(code)
        print(destination)
        return 0

    def normalize_global_arguments(self, argv):
        value_options = {
            "--config",
            "--prefix",
            "--command-phrase",
            "--profile",
            "--display-mode",
            "--desktop-components",
            "--server-wayland-components",
            "--server-x11-components",
            "--stage-path",
            "--user",
            "--container-mode",
            "--docker-podman",
        }
        feature_options = {
            "--athena", "--no-athena",
            "--chaotic-aur", "--no-chaotic-aur",
            "--garuda", "--no-garuda",
            "--paru", "--no-paru",
            "--yay", "--no-yay",
            "--flatpak", "--no-flatpak",
            "--nix", "--no-nix",
            "--pixi", "--no-pixi",
            "--mise", "--no-mise",
            "--server-development", "--no-server-development",
            "--server-media", "--no-server-media",
            "--server-office-cli", "--no-server-office-cli",
            "--server-security", "--no-server-security",
            "--server-containers", "--no-server-containers",
            "--debug",
        }
        globals_ = []
        remaining = []
        index = 0
        arguments = list(argv)
        while index < len(arguments):
            item = arguments[index]
            if item in value_options:
                if index + 1 >= len(arguments):
                    raise ValueError(f"Missing value for {item}")
                globals_.extend([item, arguments[index + 1]])
                index += 2
                continue
            if item in feature_options:
                globals_.append(item)
                index += 1
                continue
            remaining.append(item)
            index += 1
        return [*globals_, *remaining]

    def global_overrides(self, args):
        features = {name: getattr(args, name, None) for name in self.FEATURE_NAMES}
        server_categories = {
            "development": getattr(args, "server_development", None),
            "media": getattr(args, "server_media", None),
            "office_cli": getattr(args, "server_office_cli", None),
            "security": getattr(args, "server_security", None),
            "containers": getattr(args, "server_containers", None),
        }
        return {
            "config_path": args.config,
            "user": args.user,
            "prefix": args.prefix,
            "stage_paths": args.stage_path,
            "debug": args.debug,
            "container_mode": args.container_mode,
            "command_phrase": args.command_phrase,
            "profile": args.profile,
            "display_mode": args.display_mode,
            "desktop_components": args.desktop_components,
            "server_wayland_components": args.server_wayland_components,
            "server_x11_components": args.server_x11_components,
            "feature_overrides": features,
            "server_category_overrides": server_categories,
        }

    def application_from_args(self, args):
        return ToolkitApplication(self.root, **self.global_overrides(args))

    def parse_for_help(self, argv, target):
        cleaned = [item for item in argv if item != "--help"]
        if target and target not in self.parser_factory.help_catalog() and target in cleaned:
            cleaned.remove(target)
        normalized = self.parser_factory.normalize_command_aliases(cleaned)
        normalized = self.normalize_global_arguments(normalized)
        parser = self.parser_factory.build()
        return parser.parse_known_args(normalized)[0]

    def replace_prefix(self, text: str, application):
        return text.replace("<prefix>-cachy-cli", application.context.command("cachy-cli"))

    def render_root_help(self, application):
        command = application.context.command("cachy-cli")
        catalog = self.parser_factory.help_catalog()
        print(f"{command} help")
        print("=" * (len(command) + 5))
        print(f"Usage: {command} --help [command-or-stage]")
        print(f"       sudo {command} --install all")
        print("       cmd-cachy  launches the Textual TUI")
        print("")
        print("Commands:")
        width = max(len(name) for name in catalog)
        for name, details in catalog.items():
            summary = details["summary"]
            print(f"  {name:<{width}}  {summary}")
        print("")
        print("Global options:")
        global_help = self.parser_factory.global_help_catalog()
        option_width = max(len(name) for name in global_help)
        for name, description in global_help.items():
            print(f"  {name:<{option_width}}  {description}")
        return 0

    def render_command_help(self, application, target: str):
        catalog = self.parser_factory.help_catalog()
        details = catalog.get(target)
        if details is not None:
            print(f"Command: {target}")
            summary = details["summary"]
            print(f"Summary: {summary}")
            usage = self.replace_prefix(details["usage"], application)
            print(f"Usage: {usage}")
            options = details.get("options", {})
            if options:
                print("Options:")
                width = max(len(name) for name in options)
                for name, description in options.items():
                    print(f"  {name:<{width}}  {description}")
            examples = details.get("examples", [])
            if examples:
                print("Examples:")
                for example in examples:
                    print(f"  {self.replace_prefix(example, application)}")
            return 0
        if target in application.registry.names():
            stage = application.registry.get(target)
            enabled = application.context.config.is_enabled(stage.name)
            state = "enabled" if enabled else "disabled"
            command = application.context.command("cachy-cli")
            print(f"Stage: {stage.name}")
            print(f"Label: {stage.label}")
            print(f"State: {state}")
            print(f"Source: {stage.__class__.__module__}")
            print(f"Usage: sudo {command} --install {stage.name}")
            return 0
        available = [*catalog, *application.registry.names()]
        print(f"Unknown help target: {target}", file=sys.stderr)
        available_text = ", ".join(sorted(available))
        print(f"Available commands and stages: {available_text}", file=sys.stderr)
        return 2

    def synchronize_manifest(self):
        return self.manifest.synchronize(self.parser_factory.help_catalog(), self.parser_factory.global_help_catalog())

    def execute_main(self, argv):
        self.synchronize_manifest()
        help_target = self.parser_factory.help_request(argv)
        if help_target is not None:
            args = self.parse_for_help(argv, help_target)
            application = self.application_from_args(args)
            return self.render_root_help(application) if not help_target else self.render_command_help(application, help_target)
        normalized = self.parser_factory.normalize_command_aliases(argv)
        normalized = self.normalize_global_arguments(normalized)
        parser = self.parser_factory.build()
        args = parser.parse_args(normalized)
        application = self.application_from_args(args)
        if args.command is None:
            if args.prefix is not None or args.command_phrase is not None:
                return application.configure_commands()
            return self.render_root_help(application)
        if args.command == "stages":
            return application.show_stages()
        if args.command == "plan":
            return application.plan()
        if args.command == "caelestia-build-cli":
            return application.build_caelestia_cli(force=args.force)
        if args.command == "caelestia-status":
            return application.show_caelestia_status()
        if args.command == "hyprland-status":
            return application.show_hyprland_status()
        if args.command == "rice-preview":
            return application.show_rice_preview()
        if args.command == "rice":
            return application.rice_command(
                args.rice_action,
                target=args.rice_target,
                confirmed=args.confirm,
                source=args.rice_source,
            )
        if args.command == "install":
            unknown = sorted(set(args.stage or []) - set(application.registry.names()))
            if unknown:
                unknown_text = ", ".join(unknown)
                raise ValueError(f"Unknown selected stages: {unknown_text}")
            return application.install(args.stage)
        if args.command == "validate":
            return application.validate()
        if args.command == "verify":
            return application.verify(args.full)
        if args.command == "update-garuda":
            return application.update_garuda()
        if args.command == "shell-init":
            print(application.integrations.shells.render(args.shell), end="")
            return 0
        if args.command == "config":
            print(application.context.config.render(), end="")
            return 0
        if args.command == "stage-template":
            result = self.create_stage_template(application, args.name, args.label, args.order, args.path, args.category, args.tui_kind)
            self.synchronize_manifest()
            return result
        return 2

    def run(self, argv=None):
        arguments = list(sys.argv[1:] if argv is None else argv)
        executable = Path(sys.argv[0]).name
        try:
            alias_result = self.alias_dispatch(executable, arguments)
            if alias_result is not None:
                return alias_result
            return self.execute_main(arguments)
        except KeyboardInterrupt:
            return 130
        except Exception as error:
            try:
                context = self.bootstrap_context()
                context.runner.log(f"ERROR: {error}")
            except Exception:
                print(f"ERROR: {error}", file=sys.stderr)
            if os.environ.get("CMD_CACHY_DEBUG") == "1" or "--debug" in arguments:
                raise
            return 1
