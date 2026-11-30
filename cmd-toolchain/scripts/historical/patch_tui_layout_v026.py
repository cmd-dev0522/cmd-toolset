#!/usr/bin/env python3
"""Upgrade the safe classic CMD Toolset adapter without editing original TUI."""
from pathlib import Path

path=Path.home()/"Projects/cmd-toolset/cmd-toolchain-cachy/classic_ui.py"
s=path.read_text()

old='''        def refresh_profile_controls(self):
            if not self.query("#profile"):
                return  # Textual teardown may deliver late Select.Changed events.
            # Preserve legitimate profile editing and component planning; do
            # not re-enable the old installer, greeter, stage or rice switches.
            profile_select = self.query_one("#profile", Select)
            display_select = self.query_one("#display-mode", Select)
            profile_select.disabled = False
            display_select.disabled = str(profile_select.value) == "desktop"
            self.query_one("#container-mode", Select).disabled = False
            self.query_one("#theme-preset", Select).disabled = False
            for widget in self.query(Select):
                if widget.id not in ("profile", "display-mode", "container-mode", "theme-preset"):
                    widget.disabled = True
            for widget in self.query(Checkbox):
                if not widget.id or widget.id.startswith("pkg-"):
                    continue
                if widget.id in ("desktop-cosmic", "desktop-hyprland"):
                    widget.disabled = str(profile_select.value) not in ("desktop", "custom")
                elif widget.id in self.EDITABLE_COMPONENTS:
                    widget.disabled = str(profile_select.value) not in ("server", "custom")
                else:
                    widget.disabled = True

'''
new='''        def refresh_profile_controls(self):
            if not self.query("#profile"):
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
            if self.query("#server-plan-sessions"):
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
                if widget.id not in ("profile", "display-mode", "container-mode", "theme-preset"):
                    widget.disabled = True
            for widget in self.query(Checkbox):
                if not widget.id or widget.id.startswith("pkg-"):
                    continue
                if widget.id in ("desktop-cosmic", "desktop-hyprland"):
                    widget.disabled = not layout["desktop_visible"]
                elif widget.id.startswith("plan-server-"):
                    continue  # visibility and state managed above
                elif widget.id.startswith("review-"):
                    widget.disabled = False  # editable saved summary, never executed
                else:
                    widget.disabled = True  # old rice, stage and daemon switches remain inert

'''
assert old in s, "Profile visibility block changed; review before updating"
s=s.replace(old,new)

anchor='''            self.call_after_refresh(self._update_engine_status)
            self.refresh_profile_controls()
            for widget in self.query(Button):'''
replacement='''            self.call_after_refresh(self._update_engine_status)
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
            for widget in self.query(Button):'''
assert anchor in s,"on_mount anchor changed"
s=s.replace(anchor,replacement)

s=s.replace("elif widget_id in self.EDITABLE_COMPONENTS:",
            "elif widget_id in self.EDITABLE_COMPONENTS or widget_id.startswith(\"plan-server-\"):")

s=s.replace('''            servers = [name for name in ("sway", "labwc", "lxqt", "i3")
                       if self.checkbox("#server-" + name)]''','''            servers = [name for name in ("sway", "labwc", "lxqt", "i3")
                       if self.checkbox("#plan-server-" + name)]''')
path.write_text(s)
print("Patched reactive Desktop/Server/Custom layout, no legacy installer execution")
