"""Textual TUI for CMD Toolset (no legacy rice or system install on startup)."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Checkbox, Footer, Header, Input, OptionList, Static

from .container_engines import mode_status, read_config
from .repositories import inventory
from .tui_model import (
    PACKAGES, PREFIX, SECTIONS, THEMES, Settings, banner, load_catalog,
    save_settings, selected_packages,
)

PALETTES = {
    "graphite": ("#0b1016", "#151c25", "#7ed0ff"),
    "midnight": ("#080e1c", "#122037", "#72c5ff"),
    "amber": ("#100d09", "#231c15", "#ffc776"),
    "forest": ("#07120f", "#102820", "#8eecc6"),
    "violet": ("#0e0a19", "#211936", "#d2a8ff"),
    "crimson": ("#150b0e", "#2c1721", "#ff9bb5"),
}


class ConfirmInstall(ModalScreen[bool]):
    """Terminal-style, live-theme confirmation with an explicit APPLY gate.

    All colors come from Textual's active app Theme. No fixed hex colors,
    separate light palette or duplicate theme registration is necessary.
    """

    BINDINGS = [Binding("escape", "cancel", "Cancel installation")]
    CSS = """
    ConfirmInstall {
        align: center middle;
        background: $background 85%;
        color: $foreground;
    }
    ConfirmInstall #confirm-dialog {
        width: 88%; max-width: 112; min-width: 42;
        height: 76%; max-height: 33; min-height: 18;
        border: ascii $primary;
        background: $background;
        padding: 1 2;
    }
    ConfirmInstall #confirm-heading {
        width: 100%; height: 1;
        text-style: bold; color: $primary;
    }
    ConfirmInstall #confirm-command {
        width: 100%; height: 1;
        color: $primary; margin-top: 1;
    }
    ConfirmInstall #confirm-intro {
        width: 100%; height: 1;
        color: $foreground;
    }
    ConfirmInstall #confirm-plan-scroll {
        width: 100%; height: 1fr;
        background: $surface;
        padding: 0 1;
        margin: 1 0;
        scrollbar-size-vertical: 1;
    }
    ConfirmInstall #confirm-packages {
        width: 100%; height: auto;
        color: $foreground;
    }
    ConfirmInstall #confirm-caution {
        width: 100%; height: auto; max-height: 3;
        color: $warning;
    }
    ConfirmInstall #confirm-instruction {
        width: 100%; height: 1;
        color: $primary;
    }
    ConfirmInstall #confirm-prompt-row {
        width: 100%; height: 1;
    }
    ConfirmInstall #confirm-prompt {
        width: 20; height: 1;
        color: $primary;
    }
    ConfirmInstall #confirm-input {
        width: 1fr; height: 1; min-height: 1;
        border: none;
        background: $surface;
        color: $foreground;
        padding: 0 1;
    }
    ConfirmInstall #confirm-input:focus {
        background: $surface;
        color: $primary;
        border: none;
    }
    ConfirmInstall #confirm-buttons {
        width: 100%; height: 1;
        margin-top: 1;
    }
    ConfirmInstall #confirm-buttons Button {
        width: auto; min-width: 12;
        height: 1; min-height: 1;
        content-align: center middle;
        margin-right: 2;
        padding: 0 1;
        border: none;
        background: $surface;
        color: $foreground;
        text-style: bold;
    }
    ConfirmInstall #confirm-buttons Button:focus {
        background: $primary;
        color: $background;
        text-style: bold;
    }
    ConfirmInstall #confirm-validation {
        height: 1; width: 100%;
        color: $warning;
    }
    """

    def __init__(self, packages: list[str], *,
                 heading: str = "CMD-TOOLSET  /  INSTALL REVIEW",
                 preview_command: str = "selected packages (current TUI plan)",
                 caution: str = "Deferred entries are skipped; no system changes before APPLY.",
                 action_text: str = "EXECUTE"):
        super().__init__()
        self.packages = list(packages)
        self.heading = heading
        self.preview_command = preview_command
        self.caution = caution
        self.action_text = action_text
        self.plan_items = list(packages)

    def _preview_text(self) -> str:
        """One annotated action per terminal line, never a giant paragraph."""
        lines = []
        for number, item in enumerate(self.plan_items, start=1):
            item = str(item).replace("\r", " ").replace("\n", " ")
            if item.startswith("DEFERRED"):
                marker = " !"
            elif item.startswith(("FULL SYSTEM UPGRADE", "REVIEWED SOURCE BUILD")):
                marker = " *"
            elif item.startswith(("...", "Native packages:")):
                marker = " #"
            else:
                marker = " +"
            lines.append(f" {marker} {number:02d}  {item}")
        return "\n".join(lines) if lines else "    (no selected packages)"

    def compose(self) -> ComposeResult:
        with Vertical(id="confirm-dialog"):
            yield Static(self.heading, id="confirm-heading")
            yield Static(f"$ {self.preview_command}", id="confirm-command")
            yield Static("PLAN / review every item before authorizing",
                         id="confirm-intro")
            with VerticalScroll(id="confirm-plan-scroll"):
                yield Static(self._preview_text(), id="confirm-packages")
            yield Static(self.caution, id="confirm-caution")
            yield Static("AUTHORIZATION / type APPLY exactly to continue",
                         id="confirm-instruction")
            with Horizontal(id="confirm-prompt-row"):
                yield Static("toolset@local:~$  ", id="confirm-prompt")
                yield Input(placeholder="APPLY", id="confirm-input")
            with Horizontal(id="confirm-buttons"):
                yield Button(self.action_text, id="confirm-apply")
                yield Button("CANCEL", id="confirm-cancel")
            yield Static("", id="confirm-validation")

    def on_mount(self) -> None:
        # On Textual some parent Mount messages run before their children are
        # mounted. Defer focus until the composed Input is available.
        self.call_after_refresh(self._focus_input)

    def _focus_input(self) -> None:
        # Button's default CSS uses line-pad: 1 and would hide its label if
        # the button is only one row high. 0 is valid as a Python style value
        # even though this Textual version's CSS parser rejects line-pad: 0.
        for button in self.query("#confirm-buttons Button"):
            button.styles.line_pad = 0
        if self.query("#confirm-input"):
            self.query_one("#confirm-input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "confirm-input":
            if event.value == "APPLY":
                self.dismiss(True)
            else:
                self.query_one("#confirm-validation", Static).update(
                    "AUTHORIZATION FAILED: enter uppercase APPLY exactly."
                )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "confirm-cancel":
            self.dismiss(False)
        elif event.button.id == "confirm-apply":
            if self.query_one("#confirm-input", Input).value == "APPLY":
                self.dismiss(True)
            else:
                self.query_one("#confirm-validation", Static).update(
                    "AUTHORIZATION FAILED: enter uppercase APPLY exactly."
                )
                self.notify("Type APPLY to authorize installation.",
                            severity="warning")

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "confirm-input" and self.query("#confirm-validation"):
            self.query_one("#confirm-validation", Static).update(
                "" if event.value == "APPLY" else
                "No changes will run until uppercase APPLY is entered."
            )

    def action_cancel(self) -> None:
        self.dismiss(False)


class CMDToolsetTextual(App[list[str] | None]):
    """Split-pane TUI with OS-specific catalog and safe package previews."""

    TITLE = "CMD Toolset"
    SUB_TITLE = "Universal package manager · Textual"
    CSS = """
    Screen { background: #0b1016; color: #ecf2f6; }
    Header { background: #151c25; }
    Footer { background: #151c25; }
    #workspace { height: 1fr; }
    #sidebar {
        width: 27; min-width: 22; border-right: solid #597181;
        background: #10151e; padding: 1;
    }
    #banner { color: #7ed0ff; text-style: bold; height: 3; }
    #navigation { height: 1fr; background: transparent; }
    #main { width: 1fr; padding: 1 2; }
    #heading { height: 3; color: #7ed0ff; text-style: bold; }
    #filter { height: 3; display: none; margin-bottom: 1; }
    #details { height: 1fr; padding: 0 1; }
    .package-toggle { width: 100%; height: 2; }
    .panel-text { width: 100%; height: auto; margin-bottom: 1; }
    #actions { height: 3; dock: bottom; }
    #actions Button { min-width: 12; margin-right: 1; }
    #status { height: 2; background: #15212a; padding: 0 2; }
    """
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("ctrl+s", "save", "Save"),
        Binding("ctrl+p", "preview", "Preview"),
        Binding("ctrl+i", "install", "Install"),
        Binding("ctrl+t", "cycle_theme", "Theme"),
        Binding("ctrl+r", "refresh", "Refresh"),
        Binding("f1", "help", "Help"),
        *[Binding(str((index + 1) % 10), f"switch_section({index})",
                  f"Tab {index + 1}", show=False) for index in range(10)],
        Binding("f6", "switch_section(10)", "Kali Purple"),
        Binding("f7", "switch_section(11)", "Athena roles"),
    ]

    def __init__(self, profile, extension, settings: Settings, catalog):
        super().__init__()
        self.profile = profile
        self.extension = extension
        self.settings = settings
        self.catalog = list(catalog)
        self.section = 0
        self.package_by_widget: dict[str, str] = {}
        self._redrawing = False
        self.result_packages = None

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="workspace"):
            with Vertical(id="sidebar"):
                yield Static(banner(self.settings, self.profile), id="banner")
                yield OptionList(*SECTIONS, id="navigation")
            with Vertical(id="main"):
                yield Static("OVERVIEW", id="heading")
                yield Input(placeholder="Filter package catalog...", id="filter")
                yield VerticalScroll(id="details")
                with Horizontal(id="actions"):
                    yield Button("Preview", id="preview", variant="primary")
                    yield Button("Install", id="install", variant="warning")
                    yield Button("Save", id="save")
                    yield Button("Theme", id="theme")
        yield Static("Ready · Tab: change focus · Space: package selection · Ctrl+I: install",
                     id="status")
        yield Footer()

    async def on_mount(self) -> None:
        self.apply_theme()
        navigation = self.query_one("#navigation", OptionList)
        navigation.highlighted = 0
        await self.show_section(0)

    def status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)

    def apply_theme(self) -> None:
        bg, surface, accent = PALETTES[self.settings.theme]
        self.screen.styles.background = bg
        self.query_one("#sidebar").styles.background = surface
        self.query_one("#sidebar").styles.border_right = ("solid", accent)
        self.query_one("#banner").styles.color = accent
        self.query_one("#heading").styles.color = accent
        self.query_one("#status").styles.background = surface

    async def show_section(self, index: int) -> None:
        if not 0 <= index < len(SECTIONS):
            return
        self.section = index
        section = SECTIONS[index]
        self.query_one("#heading", Static).update(section.upper())
        filter_box = self.query_one("#filter", Input)
        filter_box.display = section in PACKAGES or section == "Kali Purple"
        body = self.query_one("#details", VerticalScroll)
        self._redrawing = True
        try:
            await body.remove_children()
            self.package_by_widget = {}
            if section in PACKAGES:
                needle = filter_box.value.casefold().strip()
                options = [
                    item for item in self.catalog
                    if item.category == section and
                    (not needle or needle in (item.name + " " + item.package).casefold())
                ]
                widgets = []
                for index, item in enumerate(options):
                    widget_id = f"package-{index}"
                    self.package_by_widget[widget_id] = item.package
                    label = item.name + "  [" + item.package + "]"
                    widgets.append(Checkbox(
                        label, value=item.package in self.settings.selected,
                        id=widget_id, classes="package-toggle"
                    ))
                await body.mount(*(widgets or [Static("No packages match your filter.", classes="panel-text")]))
            elif section == "Repositories":
                from .repository_setup import sources_for
                widgets = [Static(self.section_text(section), classes="panel-text"),
                           Checkbox("Enable repository setup on APPLY", value=self.settings.repo_setup_enabled, id="repo-enabled")]
                widgets += [Checkbox(label, value=key in self.settings.repo_sources,
                                     id="repo-" + key) for key, label in sources_for(self.profile, self.extension)]
                widgets += [Checkbox("Configure Flathub", value=self.settings.configure_flatpak, id="repo-flathub"),
                            Checkbox("Multi-user Nix", value=self.settings.nix_scope == "multi-user", id="repo-nix-multi")]
                await body.mount(*widgets)
            elif section == "Kali Purple":
                from .kali_purple import inventory as purple_inventory
                needle = filter_box.value.casefold().strip()
                rows = [x for x in purple_inventory()["tools"] if not needle or needle in
                        (x["id"] + " " + str(x.get("name", "")) + " " + str(x.get("short_description", ""))).casefold()]
                widgets = [Static(f"{len(rows)} matches; showing first 40. Search by name or tool ID. Selected: {len(self.settings.kali_purple_tools)}", classes="panel-text")]
                widgets += [Checkbox(x["id"] + " — " + str(x.get("short_description", "")),
                                     value=x["id"] in self.settings.kali_purple_tools, id="purple-" + x["id"]) for x in rows[:40]]
                await body.mount(*widgets)
            elif section == "Athena roles":
                from .cyber_roles import inventory as role_inventory
                from .cyber_roles import ROLE_IDS, ROLE_LABELS
                await body.mount(Static("Select Athena cybersecurity roles for Arch. Repository changes require APPLY.", classes="panel-text"),
                                 *[Checkbox(ROLE_LABELS[role], value=role in self.settings.athena_roles,
                                            id="role-" + role) for role in ROLE_IDS])
            elif section == "Settings":
                await body.mount(
                    Static(self.section_text(section), classes="panel-text"),
                    Input(value=self.settings.prefix,
                          placeholder="Displayed user prefix", id="prefix"),
                )
            else:
                await body.mount(Static(self.section_text(section), classes="panel-text"))
        finally:
            self._redrawing = False

    def section_text(self, section: str) -> str:
        if section == "Overview":
            return (
                f"System: {self.profile.variant} / {self.profile.family}\n"
                f"Package provider: {self.profile.provider}\n"
                f"Loaded extension: {self.extension.EXTENSION_ID if self.extension else 'universal'}\n"
                f"Selected packages: {len(self.settings.selected)}\n\n"
                "CMD Toolset TUI: cmd-toolset\n"
                "Headless CLI: cmd-toolset-cli\n\n"
                "Choose Native packages, Applications or Security to select software.\n"
                "Installation always requires typing APPLY.\n"
                "No rice modules are installed or loaded."
            )
        if section == "Repositories":
            return "\n".join(
                f"{item['name']}: {item['status']}  supported={item['supported']}"
                for item in inventory(self.profile)
            ) + "\n\nRepositories are never enabled without operator approval."
        if section == "Containers":
            try:
                info = mode_status(read_config()["mode"])
                entries = [
                    f"{name}: {item['status']}  {item['socket']}"
                    for name, item in info["engines"].items()
                ]
                return "Mode: " + info["mode"] + "\n" + "\n".join(entries) + (
                    "\n\nKiri is experimental. Use cmd-toolset-cli engines for configuration."
                )
            except (ValueError, OSError) as exc:
                return "Container engine inspection failed: " + str(exc)
        if section == "OS extension":
            data = self.extension.doctor(self.profile) if self.extension else {}
            return (
                f"Detected OS: {self.profile.variant}\n"
                f"Auto-loaded extension: {self.extension.EXTENSION_ID if self.extension else 'none'}\n\n"
                + json.dumps(data, indent=2)
            )
        if section == "Themes":
            return (
                "Dark Textual themes:\n\n"
                + "\n".join(("✓ " if name == self.settings.theme else "  ") + name for name in THEMES)
                + "\n\nTheme button or Ctrl+T cycles themes. Save to persist."
            )
        if section == "Settings":
            return (
                f"Per-user display prefix: {self.settings.prefix}\n"
                f"Theme: {self.settings.theme}\n"
                f"Selected packages: {', '.join(selected_packages(self.settings)) or '(none)'}\n\n"
                "Settings saved privately under ~/.config/cmd-toolset/tui.json\n"
                "Use cmd-toolset-cli for scripts. Other Linux accounts are untouched."
            )
        if section == "Help":
            return (
                "Mouse: select sidebar sections, check/uncheck packages, click actions\n"
                "Keyboard: Tab to move focus, Up/Down to navigate, Space to toggle\n"
                "Ctrl+P: preview   Ctrl+I: installation confirmation\n"
                "Ctrl+S: save      Ctrl+T: cycle dark themes\n"
                "Ctrl+R: refresh   F1: help   Q: quit\n\n"
                "cmd-toolset opens this Textual interface.\n"
                "cmd-toolset-cli handles headless operations.\n"
                "Cachy and Athena features load as extensions."
            )
        return ""

    async def on_option_list_option_highlighted(self, event: OptionList.OptionHighlighted) -> None:
        if event.option_list.id == "navigation":
            await self.show_section(event.option_index)

    async def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        if event.option_list.id == "navigation":
            await self.show_section(event.option_index)

    async def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "filter" and (SECTIONS[self.section] in PACKAGES or SECTIONS[self.section] == "Kali Purple"):
            await self.show_section(self.section)
        elif event.input.id == "prefix" and PREFIX.fullmatch(event.value):
            self.settings.prefix = event.value
            self.query_one("#banner", Static).update(banner(self.settings, self.profile))
            self.status("Display prefix: " + event.value + " · Ctrl+S to save")

    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if self._redrawing:
            return
        key = event.checkbox.id or ""
        if key.startswith(("repo-", "purple-", "role-")):
            if key == "repo-enabled":
                self.settings.repo_setup_enabled = event.value
            elif key == "repo-flathub":
                self.settings.configure_flatpak = event.value
                if event.value and "flatpak" not in self.settings.repo_sources:
                    self.settings.repo_sources.append("flatpak")
            elif key == "repo-nix-multi":
                self.settings.nix_scope = "multi-user" if event.value else "single-user"
            else:
                prefix, value = key.split("-", 1)
                values = {"repo": self.settings.repo_sources, "purple": self.settings.kali_purple_tools,
                          "role": self.settings.athena_roles}[prefix]
                if event.value and value not in values:
                    values.append(value)
                elif not event.value and value in values:
                    values.remove(value)
                    if prefix == "repo" and value == "flatpak":
                        self.settings.configure_flatpak = False
            self.status("Selection updated · Ctrl+P review · Ctrl+S save")
            return
        package = self.package_by_widget.get(key)
        if not package:
            return
        if event.value and package not in self.settings.selected:
            self.settings.selected.append(package)
        elif not event.value and package in self.settings.selected:
            self.settings.selected.remove(package)
        self.status(f"{len(self.settings.selected)} selected · Ctrl+P preview · Ctrl+S save")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        handlers = {
            "preview": self.action_preview,
            "install": self.action_install,
            "save": self.action_save,
            "theme": self.action_cycle_theme,
        }
        handler = handlers.get(event.button.id)
        if handler is not None:
            handler()

    def _selection(self):
        return dict(action="install_selection", packages=selected_packages(self.settings),
                    addons=list(self.settings.container_addons), roles=list(self.settings.athena_roles),
                    engines=list(self.settings.container_engines), kali_tools=list(self.settings.kali_purple_tools),
                    repo_setup_enabled=self.settings.repo_setup_enabled, repo_sources=list(self.settings.repo_sources),
                    configure_flatpak=self.settings.configure_flatpak, nix_scope=self.settings.nix_scope,
                    post_verify=True)

    def _review_items(self):
        data = self._selection()
        from .install import command
        from .repository_runtime import action_plan
        items = []
        packages = data["packages"]
        if packages:
            items += [" ".join(command(self.profile, packages[i:i+48])) for i in range(0, len(packages), 48)]
        repo = action_plan(data["repo_sources"], enabled=data["repo_setup_enabled"],
                           configure_flatpak=data["configure_flatpak"], nix_scope=data["nix_scope"],
                           profile=self.profile, extension=self.extension)
        items += [x["label"] for x in repo["actions"]]
        items += ["DEFERRED " + str(x) for x in repo["deferred"].values()]
        if repo["requires_full_upgrade"]:
            items.append("FULL SYSTEM UPGRADE required before package installation")
        items += ["Athena role: " + x for x in data["roles"]]
        items += ["Kali Purple: " + x for x in data["kali_tools"]]
        items += ["Container addon: " + x for x in data["addons"]]
        items += ["Container engine: " + x for x in data["engines"]]
        return items

    def action_preview(self) -> None:
        try:
            items = self._review_items()
            self.status("Preview: " + "; ".join(items) if items else "Select packages or repositories first.")
        except ValueError as exc:
            self.status("Invalid install: " + str(exc))

    def action_install(self) -> None:
        try:
            items = self._review_items()
        except ValueError as exc:
            self.status("Invalid install: " + str(exc))
            return
        if not items:
            self.status("Select packages or repositories first.")
            return
        self.push_screen(ConfirmInstall(items), self._on_confirmation)

    def _on_confirmation(self, approved: bool) -> None:
        if approved:
            self.exit(result=self._selection())
        else:
            self.status("Installation cancelled. Nothing changed.")

    def action_save(self) -> None:
        try:
            save_settings(self.settings)
            self.status("Saved your private settings.")
        except (ValueError, OSError) as exc:
            self.status("Could not save settings: " + str(exc))

    def action_cycle_theme(self) -> None:
        index = THEMES.index(self.settings.theme)
        self.settings.theme = THEMES[(index + 1) % len(THEMES)]
        self.apply_theme()
        if SECTIONS[self.section] in ("Themes", "Settings"):
            self.query_one("#details Static", Static).update(self.section_text(SECTIONS[self.section]))
        self.status("Theme: " + self.settings.theme + " · Ctrl+S to save")

    def action_refresh(self) -> None:
        self.status("Refreshed. Use Containers tab to view engine status.")

    def action_help(self) -> None:
        self.query_one("#navigation", OptionList).highlighted = SECTIONS.index("Help")

    def action_switch_section(self, index: int) -> None:
        if 0 <= index < len(SECTIONS):
            self.query_one("#navigation", OptionList).highlighted = index
