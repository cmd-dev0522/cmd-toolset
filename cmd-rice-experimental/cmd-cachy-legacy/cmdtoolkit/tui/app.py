from __future__ import annotations

import json
import os
import pwd
import re
from collections import OrderedDict
from types import SimpleNamespace
from collections import defaultdict
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.widgets import (
    Button, Checkbox, Footer, Header, Input, Select, Static,
    ContentSwitcher, OptionList, TextArea,
)

from cmdtoolkit.core import ToolkitConfig
from cmdtoolkit.core.application import ToolkitApplication
from cmdtoolkit.core.rice_policy import RiceSelectionConflict, is_rice_stage, rice_preview_lines, validate_rice_selection
from cmdtoolkit.plugins import StageRegistry
from cmdtoolkit.plugins.catalog import load_package_catalog
from cmdtoolkit.integrations.user_commands import UserCommandRegistrar
from cmdtoolkit.tui.color_picker import ColorPickTrigger, TerminalColorPicker, readable_inverse
from cmdtoolkit.tui.branding import toolkit_banner
from cmdtoolkit.tui.themes import (
    PRESETS, COLOR_ROLES, DEFAULT_PRESET, TuiThemeStore,
    contrast, textual_theme, validate_palette,
)


class NavigationCheckbox(Checkbox):
    """Compact terminal checkbox with global navigation shortcuts."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("compact", True)
        super().__init__(*args, **kwargs)

    def on_key(self, event) -> None:
        if event.key in ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9"):
            self.app.switch_section(9 if event.key == "0" else int(event.key) - 1)
            event.stop()
            event.prevent_default()
        elif event.key == "ctrl+right":
            self.app.action_next_section()
            event.stop()
            event.prevent_default()
        elif event.key == "ctrl+left":
            self.app.action_previous_section()
            event.stop()
            event.prevent_default()


class CommandAction(Static, can_focus=True):
    """Single-line terminal command that supports click, Enter, and Space."""

    def invoke(self) -> None:
        if self.id == "save":
            self.app.action_save()
        elif self.id == "theme-save":
            self.app.action_save_theme()
        elif self.id == "theme-revert":
            self.app.action_revert_theme()
        elif self.id == "install":
            self.app.action_install_now()
        elif self.id == "quit":
            self.app.action_quit_app()

    def on_click(self, event) -> None:
        event.stop()
        self.invoke()

    def on_key(self, event) -> None:
        if event.key in ("enter", "space"):
            event.stop()
            event.prevent_default()
            self.invoke()


class CmdCachyApp(App):
    """TUI_COLOR_PICKER_V2: mouse/keyboard palette and invertible hex fields."""

    TITLE = "cmd-cachy"
    SUB_TITLE = "split-pane command console"
    TAB_IDS = (
        "tab-profile",
        "tab-repositories",
        "tab-hyprland",
        "tab-cli",
        "tab-development",
        "tab-system",
        "tab-apps",
        "tab-media",
        "tab-security",
        "tab-containers",
        "tab-server",
        "tab-tools",
        "tab-stages",
        "tab-themes",
        "tab-settings",
    )
    MENU_NAMES = ("profile", "repositories", "hyprland", "cli", "development", "system", "apps", "media", "security", "containers", "server", "tools", "stages", "themes", "settings")
    BASE_MENU_LABELS = (
        "profile", "repositories", "hyprland shells", "CLI / TUI", "development",
        "system tools", "desktop apps", "media / office", "security",
        "containers / VMs", "server", "services", "all stages", "tui themes", "settings",
    )
    PACKAGE_GROUP_NAMES = ("cli", "development", "system", "apps", "media", "security")
    STAGE_GROUPS = (
        ("Repositories", ("repositories", "flathub")),
        ("Packages", ("native_packages", "extended_apps", "security_packages", "nerd_fonts")),
        ("Desktops", ("cosmic", "hyprland", "sway", "labwc", "lxqt", "i3")),
        ("Containers", ("containers", "incus", "distrobox", "dockhand", "vmware")),
        ("Services", ("surrealdb", "herdr", "omniget", "integrations", "services", "post_validate", "post_verify")),
    )
    BINDINGS = [
        Binding("1", "section_1", "profile", priority=True, show=False),
        Binding("2", "section_2", "repositories", priority=True, show=False),
        Binding("3", "section_3", "hyprland shells", priority=True, show=False),
        Binding("4", "section_4", "CLI / TUI", priority=True, show=False),
        Binding("5", "section_5", "development", priority=True, show=False),
        Binding("6", "section_6", "system tools", priority=True, show=False),
        Binding("7", "section_7", "desktop apps", priority=True, show=False),
        Binding("8", "section_8", "media / office", priority=True, show=False),
        Binding("9", "section_9", "security", priority=True, show=False),
        Binding("0", "section_0", "containers / VMs", priority=True, show=False),
        ("ctrl+right", "next_section", "Next"),
        ("ctrl+left", "previous_section", "Previous"),
        Binding("j", "menu_next", "Down", priority=True, show=False),
        Binding("k", "menu_previous", "Up", priority=True, show=False),
        Binding("colon", "command_mode", "Command", priority=True, show=False),
        Binding("slash", "search_packages", "Search", priority=True, show=False),
        ("ctrl+h", "focus_menu", "Menu"),
        ("ctrl+l", "focus_content", "Options"),
        ("ctrl+s", "save", "Save"),
        ("f5", "install_now", "Install"),
        ("f6", "reload_catalog", "Reload"),
        ("ctrl+q", "quit_app", "Quit"),
    ]
    CSS = """
    Screen { layout: vertical; background: $cmd-bg; color: $cmd-text; }
    #topline { height: 1; padding: 0 1; background: $cmd-surface; color: $cmd-accent; text-style: bold; }
    #workspace { height: 1fr; }
    #sidebar { width: 28; min-width: 19; background: $cmd-sidebar; border-right: ascii $cmd-border; padding: 0 1; }
    #nav-title { height: 1; color: $cmd-text; text-style: bold; }
    #nav { height: 1fr; width: 100%; background: transparent; color: $cmd-muted; border: none; }
    #nav .option-list--option-highlighted { background: $cmd-selection; color: $cmd-selection-text; text-style: bold; }
    #nav-help { height: 2; color: $cmd-muted; }
    #main { width: 1fr; background: $cmd-bg; }
    #section-heading { height: 1; padding: 0 1; background: $cmd-surface; color: $cmd-accent; text-style: bold; }
    #tabs { height: 1fr; }
    .section-pane { height: 1fr; }
    .pane-scroll { height: 1fr; padding: 0 1; scrollbar-size-vertical: 1; }
    .group { height: auto; background: transparent; border-bottom: ascii $cmd-border; margin-bottom: 0; padding: 0 1; }
    .heading { height: 1; color: $cmd-accent; text-style: bold; margin-bottom: 0; }
    .hint { height: auto; color: $cmd-muted; margin-bottom: 0; }
    .checks { layout: grid; grid-size: 2; grid-gutter: 0 1; height: auto; }
    .pkg-checks { layout: grid; grid-size: 1; height: auto; }
    .catalog-help { height: auto; color: $cmd-muted; margin-bottom: 0; }
    .catalog-search { width: 100%; height: 1; margin-bottom: 0; border: none; }
    #custom-rice-editor { height: auto; }
    #custom-rice-commands { height: 8; border: ascii $cmd-border; background: $cmd-input-bg; color: $cmd-text; margin-top: 1; margin-bottom: 1; }
    #custom-rice-commands:focus { border: ascii $cmd-accent; }
    Checkbox { width: 100%; height: 1; color: $cmd-text; }
    Checkbox:focus { background: $cmd-selection; }
    Select { width: 100%; height: 1; min-height: 1; background: $cmd-input-bg; color: $cmd-text; }
    Input { width: 100%; height: 1; min-height: 1; border: none; background: $cmd-input-bg; color: $cmd-text; }
    #summary { height: auto; color: $cmd-muted; }
    #bottom { height: 1; background: $cmd-status-bg; padding: 0 1; }
    #status { width: 1fr; height: 1; content-align: left middle; color: $cmd-accent; }
    #actions { width: auto; height: 1; }
    #actions .command-action { width: auto; min-width: 8; height: 1; padding: 0 1; margin-left: 1; content-align: center middle; background: $cmd-surface; color: $cmd-text; text-style: bold; }
    #actions .command-action:focus { background: $cmd-selection; color: $cmd-selection-text; }
    #command-row { height: 1; background: $cmd-status-bg; padding: 0 1; }
    #colon-label { width: 2; height: 1; content-align: center middle; text-style: bold; color: $cmd-accent; }
    #command-input { width: 1fr; height: 1; border: none; background: $cmd-status-bg; color: $cmd-text; }
    #hotkeys { height: 1; padding: 0 1; background: $cmd-status-bg; color: $cmd-muted; }
    .theme-colors { layout: grid; grid-size: 2; grid-gutter: 0 1; height: auto; }
    .theme-color-row { height: 1; width: 100%; }
    .theme-color-label { height: 1; width: 13; color: $cmd-muted; }
    .theme-color-input { height: 1; width: 1fr; min-width: 8; }
    .theme-pick-trigger {
        width: 6; height: 1; content-align: center middle;
        text-style: bold; margin-left: 1;
    }
    .theme-pick-trigger:focus { text-style: bold underline; }

    #theme-preview { height: auto; color: $cmd-text; padding: 0 1; }
    #theme-error { height: auto; color: $warning; }
    #theme-command-row { height: 1; width: 100%; }
    #theme-command-row .command-action { width: auto; min-width: 14; height: 1; margin-right: 2; padding: 0 1; background: $cmd-surface; color: $cmd-text; text-style: bold; }
    #theme-command-row .command-action:focus { background: $cmd-selection; color: $cmd-selection-text; }

    """

    def __init__(self, root: Path):
        super().__init__()
        self.root = Path(root)
        self.theme_store = TuiThemeStore(self.target_home())
        self.theme_choice, self.theme_palette, self.theme_warning = self.theme_store.load()
        self.theme_saved_choice = self.theme_choice
        self.theme_saved_palette = dict(self.theme_palette)
        self._updating_theme_widgets = False
        for preset, (_label, colors) in PRESETS.items():
            self.register_theme(textual_theme(preset, colors))
        self.register_theme(textual_theme("custom", self.theme_palette))
        self.theme = "cmd-" + self.theme_choice
        self.selection_path = self.target_home() / ".config/cmd-cachyos-stack/selection.yaml"
        chosen_path = self.selection_path if self.selection_path.exists() else None
        self.base = ToolkitConfig.load(self.root, path=chosen_path, user_home=self.target_home())
        self._building = True
        manifest_path = self.root / "config/packages.json"
        self.package_catalog = load_package_catalog(manifest_path, self.root, self.base)
        self.package_groups = self.build_package_groups()
        self.package_labels = {}
        self.discovered_stages = self.discover_stages()
        self.rice_stage_names = tuple(self.RICE_STAGES) + tuple(
            stage.name for stage in self.discovered_stages
            if stage.name not in self.RICE_STAGES and self.is_rice_stage(stage)
        )
        self.extension_sections = self.build_extension_sections()
        self.TAB_IDS = tuple(self.TAB_IDS[:-2]) + tuple(
            f"tab-ext-{slug}" for slug in self.extension_sections
        ) + ("tab-themes", "tab-settings")
        self.MENU_NAMES = tuple(self.MENU_NAMES[:-2]) + tuple(
            f"ext-{slug}" for slug in self.extension_sections
        ) + ("themes", "settings")
        self.menu_labels = tuple(self.BASE_MENU_LABELS[:-3]) + (
            f"all {len(self.discovered_stages)} stages",
        ) + tuple(f"{label} [{len(entries)}]" for slug, (label, entries) in self.extension_sections.items()) + ("tui themes", "settings")

    def discover_stages(self):
        """Same executable stage registry used by cmd-cachy-cli."""
        try:
            application = ToolkitApplication(
                self.root,
                config_path=self.base.path,
                user=os.environ.get("SUDO_USER") or pwd.getpwuid(os.getuid()).pw_name,
            )
            stages = application.stages()
            self.hyprland_inventory = application.hyprland.existing_status()
        except ValueError as error:
            if not isinstance(error, RiceSelectionConflict) and "Configured stage names are not registered" not in str(error):
                raise
            probe = SimpleNamespace(context=SimpleNamespace(root=self.root, config=self.base))
            stages = StageRegistry(probe).discover().stages()
            self.hyprland_inventory = None
        registered = {stage.name for stage in stages}
        self.base.stages = {
            name: enabled for name, enabled in self.base.stages.items()
            if name in registered
        }
        for stage in stages:
            self.base.stages.setdefault(stage.name, False)
        return stages

    @staticmethod
    def is_rice_stage(stage):
        return is_rice_stage(stage)

    def rice_checkbox_id(self, name: str) -> str:
        return f"stage-{name}" if name in self.RICE_STAGES else f"rice-{name}"

    def build_extension_sections(self):
        builtins = {name for _, names in self.STAGE_GROUPS for name in names}
        builtins.update(self.rice_stage_names)
        extensions = OrderedDict()
        for stage in self.discovered_stages:
            if stage.name in builtins:
                continue
            category = str(getattr(stage, "tui_category", "Extensions") or "Extensions").strip()
            slug = re.sub(r"[^a-z0-9]+", "-", category.lower()).strip("-") or "extensions"
            if slug not in extensions:
                extensions[slug] = (category, [])
            extensions[slug][1].append(stage)
        return extensions

    def sidebar_label(self, index, name):
        hotkey = str(index + 1) if index < 9 else "0" if index == 9 else "·"
        return f"  [{hotkey}]  {name}" if index < 10 else f"   {hotkey}   {name}"

    def build_package_groups(self):
        groups = {name: defaultdict(list) for name in self.PACKAGE_GROUP_NAMES}
        media_categories = {"office", "media", "media_cli", "graphics"}
        system_categories = {"base", "system", "mirror", "shell", "uncategorized"}
        development_categories = {"tooling", "editor", "git", "processing", "request", "devapp"}
        for section in ("native", "extended", "security"):
            for entry in self.package_catalog[section]:
                category = entry.get("category", "uncategorized")
                explicit_group = entry.get("tui_section")
                if explicit_group in self.PACKAGE_GROUP_NAMES:
                    group = explicit_group
                elif section == "security":
                    group = "security"
                elif category in media_categories:
                    group = "media"
                elif category in system_categories:
                    group = "system"
                elif category in development_categories:
                    group = "development"
                elif section == "extended" or category in {"app", "browser", "appimage", "universal", "virtualization"}:
                    group = "apps"
                else:
                    group = "cli"
                groups[group][category].append((section, entry))
        return groups

    def package_widget_id(self, section, entry):
        return "pkg-" + self.base.package_key(section, entry).replace(".", "__")

    def target_home(self) -> Path:
        sudo_user = os.environ.get("SUDO_USER")
        if sudo_user and sudo_user != "root":
            return Path(pwd.getpwnam(sudo_user).pw_dir)
        return Path.home()

    def compose(self) -> ComposeResult:
        yield Static(
            " " + toolkit_banner(self.base.command_prefix, self.base.command_phrase),
            id="topline",
        )
        with Horizontal(id="workspace"):
            with Vertical(id="sidebar"):
                yield Static("  COMMANDS", id="nav-title")
                yield OptionList(
                    *(self.sidebar_label(index, name) for index, name in enumerate(self.menu_labels)),
                    id="nav", compact=True, markup=False,
                )
                yield Static("j/k move  :help\nEnter select", id="nav-help")
            with Vertical(id="main"):
                yield Static(" /profile  configure installation profile", id="section-heading")
                with ContentSwitcher(initial="tab-profile", id="tabs"):
                    with Vertical(id="tab-profile", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            with Vertical(classes="group"):
                                yield Static("Installation profile", classes="heading")
                                yield Static("Choose a desktop, server, or custom installation.", classes="hint")
                                yield Select(
                                    [("Desktop", "desktop"), ("Server", "server"), ("Custom", "custom")],
                                    value=self.base.profile, allow_blank=False, id="profile", compact=True,
                                )
                            with Vertical(classes="group"):
                                yield Static("Desktop sessions", classes="heading")
                                yield Static("Choose which desktop components should be installed.", classes="hint")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("COSMIC", value="cosmic" in self.base.desktop_components, id="desktop-cosmic")
                                    yield NavigationCheckbox("Hyprland", value="hyprland" in self.base.desktop_components, id="desktop-hyprland")
                            with Vertical(classes="group"):
                                yield Static("Server display mode", classes="heading")
                                yield Select(
                                    [("Headless", "headless"), ("Wayland", "wayland"), ("X11", "x11")],
                                    value=self.base.display_mode, allow_blank=False, id="display-mode", compact=True,
                                )
                    with Vertical(id="tab-hyprland", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            with Vertical(classes="group"):
                                yield Static("Existing Hyprland installation", classes="heading")
                                inventory = getattr(self, "hyprland_inventory", None)
                                if inventory is None:
                                    yield Static("Status unavailable; use yaya-cachy-cli hyprland-status.", classes="hint")
                                elif inventory["installed"]:
                                    missing = ", ".join(inventory["missing"]) or "none"
                                    yield Static(f"Detected: Hyprland installed. Reuse existing base; missing support: {missing}", classes="hint")
                                    if inventory["config_paths"]:
                                        yield Static(
                                            "Existing configuration detected. Future rice installs back it up first; COSMIC remains installed.",
                                            classes="hint",
                                        )
                                    if inventory["conflicts"]:
                                        yield Static(
                                            "Conflicting Noctalia packages need manual review: " + ", ".join(inventory["conflicts"]),
                                            classes="hint",
                                        )
                                else:
                                    yield Static("Hyprland not installed. Toolkit will install the base when selected.", classes="hint")
                            with Vertical(classes="group"):
                                yield Static("Optional Hyprland shells / rices", classes="heading")
                                yield Static(
                                    "Select a rice to activate. Several saved rice profiles can coexist for each Linux user; only one is active.",
                                    classes="hint",
                                )
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("Caelestia", value=self.base.stages.get("hyprland_caelestia", False), id="stage-hyprland_caelestia")
                                    yield NavigationCheckbox("Illogical Impulse (end-4)", value=self.base.stages.get("hyprland_illogical_impulse", False), id="stage-hyprland_illogical_impulse")
                                    yield NavigationCheckbox("Ryoku", value=self.base.stages.get("hyprland_ryoku", False), id="stage-hyprland_ryoku")
                                    yield NavigationCheckbox("Ambxst", value=self.base.stages.get("hyprland_ambxst", False), id="stage-hyprland_ambxst")
                                    yield NavigationCheckbox("Custom Rice", value=self.base.stages.get("hyprland_custom_rice", False), id="stage-hyprland_custom_rice")
                                    for stage in self.discovered_stages:
                                        if stage.name in self.rice_stage_names and stage.name not in self.RICE_STAGES:
                                            yield NavigationCheckbox(
                                                stage.label or stage.name.replace("_", " "),
                                                value=self.base.stages.get(stage.name, False),
                                                id=self.rice_checkbox_id(stage.name),
                                            )
                            with Vertical(classes="group"):
                                yield Static("POST-INSTALL RICE PREVIEW / FINAL PHASE", classes="heading")
                                yield Static("", id="rice-preview", markup=False, classes="hint")
                            with Vertical(classes="group"):
                                yield Static("Guarded Rice Manager", classes="heading")
                                yield Static(
                                    "Per-user switching saves the old config, then activates the chosen one. "
                                    "No system package removal or greeter change. Confirm changes with two clicks.",
                                    classes="hint",
                                )
                                with Horizontal(classes="action-row"):
                                    yield Button("status", id="rice-status")
                                    yield Button("switch selected", id="rice-switch")
                                    yield Button("archive inactive", id="rice-uninstall")
                                with Horizontal(classes="action-row"):
                                    yield Button("saved profiles", id="rice-profiles")
                                    yield Button("import current", id="rice-import")
                                    yield Button("setup selected", id="rice-setup")
                                    yield Button("stage config only", id="rice-install")
                                with Horizontal(classes="action-row"):
                                    yield Button("dependency check", id="rice-dependencies")
                                    yield Button("install missing deps", id="rice-deps-install")
                                    yield Button("build Caelestia", id="rice-build")
                                with Horizontal(classes="action-row"):
                                    yield Button("verify login", id="rice-verify")
                                    yield Button("rollback", id="rice-rollback")
                            with Vertical(classes="group", id="custom-rice-editor"):
                                yield Static("Custom Rice installation commands", classes="heading")
                                yield Static(
                                    "Commands run in Bash as your user only when Custom Rice is enabled and Install is started. "
                                    "Use Tab to leave the editor. Shell commands may change your files and desktop.",
                                    classes="hint",
                                )
                                yield TextArea(
                                    self.base.custom_rice_commands,
                                    id="custom-rice-commands",
                                    show_line_numbers=True,
                                    soft_wrap=True,
                                    tab_behavior="focus",
                                    compact=True,
                                )
                            with Vertical(classes="group"):
                                yield Static("Important", classes="heading")
                                yield Static(
                                    "Save only writes the selected options. Install can change system packages, Hyprland and login settings.",
                                    classes="hint",
                                )
                    with Vertical(id="tab-repositories", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            with Vertical(classes="group"):
                                yield Static("Package repositories", classes="heading")
                                yield Static("Repository and mirror changes require root privileges.", classes="hint")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("Enable repository setup", value=self.base.stages.get("repositories", True), id="stage-repositories")
                                    yield NavigationCheckbox("Athena + BlackArch", value=self.base.feature_enabled("athena"), id="feature-athena")
                                    yield NavigationCheckbox("Garuda curated apps", value=self.base.feature_enabled("garuda"), id="feature-garuda")
                                    yield NavigationCheckbox("Chaotic-AUR", value=self.base.feature_enabled("chaotic_aur"), id="feature-chaotic_aur")
                                    yield NavigationCheckbox("paru", value=self.base.feature_enabled("paru"), id="feature-paru")
                                    yield NavigationCheckbox("yay", value=self.base.feature_enabled("yay"), id="feature-yay")
                                    yield NavigationCheckbox("Flatpak / Flathub", value=self.base.feature_enabled("flatpak"), id="feature-flatpak")
                                    yield NavigationCheckbox("Configure Flathub", value=self.base.stages.get("flathub", True), id="stage-flathub")
                            with Vertical(classes="group"):
                                yield Static("Package provisioning", classes="heading")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("Native packages", value=self.base.stages.get("native_packages", True), id="stage-native_packages")
                                    yield NavigationCheckbox("Extended apps", value=self.base.stages.get("extended_apps", True), id="stage-extended_apps")
                                    yield NavigationCheckbox("Security packages", value=self.base.stages.get("security_packages", True), id="stage-security_packages")
                                    yield NavigationCheckbox("Nerd Fonts", value=self.base.stages.get("nerd_fonts", True), id="stage-nerd_fonts")
                    with Vertical(id="tab-tools", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            with Vertical(classes="group"):
                                yield Static("Developer environments", classes="heading")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("Nix", value=self.base.feature_enabled("nix"), id="feature-nix")
                                    yield NavigationCheckbox("Pixi", value=self.base.feature_enabled("pixi"), id="feature-pixi")
                                    yield NavigationCheckbox("mise", value=self.base.feature_enabled("mise"), id="feature-mise")
                            with Vertical(classes="group"):
                                yield Static("Optional applications & services", classes="heading")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("SurrealDB", value=self.base.stages.get("surrealdb", True), id="stage-surrealdb")
                                    yield NavigationCheckbox("Herdr", value=self.base.stages.get("herdr", True), id="stage-herdr")
                                    yield NavigationCheckbox("OmniGet", value=self.base.stages.get("omniget", True), id="stage-omniget")
                            with Vertical(classes="group"):
                                yield Static("Installation lifecycle", classes="heading")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("Shell hooks / integrations", value=self.base.stages.get("integrations", True), id="stage-integrations")
                                    yield NavigationCheckbox("Services & cache refresh", value=self.base.stages.get("services", True), id="stage-services")
                                    yield NavigationCheckbox("Post-install validate", value=self.base.stages.get("post_validate", True), id="stage-post_validate")
                                    yield NavigationCheckbox("Post-install verify", value=self.base.stages.get("post_verify", True), id="stage-post_verify")
                            with Vertical(classes="group"):
                                yield Static("Other special installer stages", classes="heading")
                                yield Static(", ".join(self.package_catalog["special"]) + "  |  Managed by the stage switches.", classes="hint")
                    with Vertical(id="tab-containers", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            with Vertical(classes="group"):
                                yield Static("Container engine", classes="heading")
                                yield Select(
                                    [
                                        ("Docker + Podman (separate)", "docker+podman"),
                                        ("Docker command = Podman", "docker=podman"),
                                    ],
                                    value=self.base.container_mode, allow_blank=False, id="container-mode", compact=True,
                                )
                            with Vertical(classes="group"):
                                yield Static("Container & virtualization software", classes="heading")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("Docker / Podman", value=self.base.stages.get("containers", True), id="stage-containers")
                                    yield NavigationCheckbox("Distrobox", value=self.base.stages.get("distrobox", True), id="stage-distrobox")
                                    yield NavigationCheckbox("Incus", value=self.base.stages.get("incus", True), id="stage-incus")
                                    yield NavigationCheckbox("Dockhand", value=self.base.stages.get("dockhand", True), id="stage-dockhand")
                                    yield NavigationCheckbox("VMware", value=self.base.stages.get("vmware", False), id="stage-vmware")
                            with Vertical(classes="group"):
                                yield Static("Packages installed by virtualization stages", classes="heading")
                                yield Static("These packages follow the group switches above.", classes="hint")
                                for group, entries in self.package_catalog["virtualization"].items():
                                    group_title = group.upper().replace("_", " ")
                                    names = ", ".join(entry["name"] for entry in entries)
                                    yield Static(f"{group_title}: {names}", classes="hint")
                    with Vertical(id="tab-server", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            with Vertical(classes="group"):
                                yield Static("Server tool categories", classes="heading")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("Development tools", value=self.base.server_categories.get("development", True), id="server-category-development")
                                    yield NavigationCheckbox("Media CLI", value=self.base.server_categories.get("media", True), id="server-category-media")
                                    yield NavigationCheckbox("Office CLI", value=self.base.server_categories.get("office_cli", True), id="server-category-office_cli")
                                    yield NavigationCheckbox("Security", value=self.base.server_categories.get("security", True), id="server-category-security")
                                    yield NavigationCheckbox("Container tooling", value=self.base.server_categories.get("containers", True), id="server-category-containers")
                            with Vertical(classes="group"):
                                yield Static("Server desktop sessions", classes="heading")
                                with Grid(classes="checks"):
                                    yield NavigationCheckbox("Sway", value="sway" in self.base.server_wayland_components, id="server-sway")
                                    yield NavigationCheckbox("labwc", value="labwc" in self.base.server_wayland_components, id="server-labwc")
                                    yield NavigationCheckbox("LXQt", value="lxqt" in self.base.server_x11_components, id="server-lxqt")
                                    yield NavigationCheckbox("i3", value="i3" in self.base.server_x11_components, id="server-i3")
                    with Vertical(id="tab-themes", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            with Vertical(classes="group"):
                                yield Static("DARK THEME / high-contrast terminal palettes", classes="heading")
                                yield Static("Edit hex or click [pick] for a terminal color palette; valid themes preview live.", classes="hint")
                                yield Select(
                                    [(title, key) for key, (title, _palette) in PRESETS.items()]
                                    + [("Custom colors", "custom")],
                                    value=self.theme_choice, allow_blank=False,
                                    id="theme-preset", compact=True,
                                )
                            with Vertical(classes="group"):
                                yield Static("CUSTOM COLOR ROLES / click or type hex colors", classes="heading")
                                with Grid(classes="theme-colors"):
                                    for key, label in COLOR_ROLES:
                                        with Horizontal(classes="theme-color-row"):
                                            short = {
                                                "bg": "Background", "sidebar": "Sidebar",
                                                "surface": "Surface", "text": "Text",
                                                "muted": "Muted", "accent": "Accent",
                                                "border": "Borders", "selection": "Selection",
                                                "selection_text": "Selected txt",
                                                "input_bg": "Input",
                                                "status_bg": "Status",
                                            }[key]
                                            label_widget = Static(short, classes="theme-color-label")
                                            label_widget.tooltip = label
                                            yield label_widget
                                            yield Input(
                                                value=self.theme_palette[key],
                                                placeholder="#RRGGBB",
                                                id=f"theme-color-{key}",
                                                classes="theme-color-input", compact=True,
                                            )
                                            yield ColorPickTrigger(key)
                            with Vertical(classes="group"):
                                yield Static("LIVE PREVIEW / applies to the entire TUI", classes="heading")
                                yield Static("", id="theme-preview", markup=False)
                                yield Static("", id="theme-error", markup=False)
                                with Horizontal(id="theme-command-row"):
                                    yield CommandAction("[save theme]", id="theme-save", classes="command-action", markup=False)
                                    yield CommandAction("[revert]", id="theme-revert", classes="command-action", markup=False)
                            with Vertical(classes="group"):
                                yield Static("Only dark themes are accepted. Contrast: text >= 7:1; accents >= 4.5:1.", classes="hint")
                                yield Static("Theme file: ~/.config/cmd-cachyos-stack/tui-theme.json", classes="hint")
                                yield Static("Only cmd-cachy TUI uses these colors; cmd-cachy-cli is unchanged.", classes="hint")
                    with Vertical(id="tab-settings", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            with Vertical(classes="group"):
                                yield Static("Command aliases", classes="heading")
                                yield Static("Save registers commands in ~/.local/bin for Bash, Zsh and Fish. Original cmd-cachy commands remain.", classes="hint")
                                yield Static("Command prefix (yaya -> yaya-cachy, yaya-cachy-cli)", classes="heading")
                                yield Input(value=self.base.command_prefix, placeholder="cmd", id="prefix", compact=True)
                                yield Static("Optional direct command alias (NAME, NAME-cli)", classes="heading")
                                yield Input(value=self.base.command_phrase, placeholder="e.g. my-setup", id="command-phrase", compact=True)
                            with Vertical(classes="group"):
                                yield Static("Current selection", classes="heading")
                                yield Static("", id="summary")
                    with Vertical(id="tab-cli", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            yield Static("Native CLI / TUI package catalog. [X] included, [ ] excluded. Save with Ctrl+S.", classes="catalog-help")
                            yield Input(placeholder="/ search CLI tools  (Yazi, lazygit, jq, btop...)", id="package-search-cli", classes="catalog-search", compact=True)
                            for category, entries in sorted(self.package_groups["cli"].items()):
                                with Vertical(classes="group", id=f"cat-cli-{category}"):
                                    title = category.upper().replace("_", " ")
                                    yield Static(f"  {title}  /  {len(entries)} tools", classes="heading")
                                    with Grid(classes="pkg-checks"):
                                        for section, entry in entries:
                                            wid = self.package_widget_id(section, entry)
                                            target = entry.get("candidates", [entry.get("image", "")])[0]
                                            name = entry["name"]
                                            label = f"{name}    ({target})"
                                            self.package_labels[wid] = label.lower() + " " + category
                                            yield NavigationCheckbox(label, value=self.base.package_enabled(section, entry), id=wid)
                    with Vertical(id="tab-apps", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            yield Static("Native and extended desktop apps. [X] included, [ ] excluded. Save with Ctrl+S.", classes="catalog-help")
                            yield Input(placeholder="/ search applications  (Brave, VS Code, LibreOffice...)", id="package-search-apps", classes="catalog-search", compact=True)
                            for category, entries in sorted(self.package_groups["apps"].items()):
                                with Vertical(classes="group", id=f"cat-apps-{category}"):
                                    title = category.upper().replace("_", " ")
                                    yield Static(f"  {title}  /  {len(entries)} apps", classes="heading")
                                    with Grid(classes="pkg-checks"):
                                        for section, entry in entries:
                                            wid = self.package_widget_id(section, entry)
                                            target = entry.get("candidates", [entry.get("image", "")])[0]
                                            name = entry["name"]
                                            label = f"{name}    ({target})"
                                            self.package_labels[wid] = label.lower() + " " + category
                                            yield NavigationCheckbox(label, value=self.base.package_enabled(section, entry), id=wid)
                    with Vertical(id="tab-security", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            yield Static("Security packages. Athena / BlackArch and security stage controls also apply.", classes="catalog-help")
                            yield Input(placeholder="/ search security packages", id="package-search-security", classes="catalog-search", compact=True)
                            for category, entries in sorted(self.package_groups["security"].items()):
                                with Vertical(classes="group", id=f"cat-security-{category}"):
                                    title = category.upper().replace("_", " ")
                                    yield Static(f"  {title}  /  {len(entries)} tools", classes="heading")
                                    with Grid(classes="pkg-checks"):
                                        for section, entry in entries:
                                            wid = self.package_widget_id(section, entry)
                                            target = entry.get("candidates", [entry.get("image", "")])[0]
                                            name = entry["name"]
                                            label = f"{name}    ({target})"
                                            self.package_labels[wid] = label.lower() + " " + category
                                            yield NavigationCheckbox(label, value=self.base.package_enabled(section, entry), id=wid)
                    with Vertical(id="tab-development", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            yield Static("Developer tooling, editors, git, parsers and network request utilities.", classes="catalog-help")
                            yield Input(placeholder="/ search development tools", id="package-search-development", classes="catalog-search", compact=True)
                            for category, entries in sorted(self.package_groups["development"].items()):
                                with Vertical(classes="group", id=f"cat-development-{category}"):
                                    title = category.upper().replace("_", " ")
                                    yield Static(f"  {title}  /  {len(entries)} packages", classes="heading")
                                    with Grid(classes="pkg-checks"):
                                        for section, entry in entries:
                                            wid = self.package_widget_id(section, entry)
                                            target = entry.get("candidates", [entry.get("image", "")])[0]
                                            name = entry["name"]
                                            label = f"{name}    ({target})"
                                            self.package_labels[wid] = label.lower() + " " + category
                                            yield NavigationCheckbox(label, value=self.base.package_enabled(section, entry), id=wid)
                    with Vertical(id="tab-system", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            yield Static("System utilities, package managers, shell and repository helpers.", classes="catalog-help")
                            yield Input(placeholder="/ search system packages", id="package-search-system", classes="catalog-search", compact=True)
                            for category, entries in sorted(self.package_groups["system"].items()):
                                with Vertical(classes="group", id=f"cat-system-{category}"):
                                    title = category.upper().replace("_", " ")
                                    yield Static(f"  {title}  /  {len(entries)} packages", classes="heading")
                                    with Grid(classes="pkg-checks"):
                                        for section, entry in entries:
                                            wid = self.package_widget_id(section, entry)
                                            target = entry.get("candidates", [entry.get("image", "")])[0]
                                            name = entry["name"]
                                            label = f"{name}    ({target})"
                                            self.package_labels[wid] = label.lower() + " " + category
                                            yield NavigationCheckbox(label, value=self.base.package_enabled(section, entry), id=wid)
                    with Vertical(id="tab-media", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            yield Static("Media, office, recording, video, audio, graphics, and document tools.", classes="catalog-help")
                            yield Input(placeholder="/ search media and office", id="package-search-media", classes="catalog-search", compact=True)
                            for category, entries in sorted(self.package_groups["media"].items()):
                                with Vertical(classes="group", id=f"cat-media-{category}"):
                                    title = category.upper().replace("_", " ")
                                    yield Static(f"  {title}  /  {len(entries)} packages", classes="heading")
                                    with Grid(classes="pkg-checks"):
                                        for section, entry in entries:
                                            wid = self.package_widget_id(section, entry)
                                            target = entry.get("candidates", [entry.get("image", "")])[0]
                                            name = entry["name"]
                                            label = f"{name}    ({target})"
                                            self.package_labels[wid] = label.lower() + " " + category
                                            yield NavigationCheckbox(label, value=self.base.package_enabled(section, entry), id=wid)
                    with Vertical(id="tab-stages", classes="section-pane"):
                        with VerticalScroll(classes="pane-scroll"):
                            yield Static("Stages execute in order: base, packages, validation, then ricing LAST. Changes sync with categories. Ctrl+S saves.", classes="catalog-help")
                            for title, names in self.stage_groups():
                                with Vertical(classes="group"):
                                    yield Static(f"  {title.upper()}  /  {len(names)} stages", classes="heading")
                                    with Grid(classes="pkg-checks"):
                                        for name in names:
                                            yield NavigationCheckbox(
                                                next((stage.label for stage in self.discovered_stages if stage.name == name), name.replace("_", " ")),
                                                value=self.base.stages.get(name, False),
                                                id=f"review-{name}",
                                            )
                    for slug, (category, stages) in self.extension_sections.items():
                        with Vertical(id=f"tab-ext-{slug}", classes="section-pane"):
                            with VerticalScroll(classes="pane-scroll"):
                                yield Static(
                                    f"Automatically discovered {category} stages. [X] enabled / [ ] disabled.",
                                    classes="catalog-help",
                                )
                                with Vertical(classes="group"):
                                    for stage in stages:
                                        label = stage.label or stage.name.replace("_", " ")
                                        yield NavigationCheckbox(
                                            f"{label} ({stage.name})",
                                            value=self.base.stages.get(stage.name, False),
                                            id=f"extension-{stage.name}",
                                        )
        with Horizontal(id="bottom"):
            yield Static("READY  |  :help commands  |  Ctrl+S save  |  F5 install", id="status")
            with Horizontal(id="actions"):
                yield CommandAction("[save]", id="save", classes="command-action", markup=False)
                yield CommandAction("[install]", id="install", classes="command-action", markup=False)
                yield CommandAction("[quit]", id="quit", classes="command-action", markup=False)
        with Horizontal(id="command-row"):
            yield Static(":", id="colon-label")
            yield Input(placeholder="type command, e.g. :help, :save, :2, :quit", id="command-input", compact=True)
        yield Static("1-9/0 jump  j/k menu  / search  Tab focus  Space toggle  : commands  ^S save  F5 install  ^Q quit", id="hotkeys")

    STAGE_CHECKBOXES = (
        "repositories", "native_packages", "containers", "incus", "distrobox",
        "dockhand", "vmware", "hyprland_illogical_impulse", "hyprland_ryoku",
        "hyprland_caelestia", "hyprland_ambxst", "hyprland_custom_rice",
        "extended_apps", "security_packages", "nerd_fonts", "flathub",
        "surrealdb", "herdr", "omniget", "integrations", "services",
        "post_validate", "post_verify",
    )
    RICE_STAGES = (
        "hyprland_caelestia", "hyprland_illogical_impulse",
        "hyprland_ryoku", "hyprland_ambxst", "hyprland_custom_rice",
    )
    FEATURES = (
        "athena", "chaotic_aur", "garuda", "paru", "yay", "flatpak",
        "nix", "pixi", "mise",
    )
    SERVER_CATEGORIES = ("development", "media", "office_cli", "security", "containers")

    def stage_groups(self):
        known = set()
        for title, names in self.STAGE_GROUPS:
            valid = tuple(name for name in names if name in self.base.stages)
            known.update(valid)
            if valid:
                yield title, valid
        other = tuple(
            stage.name for stage in self.discovered_stages
            if stage.name not in known and not self.is_rice_stage(stage)
        )
        if other:
            yield "Automatically discovered extensions", other
        rice = tuple(
            stage.name for stage in self.discovered_stages
            if self.is_rice_stage(stage)
        )
        if rice:
            yield "FINAL PHASE / Hyprland ricing", rice

    def stage_widget_selector(self, name: str) -> str:
        if name in {"cosmic", "hyprland"}:
            return f"#desktop-{name}"
        if name in {"sway", "labwc", "lxqt", "i3"}:
            return f"#server-{name}"
        if name in self.STAGE_CHECKBOXES:
            return f"#stage-{name}"
        if name in self.rice_stage_names:
            return f"#{self.rice_checkbox_id(name)}"
        if any(stage.name == name for stage in self.discovered_stages):
            return f"#extension-{name}"
        return f"#review-{name}"

    def widget_stage_name(self, widget_id: str):
        if widget_id.startswith("stage-"):
            return widget_id.removeprefix("stage-")
        if widget_id.startswith("rice-"):
            return widget_id.removeprefix("rice-")
        if widget_id.startswith("desktop-"):
            return widget_id.removeprefix("desktop-")
        if widget_id.startswith("server-") and widget_id.removeprefix("server-") in {"sway", "labwc", "lxqt", "i3"}:
            return widget_id.removeprefix("server-")
        return None

    def sync_stage_review(self) -> None:
        for stage in self.discovered_stages:
            name = stage.name
            source = self.query_one(self.stage_widget_selector(name), Checkbox)
            target = self.query_one(f"#review-{name}", Checkbox)
            if source.value != target.value:
                target.value = source.value

    def update_theme_color_field(self, role: str) -> None:
        input_box = self.query_one(f"#theme-color-{role}", Input)
        picker = self.query_one(f"#theme-pick-{role}", ColorPickTrigger)
        color = input_box.value.strip()
        from cmdtoolkit.tui.themes import HEX
        if not HEX.fullmatch(color):
            color = self.theme_palette[role]
        color = color.lower()
        foreground = readable_inverse(color)
        for widget in (input_box, picker):
            widget.styles.background = color
            widget.styles.color = foreground

    def update_theme_color_fields(self) -> None:
        for role, _label in COLOR_ROLES:
            self.update_theme_color_field(role)

    def open_theme_picker(self, role: str) -> None:
        if role not in dict(COLOR_ROLES):
            raise ValueError("Unknown theme role")
        from cmdtoolkit.tui.themes import HEX
        current = self.query_one(f"#theme-color-{role}", Input).value.strip()
        if not HEX.fullmatch(current):
            current = self.theme_palette[role]
        self.push_screen(
            TerminalColorPicker(role, current),
            callback=lambda value: self.on_theme_color_picked(role, value),
        )

    def on_theme_color_picked(self, role: str, color: str | None) -> None:
        if color is None:
            return
        field = self.query_one(f"#theme-color-{role}", Input)
        field.value = color
        self.update_theme_color_field(role)
        self.preview_custom_colors()
        self.set_focus(field)

    def read_theme_inputs(self):
        return {
            role: self.query_one(f"#theme-color-{role}", Input).value.strip()
            for role, _label in COLOR_ROLES
        }

    def update_theme_preview(self) -> None:
        palette = self.theme_palette
        primary_ratio = contrast(palette["text"], palette["bg"])
        selected_ratio = contrast(palette["selection_text"], palette["selection"])
        name = PRESETS.get(self.theme_choice, ("Custom colors",))[0]
        summary = (
            f"theme: {name}  |  mode: DARK ONLY\n"
            f"> cmd-cachy   [X] enabled package   [ ] disabled package\n"
            f"  /themes  :theme graphite  :theme save\n"
            f"text/bg: {primary_ratio:.1f}:1    selected: {selected_ratio:.1f}:1\n"
            f"Press Ctrl+S in this section to save the TUI theme only."
        )
        if self.is_mounted:
            self.query_one("#theme-preview", Static).update(summary)

    def apply_theme_palette(self, preset: str, palette: dict[str, str]) -> None:
        palette = validate_palette(palette)
        self.theme_choice = preset
        self.theme_palette = dict(palette)
        self.register_theme(textual_theme("custom", palette))
        theme_name = "cmd-" + preset
        if self.theme == theme_name:
            self.refresh_css(animate=False)
        else:
            self.theme = theme_name
        self.update_theme_preview()
        self.update_theme_color_fields()
        self.query_one("#theme-error", Static).update("Valid high-contrast dark theme. Ctrl+S to save.")
        self.query_one("#status", Static).update("THEME PREVIEW / unsaved  |  Ctrl+S save  |  :theme revert")

    def choose_theme(self, preset: str) -> None:
        if preset == "custom":
            palette = self.theme_palette
        elif preset in PRESETS:
            palette = PRESETS[preset][1]
        else:
            return
        self._updating_theme_widgets = True
        try:
            for role, _label in COLOR_ROLES:
                self.query_one(f"#theme-color-{role}", Input).value = palette[role]
        finally:
            self._updating_theme_widgets = False
        self.apply_theme_palette(preset, palette)

    def preview_custom_colors(self) -> None:
        try:
            colors = validate_palette(self.read_theme_inputs())
        except ValueError as error:
            self.query_one("#theme-error", Static).update(f"Not applied: {error}")
            return
        if colors == self.theme_palette:
            return
        self._updating_theme_widgets = True
        try:
            self.query_one("#theme-preset", Select).value = "custom"
        finally:
            self._updating_theme_widgets = False
        self.apply_theme_palette("custom", colors)

    def action_save_theme(self) -> None:
        try:
            palette = validate_palette(self.read_theme_inputs())
            preset = self.theme_choice
            if preset != "custom" and palette != validate_palette(PRESETS[preset][1]):
                preset = "custom"
            path = self.theme_store.save(preset, palette)
            self.theme_saved_choice = preset
            self.theme_saved_palette = dict(palette)
        except (ValueError, KeyError, OSError) as error:
            self.query_one("#theme-error", Static).update(f"Theme not saved: {error}")
            self.notify(f"Theme not saved: {error}", severity="error")
            return
        self.query_one("#status", Static).update(f"THEME SAVED / {path}")
        self.query_one("#theme-error", Static).update("Saved; takes effect on next TUI launch too.")
        self.notify("TUI dark theme saved; CLI unchanged.")

    def action_revert_theme(self) -> None:
        preset, palette, warning = self.theme_store.load()
        self._updating_theme_widgets = True
        try:
            self.query_one("#theme-preset", Select).value = preset
            for role, _label in COLOR_ROLES:
                self.query_one(f"#theme-color-{role}", Input).value = palette[role]
        finally:
            self._updating_theme_widgets = False
        self.apply_theme_palette(preset, palette)
        if warning:
            self.query_one("#theme-error", Static).update(warning)
        self.query_one("#status", Static).update("THEME REVERTED / last saved colors")

    def update_toolkit_banner(self) -> None:
        """Update the TUI heading as Settings inputs change, without saving."""
        prefix = self.query_one("#prefix", Input).value
        direct_alias = self.query_one("#command-phrase", Input).value
        self.query_one("#topline", Static).update(
            " " + toolkit_banner(prefix, direct_alias)
        )

    def on_mount(self) -> None:
        self._building = False
        self.update_toolkit_banner()
        self.update_theme_color_fields()
        self.update_theme_preview()
        if self.theme_warning:
            self.query_one("#theme-error", Static).update(self.theme_warning)
        self.query_one("#nav", OptionList).highlighted = 0
        self.refresh_profile_controls()
        self.update_custom_rice_visibility()
        self.sync_stage_review()
        self.refresh_summary()
        self.update_rice_preview()
        self.set_focus(self.query_one("#nav", OptionList))

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if (action.startswith("section_") or action in ("menu_next", "menu_previous", "command_mode", "search_packages")) and isinstance(self.focused, (Input, TextArea)):
            return False
        return super().check_action(action, parameters)

    def switch_section(self, index: int) -> None:
        self.set_focus(None)
        self.query_one("#tabs", ContentSwitcher).current = self.TAB_IDS[index]
        self.query_one("#nav", OptionList).highlighted = index
        name = self.TAB_IDS[index].removeprefix("tab-")
        self.query_one("#section-heading", Static).update(f"  /{name}     Configure {name}")
        self.query_one("#status", Static).update(f"READY  |  /{name}  |  :help for commands")
        self.set_focus(self.query_one("#nav", OptionList))

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id == "nav":
            self.switch_section(event.option_index)

    def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if self._building or event.option_list.id != "nav":
            return
        if event.option_index is None:
            return
        switcher = self.query_one("#tabs", ContentSwitcher)
        if switcher.current != self.TAB_IDS[event.option_index]:
            self.switch_section(event.option_index)

    def action_section_1(self) -> None:
        self.switch_section(0)

    def action_section_2(self) -> None:
        self.switch_section(1)

    def action_section_3(self) -> None:
        self.switch_section(2)

    def action_section_4(self) -> None:
        self.switch_section(3)

    def action_section_5(self) -> None:
        self.switch_section(4)

    def action_section_6(self) -> None:
        self.switch_section(5)

    def action_section_7(self) -> None:
        self.switch_section(6)

    def action_section_8(self) -> None:
        self.switch_section(7)

    def action_section_9(self) -> None:
        self.switch_section(8)

    def action_section_0(self) -> None:
        self.switch_section(9)

    def action_next_section(self) -> None:
        current = self.query_one("#tabs", ContentSwitcher).current
        self.switch_section((self.TAB_IDS.index(current) + 1) % len(self.TAB_IDS))

    def action_previous_section(self) -> None:
        current = self.query_one("#tabs", ContentSwitcher).current
        self.switch_section((self.TAB_IDS.index(current) - 1) % len(self.TAB_IDS))

    def action_menu_next(self) -> None:
        self.action_next_section()

    def action_menu_previous(self) -> None:
        self.action_previous_section()

    def action_focus_menu(self) -> None:
        self.set_focus(self.query_one("#nav", OptionList))

    def action_focus_content(self) -> None:
        current = self.query_one("#tabs", ContentSwitcher).current
        for widget in self.query_one(f"#{current}").query("Checkbox, Select, Input"):
            if not widget.disabled:
                self.set_focus(widget)
                return

    def action_command_mode(self) -> None:
        self.set_focus(self.query_one("#command-input", Input))

    def action_search_packages(self) -> None:
        active = self.query_one("#tabs", ContentSwitcher).current
        group = active.removeprefix("tab-")
        if group not in self.package_groups:
            group = "cli"
            self.switch_section(self.TAB_IDS.index("tab-cli"))
        self.set_focus(self.query_one(f"#package-search-{group}", Input))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "command-input":
            return
        command = event.value.strip().removeprefix(":").strip().lower()
        event.input.value = ""
        self.run_command(command)

    def run_command(self, command: str) -> None:
        names = self.MENU_NAMES
        aliases = {
            "theme": "themes", "appearance": "themes",
            "repos": "repositories", "rice": "hyprland", "rice-preview": "hyprland", "catalog": "cli",
            "packages": "cli", "tui": "cli", "dev": "development",
            "office": "media", "sys": "system", "browser": "apps",
            "services": "tools", "review": "stages", "config": "settings",
            "q": "quit", "w": "save",
        }
        command = aliases.get(command, command)
        if command.startswith("theme "):
            selected = command.split(" ", 1)[1].strip()
            if selected == "save":
                self.action_save_theme()
            elif selected == "revert":
                self.action_revert_theme()
            elif selected in PRESETS:
                self.switch_section(self.TAB_IDS.index("tab-themes"))
                self.query_one("#theme-preset", Select).value = selected
            else:
                self.query_one("#status", Static).update("Theme: graphite/midnight/amber/forest/violet/crimson/save/revert")
            return
        if command.startswith("stage "):
            arguments = command.split()
            if len(arguments) not in (2, 3):
                self.query_one("#status", Static).update("USAGE :stage <name> [on|off|toggle]")
                return
            name = arguments[1]
            if name not in self.base.stages:
                self.query_one("#status", Static).update(f"UNKNOWN STAGE: {name}")
                return
            value = arguments[2] if len(arguments) == 3 else "toggle"
            if value not in {"on", "off", "toggle"}:
                self.query_one("#status", Static).update("USAGE :stage <name> [on|off|toggle]")
                return
            checkbox = self.query_one(self.stage_widget_selector(name), Checkbox)
            checkbox.value = not checkbox.value if value == "toggle" else value == "on"
            self.switch_section(self.TAB_IDS.index("tab-stages"))
            state = "ON" if checkbox.value else "OFF"
            self.query_one("#status", Static).update(f"STAGE {name}: {state}")
            return
        if command.startswith("find ") or command.startswith("search "):
            word = command.split(" ", 1)[1].strip()
            group = next((name for name in self.PACKAGE_GROUP_NAMES if any(word in self.package_labels.get(self.package_widget_id(section, entry), "") for entries in self.package_groups[name].values() for section, entry in entries)), "cli")
            self.switch_section(self.TAB_IDS.index("tab-" + group))
            field = self.query_one(f"#package-search-{group}", Input)
            field.value = word
            self.set_focus(field)
            return
        if command in names:
            self.switch_section(names.index(command))
        elif command == "extensions" and self.extension_sections:
            self.switch_section(self.TAB_IDS.index(f"tab-ext-{next(iter(self.extension_sections))}"))
        elif command in ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9"):
            self.switch_section(9 if command == "0" else int(command) - 1)
        elif command in ("next", "n"):
            self.action_next_section()
        elif command in ("prev", "previous", "p"):
            self.action_previous_section()
        elif command in ("reload", "refresh"):
            self.action_reload_catalog()
        elif command == "save":
            self.action_save()
        elif command == "install":
            self.action_install_now()
        elif command == "quit":
            self.action_quit_app()
        elif command == "help":
            self.query_one("#status", Static).update(":themes :theme PRESET :theme save :theme revert :stages :find NAME :save :reload :install :quit")
            self.set_focus(self.query_one("#nav", OptionList))
        elif command == "":
            self.set_focus(self.query_one("#nav", OptionList))
        else:
            self.query_one("#status", Static).update(f"UNKNOWN COMMAND: {command}   |   try :help")
            self.set_focus(self.query_one("#command-input", Input))

    def action_reload_catalog(self) -> None:
        try:
            path = self.save_selection()
        except Exception as error:
            self.notify(str(error), severity="error")
            return
        self.exit({"action": "reload", "config": str(path)})

    def action_install_now(self) -> None:
        try:
            path = self.save_selection()
        except Exception as error:
            self.notify(str(error), severity="error")
            return
        self.exit({"action": "install", "config": str(path)})

    def checkbox(self, selector: str) -> bool:
        return bool(self.query_one(selector, Checkbox).value)

    def select_value(self, selector: str) -> str:
        return str(self.query_one(selector, Select).value)

    def components(self, pairs):
        return [name for selector, name in pairs if self.checkbox(selector)]

    def feature_values(self):
        features = {name: self.checkbox(f"#feature-{name}") for name in self.FEATURES}
        if features["garuda"]:
            features["chaotic_aur"] = True
        return features

    def server_category_values(self):
        return {name: self.checkbox(f"#server-category-{name}") for name in self.SERVER_CATEGORIES}

    def current_config(self):
        config = ToolkitConfig.load(
            self.root,
            path=self.base.path,
            user_home=self.target_home(),
            prefix=self.query_one("#prefix", Input).value,
            command_phrase=self.query_one("#command-phrase", Input).value,
            profile=self.select_value("#profile"),
            display_mode=self.select_value("#display-mode"),
            container_mode=self.select_value("#container-mode"),
            desktop_components=self.components(
                (("#desktop-cosmic", "cosmic"), ("#desktop-hyprland", "hyprland"))
            ),
            server_wayland_components=self.components(
                (("#server-sway", "sway"), ("#server-labwc", "labwc"))
            ),
            server_x11_components=self.components(
                (("#server-lxqt", "lxqt"), ("#server-i3", "i3"))
            ),
            feature_overrides=self.feature_values(),
            server_category_overrides=self.server_category_values(),
        )
        for stage in self.STAGE_CHECKBOXES:
            config.stages[stage] = self.checkbox(f"#stage-{stage}")
        for group in self.PACKAGE_GROUP_NAMES:
            for entries in self.package_groups[group].values():
                for section, entry in entries:
                    key = config.package_key(section, entry)
                    if self.checkbox("#" + self.package_widget_id(section, entry)):
                        config.package_selections.pop(key, None)
                    else:
                        config.package_selections[key] = False
        config.stages["cosmic"] = self.checkbox("#desktop-cosmic")
        config.stages["hyprland"] = self.checkbox("#desktop-hyprland")
        for name, group in (
            ("sway", "server-sway"),
            ("labwc", "server-labwc"),
            ("lxqt", "server-lxqt"),
            ("i3", "server-i3"),
        ):
            config.stages[name] = self.checkbox(f"#{group}")
        active = {stage.name for stage in self.discovered_stages}
        config.stages = {name: value for name, value in config.stages.items() if name in active}
        for stage in self.discovered_stages:
            config.stages[stage.name] = self.checkbox(self.stage_widget_selector(stage.name))
        config.custom_rice_commands = self.query_one("#custom-rice-commands", TextArea).text
        if len(config.custom_rice_commands.encode("utf-8")) > 32768:
            raise ValueError("Custom Rice commands exceed 32 KiB")
        return config

    def update_rice_preview(self) -> None:
        """Refresh the read-only plan; this never runs rice or modifies the system."""
        try:
            config = self.current_config()
            details = rice_preview_lines(
                config, self.discovered_stages,
                getattr(self, "hyprland_inventory", None),
            )
            message = "\n".join(details)
        except Exception as error:
            message = f"Rice preview error: {error}"
        self.query_one("#rice-preview", Static).update(message)

    def update_custom_rice_visibility(self) -> None:
        selected = self.query_one("#stage-hyprland_custom_rice", Checkbox).value
        self.query_one("#custom-rice-editor", Vertical).display = selected

    def refresh_profile_controls(self) -> None:
        profile = self.select_value("#profile")
        display = self.select_value("#display-mode")
        desktop = profile == "desktop"
        server = profile == "server"
        custom = profile == "custom"
        self.query_one("#display-mode", Select).disabled = desktop
        for name in ("cosmic", "hyprland"):
            self.query_one(f"#desktop-{name}", Checkbox).disabled = not (desktop or custom)
        for name in self.rice_stage_names:
            self.query_one("#" + self.rice_checkbox_id(name), Checkbox).disabled = not (desktop or custom)
        for name in ("sway", "labwc"):
            self.query_one(f"#server-{name}", Checkbox).disabled = not ((server and display == "wayland") or custom)
        for name in ("lxqt", "i3"):
            self.query_one(f"#server-{name}", Checkbox).disabled = not ((server and display == "x11") or custom)
        for name in self.SERVER_CATEGORIES:
            self.query_one(f"#server-category-{name}", Checkbox).disabled = not server

    def refresh_summary(self) -> None:
        try:
            config = self.current_config()
            enabled = [name for name, active in config.stages.items() if active]
            rice = [name.replace("hyprland_", "") for name in self.rice_stage_names if config.stages.get(name)]
            desktop_names = ", ".join(config.desktop_components) or "none"
            feature_names = ", ".join(name for name, state in config.features.items() if state)
            rice_names = ", ".join(rice) or "none"
            disabled_packages = len(config.package_selections)
            total_packages = sum(len(entries) for group in self.package_groups.values() for entries in group.values())
            details = (
                f"Package catalog: {total_packages - disabled_packages}/{total_packages} selected  |  {disabled_packages} excluded\n"
                f"Profile: {config.profile}  |  Display: {config.display_mode}\n"
                f"Desktop: {desktop_names}\n"
                f"Container engine: {config.container_mode}\n"
                f"Features: {feature_names}\n"
                f"Selected rice: {rice_names}\n"
                f"Enabled provisioning groups: {len(enabled)}\n"
                f"Commands: cmd-cachy / cmd-cachy-cli\n"
                f"Selection file: {self.selection_path}\n\n"
                "Save writes configuration only. Install can modify repositories, "
                "packages, services, desktops and user settings."
            )
        except Exception as error:
            details = f"Selection error: {error}"
        self.query_one("#summary", Static).update(details)

    def save_selection(self) -> Path:
        config = self.current_config()
        validate_rice_selection(config, self.discovered_stages)
        if config.stages.get("hyprland_custom_rice") and not config.custom_rice_commands.strip():
            raise ValueError("Custom Rice needs installation commands before saving")
        registrar = UserCommandRegistrar(self.target_home())
        if registrar.available():
            registrar.preflight(config)
        self.selection_path.parent.mkdir(parents=True, exist_ok=True)
        self.selection_path.write_text(config.render(), encoding="utf-8")
        self.selection_path.chmod(0o600)
        self.alias_registration_missing = not registrar.available()
        self.registered_aliases = registrar.sync(config) if not self.alias_registration_missing else {}
        return self.selection_path

    def on_select_changed(self, event: Select.Changed) -> None:
        if self._building:
            return
        if event.select.id == "theme-preset":
            if not self._updating_theme_widgets:
                self.choose_theme(str(event.value))
            return
        self.refresh_profile_controls()
        self.refresh_summary()

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if self._building:
            return
        chosen = event.checkbox.id
        if chosen and chosen.startswith("review-"):
            name = chosen.removeprefix("review-")
            source = self.query_one(self.stage_widget_selector(name), Checkbox)
            if source.value != event.value:
                source.value = event.value
        if chosen and chosen.startswith("extension-"):
            name = chosen.removeprefix("extension-")
            mirror = self.query_one(f"#review-{name}", Checkbox)
            if mirror.value != event.value:
                mirror.value = event.value
        if chosen == "feature-garuda" and event.value:
            self.query_one("#feature-chaotic_aur", Checkbox).value = True
        rice_ids = {self.rice_checkbox_id(name) for name in self.rice_stage_names}
        if chosen in rice_ids and event.value:
            for stage in self.rice_stage_names:
                checkbox_id = self.rice_checkbox_id(stage)
                if chosen != checkbox_id:
                    other = self.query_one("#" + checkbox_id, Checkbox)
                    if other.value:
                        other.value = False
            self.query_one("#desktop-hyprland", Checkbox).value = True
            self.query_one("#status", Static).update(
                "Only one Hyprland rice can be selected at a time."
            )
        elif chosen == "desktop-hyprland" and not event.value:
            for stage in self.rice_stage_names:
                self.query_one("#" + self.rice_checkbox_id(stage), Checkbox).value = False
        if chosen in rice_ids:
            self.update_custom_rice_visibility()
        if chosen and chosen.startswith("pkg-"):
            state = "INCLUDE" if event.value else "EXCLUDE"
            self.query_one("#status", Static).update(f"{state}: {event.checkbox.label.plain}  |  Ctrl+S to save")
        stage = self.widget_stage_name(chosen or "")
        if stage is not None and stage in self.base.stages:
            mirror = self.query_one(f"#review-{stage}", Checkbox)
            if mirror.value != event.value:
                mirror.value = event.value
        self.refresh_summary()
        self.update_rice_preview()

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if not self._building and event.text_area.id == "custom-rice-commands":
            self.query_one("#status", Static).update(
                "Custom Rice script edited  |  Ctrl+S to save  |  F5 to install"
            )

    def on_input_changed(self, event: Input.Changed) -> None:
        if self._building:
            return
        if event.input.id and event.input.id.startswith("theme-color-"):
            if not self._updating_theme_widgets:
                self.update_theme_color_field(event.input.id.removeprefix("theme-color-"))
                self.preview_custom_colors()
        elif event.input.id and event.input.id.startswith("package-search-"):
            self.filter_package_list(event.input.id.removeprefix("package-search-"), event.value)
        elif event.input.id in ("prefix", "command-phrase"):
            self.update_toolkit_banner()
            self.refresh_summary()
        elif event.input.id != "command-input":
            self.refresh_summary()

    def filter_package_list(self, group: str, value: str) -> None:
        query = value.strip().lower()
        for category, entries in self.package_groups[group].items():
            any_match = False
            for section, entry in entries:
                wid = self.package_widget_id(section, entry)
                matches = query in self.package_labels[wid]
                self.query_one("#" + wid, Checkbox).display = matches
                any_match = any_match or matches
            self.query_one(f"#cat-{group}-{category}", Vertical).display = any_match
        shown = query or "all"
        self.query_one("#status", Static).update(f"FILTER /{group}: {shown}  |  Clear search to show all")

    def action_save(self) -> None:
        if self.query_one("#tabs", ContentSwitcher).current == "tab-themes":
            self.action_save_theme()
            return
        try:
            path = self.save_selection()
        except Exception as error:
            self.notify(str(error), severity="error")
            return
        aliases = ", ".join(sorted(getattr(self, "registered_aliases", {})))
        message = f"Saved: {path}" if not aliases else f"Saved; registered: {aliases}"
        self.query_one("#status", Static).update(message)
        if getattr(self, "alias_registration_missing", False):
            self.notify("Configuration saved; command launchers are unavailable.", severity="warning")
        else:
            self.notify("Selection and command aliases saved.")
        self.refresh_summary()

    def action_quit_app(self) -> None:
        self.exit({"action": "quit"})

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id and event.button.id.startswith("rice-"):
            action = event.button.id.removeprefix("rice-")
            if action == "status":
                self.update_rice_preview()
                self.query_one("#status", Static).update(
                    "RICE PREVIEW / use the CLI 'rice status' for system rollback state"
                )
                return
            if action in ("switch", "uninstall", "rollback", "import", "install", "deps-install", "build", "setup"):
                import time
                now = time.monotonic()
                pending = getattr(self, "_pending_rice_action", None)
                if pending != action or now > getattr(self, "_pending_rice_until", 0):
                    self._pending_rice_action = action
                    self._pending_rice_until = now + 15
                    self.query_one("#status", Static).update(
                        f"CONFIRM {action.upper()}: click the same button again within 15 seconds"
                    )
                    return
            try:
                config = self.current_config()
                selected = validate_rice_selection(config, self.discovered_stages)
                if action in ("switch", "import", "install", "uninstall", "deps-install", "dependencies", "setup") and len(selected) != 1:
                    raise ValueError("Select exactly one Hyprland rice before switching")
                path = self.save_selection()
            except Exception as error:
                self.notify(str(error), severity="error")
                return
            self.exit({
                "action": "rice", "rice_action": action,
                "config": str(path), "rice_target": selected[0] if selected else "",
            })
            return
        if event.button.id == "quit":
            self.action_quit_app()
            return
        if event.button.id == "save":
            self.action_save()
            return
        if event.button.id == "install":
            try:
                path = self.save_selection()
            except Exception as error:
                self.notify(str(error), severity="error")
                return
            self.exit({"action": "install", "config": str(path)})
