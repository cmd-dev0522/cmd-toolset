from __future__ import annotations

import os
import textwrap
from pathlib import Path

from cmdtoolkit.integrations import IntegrationManager
from cmdtoolkit.managers import DisplayManager, HyprlandManager, PackageManager, RepositoryManager, ServiceManager, SpecialInstaller, VerificationManager, VirtualizationManager
from cmdtoolkit.plugins import StageRegistry
from cmdtoolkit.managers.rice_lifecycle import RiceLifecycle

from .context import ToolkitContext
from .rice_policy import is_rice_stage, rice_preview_lines, validate_rice_selection


class ToolkitApplication:
    def __init__(
        self,
        root,
        config_path=None,
        user=None,
        prefix=None,
        stage_paths=None,
        debug=False,
        container_mode=None,
        command_phrase=None,
        profile=None,
        display_mode=None,
        desktop_components=None,
        server_wayland_components=None,
        server_x11_components=None,
        feature_overrides=None,
        server_category_overrides=None,
    ):
        self.context = ToolkitContext.create(
            root,
            config_path,
            user,
            prefix,
            container_mode,
            command_phrase,
            profile,
            display_mode,
            desktop_components,
            server_wayland_components,
            server_x11_components,
            feature_overrides,
            server_category_overrides,
        )
        self.debug = debug
        self.repositories = RepositoryManager(self.context)
        self.display = DisplayManager(self.context)
        self.packages = PackageManager(self.context, self.repositories)
        self.special = SpecialInstaller(self.context, self.repositories, self.packages)
        self.hyprland = HyprlandManager(self.context, self.repositories, self.packages)
        self.virtualization = VirtualizationManager(self.context, self.repositories, self.packages)
        self.integrations = IntegrationManager(self.context)
        self.services = ServiceManager(self.context)
        self.verification = VerificationManager(
            self.context,
            self.repositories,
            self.packages,
            self.integrations,
            self.hyprland,
            self.virtualization,
        )
        self.registry = StageRegistry(self).discover(stage_paths)
        self.verification.rice_stage_names = tuple(
            stage.name for stage in self.registry.stages() if is_rice_stage(stage)
        )
        self.effective_stage_map = self.stage_map()
        self.rice = RiceLifecycle(self)

    def require_root(self):
        if os.geteuid() != 0:
            command = self.context.command("cachy-cli")
            raise SystemExit(f"This action changes the system. Run with sudo, for example: sudo {command} install")

    def stage_map(self, selected=None):
        validate_rice_selection(self.context.config, self.registry.stages())
        selected_names = set(selected or [])
        mapping = {}
        for stage in self.registry.stages():
            enabled = self.context.config.is_enabled(stage.name)
            if selected_names:
                enabled = enabled and stage.name in selected_names
            mapping[stage.name] = enabled
        unknown = sorted(set(self.context.config.stages) - set(mapping))
        if unknown:
            names = ", ".join(unknown)
            raise ValueError(f"Configured stage names are not registered: {names}")
        return mapping

    def stages(self):
        return self.registry.stages()

    def build_caelestia_cli(self, force=False):
        """User-scoped CLI source build only; no dotfiles/shell installation."""
        binary = self.hyprland.build_caelestia_cli(force=force)
        print(f"Verified Caelestia CLI executable: {binary}")
        print("Full dotfiles installation was not started.")
        return 0

    def show_caelestia_status(self):
        """Read-only information about the CLI build and incomplete shell setup."""
        status = self.hyprland.caelestia_source_status()
        print("Caelestia CLI (source build): " + (status["source_cli"] or "not built"))
        print("Previous user CLI wrapper: " + (status["legacy_cli"] or "none"))
        print("Quickshell executable: " + (status["quickshell"] or "missing (quickshell-git required)"))
        print("Caelestia shell version helper: " + (status["shell_helper"] or "missing or inaccessible"))
        if status["inaccessible_shell_dir"]:
            print("WARNING /usr/lib/caelestia is inaccessible to this user; review the root-owned directory.")
        print("Current session: " + os.environ.get("XDG_CURRENT_DESKTOP", "not specified"))
        print("This command does not install packages or change desktop files.")
        return 0

    def rice_command(self, action, *, target=None, confirmed=False, source=None):
        """User-owned rice profiles; root-owned system packages are unaffected."""
        import json
        from cmdtoolkit.managers.rice_profiles import UserRiceProfiles
        manager = UserRiceProfiles(self)
        selected = self.rice.enabled()
        desired = target or (selected[0] if len(selected) == 1 else None)
        if action in ("profiles", "status", "preview"):
            info = manager.list()
            if action in ("status", "preview"):
                info["selected"] = list(selected)
                info["rollback"] = self.rice.status()["rollback"]
                if desired:
                    info["dependencies"] = manager.requirements(desired)
            print(json.dumps(info, indent=2))
            return 0
        if action == "build":
            if desired in ("hyprland_caelestia", "caelestia"):
                result = manager.build_caelestia_runtime(confirmed=confirmed)
            elif desired in ("hyprland_ambxst", "ambxst"):
                result = manager.build_ambxst_runtime(confirmed=confirmed)
            else:
                raise ValueError(
                    "Native source build is supported for Caelestia and Ambxst; "
                    "End-4 has upstream package manifests and Ryoku uses signed packages."
                )
            print(result)
            return 0
        if action == "setup":
            if not confirmed:
                raise ValueError("Setup requires --confirm")
            if not desired:
                raise ValueError("Choose one built-in rice via --to")
            rice = manager._profile(desired)[0]
            if rice not in ("caelestia", "end4", "ambxst", "ryoku"):
                raise ValueError("The built-in setup workflow is not for custom rices")
            if not manager._profile(rice)[1].is_dir():
                print("Preparing " + rice + " user profile from official sources...")
                print(manager.install_catalog(rice, confirmed=True))
            # Reuse existing packages. User confirmation remains mandatory
            # for AUR transactions and no installed package is uninstalled.
            requirements = manager.requirements(rice)
            if requirements["missing"] or requirements["upgrade"]:
                print(manager.install_shared_dependencies(rice, confirmed=True))
            if rice == "caelestia":
                cli = manager.home / ".local/share/cmd-cachyos-stack/rices/caelestia-cli-venv/bin/caelestia"
                if not cli.is_file():
                    self.hyprland.build_caelestia_cli()
                print(manager.build_caelestia_runtime(confirmed=True))
            elif rice == "ambxst":
                print(manager.build_ambxst_runtime(confirmed=True))
            check = manager.readiness(rice)
            print(json.dumps(check, indent=2))
            if not check["ready"]:
                raise ValueError(
                    "Built-in rice setup is incomplete; desktop unchanged. "
                    + "; ".join(check["issues"])
                )
            print("Rice dependencies and files validated; no graphical login attempted.")
            print("User-owned profile prepared; activate explicitly using 'rice switch'.")
            return 0
        if action == "deps-install":
            if not desired:
                raise ValueError("Choose a rice via --to or the TUI")
            print(manager.install_shared_dependencies(desired, confirmed=confirmed))
            return 0
        if action == "dependencies":
            if not desired:
                raise ValueError("Choose a rice via --to or the TUI")
            print(json.dumps(manager.requirements(desired), indent=2))
            return 0
        if action == "verify":
            desired = desired or manager._state().get("active")
            if not desired:
                raise ValueError("No rice profile selected or active")
            check = manager.readiness(desired)
            print(json.dumps(check, indent=2))
            return 0 if check["ready"] else 1
        if action in ("switch", "import", "install"):
            if not desired:
                raise ValueError("Choose a rice via --to or the TUI")
            if action == "switch":
                result = manager.activate(desired, confirmed=confirmed)
            elif action == "import":
                result = manager.import_current(desired, confirmed=confirmed)
            else:
                if source:
                    result = manager.install_from_directory(desired, source, confirmed=confirmed)
                else:
                    result = manager.install_catalog(desired, confirmed=confirmed)
            print(result)
            return 0
        if action in ("remove", "uninstall"):
            if not desired:
                raise ValueError("Specify an inactive saved profile with --to")
            print(manager.remove(desired, confirmed=confirmed))
            return 0
        if action == "rollback":
            print(manager.rollback(confirmed=confirmed))
            return 0
        raise ValueError("Unknown rice command: " + action)

    def show_rice_preview(self):
        """Read-only preview of the selected final-stage rice installation."""
        inventory = self.hyprland.existing_status()
        print("RICE INSTALLATION PREVIEW / read-only")
        for line in rice_preview_lines(
            self.context.config, self.stages(), inventory,
        ):
            print("  " + line)
        print("No user config, package, session, or greeter was changed.")
        return 0

    def show_hyprland_status(self):
        """Report existing Hyprland without installing or modifying anything."""
        status = self.hyprland.existing_status()
        print("Hyprland base: " + ("INSTALLED — reuse existing" if status["installed"] else "NOT INSTALLED — fresh installation required"))
        print("Missing support packages: " + (", ".join(status["missing"]) or "none"))
        print("Noctalia packages: " + (", ".join(status["conflicts"]) or "none"))
        legacy_files = len(status["noctalia_legacy_files"])
        legacy_refs = len(status["noctalia_legacy_references"])
        print(f"Noctalia legacy themes: {legacy_files} files, {legacy_refs} references")
        print("Existing user configurations:")
        for location in status["config_paths"]:
            print("  " + location)
        if not status["config_paths"]:
            print("  none found")
        print("Policy: existing Hyprland is preserved; rice changes require explicit installation.")
        return 0

    def show_stages(self):
        validate_rice_selection(self.context.config, self.registry.stages())
        phrase = self.context.config.command_phrase or "(none)"
        print(f"Stage config: {self.context.config.path}")
        print(f"Profile: {self.context.config.profile}")
        print(f"Display mode: {self.context.config.display_mode}")
        print(f"Command prefix: {self.context.config.command_prefix}")
        print(f"Command phrase: {phrase}")
        print(f"External stage path: {self.context.config.external_stage_path}")
        print(f"Container mode: {self.context.config.container_mode}")
        for index, stage in enumerate(self.stages(), 1):
            state = "ENABLED" if self.context.config.is_enabled(stage.name) else "DISABLED"
            source = stage.__class__.__module__
            print(f"{index:02d}. {state:8}  {stage.name:<20} {stage.label} [{source}]")
        return 0

    def plan(self):
        validate_rice_selection(self.context.config, self.registry.stages())
        manifest = self.packages.manifest()
        toolkit = self.context.command("cachy-cli")
        motd = self.context.command("motd")
        phrase = self.context.config.command_phrase or "(none)"
        policy = f"""{toolkit} installation policy
===================================
Base/system owner : CachyOS + Arch
Cybersecurity     : Athena + BlackArch when enabled
Curated app layer : Garuda + Chaotic-AUR when enabled
Source fallback   : AUR via enabled paru/yay helpers
Isolation         : Nix + Pixi + mise + Flatpak according to feature flags
Shell UX          : Bash + Zsh + Fish -> Starship + Atuin + {motd}
"""
        print(textwrap.dedent(policy))
        print(f"Stage config      : {self.context.config.path}")
        print(f"Profile           : {self.context.config.profile}")
        print(f"Display mode      : {self.context.config.display_mode}")
        print(f"Command prefix    : {self.context.config.command_prefix}")
        print(f"Command phrase    : {phrase}")
        print(f"External stages   : {self.context.config.external_stage_path}")
        print(f"Container mode    : {self.context.config.container_mode}")
        enabled_features = ", ".join(name for name, enabled in self.context.config.features.items() if enabled)
        print(f"Features          : {enabled_features}")
        if self.context.config.profile == "server":
            enabled_server_categories = ", ".join(name for name, enabled in self.context.config.server_categories.items() if enabled)
            print(f"Server categories : {enabled_server_categories}")
        print("\nStages:")
        for index, stage in enumerate(self.stages(), 1):
            state = "ON " if self.context.config.is_enabled(stage.name) else "OFF"
            print(f"  {index:02d}. {state} {stage.name:<20} {stage.label}")
        stage_by_section = {
            "native": "native_packages",
            "extended": "extended_apps",
            "security": "security_packages",
        }
        for section in ("native", "extended", "security"):
            enabled = "enabled" if self.context.config.is_enabled(stage_by_section[section]) else "disabled"
            entries = [entry for entry in manifest[section] if self.packages.entry_allowed(entry, section)]
            print(f"\n{section.title()} ({len(entries)}, {enabled}):")
            for entry in entries:
                suffix = " [Garuda-app eligible]" if entry.get("garuda_ok") else ""
                if entry.get("kind") == "docker_image":
                    targets = entry["image"]
                else:
                    targets = " / ".join(entry["candidates"])
                entry_name = entry["name"]
                print(f"  - {entry_name}: {targets}{suffix}")
        virtualization_stage = {
            "docker": "containers",
            "podman": "containers",
            "podman_docker": "containers",
            "incus": "incus",
            "distrobox": "distrobox",
            "vmware": "vmware",
        }
        for group in ("docker", "podman", "podman_docker", "incus", "distrobox", "vmware"):
            entries = manifest.get("virtualization", {}).get(group, [])
            stage_name = virtualization_stage[group]
            state = "enabled" if self.context.config.is_enabled(stage_name) else "disabled"
            print(f"\nVirtualization/{group} ({len(entries)}, {state}):")
            for entry in entries:
                targets = " / ".join(entry["candidates"])
                entry_name = entry["name"]
                print(f"  - {entry_name}: {targets}")
        return 0

    def run_stage(self, stage, enabled):
        index = self.registry.names().index(stage.name) + 1
        total = len(self.stages())
        separator = "=" * 78
        print(f"\n{separator}\nSTAGE {index:02d}/{total:02d}: {stage.label} [{stage.name}]\n{separator}")
        if not enabled:
            self.context.runner.log(f"SKIP STAGE {stage.name}: disabled by profile, configuration, or CLI filter")
            return 0
        self.context.runner.log(f"START STAGE {stage.name}")
        try:
            if is_rice_stage(stage):
                # Full installation runs as root; user rice files must not.
                import subprocess
                import sys
                command = [
                    sys.executable, str(self.context.root / "cmd_cachy_cli.py"),
                    "--config", str(self.context.config.path),
                    "--user", self.context.user, "rice",
                    "setup", "--to", stage.name, "--confirm",
                ]
                if os.geteuid() == 0 and self.context.user != "root":
                    command = ["runuser", "-u", self.context.user, "--", *command]
                result = subprocess.run(command, check=False).returncode
                if result == 0:
                    self.context.runner.log(
                        "Final rice dependencies and user profile preflight passed. "
                        "Desktop remains unchanged until explicit rice switch."
                    )
                else:
                    self.context.runner.log(
                        "Rice setup incomplete (exit " + str(result) + "). "
                        "Do not select its Hyprland login until preflight passes."
                    )
            else:
                result = stage.run()
        except Exception as error:
            self.context.runner.log(f"FAIL STAGE {stage.name}: {error}")
            if self.debug:
                raise
            return 1
        return_code = 0 if result is None else int(result)
        if return_code:
            self.context.runner.log(f"DONE STAGE {stage.name} with issues (exit {return_code})")
        else:
            self.context.runner.log(f"DONE STAGE {stage.name}")
        return return_code

    def configure_commands(self):
        previous = self.integrations.previous_prefix() or "cmd"
        current = self.context.config.command_prefix
        if os.geteuid() != 0:
            source = self.context.root / "cmd_cachy_cli.py"
            raise SystemExit(f"Changing command aliases is system-wide. Run: sudo python3 {source} --prefix {current}")
        self.integrations.install()
        custom = self.context.config.custom_command()
        if previous == current:
            print(f"Command prefix remains: {current}")
        else:
            print(f"Command prefix changed: {previous} -> {current}")
        print("Canonical commands: cmd-cachy, cmd-cachy-cli")
        prefix_tui = self.context.command("cachy")
        prefix_cli = self.context.command("cachy-cli")
        print(f"Prefix commands: {prefix_tui}, {prefix_cli}")
        if custom:
            print(f"Custom command phrase: {custom}, {self.context.config.custom_command(cli=True)}")
        return 0

    def install(self, selected=None):
        self.require_root()
        arch_ok, description = self.repositories.arch_like()
        if not arch_ok:
            raise SystemExit(description)
        self.context.runner.log(description)
        self.effective_stage_map = self.stage_map(selected)
        if selected:
            selected_text = ", ".join(selected)
            self.context.runner.log(f"CLI stage filter: {selected_text}")
        result = 0
        previous_stage_failed = False
        for stage in self.stages():
            enabled = self.effective_stage_map[stage.name]
            if is_rice_stage(stage) and previous_stage_failed and enabled:
                self.context.runner.log(
                    f"SKIP STAGE {stage.name}: preceding installation or validation "
                    "stage failed; refusing to modify desktop configuration"
                )
                result = 1
                continue
            status = self.run_stage(stage, enabled)
            if status:
                result = 1
                if not is_rice_stage(stage):
                    previous_stage_failed = True
        self.context.runner.log("Installation stages complete")
        return result

    def validate(self):
        return self.verification.validate(self.stage_map())

    def verify(self, full=False):
        return self.verification.verify(self.stage_map(), full=full)

    def update_garuda(self):
        self.require_root()
        return self.repositories.update_garuda()
