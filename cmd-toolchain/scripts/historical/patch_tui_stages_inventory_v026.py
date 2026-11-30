#!/usr/bin/env python3
"""Add editable searchable stage summary and local installed package highlights."""
from pathlib import Path
p=Path.home()/"Projects/cmd-toolset/cmd-toolchain-cachy/classic_ui.py"
s=p.read_text()
anchor='''            self.call_after_refresh(self.refresh_profile_controls)
            for widget in self.query(Button):'''
replace='''            self.call_after_refresh(self.refresh_profile_controls)
            # Add an editable stage summary and a live search bar. This
            # section only stores per-user plans, never invokes old installers.
            stage_scroll = self.query_one("#tab-stages .pane-scroll")
            stage_scroll.mount(
                Static("Stage summary (configuration only): no legacy stage or rice executor will run.",
                       classes="hint", id="stage-summary-count"),
                Input(placeholder="Search stages by name or group (e.g. packages, services, docker)...",
                      id="stage-search", classes="catalog-search", compact=True),
                before=0,
            )
            self.call_after_refresh(self._refresh_stage_summary)
            # Highlight installed packages using local pacman inventory.
            # A green check is an observed installed package/version, not a
            # network-based claim that a newer version is available.
            for group in self.PACKAGE_GROUP_NAMES:
                for entries in self.package_groups[group].values():
                    for section, entry in entries:
                        candidates = entry.get("candidates", ())
                        if not candidates:
                            continue
                        name = candidates[0]
                        box = self.query_one("#" + self.package_widget_id(section, entry), Checkbox)
                        if name in self.package_versions:
                            box.label = str(box.label) + "   ✓ INSTALLED " + self.package_versions[name]
                            box.styles.color = "#93f5c9"
                            box.styles.text_style = "bold"
                        else:
                            box.label = str(box.label) + "   ○ NOT INSTALLED"
                            box.styles.color = "#b9cbd8"
            for widget in self.query(Button):'''
assert anchor in s,"on_mount injection point changed"
s=s.replace(anchor,replace)
anchor='''        def update_rice_preview(self) -> None:'''
addition='''        def _refresh_stage_summary(self):
            if not self.query("#stage-summary-count"):
                return
            name = (self.query_one("#stage-search", Input).value.strip().casefold()
                    if self.query("#stage-search") else "")
            total = 0
            enabled = 0
            matched = 0
            for title, names in self.stage_groups():
                # The old TUI groups 24 non-rice stages by category.
                for stage in names:
                    matches = self.query("#review-" + stage)
                    if not matches:
                        continue
                    box = self.query_one("#review-" + stage, Checkbox)
                    total += 1
                    enabled += int(box.value)
                    relevant = (not name or name in stage.casefold()
                                or name in title.casefold()
                                or name in str(box.label).casefold())
                    box.display = relevant
                    matched += int(relevant)
                    # The whole group can collapse if no stage matches.
                    group = box.parent.parent
                    # Group visibility is handled after all checkboxes.
            for group in self.query("#tab-stages .group"):
                boxes = list(group.query("Checkbox"))
                if boxes and any(box.id and box.id.startswith("review-") for box in boxes):
                    group.display = any(box.display for box in boxes)
            self.query_one("#stage-summary-count", Static).update(
                f"SUMMARY: {enabled}/{total} stages enabled in the saved plan; "
                f"{matched} shown. Search and toggle freely; no legacy stage execution."
            )

        def on_input_changed(self, event: Input.Changed):
            if event.input.id == "stage-search":
                if not self._building:
                    self._refresh_stage_summary()
                return
            # Textual also invokes the original handler for the classic
            # package search, theme picker and prefix-input behavior.

'''
assert anchor in s
s=s.replace(anchor,addition+anchor)
anchor='''            elif widget_id in self.EDITABLE_COMPONENTS or widget_id.startswith("plan-server-"):'''
addition='''            elif widget_id.startswith("review-"):
                name = widget_id.removeprefix("review-")
                self.base.stages[name] = bool(event.value)
                self.query_one("#status", Static).update(
                    f"Stage plan {name}: {'enabled' if event.value else 'disabled'}; Ctrl+S saves. "
                    "Execution remains unavailable."
                )
                self._refresh_stage_summary()
                self.refresh_summary()
'''
assert anchor in s
s=s.replace(anchor,addition+anchor)
s=s.replace('''                \"Saving registers aliases, profile preferences, and engine mode only; no daemon migration.\"''','''                \"Summary stages are searchable/editable saved plans; no legacy provisioning runs.\\n\"
                \"Saving registers aliases, profile preferences, and engine mode only; no daemon migration.\"''')
# The string above embeds \n in a generated Python string. Normalize it into a valid escaped literal.
s=s.replace('''\"Summary stages are searchable/editable saved plans; no legacy provisioning runs.\n\"''',
'''\"Summary stages are searchable/editable saved plans; no legacy provisioning runs.\\n\"''')
s=s.replace('''            servers = [name for name in ("sway", "labwc", "lxqt", "i3")
                       if self.checkbox("#plan-server-" + name)]
            value = Settings''','''            servers = [name for name in ("sway", "labwc", "lxqt", "i3")
                       if self.checkbox("#plan-server-" + name)]
            stage_settings = {
                stage.name: bool(self.checkbox("#review-" + stage.name))
                for stage in self.discovered_stages
                if not stage.name.startswith("hyprland_")
            }
            value = Settings''')
s=s.replace('''                             server_components=servers)''','''                             server_components=servers,
                             stage_selections=stage_settings)''')
p.write_text(s)
print("Added original Textual editable searchable stage summary and installed-package labels")
