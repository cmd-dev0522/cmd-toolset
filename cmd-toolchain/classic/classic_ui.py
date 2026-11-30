"""Safe adapter for the *original*, unmodified CMD-CachyOS Textual TUI.

The original application and theme/color-picker files are kept in the sibling
vendored original source in cmd-toolchain/vendor; no old installer is invoked.
This module reuses its actual UI and routes package selections to the current
cmd-toolset core; it never invokes old installer, rice, greeter or shell aliases.
"""
from __future__ import annotations

from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL_ROOT = ROOT / "vendor" / "cmd-cachy-legacy"
ORIGINAL_APP = ORIGINAL_ROOT / "cmdtoolkit" / "tui" / "app.py"

def classic_available() -> bool:
    return ORIGINAL_APP.is_file() and (ORIGINAL_ROOT / "config/packages.json").is_file()

def run_original_classic(profile, extension, settings, *, _test_callback=None):
    if profile.family != "arch":
        raise ValueError("CMD Toolset requires an Arch-based system")
    if not classic_available():
        raise RuntimeError(
            "Original CMD-CachyOS Textual UI source is missing. "
            "Restore the bundled vendor/cmd-cachy-legacy UI source"
        )
    if str(ORIGINAL_ROOT) not in sys.path:
        sys.path.insert(0, str(ORIGINAL_ROOT))
    from textual.css.query import NoMatches
    from textual.widgets import Button, Checkbox, Input, Select, Static, OptionList, ContentSwitcher
    from textual.containers import Vertical, Grid, VerticalScroll
    from cmdtoolkit.tui import app as classic
    # Textual invokes class-specific handlers throughout the MRO, even when
    # the subclass declares on_checkbox_changed. Disable the original stage
    # synchronization handler *in memory only*; the archived source remains
    # unchanged and is still hash-verified. The subclass below handles the
    # selected package/profile widgets without executing legacy stages.
    if not getattr(classic.CmdCachyApp, "_cmd_toolset_safe_checkbox", False):
        def _legacy_checkbox_disabled(self, event):
            return None
        classic.CmdCachyApp.on_checkbox_changed = _legacy_checkbox_disabled
        classic.CmdCachyApp._cmd_toolset_safe_checkbox = True
    if not getattr(classic.CmdCachyApp, "_cmd_toolset_safe_select", False):
        def _legacy_select_disabled(self, event):
            return None
        classic.CmdCachyApp.on_select_changed = _legacy_select_disabled
        classic.CmdCachyApp._cmd_toolset_safe_select = True
    from cmd_toolchain.tui_model import (
        PACKAGE_NAME, PREFIX, THEMES, Settings, save_settings, selected_packages
    )
    from cmd_toolchain.command_aliases import CommandAliasRegistrar
    from cmd_toolchain.profile_view import profile_layout
    from cmd_toolchain.package_inventory import installed_packages, classify, pacman_upgrade_command
    # Add high-contrast dark themes to the original PRESETS dict in memory.
    # The historical theme/color picker source stays byte-for-byte unchanged.
    from cmdtoolkit.tui import themes as original_themes
    theme_dir = Path(__file__).resolve().parent
    if str(theme_dir) not in sys.path:
        sys.path.insert(0, str(theme_dir))
    from more_themes import register_extra_themes
    from upgrade_modal import ConfirmSystemUpgrade
    from addon_modal import ConfirmAddonInstall
    from cmd_toolchain.addon_install import ADDONS, plan_addons
    from cmd_toolchain.catalog_registry import (
        GROUPS, STAGE_IDS, build_groups, records_from_groups, stage_inventory,
        stage_number, plan_extra_key,
    )
    from cmd_toolchain.repository_setup import (
        sources_for, NIX_SCOPES, plan as plan_repo_setup,
    )
    REPO_SOURCES = sources_for(profile, extension)
    GARUDA_ENABLED = "garuda" in dict(REPO_SOURCES)
    from cmd_toolchain.cyber_roles import ROLE_IDS, ROLE_LABELS, plan_roles
    from cmd_toolchain.kali_purple import (
        load_manifest, plan as kali_plan, GROUPS as KALI_GROUPS,
        configured_repos, source_installed,
    )
    from cmd_toolchain.kali_picker import picker_page
    from cmd_toolchain.kali_display import category_heading, format_tool
    from shutil import which
    register_extra_themes(original_themes)
    from cmd_toolchain.container_engines import MODES, read_config, write_config, mode_status
    from cmd_toolchain.tui_textual import ConfirmInstall

    def classic_banner(prefix: str | None, alias: str | None) -> str:
        # Keep the original Textual style; customize only the renamed heading.
        prefix = (prefix or "cmd").strip() or "cmd"
        displayed = alias or (prefix + "-cmd" if prefix != "cmd" else "cmd-toolset")
        return f"{displayed}  ::  {prefix.upper()} Toolset"

    classic.toolkit_banner = classic_banner

    class OriginalCmdToolsetApp(classic.CmdCachyApp):
        """Source-exact old TUI, with installation and rice explicitly fenced."""

        TITLE = "cmd-toolset"
        SUB_TITLE = "Arch system management console"
        # The rice tab and rice stages live in a separate experimental project.
        RICE_STAGES = ()
        STAGE_CHECKBOXES = tuple(
            name for name in classic.CmdCachyApp.STAGE_CHECKBOXES
            if not name.startswith("hyprland_")
        )
        EDITABLE_COMPONENTS = (
            "desktop-cosmic", "desktop-hyprland",
            "server-sway", "server-labwc", "server-lxqt", "server-i3",
        )
        # Seven Apps and Tools subviews. Games uses a dynamically mounted
        # page; no extra sidebar command and no changes to legacy TUI sources.
        PACKAGE_GROUP_NAMES = (*classic.CmdCachyApp.PACKAGE_GROUP_NAMES, "games")
        APP_SUBCATEGORIES = tuple((label, key) for key, label in GROUPS)
        # Visible group shortcuts make Games discoverable without opening the
        # legacy dropdown. Keep all seven groups under the ONE Curated Apps page.
        CSS = classic.CmdCachyApp.CSS + """
        #curated-group-shortcuts {
            layout: grid;
            grid-size: 4;
            grid-gutter: 0 1;
            height: auto;
            margin: 0 1;
        }
        #curated-group-shortcuts Button {
            width: 100%;
            height: 1;
            min-height: 1;
            padding: 0 1;
            border: none;
            background: $cmd-surface;
            color: $cmd-muted;
            content-align: center middle;
        }
        #curated-group-shortcuts Button.curated-selected {
            background: $cmd-selection;
            color: $cmd-selection-text;
            text-style: bold;
        }
        """
        SERVICE_FEATURES = ("pixi", "mise")
        REPO_WIDGETS = {
            "chaotic_aur": "feature-chaotic_aur",
            "athena_blackarch": "feature-athena",
            "garuda": "feature-garuda",
            "paru": "feature-paru",
            "yay": "feature-yay",
            "flatpak": "feature-flatpak",
            "nix": "repo-nix",
        }
        HIDDEN_APP_TABS = ("tab-development", "tab-system", "tab-apps",
                           "tab-media", "tab-server")
        ENGINE_OPTIONS = (
            ("Kiri + Docker + Podman (independent; Docker API = Docker)", "kiri+docker+podman"),
            ("Kiri + Docker == Podman (Kiri separate; Podman replaces Docker)", "kiri+docker==podman"),
            ("Kiri + Podman (no Docker)", "kiri+podman"),
            ("Kiri == Docker + Podman (Kiri replaces Docker; Podman separate)", "kiri==docker+podman"),
        )

        def build_package_groups(self):
            # One declarative catalog drives Curated Apps, security, CLI and
            # stage-numbered summary; extension JSON is validated before load.
            return build_groups(
                self.package_catalog,
                ROOT / "cmd_toolchain/data/catalog_extensions",
            )

        def discover_stages(self):
            # Do not instantiate or discover any old installers (rice included).
            # Fake stage metadata retains the original widgets and stage review.
            sections = tuple(
                dict.fromkeys(
                    item for _, names in self.STAGE_GROUPS
                    for item in names
                    if not item.startswith("hyprland_")
                )
            )
            self.hyprland_inventory = None
            return [
                SimpleNamespace(
                    name=name,
                    label=name.replace("_", " ").title(),
                    tui_category="Core",
                    order=index,
                ) for index, name in enumerate(sections)
            ]

        def __init__(self, original_root: Path, user_settings: Settings):
            self.user_settings = user_settings
            self._kali_manifest = load_manifest()
            self._kali_catalog = {row["id"]: row for row in self._kali_manifest["tools"]}
            self._kali_selected = set(user_settings.kali_purple_tools)
            self._kali_current = (user_settings.kali_purple_tools[0]
                                  if user_settings.kali_purple_tools else
                                  self._kali_manifest["tools"][0]["id"])
            self._kali_summary_current = self._kali_current
            self._kali_page = 0
            self._kali_summary_page = 0
            self._kali_group_current = "all"
            self._kali_summary_group_current = "all"
            self._kali_row_tools = {"kali": {}, "summary-kali": {}}
            self._kali_row_rendered_state = {"kali": {}, "summary-kali": {}}
            # One read-only provider lookup, and at most three receipt checks.
            # No network checks or package installation during TUI rendering.
            self._kali_repos = configured_repos()
            self._kali_nix_available = which("nix") is not None
            self._kali_source_receipts = {
                row["id"]: source_installed(row)
                for row in self._kali_manifest["tools"] if row.get("recipe")
            }
            super().__init__(original_root)
            self.catalog_records = records_from_groups(self.package_groups)
            self.catalog_by_stage = stage_inventory(self.catalog_records)
            self._summary_pkg_mirrors = {}
            self._summary_special_controls = {}
            self._summary_metadata = {}
            self._full_summary_mounted = False
            self._summary_loaded_stages = set()
            self._summary_stage_load_order = []
            self._summary_extra_state = set(user_settings.summary_extras)
            self._summary_max_loaded_stages = 4
            self._theme_cached_preset = None
            # Preserve the original sidebar/layout, removing the unfinished
            # rice page from the selection/navigation.
            if "tab-hyprland" in self.TAB_IDS:
                position = self.TAB_IDS.index("tab-hyprland")
                for field in ("TAB_IDS", "MENU_NAMES", "menu_labels"):
                    entries = getattr(self, field)
                    setattr(self, field, tuple(
                        item for idx, item in enumerate(entries) if idx != position
                    ))
            # Keep the old sidebar navigation/layout but present its 24-stage
            # read-only page as a searchable, editable planning summary.
            if "tab-stages" in self.TAB_IDS:
                index = self.TAB_IDS.index("tab-stages")
                labels = list(self.menu_labels)
                labels[index] = "summary"
                self.menu_labels = tuple(labels)
                menu = list(self.MENU_NAMES)
                menu[index] = "summary"
                self.MENU_NAMES = tuple(menu)
            # Replace the six old top-level command categories with one
            # curated apps category. Original tabs remain mounted as
            # selectable subviews, so historical package IDs and selections
            # continue to work. Server desktop sessions stay in Profile.
            remove = set(self.HIDDEN_APP_TABS)
            fields = {
                "TAB_IDS": list(self.TAB_IDS),
                "MENU_NAMES": list(self.MENU_NAMES),
                "menu_labels": list(self.menu_labels),
            }
            keep = [i for i, tab in enumerate(fields["TAB_IDS"]) if tab not in remove]
            for field, entries in fields.items():
                setattr(self, field, tuple(entries[i] for i in keep))
            app_index = self.TAB_IDS.index("tab-cli")
            menu = list(self.MENU_NAMES)
            menu[app_index] = "curated-apps"
            self.MENU_NAMES = tuple(menu)
            labels = list(self.menu_labels)
            labels[app_index] = "curated apps"
            self.menu_labels = tuple(labels)
            self._app_subview = "cli"
            self._changing_app_subview = False
            self._server_widget_canonicals = {}
            for name in self.SERVICE_FEATURES:
                self.base.features[name] = name in user_settings.service_features
            self.base.command_prefix = user_settings.prefix
            self.base.command_phrase = user_settings.display_alias
            self.base.profile = user_settings.profile
            self.base.display_mode = user_settings.display_mode
            self.base.desktop_components = tuple(user_settings.desktop_components)
            self.base.server_wayland_components = tuple(
                item for item in user_settings.server_components if item in ("sway", "labwc")
            )
            self.base.server_x11_components = tuple(
                item for item in user_settings.server_components if item in ("lxqt", "i3")
            )
            selected = set(selected_packages(user_settings))
            self._plan_only_catalog_ids = {}
            # The historical catalog selected most software by default.
            # Opt-in instead, so an accidental installation never installs
            # dozens of packages.
            for group in self.PACKAGE_GROUP_NAMES:
                for entries in self.package_groups[group].values():
                    for section, entry in entries:
                        candidates = entry.get("candidates", [])
                        candidate = candidates[0] if candidates else None
                        name = self.base.package_key(section, entry)
                        if candidate:
                            self.base.package_selections[name] = candidate in selected
                        else:
                            token = plan_extra_key("image", entry.get("name"))
                            self._plan_only_catalog_ids[
                                self.package_widget_id(section, entry)] = token
                            self.base.package_selections[name] = (
                                token in user_settings.summary_extras)

            self.selected_for_install: list[str] = []
            self.package_versions = installed_packages()
            self.base.stages.update(user_settings.stage_selections)
            # The old archive defaulted Incus/Distrobox to ON. Optional
            # installs are opt-in; do not inherit those implicit defaults.
            for addon in ADDONS:
                self.base.stages[addon] = addon in user_settings.container_addons
            self.saved_engine_result = {
                "mode": read_config()["mode"], "saved": False,
                "applied_to_services": False,
            }

        def _find_widget(self, selector):
            """Fast exact-ID existence check; preserve Textual's cache/invalidation."""
            try:
                return self.query_one(selector)
            except NoMatches:
                return None

        def refresh_profile_controls(self):
            if not self._find_widget("#profile"):
                return  # Ignore late Textual teardown events.
            profile_select = self.query_one("#profile", Select)
            display_select = self.query_one("#display-mode", Select)
            layout = profile_layout(str(profile_select.value), str(display_select.value))
            profile_select.disabled = False
            display_select.disabled = False  # hidden, rather than greyed out on Desktop
            self.query_one("#container-mode", Select).disabled = False
            self.query_one("#theme-preset", Select).disabled = False
            # Hide the old Desktop group entirely on Server. This is the
            # actual original Textual group, not a second static mock.
            desktop_group = self.query_one("#desktop-cosmic", Checkbox).parent.parent
            desktop_group.display = layout["desktop_visible"]
            self.query_one("#display-mode", Select).parent.display = layout["server_display_visible"]
            if self._find_widget("#server-plan-sessions") and self._find_widget("#server-session-help") and self._find_widget("#plan-server-sway"):
                server_group = self.query_one("#server-plan-sessions", Vertical)
                server_group.display = layout["server_sessions_visible"]
                self.query_one("#server-session-help", Static).update(layout["server_help"])
                for name in ("sway", "labwc", "lxqt", "i3"):
                    box = self.query_one("#plan-server-" + name, Checkbox)
                    box.display = name in layout["server_session_options"]
                    box.disabled = name not in layout["server_session_options"]
            # Preserve all four server choices across mode switches. No
            # unavailable option is discarded simply because it is hidden.
            for widget in self.query(Select):
                if (widget.id not in ("profile", "display-mode", "container-mode", "theme-preset")
                    and widget.id not in ("apps-tools-view", "repo-nix-scope",
                                          "kali-group", "kali-tool", "kali-page")
                    and not widget.id.startswith("summary-")):
                    if not widget.disabled:
                        widget.disabled = True
            for widget in self.query(Checkbox):
                if (not widget.id or widget.id.startswith("pkg-")
                        or widget.id.startswith("summary-")):
                    continue
                if widget.id in ("desktop-cosmic", "desktop-hyprland"):
                    widget.disabled = not layout["desktop_visible"]
                elif widget.id.startswith("plan-server-"):
                    continue  # visibility and state managed above
                elif widget.id.startswith("review-"):
                    widget.disabled = False  # editable saved summary, never executed
                elif widget.id in {"stage-incus", "stage-vmware", "stage-distrobox",
                                    "stage-dockhand", "stage-podman", "stage-kiri"}:
                    widget.disabled = False  # independent optional installations
                elif widget.id.startswith("athena-role-") or widget.id=="kali-toggle":
                    widget.disabled = False  # Athena role preferences are opt-in
                elif widget.id in {"feature-pixi", "feature-mise"}:
                    widget.disabled = False  # configurable service/developer plans
                elif widget.id == "feature-nix":
                    widget.disabled = True
                    widget.display = False  # Nix is managed only in repositories
                elif widget.id.startswith("stage-") and widget.id.removeprefix("stage-") in STAGE_IDS:
                    widget.disabled = False  # editable saved plan, NOT legacy execution
                elif widget.id.startswith(("summary-pkg-", "summary-role-", "summary-repo-")):
                    widget.disabled = False
                elif widget.id == "stage-repositories":
                    widget.disabled = False
                elif widget.id == "feature-garuda" and not GARUDA_ENABLED:
                    widget.value = False
                    widget.display = False
                    widget.disabled = True
                elif widget.id in self.REPO_WIDGETS.values() or widget.id == "stage-flathub":
                    widget.disabled = not self.checkbox("#stage-repositories")
                elif widget.id.startswith("serverpkg-"):
                    widget.disabled = False
                else:
                    widget.disabled = True  # old rice, stage and daemon switches remain inert

        def _engine_status_text(self):
            selected = str(self.query_one("#container-mode", Select).value)
            if selected not in MODES:
                return "Select one of the four Kiri/Docker/Podman modes."
            info = mode_status(selected)
            lines = [
                "Configured mode (save to stage; never replaces running daemons): " + selected,
                "Docker API compatibility: " + str(info["docker_api_provider"] or "none"),
            ]
            for engine in info["enabled"]:
                status = info["engines"][engine]
                lines.append(engine.upper() + ": " + status["status"] + " — " + status["socket"])
                lines.extend("  " + step for step in status.get("recovery_steps", ()))
            lines.append("Engine mode controls API routing, not installation. "
                         "Kiri on Arch uses reviewed AUR packages.")
            lines.append("Selecting a replacement mode does NOT migrate Docker containers or volumes.")
            return "\n".join(lines)

        def _update_engine_status(self):
            try:
                text = self._engine_status_text()
            except (OSError, ValueError) as error:
                text = "Engine inspection unavailable: " + str(error)
            try:
                self.query_one("#engine-health", Static).update(text)
            except Exception:
                pass

        async def on_mount(self):
            # Textual mounts children asynchronously. The original on_mount
            # reads every package checkbox immediately: await the Games pane
            # first to prevent occasional NoMatches and missing selections.
            games_mount=self._mount_games_catalog()
            if games_mount is not None:
                await games_mount
            super().on_mount()
            select = self.query_one("#container-mode", Select)
            self._building = True
            try:
                select.set_options(self.ENGINE_OPTIONS)
                select.value = read_config()["mode"]
            finally:
                self._building = False
            select.parent.mount(Static("Kiri/Docker/Podman engine readiness", id="engine-health", classes="hint"))
            self.call_after_refresh(self._update_engine_status)
            self.query_one("#tab-containers .pane-scroll").mount(
                Static("Incus, Distrobox, VMware and Dockhand can be selected independently "
                       "of the chosen Docker/Podman/Kiri coexistence mode. "
                       "F5 installs supported selections after typed confirmation.",
                       classes="hint", id="addon-install-status")
            )
            self.call_after_refresh(self._update_addon_status)
            self._mount_apps_tools_subcategories()
            self._mount_container_engine_controls()
            self.query_one("#feature-nix", Checkbox).display = False
            self._mount_repository_setup()
            # Athena roles are selection-only until upstream cyber-toolkit and
            # explicitly reviewed repositories are available. No repo changes.
            security_scroll = self.query_one("#tab-security .pane-scroll")
            security_scroll.mount(Vertical(
                Static("Athena Cyber Security Roles (optional)", classes="heading"),
                Static("Choose any of Athena's 12 cybersecurity tool profiles. "
                       "Ctrl+S saves per-user selections only; no repositories "
                       "or system packages are changed.", classes="hint"),
                Grid(*(
                    classic.NavigationCheckbox(
                        ROLE_LABELS[role],
                        value=role in self.user_settings.athena_roles,
                        id="athena-role-" + role,
                    ) for role in ROLE_IDS
                ), classes="checks"),
                Static("F5 automatically adds Athena + BlackArch repositories, "
                       "installs cyber-toolkit (with an Arch FULL SYSTEM UPGRADE) "
                       "and then selected roles, ONLY after typed APPLY. "
                       "The headless CLI uses the same install-selected backend.",
                       classes="hint", id="athena-role-status"),
                Static("athena@cmd:~$ :roles plan\n"
                       "athena@cmd:~$ :roles install\n"
                       "athena@cmd:~$ :roles install APPLY  # repo + cyber-toolkit + roles\n"
                       "F5 installs selected roles together with packages/addons (typed APPLY).",
                       classes="hint", id="athena-role-console"),
                id="athena-roles-panel", classes="group",
            ))
            self.call_after_refresh(self._refresh_athena_roles)
            self._mount_kali_selector()
            # Put the four original server session choices into the Profile
            # workflow rather than leaving them locked on a different page.
            # Keep the old server panel read-only for compatibility.
            profile_scroll = self.query_one("#tab-profile .pane-scroll")
            server_plan = Vertical(
                Static("Server desktop sessions", classes="heading"),
                Static("Select a server display mode above.", id="server-session-help", classes="hint"),
                Grid(
                    classic.NavigationCheckbox(
                        "Sway", value="sway" in self.user_settings.server_components,
                        id="plan-server-sway"
                    ),
                    classic.NavigationCheckbox(
                        "labwc", value="labwc" in self.user_settings.server_components,
                        id="plan-server-labwc"
                    ),
                    classic.NavigationCheckbox(
                        "LXQt", value="lxqt" in self.user_settings.server_components,
                        id="plan-server-lxqt"
                    ),
                    classic.NavigationCheckbox(
                        "i3", value="i3" in self.user_settings.server_components,
                        id="plan-server-i3"
                    ),
                    classes="checks",
                ),
                id="server-plan-sessions", classes="group",
            )
            profile_scroll.mount(server_plan)
            self.call_after_refresh(self.refresh_profile_controls)
            # Add an editable stage summary and a live search bar. This
            # section only stores per-user plans, never invokes old installers.
            stage_scroll = self.query_one("#tab-stages .pane-scroll")
            stage_scroll.mount(
                Static("Stage summary (configuration only): no legacy stage or rice executor will run.",
                       classes="hint", id="stage-summary-count"),
                Input(placeholder="/ search every stage, package, tool or setting...",
                      id="stage-search", classes="catalog-search", compact=True),
                before=0,
            )
            self.call_after_refresh(self._refresh_stage_summary)
            # Highlight installed packages using local pacman inventory.
            # A green check is an observed installed package/version, not a
            # network-based claim that a newer version is available.
            package_boxes = {box.id: box for box in self.query(Checkbox) if box.id}
            for group in self.PACKAGE_GROUP_NAMES:
                for entries in self.package_groups[group].values():
                    for section, entry in entries:
                        candidates = entry.get("candidates", ())
                        if not candidates:
                            continue
                        name = candidates[0]
                        checkbox_id=self.package_widget_id(section, entry)
                        # Games is dynamically mounted in a ContentSwitcher:
                        # its rows can be queued until the next refresh.
                        # Their initial labels already include the status.
                        box = package_boxes.get(checkbox_id)
                        if group=="games" or box is None:
                            continue
                        if name in self.package_versions:
                            box.label = str(box.label) + "   ✓ INSTALLED " + self.package_versions[name]
                            box.styles.color = "#93f5c9"
                            box.styles.text_style = "bold"
                        else:
                            box.label = str(box.label) + "   ○ NOT INSTALLED"
                            box.styles.color = "#b9cbd8"
            # Mount the full catalog when summary is opened (responsive startup).
            for widget in self.query(Button):
                if widget.id and widget.id.startswith("rice-"):
                    widget.disabled = True
            profile_tab = self.query_one("#tab-profile")
            profile_tab.mount(Static(
                "Profile settings are editable and saved per-user. "
                "Desktop/server deployment stages remain disabled until their "
                "new installers are validated.", classes="hint", id="profile-safety"
            ))
            self.query_one("#hotkeys", Static).update(
                "1–9/0 sections  j/k navigate  / search  Tab focus  Space select  "
                ": commands  ^S save  F5 install  ^Q quit"
            )
            for line in self.query(Static):
                source = str(line.render())
                if "Save registers commands in" in source:
                    line.update("Save registers per-user aliases in ~/.local/bin for Fish, Bash and Zsh. Permanent commands remain available.")
                elif "Command prefix (yaya" in source:
                    line.update("Prefix: yaya-toolset, yaya-cachy, yaya-cmd (+ their -cli commands)")
                elif "Save only writes the selected options" in source:
                    line.update("Legacy rice/stage execution is disabled. Only explicitly selected packages can install.")
                elif "Stages execute in order" in source:
                    line.update("Original stage review is read-only; use cmd-toolset-cli for supported installation commands.")
                elif "Only cmd-cachy TUI uses these colors" in source:
                    line.update("The original color picker and dark themes apply only to this Textual interface.")
                elif "Choose a desktop, server, or custom installation" in source:
                    line.update("Choose Desktop, Server, or Custom. These are editable saved plans, not immediate installations.")
                elif "These packages follow the group switches above" in source:
                    line.update("Incus, Distrobox, VMware and Dockhand are independent options. F5 installs available selections after confirmation.")
                elif "Athena / BlackArch and security stage controls" in source:
                    line.update("Python/Odoo SAST, secrets, dependencies and host security — optional packages, no services enabled automatically.")
                elif "Server tool categories" in source:
                    line.update("Server Tools — optional applications; the desktop sessions are configured in Profile.")
            self.query_one("#status", Static).update(
                "CMD TOOLSET ARCH CONSOLE | Only selected packages install; "
                "non-package stages are read-only"
            )

        def _mount_repository_setup(self):
            """Rebuild the repository plan from private user preferences.

            The obsolete installer switches do not execute; only the explicit
            per-user plan is saved by Ctrl+S. No signing keys or repos touched.
            """
            group = self.query_one("#stage-repositories", Checkbox).parent
            self._building = True
            try:
                gate = self.query_one("#stage-repositories", Checkbox)
                gate.value = self.user_settings.repo_setup_enabled
                for key, label in REPO_SOURCES:
                    if key == "nix":
                        continue
                    box = self.query_one("#" + self.REPO_WIDGETS[key], Checkbox)
                    box.label = label
                    box.value = key in self.user_settings.repo_sources
                flatpak = self.query_one("#stage-flathub", Checkbox)
                flatpak.label = "Configure Flatpak"
                flatpak.value = self.user_settings.configure_flatpak
                self.query_one("#review-repositories", Checkbox).value = gate.value
                self.query_one("#review-flathub", Checkbox).value = flatpak.value
            finally:
                self._building = False
            if not GARUDA_ENABLED:
                garuda = self.query_one("#feature-garuda", Checkbox)
                garuda.value = False
                garuda.disabled = True
                garuda.display = False
            # The original two-column Grid pushed the Nix selector into a
            # neighboring cell. Keep the repository options in one CLI-style
            # vertical list; put Nix and its scope in their own Vertical.
            group.styles.grid_size_columns = 1
            ordered = ("stage-repositories", "feature-chaotic_aur",
                       "feature-athena", "feature-garuda", "feature-paru",
                       "feature-yay", "feature-flatpak", "stage-flathub")
            for previous, current in zip(ordered, ordered[1:]):
                group.move_child(self.query_one("#" + current, Checkbox),
                                 after=self.query_one("#" + previous, Checkbox))
            # Keep Nix in exactly the same Grid and column as the other
            # package managers. The scope selector is a separate sibling
            # BELOW the grid, not a nested .group with added padding.
            group.mount(
                classic.NavigationCheckbox(
                    "Nix", value="nix" in self.user_settings.repo_sources,
                    id="repo-nix",
                ), after=self.query_one("#stage-flathub", Checkbox)
            )
            group.parent.mount(
                Static("Nix installation scope (choose one)",
                       id="repo-nix-label", classes="hint"),
                Select([("Single user", "single-user"),
                        ("Multi user", "multi-user")],
                       value=self.user_settings.nix_scope,
                       allow_blank=False, compact=True, id="repo-nix-scope"),
                after=group,
            )
            group.parent.mount(
                Static("Ctrl+S saves repository preferences; F5 opens a detailed "
                       "repository + package review. Only typed APPLY can alter "
                       "signing keys, pacman.conf, remotes or Nix setup.",
                       id="repo-setup-help", classes="hint")
            )
            self.call_after_refresh(self._refresh_repository_setup)

        def selected_repo_sources(self):
            return [name for name, _ in REPO_SOURCES
                    if self._find_widget("#" + self.REPO_WIDGETS[name])
                    and self.query_one("#" + self.REPO_WIDGETS[name], Checkbox).value]

        def _refresh_repository_setup(self):
            if not self._find_widget("#stage-repositories"):
                return
            enabled = self.query_one("#stage-repositories", Checkbox).value
            selections = self.selected_repo_sources()
            for name, _ in REPO_SOURCES:
                key = self.REPO_WIDGETS[name]
                if self._find_widget("#" + key):
                    box = self.query_one("#" + key, Checkbox)
                    box.display = enabled
                    box.disabled = not enabled
            flatpak = self.query_one("#stage-flathub", Checkbox)
            flatpak.display = enabled and "flatpak" in selections
            flatpak.disabled = not flatpak.display
            for key in ("repo-nix-label", "repo-nix-scope"):
                if self._find_widget("#" + key):
                    box = self.query_one("#" + key)
                    box.display = enabled and "nix" in selections
                    box.disabled = not box.display
            if self._find_widget("#repo-setup-help"):
                plan = plan_repo_setup(
                    selections, enabled=enabled,
                    configure_flatpak=flatpak.value and "flatpak" in selections,
                    nix_scope=(str(self.query_one("#repo-nix-scope", Select).value)
                               if str(self.query_one("#repo-nix-scope", Select).value)
                               in NIX_SCOPES else self.user_settings.nix_scope),
                )
                self.query_one("#repo-setup-help", Static).update(
                    f"repo setup: {'enabled' if enabled else 'disabled'} | "
                    f"{plan['selected_count']} selected | preview: cmd-toolset-cli repo-setup plan\n"
                    "Ctrl+S: preferences only | F5: review repository actions + full upgrade"
                )

        def _curated_group_count(self, group):
            if group == "server":
                return sum(
                    1 for cats in self.package_groups.values()
                    for entries in cats.values() for _, entry in entries
                    if entry.get("server_category")
                )
            return sum(
                len(entries) for entries in self.package_groups[group].values()
            )

        GAME_CATEGORY_ORDER=(
            "launchers", "compatibility", "performance",
            "emulation", "controllers", "bundles",
        )

        def _mount_games_catalog(self):
            """Mount Games before the original handlers scan package rows."""
            if self._find_widget("#tab-games"):
                return None
            groups=[]
            ordered=sorted(
                self.package_groups["games"].items(),
                key=lambda pair: (
                    self.GAME_CATEGORY_ORDER.index(pair[0])
                    if pair[0] in self.GAME_CATEGORY_ORDER
                    else len(self.GAME_CATEGORY_ORDER), pair[0]))
            for category, entries in ordered:
                boxes=[]
                for section, entry in entries:
                    wid=self.package_widget_id(section,entry)
                    target=entry["candidates"][0]
                    label=f"{entry['name']}    ({target})"
                    self.package_labels[wid]=label.casefold()+" "+category
                    is_installed=target in self.package_versions
                    if is_installed:
                        label += "   ✓ INSTALLED " + self.package_versions[target]
                    else:
                        label += "   ○ NOT INSTALLED"
                    box=classic.NavigationCheckbox(
                        label,
                        value=self.base.package_enabled(section,entry),
                        id=wid,
                    )
                    if is_installed:
                        box.styles.color="#93f5c9"
                        box.styles.text_style="bold"
                    boxes.append(box)
                groups.append(Vertical(
                    Static(
                        f"  {category.upper().replace('_',' ')}  / "
                        f"{len(boxes)} gaming tools",classes="heading",
                        id=f"games-heading-{category}"),
                    Grid(*boxes,classes="pkg-checks"),
                    id=f"cat-games-{category}",classes="group",
                ))
            # ContentSwitcher.mount() leaves dynamically added children visible
            # outside their selected page. add_content() initializes display=False
            # so Games can appear only when current == "tab-games".
            return self.query_one("#tabs",ContentSwitcher).add_content(
                Vertical(
                    VerticalScroll(
                        Static("Games / Steam, Proton, launchers, gaming "
                               "runtimes and performance tools. Select "
                               "individual packages and Ctrl+S to save.",
                               classes="catalog-help"),
                        Input(placeholder="/ search gaming tools (Steam, Proton, "
                              "Lutris, MangoHud, RetroArch...)",
                              id="package-search-games",
                              classes="catalog-search",compact=True),
                        Static(
                            "Showing 24 of 24 gaming packages.",
                            id="games-filter-count",classes="hint",markup=False),
                        Static(
                            "Valve Proton is installed/updated by Steam Play. "
                            "For custom GE-Proton, install ProtonUp-Qt or "
                            "ProtonPlus and select a compatibility build.",
                            classes="hint",markup=False),
                        Static(
                            "On CachyOS, prefer Proton-CachyOS SLR, not "
                            "the experimental native runner. Steam requires "
                            "[multilib] and matching 32-bit GPU libraries. "
                            "CachyOS gaming meta installs a broad dependency set.",
                            classes="hint",markup=False),
                        *groups,classes="pane-scroll",
                    ),id="tab-games",classes="section-pane",
                )
            )

        def filter_package_list(self, group: str, value: str) -> None:
            """Use the standard checkbox search with accurate Games counts."""
            if group!="games":
                return super().filter_package_list(group,value)
            if not self._find_widget("#tab-games"):
                return
            query=value.strip().casefold()
            total=0
            shown=0
            for category, entries in self.package_groups["games"].items():
                category_matches=0
                for section, entry in entries:
                    widget_id="#"+self.package_widget_id(section,entry)
                    if not self._find_widget(widget_id):
                        continue
                    checkbox=self.query_one(widget_id,Checkbox)
                    visible=not query or query in self.package_labels[
                        checkbox.id]
                    if checkbox.display != visible:
                        checkbox.display=visible
                    category_matches+=int(visible)
                    total+=1
                container=self.query_one(
                    "#cat-games-"+category,Vertical)
                if container.display != (category_matches>0):
                    container.display=category_matches>0
                heading=self.query_one(
                    "#games-heading-"+category,Static)
                caption=(f"  {category.upper().replace('_',' ')}  / "
                         f"{category_matches} matching"
                         if query else
                         f"  {category.upper().replace('_',' ')}  / "
                         f"{len(entries)} gaming tools")
                heading.update(caption)
                shown+=category_matches
            self.query_one("#games-filter-count",Static).update(
                f"Showing {shown} of {total} gaming packages"
                + (f" matching '{value.strip()}'." if query else ".")
                + ("  No matches; clear search to view all." if not shown else "")
            )
            self.query_one("#status",Static).update(
                f"GAMES / {shown} matching | Ctrl+S saves choices; "
                "F5 previews installation."
            )

        def _mount_apps_tools_subcategories(self):
            # Keep legacy catalog sections intact and accessible through a
            # persistent curated apps group selector and command aliases.
            # ONE persistent dropdown above the ContentSwitcher, so its
            # selected value remains synchronized while any of the six
            # original package tabs is displayed. Avoid six independent
            # dropdowns with stale selections and mount-time Changed events.
            self.query_one("#main").mount(
                Grid(*(
                    Button(label, id="curated-group-" + key, compact=True)
                    for label, key in self.APP_SUBCATEGORIES
                ), id="curated-group-shortcuts"),
                Select(list(self.APP_SUBCATEGORIES),
                       value="cli", allow_blank=False, compact=True,
                       id="apps-tools-view"),
                Static("Select a group above, then edit its package checkboxes. "
                       "All groups and stages are also searchable in summary.",
                       id="curated-apps-count", classes="catalog-help"),
                before=self.query_one("#tabs", ContentSwitcher),
            )
            self.query_one("#curated-group-shortcuts", Grid).display = False
            self.query_one("#apps-tools-view", Select).display = False
            self.query_one("#curated-apps-count", Static).display = False
            server_panel = self.query_one("#tab-server .pane-scroll")
            for child in server_panel.query(".group"):
                child.display = False  # profile/server flags remain in Profile
            server_apps = []
            for group in self.PACKAGE_GROUP_NAMES:
                for category, entries in self.package_groups[group].items():
                    for section, entry in entries:
                        if not entry.get("server_category"):
                            continue
                        pkg_id = self.package_widget_id(section, entry)
                        new_id = "serverpkg-" + pkg_id
                        if any(w.id == new_id for w in server_apps):
                            continue
                        src = self.query_one("#" + pkg_id, Checkbox)
                        target_package = (entry.get("candidates") or [None])[0]
                        shown_label = str(src.label)
                        if target_package in self.package_versions:
                            shown_label += "  ✓ INSTALLED " + self.package_versions[target_package]
                        else:
                            shown_label += "  ○ NOT INSTALLED"
                        child = classic.NavigationCheckbox(
                            shown_label, value=src.value, id=new_id
                        )
                        if entry.get("candidates") and entry["candidates"][0] in self.package_versions:
                            child.styles.color = "#93f5c9"
                            child.styles.text_style = "bold"
                        self._server_widget_canonicals[new_id] = pkg_id
                        server_apps.append(child)
            server_panel.mount(
                Vertical(
                    Static("Server Tools — select packages for installation",
                           classes="heading"),
                    Input(placeholder="Search server tools", id="server-tools-search",
                          classes="catalog-search", compact=True),
                    Grid(*server_apps, classes="pkg-checks"),
                    id="server-apps-tools", classes="group",
                )
            )
            self.call_after_refresh(self.refresh_profile_controls)

        def _select_app_subcategory(self, group):
            if group not in dict((value, label) for label, value in self.APP_SUBCATEGORIES):
                return
            self._app_subview = group
            if self._find_widget("#curated-group-shortcuts"):
                for _, key in self.APP_SUBCATEGORIES:
                    button = self.query_one("#curated-group-" + key, Button)
                    button.set_class(key == group, "curated-selected")
            if self._find_widget("#apps-tools-view"):
                field = self.query_one("#apps-tools-view", Select)
                if str(field.value) != group:
                    field.value = group
            switcher = self.query_one("#tabs", ContentSwitcher)
            switcher.current = "tab-" + group
            label = dict(GROUPS)[group]
            count = self._curated_group_count(group)
            self.query_one("#curated-apps-count", Static).update(
                f"curated apps > {label} | {count} catalog packages | "
                "Space=select  /=search  Ctrl+S=save  :plan=preview"
            )
            self.query_one("#section-heading", Static).update(
                f"  /curated apps  /{label}  [{count}]"
            )
            self.query_one("#status", Static).update(
                f"curated apps / {label} | {count} tools and apps | Ctrl+S save"
            )

        def action_next_section(self):
            nav = self.query_one("#nav", OptionList)
            self.switch_section(((nav.highlighted or 0) + 1) % len(self.TAB_IDS))

        def action_previous_section(self):
            nav = self.query_one("#nav", OptionList)
            self.switch_section(((nav.highlighted or 0) - 1) % len(self.TAB_IDS))

        def on_option_list_option_highlighted(self, event):
            # Curated subpages (including Games) are not sidebar commands.
            # The original handler compares the physical content tab with
            # tab-cli and can re-enter Curated Apps on a stale nav event.
            if self._building or event.option_list.id != "nav":
                return
            if event.option_index is None:
                return
            active = self.query_one("#tabs", ContentSwitcher).current
            selected = self.TAB_IDS[event.option_index]
            if selected == "tab-cli" and active == "tab-" + self._app_subview:
                return
            if active != selected:
                self.switch_section(event.option_index)

        def switch_section(self, index):
            # Hide the curated-only controls before the parent changes tabs.
            # They live above the switcher, outside individual tab panes.
            on_catalog = self.TAB_IDS[index] == "tab-cli"
            if self._find_widget("#apps-tools-view"):
                self.query_one("#curated-group-shortcuts", Grid).display = on_catalog
                self.query_one("#apps-tools-view", Select).display = on_catalog
                self.query_one("#curated-apps-count", Static).display = on_catalog
            super().switch_section(index)
            if on_catalog:
                self._select_app_subcategory(self._app_subview)
            elif self.TAB_IDS[index] == "tab-stages":
                self.query_one("#section-heading", Static).update(
                    "  /summary     24 numbered stages + all tools/apps/packages"
                )
                if not self._full_summary_mounted:
                    self._full_summary_mounted = True
                    self._mount_full_summary()

        def action_search_packages(self):
            active = self.query_one("#tabs", ContentSwitcher).current
            section = active.removeprefix("tab-")
            if section == "stages":
                self.set_focus(self.query_one("#stage-search", Input))
            elif section == "server":
                self.set_focus(self.query_one("#server-tools-search", Input))
            elif section in ("cli", "development", "system", "apps", "media", "games", "security"):
                self.set_focus(self.query_one(f"#package-search-{section}", Input))
            else:
                self.switch_section(self.TAB_IDS.index("tab-cli"))
                self.set_focus(self.query_one("#package-search-cli", Input))

        def _filter_server_tools(self):
            value = self.query_one("#server-tools-search", Input).value.casefold().strip()
            for field in self.query("#server-apps-tools Checkbox"):
                field.display = not value or value in str(field.label).casefold()

        def apply_theme_palette(self, preset, palette):
            """Avoid re-registering the custom theme on every preset choice.

            The old handler re-registered a dynamically generated 'custom'
            CSS theme on every change, including preset-to-preset switches,
            then refreshed every color field even when already identical.
            With Summary's large widget tree this caused synchronous restyles.
            """
            from cmdtoolkit.tui.themes import (
                validate_palette, textual_theme,
            )
            clean = validate_palette(palette)
            active = ("cmd-" + preset)
            if (preset == self.theme_choice and self.theme == active
                    and clean == self.theme_palette):
                return
            self._updating_theme_widgets = True
            try:
                changed = preset == "custom" and (
                    clean != getattr(self, "_theme_cached_custom_palette", None))
                if changed:
                    self.register_theme(textual_theme("custom", clean))
                    self._theme_cached_custom_palette = dict(clean)
                self.theme_choice = preset
                self.theme_palette = dict(clean)
                if self._find_widget("#theme-preset"):
                    preset_select = self.query_one("#theme-preset", Select)
                    if preset_select.value != preset:
                        preset_select.value = preset
                if self.theme != active:
                    self.theme = active
                # Only set actually changed field values: Input.Changed
                # propagation is expensive on a large Textual widget tree.
                for role, _label in classic.COLOR_ROLES:
                    widget = self.query_one("#theme-color-" + role, Input)
                    if widget.value != clean[role]:
                        widget.value = clean[role]
                self.update_theme_color_fields()
                self.update_theme_preview()
                if self._find_widget("#theme-error"):
                    self.query_one("#theme-error", Static).update(
                        "Valid high-contrast dark theme. Ctrl+S to save."
                    )
                if self._find_widget("#status"):
                    self.query_one("#status", Static).update(
                        "THEME PREVIEW / unsaved | Ctrl+S save | :theme revert"
                    )
            finally:
                self._updating_theme_widgets = False

        def choose_theme(self, preset):
            if preset == "custom":
                palette = self.theme_palette
            elif preset in original_themes.PRESETS:
                palette = original_themes.PRESETS[preset][1]
            else:
                return
            self.apply_theme_palette(preset, palette)

        def _summary_register(self, widget_id, stage, group, search=""):
            self._summary_metadata[widget_id] = (stage, group, search.casefold())

        def _mount_full_summary(self):
            """All current selections in one filtered, editable TUI page.

            Existing original canonical widget IDs are the single source of
            installable package selection. This page mirrors them, including
            profile, repositories, services, Athena, themes, optional packages,
            specialized stage tools, and plan-only external images.
            """
            stage_root = self.query_one("#tab-stages .pane-scroll")
            reverse = {
                entry["candidates"][0]: self.package_widget_id(section, entry)
                for cats in self.package_groups.values()
                for entries in cats.values() for section, entry in entries
                if entry.get("candidates")
            }

            extras = {r.stage: r.stage_number for r in self.catalog_records
                      if r.stage not in STAGE_IDS}
            stage_opts = [("All stages", "all"),
                          ("General / profile, settings", "general")]
            stage_opts.extend(
                (f"{stage_number(name, extras):02d} · {name.replace('_', ' ')}", name)
                for name in STAGE_IDS + tuple(sorted(extras, key=lambda n: extras[n]))
            )
            group_opts = [("All groups", "all")]
            group_opts.extend((label, key) for key, label in GROUPS)
            group_opts.extend([
                ("security packages", "security"),
                ("Athena roles", "roles"),
                ("Kali Purple", "kali"),
                ("repositories", "repositories"),
                ("package stages", "packages"),
                ("desktop / sessions", "desktop"),
                ("containers / VMs", "containers"),
                ("services / lifecycle", "services"),
                ("profile", "profile"),
                ("settings / appearance", "settings"),
                ("extra stage tools (plan only)", "special"),
            ])
            first_group = stage_root.query(".group").first()
            stage_root.mount(
                Static("Stage filter", classes="heading"),
                Select(stage_opts, value="all", allow_blank=False, compact=True,
                       id="summary-stage-filter"),
                Static("Group filter", classes="heading"),
                Select(group_opts, value="all", allow_blank=False, compact=True,
                       id="summary-group-filter"),
                before=first_group,
            )

            # General settings: controls synchronize with the exact controls in
            # Profile, Containers, Themes, and Settings, without extra configs.
            general = [
                Static("General configuration / all editable settings",
                       classes="heading"),
                Static("Changes here update the existing TUI fields immediately. "
                       "Ctrl+S saves them. Package installation remains separate.",
                       classes="hint"),
                Static("Installation profile", classes="heading"),
                Select([("Desktop", "desktop"), ("Server", "server"),
                        ("Custom", "custom")],
                       value=self.select_value("#profile"), allow_blank=False,
                       compact=True, id="summary-select-profile"),
                Static("Server display mode", classes="heading"),
                Select([("Headless", "headless"), ("Wayland", "wayland"),
                        ("X11", "x11")],
                       value=self.select_value("#display-mode"), allow_blank=False,
                       compact=True, id="summary-select-display-mode"),
                Static("Desktop and server sessions", classes="heading"),
            ]
            profile_checkboxes = []
            for target, label in (
                    ("desktop-cosmic", "COSMIC"),
                    ("desktop-hyprland", "Hyprland"),
                    ("plan-server-sway", "Sway"),
                    ("plan-server-labwc", "labwc"),
                    ("plan-server-lxqt", "LXQt"),
                    ("plan-server-i3", "i3")):
                wid = "summary-" + target
                profile_checkboxes.append(classic.NavigationCheckbox(
                    label, value=self.checkbox("#" + target), id=wid
                ))
                self._summary_register(wid, "general", "profile", label)
            general.append(Grid(*profile_checkboxes, classes="checks"))
            general.extend([
                Static("Container engine mode", classes="heading"),
                Select(self.ENGINE_OPTIONS,
                       value=self.select_value("#container-mode"),
                       allow_blank=False, compact=True,
                       id="summary-select-container-mode"),
                Static("TUI theme", classes="heading"),
                Select([(label, name) for name, (label, _palette)
                        in original_themes.PRESETS.items()]
                       + [("Custom colors", "custom")],
                       value=self.theme_choice, allow_blank=False,
                       compact=True, id="summary-select-theme"),
                Static("Command prefix and direct alias", classes="heading"),
                Input(value=self.query_one("#prefix", Input).value,
                      placeholder="command prefix", id="summary-input-prefix",
                      compact=True),
                Input(value=self.query_one("#command-phrase", Input).value,
                      placeholder="direct alias (optional)",
                      id="summary-input-command-phrase", compact=True),
                Static("Advanced theme colors (hex)", classes="heading"),
            ])
            for role, label in classic.COLOR_ROLES:
                name = "summary-input-theme-color-" + role
                general.extend([
                    Static(label, classes="hint"),
                    Input(value=self.query_one("#theme-color-" + role, Input).value,
                          compact=True, id=name),
                ])
                self._summary_register(name, "general", "settings", label)
            for wid, group, search in (
                ("summary-select-profile", "profile", "installation profile"),
                ("summary-select-display-mode", "profile", "server display mode"),
                ("summary-select-container-mode", "containers", "container engine mode"),
                ("summary-select-theme", "settings", "theme color preset"),
                ("summary-input-prefix", "settings", "prefix command"),
                ("summary-input-command-phrase", "settings", "alias command"),
            ):
                self._summary_register(wid, "general", group, search)
            stage_root.mount(
                Vertical(*general, id="summary-general",
                         classes="group summary-config-group"),
                before=first_group,
            )

            # Enumerate all non-native special tools and virtualization entries.
            # These are explicitly PLAN ONLY: never passed to F5's pacman install.
            notes = {stage: [] for stage in STAGE_IDS}
            for engine, entries in self.package_catalog.get("virtualization", {}).items():
                stage = engine if engine in STAGE_IDS else "containers"
                for item in entries:
                    target = (item.get("candidates") or
                              [item.get("image", "external")])[0]
                    token = plan_extra_key("virtual-" + engine, target)
                    notes[stage].append((
                        f"{item['name']} ({target}) — virtualization plan only",
                        "containers", token
                    ))
            for item in self.package_catalog.get("special", ()):
                stage = ("flathub" if item == "flathub"
                         else "nerd_fonts" if "font" in item
                         else item if item in STAGE_IDS else "native_packages")
                notes[stage].append((
                    f"{item} — special stage tool (plan only)", "special",
                    plan_extra_key("special", item)
                ))
            for item in self.package_catalog.get("extended", ()):
                if not item.get("candidates"):
                    notes["extended_apps"].append((
                        f"{item.get('name')} ({item.get('image','external')}) — external image (plan only)",
                        "special", plan_extra_key("image", item.get("name"))
                    ))

            # Only filter widgets and general configuration load on first
            # visit. Detailed stage/package controls load on filter/search.
            self._summary_stage_root = stage_root
            self._summary_stage_reverse = reverse
            self._summary_stage_extras = extras
            self._summary_stage_notes = notes
            stage_root.mount(
                Static("Summary ready. Choose a stage/group or search to "
                       "load editable package details on demand.",
                       id="summary-lazy-hint", classes="hint"),
                before=first_group,
            )

            # Label existing 24 editable stage switches without duplicating them.
            for stage in self.discovered_stages:
                if stage.name in STAGE_IDS:
                    box = self.query_one("#review-" + stage.name, Checkbox)
                    box.label = f"[{stage_number(stage.name):02d}] {box.label}"
            self.call_after_refresh(self._refresh_stage_summary)

        def _unload_summary_stage(self, stage):
            """Keep a bounded widget tree so theme changes remain fast."""
            prefix = "summary-extra-" + stage + "-"
            for mirror, token in list(self._summary_special_controls.items()):
                if mirror.startswith(prefix):
                    if self._find_widget("#" + mirror) and self.checkbox("#" + mirror):
                        self._summary_extra_state.add(token)
                    elif self._find_widget("#" + mirror):
                        self._summary_extra_state.discard(token)
                    del self._summary_special_controls[mirror]
            for ident, meta in list(self._summary_metadata.items()):
                if meta[0] == stage:
                    del self._summary_metadata[ident]
                    self._summary_pkg_mirrors.pop(ident, None)
            widget_id = "summary-stage-" + stage
            if self._find_widget("#" + widget_id):
                self.query_one("#" + widget_id).remove()
            self._summary_loaded_stages.discard(stage)
            if stage in self._summary_stage_load_order:
                self._summary_stage_load_order.remove(stage)

        def _ensure_summary_stage(self, stage):
            """Mount one stage of detail, with a four-stage LRU widget cache."""
            if not self._full_summary_mounted or not hasattr(self,"_summary_stage_root"):
                return
            if stage not in STAGE_IDS and stage not in self._summary_stage_extras:
                return
            if stage in self._summary_loaded_stages:
                if stage in self._summary_stage_load_order:
                    self._summary_stage_load_order.remove(stage)
                self._summary_stage_load_order.append(stage)
                return
            while len(self._summary_loaded_stages) >= self._summary_max_loaded_stages:
                self._unload_summary_stage(self._summary_stage_load_order[0])
            stage_root = self._summary_stage_root
            reverse = self._summary_stage_reverse
            extras = self._summary_stage_extras
            notes = self._summary_stage_notes
            for stage in (stage,):
                number = stage_number(stage, extras)
                items = self.catalog_by_stage.get(stage, ())
                children = []
                for item in items:
                    canonical = reverse[item.package]
                    wid = "summary-" + canonical
                    original = self.query_one("#" + canonical, Checkbox)
                    shown = f"[{number:02d}] {item.name} ({item.package})  /{item.group}/{item.category}"
                    if item.package in self.package_versions:
                        shown += "  ✓ INSTALLED " + self.package_versions[item.package]
                    else:
                        shown += "  ○ NOT INSTALLED"
                    child = classic.NavigationCheckbox(
                        shown, value=original.value, id=wid
                    )
                    if item.package in self.package_versions:
                        child.styles.color = "#93f5c9"
                    self._summary_pkg_mirrors[wid] = canonical
                    self._summary_register(wid, stage, item.group,
                                           item.name + " " + item.package + " " + item.category)
                    children.append(child)
                if stage == "repositories":
                    for name, label in REPO_SOURCES:
                        wid = "summary-repo-" + name
                        children.append(classic.NavigationCheckbox(
                            f"[{number:02d}] {label} (repository / manager)",
                            value=name in self.selected_repo_sources(), id=wid
                        ))
                        self._summary_register(wid, stage, "repositories", label)
                    wid = "summary-repo-configure-flatpak"
                    children.append(classic.NavigationCheckbox(
                        f"[{number:02d}] Configure Flatpak",
                        value=self.checkbox("#stage-flathub"), id=wid
                    ))
                    self._summary_register(wid, stage, "repositories", "flatpak")
                if stage == "security_packages":
                    for role in ROLE_IDS:
                        wid = "summary-role-" + role
                        children.append(classic.NavigationCheckbox(
                            f"[{number:02d}] Athena / {ROLE_LABELS[role]}",
                            value=role in self.selected_athena_roles(), id=wid
                        ))
                        self._summary_register(wid, stage, "roles", ROLE_LABELS[role])
                if stage == "containers":
                    for engine in ("docker", "podman", "kiri"):
                        wid = "summary-engine-" + engine
                        children.append(classic.NavigationCheckbox(
                            f"[{number:02d}] Install {engine.title()} engine",
                            value=engine in self.selected_engines(), id=wid
                        ))
                        self._summary_register(wid, stage, "containers", engine)
                if stage == "security_packages":
                    view=picker_page(
                        self._kali_manifest["tools"],selected=self._kali_selected,
                        current=self._kali_summary_current,focus_current=True)
                    self._kali_summary_page=view["page"]
                    self._kali_summary_current=view["current"]
                    children.extend([
                        Static(category_heading("all"),
                               id="summary-kali-heading",classes="heading"),
                        Select([("All Kali categories","all")]
                               + [(name.title(),name) for name in KALI_GROUPS]
                               + [("Selected tools","selected")],
                               value="all",allow_blank=False,compact=True,
                               id="summary-kali-group"),
                        Input(placeholder="Search Kali Purple tools...",
                              id="summary-kali-search",
                              classes="catalog-search",compact=True),
                        Select(view["page_options"],value=view["page"],
                               allow_blank=False,compact=True,
                               id="summary-kali-page"),
                        Grid(*(self._kali_toggle_line("summary-kali",i)
                               for i in range(14)),
                            classes="pkg-checks",id="summary-kali-list"),
                        Static(
                            f"Page {view['page']+1}/{view['pages']} | "
                            f"{view['total']} matching | {len(self._kali_selected)} selected",
                            id="summary-kali-page-status",classes="hint"),
                    ])
                    keywords=("Kali Purple defensive security tools "+
                              " ".join(item["name"].casefold()
                                       for item in self._kali_manifest["tools"]))
                    for wid in ("summary-kali-group","summary-kali-search",
                                "summary-kali-page",
                                *(f"summary-kali-row-{i}" for i in range(14))):
                        self._summary_register(wid,stage,"kali",keywords)
                if stage == "integrations":
                    for feature in self.SERVICE_FEATURES:
                        wid = "summary-feature-" + feature
                        children.append(classic.NavigationCheckbox(
                            f"[{number:02d}] {feature} / developer environment",
                            value=self.checkbox("#feature-" + feature), id=wid
                        ))
                        self._summary_register(wid, stage, "services", feature)
                for i, (message, group, token) in enumerate(notes.get(stage, ())):
                    wid = f"summary-extra-{stage}-{i}"
                    native_value = next((
                        self.checkbox("#" + original_id)
                        for original_id, native_token in self._plan_only_catalog_ids.items()
                        if native_token == token and self._find_widget("#" + original_id)
                    ), False)
                    children.append(classic.NavigationCheckbox(
                        f"[{number:02d}] {message}",
                        value=(native_value or token in self._summary_extra_state),
                        id=wid
                    ))
                    self._summary_special_controls[wid] = token
                    self._summary_register(wid, stage, group, message)

                panel = [
                    Static(f"Stage {number:02d} / {stage.replace('_',' ')}"
                           f"  ·  {len(items)} native packages",
                           classes="heading"),
                    Grid(*children, classes="pkg-checks"),
                ]
                if stage == "repositories":
                    panel.extend([
                        Static("Nix installation scope", classes="hint"),
                        Select([("Single user", "single-user"),
                                ("Multi user", "multi-user")],
                               value=(self.select_value("#repo-nix-scope")
                                      if self.select_value("#repo-nix-scope") in NIX_SCOPES
                                      else self.user_settings.nix_scope),
                               allow_blank=False, compact=True,
                               id="summary-select-nix-scope"),
                    ])
                    self._summary_register(
                        "summary-select-nix-scope", stage, "repositories", "nix scope"
                    )
                stage_root.mount(
                    Vertical(*panel, id="summary-stage-" + stage,
                             classes="group summary-catalog-stage")
                )

            self._summary_loaded_stages.add(stage)
            self._summary_stage_load_order.append(stage)
            self.call_after_refresh(self._refresh_stage_summary)

        def _load_summary_matching_stages(self):
            """Expand only explicit filtered/search results, never all at startup."""
            if not self._full_summary_mounted or not self._find_widget("#summary-stage-filter"):
                return
            stage = str(self.query_one("#summary-stage-filter", Select).value)
            group = str(self.query_one("#summary-group-filter", Select).value)
            term = self.query_one("#stage-search", Input).value.strip().casefold()
            if stage not in ("all","general"):
                self._ensure_summary_stage(stage)
                return
            if stage == "general" or (group=="all" and not term):
                return
            matches=[]
            for record in self.catalog_records:
                if group not in ("all",record.group):
                    continue
                if term and not any(term in field.casefold() for field in (
                    record.name,record.package,record.category,
                    record.stage.replace("_"," "))):
                    continue
                if record.stage not in matches:
                    matches.append(record.stage)
            if group in ("roles","security") and not term:
                matches.append("security_packages")
            if group == "repositories" and not term:
                matches.append("repositories")
            if group == "services" and not term:
                matches.append("integrations")
            if group == "kali":
                matches.append("security_packages")
            if term and any(word in term for word in ("athena","role","cyber")):
                matches.append("security_packages")
            if term and any(term in item["id"] or term in item["name"].casefold()
                            for item in self._kali_manifest["tools"]):
                matches.append("security_packages")
            for name in dict.fromkeys(matches[:self._summary_max_loaded_stages]):
                self._ensure_summary_stage(name)

        def _sync_summary_checkbox(self, canonical):
            mirror = "summary-" + canonical
            if self._find_widget("#" + mirror):
                source = self.query_one("#" + canonical, Checkbox)
                target = self.query_one("#" + mirror, Checkbox)
                if target.value != source.value:
                    target.value = source.value

        def _sync_setting_checkbox(self, source_id, mirror_id):
            if self._find_widget("#" + source_id) and self._find_widget("#" + mirror_id):
                source = self.query_one("#" + source_id, Checkbox)
                mirror = self.query_one("#" + mirror_id, Checkbox)
                if mirror.value != source.value:
                    mirror.value = source.value

        def _refresh_stage_summary(self):
            if not self._find_widget("#stage-summary-count"):
                return
            term = (self.query_one("#stage-search", Input).value.strip().casefold()
                    if self._find_widget("#stage-search") else "")
            selected_stage = (str(self.query_one("#summary-stage-filter", Select).value)
                              if self._find_widget("#summary-stage-filter") else "all")
            selected_group = (str(self.query_one("#summary-group-filter", Select).value)
                              if self._find_widget("#summary-group-filter") else "all")
            if selected_stage not in ("general", "all", *STAGE_IDS):
                extra = {r.stage for r in self.catalog_records}
                if selected_stage not in extra: selected_stage = "all"
            if selected_group not in (
                    "all", "cli", "development", "system", "apps", "media",
                    "games", "server", "security", "roles", "repositories", "packages",
                    "desktop", "containers", "services", "profile", "settings",
                    "special", "kali"):
                selected_group = "all"
            total = 0
            enabled = 0
            shown = 0
            title_groups = {
                "Repositories": "repositories", "Packages": "packages",
                "Desktop": "desktop", "Desktops": "desktop",
                "Containers": "containers", "Containers / VMs": "containers",
                "Services": "services"
            }
            for title, stages in self.stage_groups():
                for stage in stages:
                    box = self._find_widget("#review-" + stage)
                    if box is None:
                        continue
                    total += 1
                    enabled += int(box.value)
                    stage_ok = selected_stage == "all" or selected_stage == stage
                    group_ok = selected_group in ("all", title_groups.get(title, "stages"))
                    filter_text = (stage + " " + title + " " +
                                   str(box.label)).casefold()
                    search_ok = not term or term in filter_text or (
                        stage in STAGE_IDS and term in f"stage {stage_number(stage):02d}"
                    )
                    visible = stage_ok and group_ok and search_ok
                    if box.display != visible:
                        box.display = visible
                    shown += int(visible)
            for group in self.query("#tab-stages .group"):
                if group.has_class("summary-catalog-stage") or group.id == "summary-general":
                    continue
                boxes = [x for x in group.query(Checkbox)
                         if x.id and x.id.startswith("review-")]
                if boxes:
                    group.display = any(x.display for x in boxes)

            if self._find_widget("#summary-lazy-hint"):
                self.query_one("#summary-lazy-hint", Static).update(
                    f"Detailed stages loaded: {len(self._summary_loaded_stages)} "
                    f"(maximum {self._summary_max_loaded_stages}); "
                    "select a stage/group or search to load its controls."
                )
            containers = list(self.query(".summary-catalog-stage"))
            if self._find_widget("#summary-general"):
                containers.append(self.query_one("#summary-general"))
            for container in containers:
                stage = ("general" if container.id == "summary-general"
                         else container.id.removeprefix("summary-stage-"))
                stage_ok = selected_stage in ("all", stage)
                any_visible = False
                for widget in container.query("Checkbox, Select, Input"):
                    metadata = self._summary_metadata.get(widget.id)
                    if metadata is None:
                        continue
                    _item_stage, group, keywords = metadata
                    group_ok=(selected_group in ("all",group)
                              or (group=="kali" and selected_group=="security"))
                    label = (str(widget.label) if isinstance(widget, Checkbox)
                             else keywords)
                    search_ok = (not term or term in label.casefold()
                                 or term in keywords
                                 or term in stage.replace("_", " "))
                    visible = stage_ok and group_ok and search_ok
                    if widget.display != visible:
                        widget.display = visible
                    any_visible |= visible
                    shown += int(widget.display)
                # Headers remain inside visible group containers and are
                # filtered out together with their associated controls.
                visibility = stage_ok and any_visible
                if container.display != visibility:
                    container.display = visibility
            self.query_one("#stage-summary-count", Static).update(
                f"SUMMARY | {enabled}/{total} stage switches | "
                f"{len(self.catalog_records)} curated packages | "
                f"{len(ROLE_IDS)} Athena roles | "
                f"{len(self._summary_special_controls)} extra tools (plan only) | "
                f"{shown} shown. Search and edit everything; no legacy execution."
            )

        def on_input_changed(self, event: Input.Changed):
            if self._building:
                return
            if (self._updating_theme_widgets and event.input.id
                    and (event.input.id.startswith("theme-color-")
                         or event.input.id.startswith("summary-input-theme-color-"))):
                # The original theme picker sets several Input values in a
                # batch; these are not user keystrokes and must not be mirrored
                # back into Summary and cause another layout cascade.
                return
            source = event.input.id or ""
            if source in ("kali-search","summary-kali-search"):
                if event.value == event.input.value:
                    self._render_kali_picker(source.removesuffix("-search"),page=0)
                return
            if source.startswith("summary-input-"):
                target_id = source.removeprefix("summary-input-")
                target = self.query_one("#" + target_id, Input)
                if target.value != event.value:
                    target.value = event.value
                return
            if source in ("prefix", "command-phrase") or source.startswith("theme-color-"):
                mirror_id = "summary-input-" + source
                if self._find_widget("#" + mirror_id):
                    mirror = self.query_one("#" + mirror_id, Input)
                    if mirror.value != event.value:
                        mirror.value = event.value
            if event.input.id == "stage-search":
                if not self._building and (self._full_summary_mounted or event.value):
                    self._load_summary_matching_stages()
                    self.call_after_refresh(self._refresh_stage_summary)
                return
            if event.input.id == "server-tools-search":
                if not self._building:
                    self._filter_server_tools()
                return
            # Textual also invokes the original handler for classic search,
            # theme picker and prefix-input behavior.

        def update_rice_preview(self) -> None:
            # Do not call any old rice manager, shell command or preview.
            box = self.query_one("#rice-preview", Static)
            box.update("Ricing is maintained separately in cmd-arice.")

        def refresh_summary(self):
            if not self._find_widget("#summary") or not self._find_widget("#profile"):
                return  # Textual teardown may unmount widgets between events
            selection = self.selected_package_names()
            report = (
                f"Selected packages: {len(selection)}\n"
                f"Profile: {self.select_value('#profile')} | Display: {self.select_value('#display-mode')}\n"
                f"Kiri/Docker/Podman mode: {self.select_value('#container-mode')} (saved plan only)\n"
                f"Independent engines to install: {', '.join(self.selected_engines()) or '(none)'}\n"
                f"Optional independent addons: {', '.join(self.selected_addons()) or '(none)'}\n"
                f"curated apps: {len(self.catalog_records)} package records / numbered stages\n"
                f"Repository setup: {'on' if self.checkbox('#stage-repositories') else 'off'} "
                f"| selections: {', '.join(self.selected_repo_sources()) or '(none)'}\n"
                f"Athena roles: {', '.join(self.selected_athena_roles()) or '(none)'}\n"
                f"Kali Purple selected: {len(self.selected_kali_tools())} / "
                f"{len(self._kali_manifest['tools'])} audited tools\n"
                f"Command: cmd-toolset (Textual UI) / cmd-toolset-cli (headless)\n"
                f"Prefix: {self.query_one('#prefix', Input).value} → prefix-toolset, prefix-cachy, prefix-cmd (+ -cli)\n"
                f"Direct alias: {self.query_one('#command-phrase', Input).value or '(none)'} → alias / alias-cli\n"
                "Only explicitly selected packages are installable via CMD Toolset.\n"
                "Legacy stage switches are read-only; no rice/greeter changes.\n"
                "Summary stages are searchable/editable saved plans; no legacy provisioning runs.\n"
                "Saving registers aliases, profile preferences, and engine mode only; no daemon migration."
            )
            # Redrawing an identical multi-line summary causes Textual layout
            # work on every event, including those unrelated to selections.
            if getattr(self, "_last_summary_report", None) != report:
                self._last_summary_report = report
                self.query_one("#summary", Static).update(report)

        def on_checkbox_changed(self, event: Checkbox.Changed):
            # Textual traverses MRO handlers; stop prevents the original
            # callback from mutating obsolete rice/stage mirror widgets.
            event.stop()
            # The original handler synchronized desktop/rice/stage switches
            # with executable legacy stages. Those backends have moved to
            # cmd-arice and MUST NOT run just because a profile was edited.
            if self._building or not event.checkbox.id:
                return
            widget_id = event.checkbox.id
            if (widget_id.startswith("kali-row-")
                    or widget_id.startswith("summary-kali-row-")):
                prefix=("summary-kali" if
                        widget_id.startswith("summary-kali-row-") else "kali")
                index=int(widget_id.rsplit("-",1)[-1])
                ident=self._kali_row_tools[prefix].get(index)
                if (ident not in self._kali_catalog or
                        event.value != event.checkbox.value or
                        not event.checkbox.display):
                    return
                if event.value:
                    self._kali_selected.add(ident)
                else:
                    self._kali_selected.discard(ident)
                self._render_kali_picker("kali")
                self._render_kali_picker("summary-kali")
                self.refresh_summary()
                return
            if widget_id in {"stage-containers", "stage-podman", "stage-kiri"}:
                engine = ("docker" if widget_id == "stage-containers"
                          else widget_id.removeprefix("stage-"))
                self._sync_setting_checkbox(widget_id, "summary-engine-" + engine)
                self._update_engine_install_selection_status()
                self.refresh_summary()
                return
            if widget_id.startswith("summary-engine-"):
                engine = widget_id.removeprefix("summary-engine-")
                target = "stage-containers" if engine == "docker" else "stage-" + engine
                self._sync_setting_checkbox(widget_id, target)
                self._update_engine_install_selection_status()
                return
            if widget_id in self._server_widget_canonicals:
                original_id = self._server_widget_canonicals[widget_id]
                original = self.query_one("#" + original_id, Checkbox)
                if original.value != event.value:
                    original.value = event.value
                return
            if widget_id in self._summary_special_controls:
                token = self._summary_special_controls[widget_id]
                if event.value:
                    self._summary_extra_state.add(token)
                else:
                    self._summary_extra_state.discard(token)
                for native_id, native_token in self._plan_only_catalog_ids.items():
                    if native_token == token and self._find_widget("#" + native_id):
                        self._sync_setting_checkbox(widget_id, native_id)
                self.query_one("#status", Static).update(
                    "Extra stage tool updated (plan only) | Ctrl+S saves, no installer runs.")
                self._refresh_stage_summary()
                return
            if widget_id.startswith(("summary-desktop-", "summary-plan-server-",
                                      "summary-feature-")):
                canonical_id = widget_id.removeprefix("summary-")
                if self._find_widget("#" + canonical_id):
                    original = self.query_one("#" + canonical_id, Checkbox)
                    if original.value != event.value:
                        original.value = event.value
                return
            if widget_id in self._summary_pkg_mirrors:
                original = self.query_one(
                    "#" + self._summary_pkg_mirrors[widget_id], Checkbox)
                if original.value != event.value:
                    original.value = event.value
                self.refresh_summary()
                return
            if widget_id.startswith("summary-role-"):
                role = widget_id.removeprefix("summary-role-")
                target = self.query_one("#athena-role-" + role, Checkbox)
                if target.value != event.value:
                    target.value = event.value
                self._refresh_athena_roles()
                return
            if widget_id.startswith("summary-repo-"):
                suffix = widget_id.removeprefix("summary-repo-")
                orig_id = ("stage-flathub" if suffix == "configure-flatpak"
                           else self.REPO_WIDGETS.get(suffix))
                if orig_id and self._find_widget("#" + orig_id):
                    original = self.query_one("#" + orig_id, Checkbox)
                    if original.value != event.value:
                        original.value = event.value
                self._refresh_repository_setup()
                return
            if widget_id in self._plan_only_catalog_ids:
                token = self._plan_only_catalog_ids[widget_id]
                if event.value:
                    self._summary_extra_state.add(token)
                else:
                    self._summary_extra_state.discard(token)
                for mirror_id, mirror_token in self._summary_special_controls.items():
                    if mirror_token == token and self._find_widget("#" + mirror_id):
                        self._sync_setting_checkbox(widget_id, mirror_id)
                self.refresh_summary()
                return
            if widget_id.startswith("pkg-"):
                self._sync_summary_checkbox(widget_id)
                matching_server = "serverpkg-" + widget_id
                if self._find_widget("#" + matching_server):
                    mirror = self.query_one("#" + matching_server, Checkbox)
                    if mirror.value != event.value:
                        mirror.value = event.value
                self.query_one("#status", Static).update(
                    ("INCLUDE: " if event.value else "EXCLUDE: ")
                    + event.checkbox.label.plain + " | Ctrl+S to save"
                )
                self.refresh_summary()
            elif widget_id.startswith("athena-role-"):
                self._sync_setting_checkbox(
                    widget_id, "summary-role-" + widget_id.removeprefix("athena-role-"))
                self._refresh_athena_roles()
                self.query_one("#status", Static).update(
                    "Athena role selection updated; Ctrl+S to save; installation is separate.")
            elif widget_id.startswith("review-"):
                name = widget_id.removeprefix("review-")
                self.base.stages[name] = bool(event.value)
                if name in ("repositories", "flathub"):
                    source = "stage-repositories" if name == "repositories" else "stage-flathub"
                    if self._find_widget("#" + source):
                        linked = self.query_one("#" + source, Checkbox)
                        if linked.value != event.value:
                            linked.value = event.value
                    self._refresh_repository_setup()
                if name not in {"repositories", "flathub", "containers"}:
                    other_id = ("stage-" + name if self._find_widget("#stage-" + name)
                                else "desktop-" + name if name in ("cosmic", "hyprland")
                                else "plan-server-" + name if name in ("sway","labwc","lxqt","i3")
                                else "")
                    if other_id:
                        self._sync_setting_checkbox(widget_id, other_id)
                if name in ADDONS:
                    mirror = self.query_one("#stage-" + name, Checkbox)
                    if mirror.value != event.value:
                        mirror.value = event.value
                self.query_one("#status", Static).update(
                    f"Stage plan {name}: {'enabled' if event.value else 'disabled'}; Ctrl+S saves. "
                    "Execution remains unavailable."
                )
                self._refresh_stage_summary()
                self.refresh_summary()
            elif (widget_id in self.REPO_WIDGETS.values()
                  or widget_id in ("stage-repositories", "stage-flathub")):
                if widget_id == "stage-repositories":
                    self._sync_setting_checkbox(
                        widget_id, "review-repositories")
                elif widget_id == "stage-flathub":
                    self._sync_setting_checkbox(
                        widget_id, "review-flathub")
                    self._sync_setting_checkbox(
                        widget_id, "summary-repo-configure-flatpak")
                else:
                    for source, original in self.REPO_WIDGETS.items():
                        if original == widget_id:
                            self._sync_setting_checkbox(
                                widget_id, "summary-repo-" + source)
                            break
                self._refresh_repository_setup()
                self._refresh_stage_summary()
                self.refresh_summary()
            elif widget_id in {"feature-pixi", "feature-mise"}:
                feature = widget_id.removeprefix("feature-")
                self.base.features[feature] = bool(event.value)
                self._sync_setting_checkbox(widget_id, "summary-" + widget_id)
                self.refresh_summary()
            elif (widget_id.startswith("stage-") and
                  widget_id.removeprefix("stage-") in STAGE_IDS and
                  widget_id != "stage-repositories"):
                stage = widget_id.removeprefix("stage-")
                self.base.stages[stage] = bool(event.value)
                self._sync_setting_checkbox(widget_id, "review-" + stage)
                self._refresh_stage_summary()
                self.refresh_summary()
            elif widget_id in ("stage-" + name for name in ADDONS):
                addon = widget_id.removeprefix("stage-")
                self.base.stages[addon] = bool(event.value)
                mirror = self.query_one("#review-" + addon, Checkbox)
                if mirror.value != event.value:
                    mirror.value = event.value
                self.query_one("#status", Static).update(
                    f"Optional {addon}: {'selected' if event.value else 'deselected'} · "
                    "F5 to install with confirmation · mode independent"
                )
                self._refresh_stage_summary()
            elif widget_id in self.EDITABLE_COMPONENTS or widget_id.startswith("plan-server-"):
                self._sync_setting_checkbox(widget_id, "summary-" + widget_id)
                self.query_one("#status", Static).update(
                    f"Profile plan: {widget_id} {'selected' if event.value else 'deselected'}; "
                    "no desktop changes will run"
                )
                self.refresh_summary()
            # All old stage, rice and third-party repo toggles are read-only.

        def on_select_changed(self, event: Select.Changed):
            event.stop()
            if self._building or not self._find_widget("#profile"):
                return
            if event.select.id in (
                    "kali-group","kali-page",
                    "summary-kali-group","summary-kali-page"):
                if event.value != event.select.value:
                    return  # ignore outdated queued programmatic events
            if event.select.id == "summary-kali-group":
                self._change_summary_kali_group(str(event.value))
                return
            if event.select.id == "summary-kali-page":
                if isinstance(event.value,int):
                    self._render_kali_picker("summary-kali",page=event.value)
                return
            if event.select.id == "kali-group":
                self._change_kali_group(str(event.value))
                return
            if event.select.id == "kali-page":
                if isinstance(event.value,int):
                    self._render_kali_picker("kali",page=event.value)
                return
            if event.select.id in ("summary-stage-filter", "summary-group-filter"):
                self._load_summary_matching_stages()
                self.call_after_refresh(self._refresh_stage_summary)
                return
            if event.select.id.startswith("summary-select-"):
                name = event.select.id.removeprefix("summary-select-")
                canonical = {"profile": "profile", "display-mode": "display-mode",
                             "container-mode": "container-mode",
                             "theme": "theme-preset", "nix-scope": "repo-nix-scope"}.get(name)
                if canonical and self._find_widget("#" + canonical):
                    original = self.query_one("#" + canonical, Select)
                    if original.value != event.value:
                        original.value = event.value
                return
            if event.select.id in ("profile", "display-mode", "container-mode",
                                   "theme-preset", "repo-nix-scope"):
                name = ("theme" if event.select.id == "theme-preset"
                        else "nix-scope" if event.select.id == "repo-nix-scope"
                        else event.select.id)
                mirror_id = "summary-select-" + name
                if self._find_widget("#" + mirror_id):
                    mirror = self.query_one("#" + mirror_id, Select)
                    if mirror.value != event.value:
                        mirror.value = event.value
            if event.select.id == "apps-tools-view":
                # The dropdown belongs exclusively to Curated Apps. Ignore
                # stale selection events when another sidebar command is open.
                nav = self.query_one("#nav", OptionList)
                catalog_index = self.TAB_IDS.index("tab-cli")
                if nav.highlighted != catalog_index or not event.select.display:
                    return
                if str(event.value) != self._app_subview:
                    self._select_app_subcategory(str(event.value))
                return
            if event.select.id == "repo-nix-scope":
                self._refresh_repository_setup()
                self.refresh_summary()
                return
            if event.select.id == "theme-preset":
                if not self._updating_theme_widgets:
                    self.choose_theme(str(event.value))
                return
            self.refresh_profile_controls()
            self.refresh_summary()
            if event.select.id == "container-mode":
                self.call_after_refresh(self._update_engine_status)
                self.call_after_refresh(self._update_addon_status)

        def selected_athena_roles(self):
            return [role for role in ROLE_IDS
                    if (self.query_one("#athena-role-" + role, Checkbox).value
                        if self._find_widget("#athena-role-" + role)
                        else role in self.user_settings.athena_roles)]

        def _refresh_athena_roles(self):
            if not self._find_widget("#athena-role-status"):
                return
            plan = plan_roles(self.selected_athena_roles())
            message = (f"athena@cmd:~$ roles plan {(' '.join(self.selected_athena_roles()))}\n"
                       f"{plan['selected_count']} role(s) selected | Ctrl+S saves only\n")
            if plan["blockers"]:
                message += "BLOCKED: " + "; ".join(plan["blockers"])
            else:
                message += ("F5 / :roles install APPLY will provision the missing "
                            "Athena + BlackArch repos, cyber-toolkit, then roles; "
                            "FULL SYSTEM UPGRADE required. Review first.")
            self.query_one("#athena-role-status", Static).update(message)

        def _kali_toggle_line(self, prefix, number):
            """Reuse the exact checkbox class used by every other app."""
            return classic.NavigationCheckbox(
                "Loading tools...", value=False, id=f"{prefix}-row-{number}"
            )

        def selected_kali_tools(self):
            """One canonical per-user selection, shared by Security/CLI/Summary."""
            return [row["id"] for row in self._kali_manifest["tools"]
                    if row["id"] in self._kali_selected]

        def _mount_kali_selector(self):
            options = [("All Purple categories", "all")]
            options.extend((name.title(), name) for name in KALI_GROUPS)
            options.append(("Selected tools", "selected"))
            view=picker_page(self._kali_manifest["tools"],
                             selected=self._kali_selected,
                             current=self._kali_current,focus_current=True)
            self._kali_page=view["page"]
            self._kali_current=view["current"]
            self.query_one("#tab-security .pane-scroll").mount(Vertical(
                Static(category_heading("all"), id="kali-heading",
                       classes="heading"),
                Static("141 tools. Search and browse 14 tools per page; "
                       "unsupported builds are deferred.", classes="hint"),
                Select(options,value="all",allow_blank=False,
                       compact=True,id="kali-group"),
                Input(placeholder="Search tool, source or category...",
                      id="kali-search",classes="catalog-search",compact=True),
                Select(view["page_options"],value=view["page"],
                       allow_blank=False,compact=True,id="kali-page"),
                Grid(*(self._kali_toggle_line("kali",i)
                       for i in range(14)),
                     classes="pkg-checks",id="kali-list"),
                Static(
                    f"Page {view['page']+1}/{view['pages']} | "
                    f"{view['total']} matching | {len(self._kali_selected)} selected",
                    id="kali-page-status",classes="hint"),
                Static("",id="kali-status",classes="hint"),
                Static("Ctrl+S saves. F5 previews installed/deferred actions; "
                       "source builds require typed APPLY.",classes="hint"),
                id="kali-purple-panel",classes="group",
            ),before=0)
            self.call_after_refresh(lambda: self._render_kali_picker(
                "kali",page=self._kali_page))

        def _render_kali_picker(self, prefix, *, page=None):
            """Bounded per-tool toggles; avoids mounting all 141 widgets."""
            if prefix not in ("kali","summary-kali"):
                raise ValueError("Unknown Kali Purple picker")
            if not self._find_widget("#" + prefix + "-list"):
                return
            summary=prefix=="summary-kali"
            page_attr="_kali_summary_page" if summary else "_kali_page"
            current_attr="_kali_summary_current" if summary else "_kali_current"
            group_value=self.query_one("#" + prefix + "-group",Select).value
            group=(str(group_value) if str(group_value) in
                   ("all","selected",*KALI_GROUPS) else "all")
            query=self.query_one("#" + prefix + "-search",Input).value
            view=picker_page(
                self._kali_manifest["tools"],group=group,query=query,
                selected=self._kali_selected,
                page=getattr(self,page_attr) if page is None else page,
                current=getattr(self,current_attr))
            prior=self._building
            self._building=True
            try:
                pages=self.query_one("#" + prefix + "-page",Select)
                # Render only 14 standard NavigationCheckbox widgets;
                # set_reactive prevents duplicate Changed events.
                page_options=[x[1] for x in pages._options]
                expected=[x[1] for x in view["page_options"]]
                if page_options != expected:
                    pages.set_options(view["page_options"])
                if pages.value!=view["page"]:
                    pages.value=view["page"]
                # Textual Select.set_options() can leave an old prompt visible
                # when option labels change but the selected value stays 0.
                # Explicitly redraw the SelectCurrent prompt in that case.
                expected_prompt=view["page_options"][view["page"]][0]
                displayed=pages.query_one("SelectCurrent")
                if str(displayed.label)!=expected_prompt:
                    displayed.update(expected_prompt)
                heading_id=("#summary-kali-heading" if summary
                            else "#kali-heading")
                self.query_one(heading_id,Static).update(
                    f"{category_heading(group)}  ·  {view['total']} matching"
                )
                mapping=self._kali_row_tools[prefix]
                old_mapping=dict(mapping)
                rendered=self._kali_row_rendered_state[prefix]
                visible=view["options"] if view["current"] is not None else []
                mapping.clear()
                for i in range(14):
                    checkbox=self.query_one(
                        "#" + prefix + "-row-" + str(i), Checkbox
                    )
                    if i<len(visible):
                        name, ident=visible[i]
                        mapping[i]=ident
                        record=self._kali_catalog[ident]
                        display=format_tool(
                            record, self.package_versions,
                            repos=self._kali_repos,
                            nix_available=self._kali_nix_available,
                            source_receipt=self._kali_source_receipts.get(
                                ident,False), max_description=44)
                        label=display.label
                        checkbox.tooltip=display.tooltip
                        active=ident in self._kali_selected
                        # Avoid changing a recently clicked checkbox before
                        # its queued Changed message has been processed.
                        if old_mapping.get(i)!=ident or rendered.get(i)!=active:
                            checkbox.set_reactive(Checkbox.value,active)
                            checkbox.set_class(active,"-on")
                            checkbox.refresh()
                            rendered[i]=active
                        if str(checkbox.label)!=label:
                            checkbox.label=label
                        checkbox.disabled=False
                        checkbox.display=True
                    else:
                        rendered.pop(i,None)
                        checkbox.disabled=True
                        checkbox.display=False
                setattr(self,page_attr,view["page"])
                setattr(self,current_attr,view["current"])
                self.query_one("#" + prefix + "-page-status",Static).update(
                    f"Page {view['page']+1}/{view['pages']} | "
                    f"{view['total']} matching | "
                    f"{len(self._kali_selected)} selected")
            finally:
                self._building=prior
            if not summary:
                self.query_one("#kali-status",Static).update(
                    "Select any checkbox to include the tool. "
                    "F5 previews native/Nix/source install methods and "
                    "deferred prerequisites; Ctrl+S saves. Hover for details.")

        def _change_kali_group(self,group):
            if group==self._kali_group_current:
                return  # ignore Textual's initial mount-time selection event
            self._kali_group_current=group
            self._kali_page=0
            self._render_kali_picker("kali",page=0)

        def _refresh_kali_selector(self):
            # Compatibility hook: selections are now all individual toggles.
            if self._find_widget("#kali-list"):
                self._render_kali_picker("kali")

        def _change_summary_kali_group(self,group):
            if group==self._kali_summary_group_current:
                return
            self._kali_summary_group_current=group
            self._kali_summary_page=0
            self._render_kali_picker("summary-kali",page=0)

        def _refresh_summary_kali_toggle(self):
            if self._find_widget("#summary-kali-list"):
                self._render_kali_picker("summary-kali")

        def _sync_kali_summary(self):
            # Both screens use the same NavigationCheckbox class and shared
            # selection set, with only 14 lazily displayed rows per page.
            self._render_kali_picker("summary-kali")

        def selected_engines(self):
            """Package installation selection, independent of API routing mode."""
            mapping = {"docker": "stage-containers",
                       "podman": "stage-podman",
                       "kiri": "stage-kiri"}
            return [name for name, ident in mapping.items()
                    if self._find_widget("#" + ident) and self.checkbox("#" + ident)]

        def _mount_container_engine_controls(self):
            """Reuse the old Docker/Podman checkbox as Docker only."""
            original = self.query_one("#stage-containers", Checkbox)
            group = original.parent
            prior = self._building
            self._building = True
            try:
                original.label = "Docker Engine"
                original.value = "docker" in self.user_settings.container_engines
                group.mount(
                    classic.NavigationCheckbox(
                        "Podman Engine",
                        value="podman" in self.user_settings.container_engines,
                        id="stage-podman",
                    ), after=original
                )
                group.mount(
                    classic.NavigationCheckbox(
                        "Kiri Engine (AUR: kiri-bin; interactive review)",
                        value="kiri" in self.user_settings.container_engines,
                        id="stage-kiri",
                    ), after=self.query_one("#stage-podman", Checkbox)
                )
            finally:
                self._building = prior
            group.parent.mount(
                Static("", id="engine-install-selection-status",
                       classes="hint"), after=group
            )
            self.call_after_refresh(self._update_engine_install_selection_status)

        def _update_engine_install_selection_status(self):
            if not self._find_widget("#engine-install-selection-status"):
                return
            from cmd_toolchain.container_selection import plan_engines
            selected = self.selected_engines()
            plan = plan_engines(selected, installed=self.package_versions)
            lines = [
                "Install selection (independent from container API mode): "
                + (", ".join(selected) if selected else "(none)"),
                "Native package candidates: " +
                (", ".join(plan["pacman"]) if plan["pacman"] else "(none)")
            ]
            for command in plan["aur_commands"]:
                lines.append("AUR (interactive review): " + " ".join(command))
            for name, reason in plan["deferred"].items():
                lines.append("DEFERRED " + name.upper() + ": " + reason)
            lines.append(
                "Docker/Podman install by pacman after F5 confirmation. "
                "No engines or services are auto-started. "
                "Kiri uses kiri-bin via AUR after typed APPLY and package review. "
                "Docker recovery: cmd-toolset-cli engines docker-access." 
            )
            self.query_one("#engine-install-selection-status", Static).update(
                "\n".join(lines)
            )

        def selected_addons(self):
            return [
                name for name in ADDONS
                if self.query_one("#stage-" + name, Checkbox).value
            ]

        def _optional_addon_status(self):
            plan = plan_addons(self.selected_addons(), inventory=self.package_versions)
            lines = ["Independent Incus / VMware / Distrobox / Dockhand choices:"]
            for name in ADDONS:
                if name not in plan.selected:
                    lines.append(f"  ○ {name}: not selected")
                elif name in plan.blocked:
                    lines.append(f"  ◇ {name}: DEFERRED — {plan.blocked[name]}")
                elif name in plan.already_installed:
                    lines.append(f"  ✓ {name}: already installed")
                elif name == "dockhand":
                    lines.append("  ◇ dockhand: Docker Compose deployment (host socket access)")
                elif name == "vmware":
                    lines.append("  ◇ vmware: AUR helper build, review PKGBUILD")
                else:
                    lines.append(f"  ◇ {name}: native pacman installation available")
            lines.append("Deferred optional add-ons cannot block independent installations. "
                         "Dockhand needs Docker Compose and a running Docker API.")
            return "\n".join(lines)

        def _update_addon_status(self):
            if self._find_widget("#addon-install-status"):
                self.query_one("#addon-install-status", Static).update(
                    self._optional_addon_status()
                )

        def selected_package_names(self) -> list[str]:
            """Read live checkbox state without hundreds of CSS tree searches.

            Canonical package widgets have a stable lifetime. Build their
            references once when fully mounted, while still reading each
            checkbox's current value so selections stay live and editable.
            """
            widgets = getattr(self, "_canonical_package_widgets", None)
            if widgets is None:
                by_id = {widget.id: widget for widget in self.query(Checkbox)
                         if widget.id}
                found = []
                missing = False
                for group in self.PACKAGE_GROUP_NAMES:
                    for entries in self.package_groups[group].values():
                        for section, entry in entries:
                            candidate = (entry.get("candidates") or [None])[0]
                            if not isinstance(candidate, str) or not PACKAGE_NAME.fullmatch(candidate):
                                continue
                            widget = by_id.get(self.package_widget_id(section, entry))
                            if widget is None:
                                missing = True  # asynchronous mount: try again later
                                continue
                            found.append((widget, candidate))
                widgets = tuple(found)
                if not missing:
                    self._canonical_package_widgets = widgets
            selected = []
            seen = set()
            for widget, candidate in widgets:
                if widget.value and candidate not in seen:
                    selected.append(candidate)
                    seen.add(candidate)
            return selected

        def saved_plan_only_extras(self):
            """Save stable plan-only IDs; never pass these to pacman."""
            all_visible = set(self._summary_special_controls.values())
            all_visible.update(self._plan_only_catalog_ids.values())
            extras = set(self._summary_extra_state)
            extras.update(
                token for widget_id, token in self._plan_only_catalog_ids.items()
                if self._find_widget("#" + widget_id)
                and self.checkbox("#" + widget_id)
            )
            extras.update(
                token for widget_id, token in self._summary_special_controls.items()
                if self._find_widget("#" + widget_id) and self.checkbox("#" + widget_id)
            )
            return sorted(extras)

        def save_selection(self):
            prefix = self.query_one("#prefix", Input).value
            alias = self.query_one("#command-phrase", Input).value
            if not PREFIX.fullmatch(prefix):
                raise ValueError("Display prefix must have 1–24 letters/digits/-/_")
            if alias and not PREFIX.fullmatch(alias):
                raise ValueError("Display alias must have 1–24 letters/digits/-/_")
            theme = self.theme_choice if self.theme_choice in THEMES else "graphite"
            selected_mode = self.select_value("#container-mode")
            if selected_mode not in MODES:
                raise ValueError("Select one of the four supported Kiri/Docker/Podman modes")
            profile_name = self.select_value("#profile")
            display = self.select_value("#display-mode")
            desktops = [name for name in ("cosmic", "hyprland")
                        if self.checkbox("#desktop-" + name)]
            servers = [name for name in ("sway", "labwc", "lxqt", "i3")
                       if self.checkbox("#plan-server-" + name)]
            addons = self.selected_addons()
            stage_settings = {
                stage.name: bool(self.checkbox("#review-" + stage.name))
                for stage in self.discovered_stages
                if not stage.name.startswith("hyprland_")
            }
            value = Settings(prefix=prefix, theme=theme,
                             selected=self.selected_package_names(),
                             display_alias=alias, profile=profile_name,
                             display_mode=display, desktop_components=desktops,
                             server_components=servers,
                             stage_selections=stage_settings,
                             container_addons=addons,
                             container_engines=self.selected_engines(),
                             athena_roles=self.selected_athena_roles(),
                             repo_setup_enabled=self.checkbox("#stage-repositories"),
                             repo_sources=self.selected_repo_sources(),
                             configure_flatpak=(
                                 self.checkbox("#stage-flathub")
                                 and "flatpak" in self.selected_repo_sources()
                             ),
                             nix_scope=self.select_value("#repo-nix-scope"),
                             service_features=[
                                 name for name in self.SERVICE_FEATURES
                                 if self.checkbox("#feature-" + name)
                             ],
                             summary_extras=self.saved_plan_only_extras(),
                             kali_purple_tools=self.selected_kali_tools())
            registrar = CommandAliasRegistrar()
            registrar.preflight(value)  # Reject collisions BEFORE changing anything.
            from cmd_toolchain.tui_model import check_settings
            check_settings(value)
            path = save_settings(value)
            self.registered_aliases = registrar.sync(value)
            # Only stage mode config. Never install or replace live runtimes.
            prior = read_config()
            self.saved_engine_result = (
                write_config(selected_mode) if selected_mode != prior["mode"]
                else {"mode": selected_mode, "saved": False,
                      "applied_to_services": False}
            )
            self.user_settings = value
            self._summary_extra_state = set(value.summary_extras)
            self._kali_selected = set(value.kali_purple_tools)
            return path

        def action_save(self):
            if self.query_one("#tabs").current == "tab-themes":
                return self.action_save_theme()
            try:
                path = self.save_selection()
            except (OSError, ValueError) as exc:
                self.notify(str(exc), severity="error")
                return
            registered = ", ".join(sorted(getattr(self, "registered_aliases", {})))
            self.query_one("#status", Static).update(
                f"Saved: {path} | Profile: {self.user_settings.profile} | "
                f"Engine: {self.saved_engine_result['mode']} (not applied) | "
                f"Commands: {registered or 'cmd-toolset'}"
            )
            self.refresh_summary()

        def action_install_now(self):
            """Same source-of-truth plan as cmd-toolset-cli install-selected.

            No configuration writes or system installers until modal APPLY.
            Handles native packages in safe batches, independent addons, and
            Athena roles that auto-bootstrap their repository dependencies.
            """
            from cmd_toolchain.installation_pipeline import selection_plan
            packages = self.selected_package_names()
            addons = self.selected_addons()
            roles = self.selected_athena_roles()
            engines = self.selected_engines()
            kali_tools = self.selected_kali_tools()
            repo_enabled = self.checkbox("#stage-repositories")
            repo_sources = self.selected_repo_sources()
            configure_flatpak = (repo_enabled and "flatpak" in repo_sources
                                 and self.checkbox("#stage-flathub"))
            nix_scope = self.select_value("#repo-nix-scope")
            try:
                plan = selection_plan(
                    packages, addons, roles, engines=engines,
                    kali_tools=kali_tools, allow_source=True,
                    inventory=self.package_versions,
                    repo_setup_enabled=repo_enabled, repo_sources=repo_sources,
                    configure_flatpak=configure_flatpak, nix_scope=nix_scope
                )
            except (ValueError, OSError) as exc:
                self.query_one("#status", Static).update(
                    "Installation selection invalid: " + str(exc))
                return
            if not plan["can_apply"]:
                reason = "; ".join(plan["blockers"]) or "; ".join(
                    name + ": " + reason
                    for name, reason in plan["deferred"].items()
                ) or "All selected packages are already installed."
                self.query_one("#status", Static).update(
                    "Nothing runnable: " + reason)
                return
            if (not plan["packages_not_installed"]
                    and not plan["ready_addons"] and not roles
                    and not plan["engine_plan"]["aur"]
                    and not plan["kali_purple"]["actions"]
                    and not plan["repository_plan"]["actions"]):
                self.query_one("#status", Static).update(
                    "All selected packages are already installed; use :upgrade "
                    "for an independently confirmed system upgrade."
                )
                return
            items = []
            if plan["repository_plan"]["actions"]:
                items += ["REPOSITORY APPLY: " + item["label"]
                          for item in plan["repository_plan"]["actions"]]
                if plan["repository_plan"]["requires_full_upgrade"]:
                    items.append("FULL SYSTEM UPGRADE: sudo pacman -Syu (after repo setup)")
                items.append("POST-INSTALL DOCTOR: verify repositories and saved packages")
            if roles:
                dependencies = plan["athena"]["prerequisites"]
                if dependencies["repositories_to_configure"]:
                    items.append("AUTO: Configure signed Athena + BlackArch repositories")
                if dependencies["system_upgrade_required"]:
                    items.append(
                        "FULL SYSTEM UPGRADE: sudo pacman -Syu --needed cyber-toolkit"
                    )
                items += ["Athena cyber role: " + role for role in roles]
            missing = plan["packages_not_installed"]
            if missing:
                items.append(
                    f"Native packages: {len(missing)} not installed "
                    "(batches of 48)"
                )
                # The terminal-style review has its own scrollable plan:
                # show ALL selected native packages for meaningful approval.
                items.extend("pacman: " + pkg for pkg in missing)
            items += ["Container engine package selection: " + name
                      for name in engines if name not in plan["deferred"]]
            for command in plan["engine_plan"]["aur_commands"]:
                items.append("KIRI AUR (interactive PKGBUILD review): " + " ".join(command))
                items.append("Kiri service and host-access setup are manual after installation.")
            items += ["Optional container addon: " + name
                      for name in plan["ready_addons"]]
            for action in plan["kali_purple"]["actions"]:
                if action["provider"]=="source":
                    items.append("REVIEWED SOURCE BUILD (as user; executes upstream "
                                 "Python build code): "+action["tool"]+
                                 " @ "+action["commit"])
                else:
                    items.append("Kali Purple "+action["provider"]+": "+
                                 action["tool"]+" / "+action["package"])
            for name, why in plan["deferred"].items():
                if (name.startswith("pacman:") and
                        plan["repository_plan"]["requires_full_upgrade"]):
                    items.append("PENDING REPO SYNC (may install if verified after "
                                 "full system upgrade): " + name + " — " + why)
                else:
                    items.append("DEFERRED (not installing): " + name + " — " + why)
            self.push_screen(
                ConfirmInstall(items),
                lambda approved: (
                    self.exit({
                        "action": "install_selection",
                        "packages": list(packages),
                        "addons": list(addons),
                        "engines": list(engines),
                        "roles": list(roles),
                        "kali_tools": list(kali_tools),
                        "allow_source": True,
                        "repo_setup_enabled": repo_enabled,
                        "repo_sources": list(repo_sources),
                        "configure_flatpak": configure_flatpak,
                        "nix_scope": nix_scope,
                        "post_verify": self.checkbox("#stage-post_verify"),
                    }) if approved else self.query_one("#status", Static).update(
                        "Installation cancelled; nothing changed."
                    )
                ),
            )

        def action_install_athena_roles(self, *, confirmed=False):
            roles = self.selected_athena_roles()
            if not roles:
                self.query_one("#status", Static).update(
                    "athena@cmd:~$ no roles selected; check roles and Ctrl+S")
                return
            plan = plan_roles(roles)
            if plan["blockers"]:
                self.query_one("#status", Static).update(
                    "BLOCKED: " + "; ".join(plan["blockers"]))
                self._refresh_athena_roles()
                return
            if not confirmed:
                self.query_one("#status", Static).update(
                    "Preview: Athena + BlackArch repo bootstrap → FULL system upgrade "
                    "and cyber-toolkit → " + ", ".join(roles)
                    + " | type :roles install APPLY to proceed")
                return
            self.exit({"action": "install_athena_roles", "roles": roles})

        def action_upgrade_now(self):
            selected = self.selected_package_names()
            if not selected or len(selected) > 48:
                self.query_one("#status", Static).update(
                    "Select 1–48 packages before an explicit full-system upgrade."
                )
                return
            self.push_screen(
                ConfirmSystemUpgrade(selected),
                lambda approved: (
                    self.exit({"action": "upgrade_packages", "packages": selected})
                    if approved
                    else self.query_one("#status", Static).update(
                        "Upgrade cancelled; no system modifications."
                    )
                )
            )

        def action_reload_catalog(self):
            self.query_one("#status", Static).update(
                "Restart CMD Toolset to reload its original package catalog"
            )

        def run_command(self, command: str):
            raw = command.strip()
            cmd = raw.lower()
            aliases = {
                "curated-apps": "cli", "curated apps": "cli",
                "apps-tools": "cli", "apps and tools": "cli",
                "catalog": "cli", "packages": "cli", "tui": "cli", "cli": "cli",
                "development": "development", "dev": "development",
                "system": "system", "sys": "system",
                "apps": "apps", "applications": "apps", "browser": "apps",
                "media": "media", "office": "media",
                "games": "games", "gaming": "games", "steam": "games",
                "proton": "games",
                "server": "server", "server-tools": "server",
            }
            if cmd in {"kali", "kali purple", "purple", "kali list"}:
                self.switch_section(self.TAB_IDS.index("tab-security"))
                self._refresh_kali_selector()
                return
            if cmd == "kali plan":
                preview=kali_plan(self.selected_kali_tools(),
                                  doc=self._kali_manifest,
                                  installed=self.package_versions)
                self.query_one("#status",Static).update(
                    f"Kali Purple: {len(preview['actions'])} ready, "
                    f"{len(preview['deferred'])} deferred; "
                    "F5 for reviewed install or Ctrl+S to save."
                )
                return
            if cmd in {"summary", "stages", "review"}:
                self.switch_section(self.TAB_IDS.index("tab-stages"))
                return
            if cmd in {"summary load-all", "summary all"}:
                self.switch_section(self.TAB_IDS.index("tab-stages"))
                if self._full_summary_mounted:
                    self._summary_max_loaded_stages = len(STAGE_IDS) + len(
                        self._summary_stage_extras)
                    for name in STAGE_IDS + tuple(self._summary_stage_extras):
                        self._ensure_summary_stage(name)
                    self.call_after_refresh(self._refresh_stage_summary)
                return
            if cmd in aliases:
                self.switch_section(self.TAB_IDS.index("tab-cli"))
                self._select_app_subcategory(aliases[cmd])
                return
            if cmd.startswith(("find ", "search ")):
                term = cmd.split(" ", 1)[1].strip().casefold()
                if not term:
                    self.query_one("#status", Static).update("Enter a package name to find")
                    return
                found = None
                for group in self.PACKAGE_GROUP_NAMES:
                    if any(term in self.package_labels.get(
                            self.package_widget_id(section, entry), "")
                           for entries in self.package_groups[group].values()
                           for section, entry in entries):
                        found = group
                        break
                if found == "security":
                    self.switch_section(self.TAB_IDS.index("tab-security"))
                    field = self.query_one("#package-search-security", Input)
                elif found:
                    self.switch_section(self.TAB_IDS.index("tab-cli"))
                    self._select_app_subcategory(found)
                    field = self.query_one("#package-search-" + found, Input)
                else:
                    self.query_one("#status", Static).update("Package not found: " + term)
                    return
                field.value = term
                self.set_focus(field)
                return
            if cmd in {"roles", "athena-roles", "roles status", "roles plan",
                       "roles install"} or raw == "roles install APPLY":
                self.switch_section(self.TAB_IDS.index("tab-security"))
                if cmd == "roles plan":
                    plan = plan_roles(self.selected_athena_roles())
                    self._refresh_athena_roles()
                    self.query_one("#status", Static).update(
                        "athena@cmd:~$ " +
                        " && ".join(" ".join(row) for row in plan["commands"])
                        + (" | BLOCKED: " + "; ".join(plan["blockers"])
                           if plan["blockers"] else " | :roles install APPLY"))
                elif cmd == "roles install" or raw == "roles install APPLY":
                    self.action_install_athena_roles(
                        confirmed=(raw == "roles install APPLY"))
                else:
                    self._refresh_athena_roles()
                return
            if cmd in {"repo-setup", "repositories plan"}:
                self.switch_section(self.TAB_IDS.index("tab-repositories"))
                self._refresh_repository_setup()
                return
            if cmd in {"docker-access", "docker access", "docker doctor"}:
                from cmd_toolchain.container_engines import docker_access_plan
                self.switch_section(self.TAB_IDS.index("tab-containers"))
                result = docker_access_plan()
                self._update_engine_status()
                self.query_one("#status", Static).update(
                    "Docker access: " + ("READY" if result["ready"] else result["reason"])
                    + (" | " + " | ".join(result["recovery_steps"]) if result["recovery_steps"] else "")
                    + " | For full details: cmd-toolset-cli engines docker-access"
                )
                return
            if cmd in {"kiri-access", "kiri access", "kiri doctor"}:
                from cmd_toolchain.container_engines import kiri_access_plan
                self.switch_section(self.TAB_IDS.index("tab-containers"))
                result = kiri_access_plan()
                self._update_engine_status()
                self.query_one("#status", Static).update(
                    "Kiri access: " + ("READY" if result["ready"] else result["reason"])
                    + (" | " + " | ".join(result["recovery_steps"]) if result["recovery_steps"] else "")
                    + " | For full details: cmd-toolset-cli engines kiri-access"
                )
                return
            if cmd == "addons":
                self.query_one("#status", Static).update(
                    self._optional_addon_status().replace("\n", " | ")
                )
                return
            if cmd in {"plan", "preview", "upgrade-plan"}:
                from cmd_toolchain.install import command
                try:
                    names = self.selected_package_names()
                    plan = classify(names, self.package_versions)
                    addon_plan = plan_addons(
                        self.selected_addons(), inventory=self.package_versions
                    )
                    if cmd == "upgrade-plan":
                        message = ("FULL SYSTEM UPGRADE: " + " ".join(pacman_upgrade_command(names))
                                   if names else "Select packages first")
                    elif plan.missing or addon_plan.pacman or addon_plan.aur or addon_plan.compose or addon_plan.blocked:
                        message = (
                            f"INSTALL {len(plan.missing)} NOT INSTALLED APPS; "
                            f"SKIP {len(plan.installed)} INSTALLED; "
                            f"ADDONS pacman={addon_plan.pacman}, AUR={addon_plan.aur}, "
                            f"Dockhand={addon_plan.compose}, blocked={addon_plan.blocked}; "
                            f"COMMAND: "
                        ) + (" ".join(command(profile, list(dict.fromkeys(plan.missing + addon_plan.pacman))))
                             if plan.missing or addon_plan.pacman else "none")
                    else:
                        message = (f"All {len(plan.installed)} selected packages installed; "
                                   "use :upgrade-plan to preview an explicit system-wide upgrade")
                except ValueError as error:
                    message = "Invalid package plan: " + str(error)
                self.query_one("#status", Static).update(message)
                return
            if cmd == "upgrade":
                self.action_upgrade_now()
                return
            if cmd == "help":
                self.query_one("#status", Static).update(
                    ":curated-apps  :roles plan  :roles install APPLY  :repo-setup  "
                    ":kali  :kali plan  :summary  :plan  :addons  :docker-access  :kiri-access  :upgrade-plan  :upgrade  "
                    ":theme NAME  :save  :quit; F5 installs not-installed software"
                )
                return
            if cmd in {"rice", "hyprland", "rice-preview"} or cmd.startswith(
                    ("rice ", "stage ", "rice-")):
                self.query_one("#status", Static).update(
                    "Rice/stage execution moved out of CMD Toolset"
                )
                return
            return super().run_command(command)

        def on_button_pressed(self, event):
            button_id = getattr(event.button, "id", "") or ""
            if button_id.startswith("curated-group-"):
                event.stop()
                group = button_id.removeprefix("curated-group-")
                nav = self.query_one("#nav", OptionList)
                if nav.highlighted == self.TAB_IDS.index("tab-cli"):
                    self._select_app_subcategory(group)
                return
            if button_id.startswith("rice-"):
                self.query_one("#status", Static).update(
                    "Rice actions are disabled in CMD Toolset"
                )
                return
            if button_id == "install":
                return self.action_install_now()
            if button_id == "save":
                return self.action_save()
            return super().on_button_pressed(event)

    instance = OriginalCmdToolsetApp(ORIGINAL_ROOT, settings)
    if _test_callback is not None:
        return _test_callback(instance)
    response = instance.run()
    if isinstance(response, dict) and response.get("action") == "install_selection":
        return {
            "action": "install_selection",
            "packages": list(response["packages"]),
            "addons": list(response["addons"]),
            "engines": list(response.get("engines", [])),
            "roles": list(response["roles"]),
            "kali_tools": list(response.get("kali_tools", [])),
            "allow_source": bool(response.get("allow_source", False)),
            "repo_setup_enabled": bool(response.get("repo_setup_enabled", False)),
            "repo_sources": list(response.get("repo_sources", [])),
            "configure_flatpak": bool(response.get("configure_flatpak", False)),
            "nix_scope": response.get("nix_scope", "single-user"),
            "post_verify": bool(response.get("post_verify", True)),
        }
    if isinstance(response, dict) and response.get("action") == "install_packages":
        return list(response["packages"])
    if isinstance(response, dict) and response.get("action") == "upgrade_packages":
        return {"action": "upgrade_packages", "packages": list(response["packages"])}
    if isinstance(response, dict) and response.get("action") == "install_athena_roles":
        return {"action": "install_athena_roles", "roles": list(response["roles"])}
    if isinstance(response, dict) and response.get("action") == "install_bundle":
        return {"action": "install_bundle",
                "packages": list(response["packages"]),
                "addons": list(response["addons"])}
    return None

