#!/usr/bin/env python3
"""One Apps and Tools sidebar entry with six selectable package subcategories.

Keeps original Textual source and original package widgets intact; the hidden
tabs become child views of Apps and Tools, not separate user commands.
"""
from pathlib import Path
p=Path.home()/"Projects/cmd-toolset/cmd-toolchain-cachy/classic_ui.py"
s=p.read_text()
s=s.replace(
    "from textual.widgets import Button, Checkbox, Input, Select, Static, OptionList",
    "from textual.widgets import Button, Checkbox, Input, Select, Static, OptionList, ContentSwitcher"
)
s=s.replace(
    "    from upgrade_modal import ConfirmSystemUpgrade",
    "    from upgrade_modal import ConfirmSystemUpgrade\n"
    "    from addon_modal import ConfirmAddonInstall\n"
    "    from security_additions import extend_security\n"
    "    from server_packages import extend_server_packages\n"
    "    from cmd_toolchain.addon_install import ADDONS, plan_addons"
)
anchor='''        ENGINE_OPTIONS = (
'''
s=s.replace(anchor,'''        APP_SUBCATEGORIES = (
            ("CLI / TUI", "cli"),
            ("Development", "development"),
            ("System Tools", "system"),
            ("Desktop Apps", "apps"),
            ("Media / Office", "media"),
            ("Server Tools", "server"),
        )
        HIDDEN_APP_TABS = ("tab-development", "tab-system", "tab-apps",
                           "tab-media", "tab-server")
''' + anchor)
old='''            groups["cli"]["manager"].extend(relocated)
            return groups'''
new='''            groups["cli"]["manager"].extend(relocated)
            extend_security(groups)
            extend_server_packages(groups)
            return groups'''
assert old in s
s=s.replace(old,new)

old='''                labels[index] = "summary / stage plans"'''
assert old in s
s=s.replace(old,'''                labels[index] = "summary"''')
anchor='''            self.base.command_prefix = user_settings.prefix'''
new='''            # Replace the six old top-level command categories with one
            # Apps and Tools category. Original tabs remain mounted as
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
            menu[app_index] = "apps-tools"
            self.MENU_NAMES = tuple(menu)
            labels = list(self.menu_labels)
            labels[app_index] = "Apps and Tools"
            self.menu_labels = tuple(labels)
            self._app_subview = "cli"
            self._changing_app_subview = False
            self._server_widget_canonicals = {}
            self.base.command_prefix = user_settings.prefix'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''            self.base.stages.update(user_settings.stage_selections)
            self.saved_engine_result'''
new='''            self.base.stages.update(user_settings.stage_selections)
            # The old archive defaulted Incus/Distrobox to ON. Optional
            # installs are opt-in; do not inherit those implicit defaults.
            for addon in ADDONS:
                self.base.stages[addon] = addon in user_settings.container_addons
            self.saved_engine_result'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''            for widget in self.query(Select):
                if widget.id not in ("profile", "display-mode", "container-mode", "theme-preset"):'''
new='''            for widget in self.query(Select):
                if (widget.id not in ("profile", "display-mode", "container-mode", "theme-preset")
                    and not (widget.id or "").startswith("apps-tools-view-")):'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''                elif widget.id.startswith("review-"):
                    widget.disabled = False  # editable saved summary, never executed
                else:'''
new='''                elif widget.id.startswith("review-"):
                    widget.disabled = False  # editable saved summary, never executed
                elif widget.id in {"stage-incus", "stage-vmware", "stage-distrobox", "stage-dockhand"}:
                    widget.disabled = False  # independent optional installations
                elif widget.id.startswith("serverpkg-"):
                    widget.disabled = False
                else:'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''            self.call_after_refresh(self._update_engine_status)
            # Put the four original server session choices into the Profile'''
new='''            self.call_after_refresh(self._update_engine_status)
            self._mount_apps_tools_subcategories()
            # Put the four original server session choices into the Profile'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''                elif "These packages follow the group switches above" in source:
                    line.update("Legacy virtualization switches are read-only. Kiri modes above are editable configuration plans.")'''
new='''                elif "These packages follow the group switches above" in source:
                    line.update("Incus, Distrobox, VMware and Dockhand are independent options. F5 installs available selections after confirmation.")
                elif "Athena / BlackArch and security stage controls" in source:
                    line.update("Python/Odoo SAST, secrets, dependencies and host security — optional packages, no services enabled automatically.")
                elif "Server tool categories" in source:
                    line.update("Server Tools — optional applications; the desktop sessions are configured in Profile.")'''
assert anchor in s
s=s.replace(anchor,new)

# New methods added before the existing stage-summary renderer
anchor='''        def _refresh_stage_summary(self):'''
new='''        def _mount_apps_tools_subcategories(self):
            # Keep old package catalog sections present, but accessible only
            # via this one Apps and Tools sidebar command and its selector.
            for title, group in self.APP_SUBCATEGORIES:
                container = self.query_one(f"#tab-{group} .pane-scroll")
                menu = Select(
                    list(self.APP_SUBCATEGORIES),
                    value=group, allow_blank=False, compact=True,
                    id=f"apps-tools-view-{group}",
                )
                container.mount(menu, before=0)
            server_panel = self.query_one("#tab-server .pane-scroll")
            for child in server_panel.query(".group"):
                child.display = False  # profile/server flags remain in Profile
            server_apps = []
            for group in self.PACKAGE_GROUP_NAMES:
                if group == "security":
                    continue
                for category, entries in self.package_groups[group].items():
                    for section, entry in entries:
                        if not entry.get("server_category"):
                            continue
                        pkg_id = self.package_widget_id(section, entry)
                        new_id = "serverpkg-" + pkg_id
                        if any(w.id == new_id for w in server_apps):
                            continue
                        src = self.query_one("#" + pkg_id, Checkbox)
                        child = classic.NavigationCheckbox(
                            str(src.label), value=src.value, id=new_id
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
            switcher = self.query_one("#tabs", ContentSwitcher)
            switcher.current = "tab-" + group
            self.query_one("#section-heading", Static).update(
                f"  /Apps and Tools  /{group.replace('_',' ')}"
            )
            self.query_one("#status", Static).update(
                f"Apps and Tools / {group.replace('_', ' ')} · search and select packages · Ctrl+S save"
            )

        def action_next_section(self):
            nav = self.query_one("#nav", OptionList)
            self.switch_section(((nav.highlighted or 0) + 1) % len(self.TAB_IDS))

        def action_previous_section(self):
            nav = self.query_one("#nav", OptionList)
            self.switch_section(((nav.highlighted or 0) - 1) % len(self.TAB_IDS))

        def switch_section(self, index):
            super().switch_section(index)
            if self.TAB_IDS[index] == "tab-cli":
                self._select_app_subcategory(self._app_subview)
            elif self.TAB_IDS[index] == "tab-stages":
                self.query_one("#section-heading", Static).update(
                    "  /summary     Search and edit planned stages"
                )

        def action_search_packages(self):
            active = self.query_one("#tabs", ContentSwitcher).current
            section = active.removeprefix("tab-")
            if section == "server":
                self.set_focus(self.query_one("#server-tools-search", Input))
            elif section in ("cli", "development", "system", "apps", "media", "security"):
                self.set_focus(self.query_one(f"#package-search-{section}", Input))
            else:
                self.switch_section(self.TAB_IDS.index("tab-cli"))
                self.set_focus(self.query_one("#package-search-cli", Input))

        def _filter_server_tools(self):
            value = self.query_one("#server-tools-search", Input).value.casefold().strip()
            for field in self.query("#server-apps-tools Checkbox"):
                field.display = not value or value in str(field.label).casefold()

''' +anchor
assert anchor in s
s=s.replace(anchor,new)
# Input and select changed
old='''            if event.input.id == "stage-search":
                if not self._building:
                    self._refresh_stage_summary()
                return'''
new='''            if event.input.id == "stage-search":
                if not self._building:
                    self._refresh_stage_summary()
                return
            if event.input.id == "server-tools-search":
                if not self._building:
                    self._filter_server_tools()
                return'''
assert old in s
s=s.replace(old,new)
old='''            if event.select.id == "theme-preset":'''
new='''            if (event.select.id or "").startswith("apps-tools-view-"):
                self._select_app_subcategory(str(event.value))
                return
            if event.select.id == "theme-preset":'''
assert old in s
s=s.replace(old,new)
# Package state labels
s=s.replace('''"   ○ MISSING"''','''"   ○ NOT INSTALLED"''')
p.write_text(s)
print("Patched single Apps and Tools top-level category, six package subviews and exact Summary label")
