#!/usr/bin/env python3
from pathlib import Path
p=Path.home()/"Projects/cmd-toolset/cmd-toolchain-cachy/classic_ui.py"
s=p.read_text()

# Independent addon checkboxes always editable, unaffected by engine selection
anchor='''            if self._building or not event.checkbox.id:
                return
            widget_id = event.checkbox.id
            if widget_id.startswith("pkg-"):'''
new='''            if self._building or not event.checkbox.id:
                return
            widget_id = event.checkbox.id
            if widget_id in self._server_widget_canonicals:
                original_id = self._server_widget_canonicals[widget_id]
                original = self.query_one("#" + original_id, Checkbox)
                if original.value != event.value:
                    original.value = event.value
                return
            if widget_id.startswith("pkg-"):
                matching_server = "serverpkg-" + widget_id
                if self.query("#" + matching_server):
                    mirror = self.query_one("#" + matching_server, Checkbox)
                    if mirror.value != event.value:
                        mirror.value = event.value'''
assert anchor in s
s=s.replace(anchor,new)
anchor='''            elif widget_id.startswith("review-"):
                name = widget_id.removeprefix("review-")
                self.base.stages[name] = bool(event.value)'''
new='''            elif widget_id.startswith("review-"):
                name = widget_id.removeprefix("review-")
                self.base.stages[name] = bool(event.value)
                if name in ADDONS:
                    mirror = self.query_one("#stage-" + name, Checkbox)
                    if mirror.value != event.value:
                        mirror.value = event.value'''
assert anchor in s
s=s.replace(anchor,new)
anchor='''            elif widget_id in self.EDITABLE_COMPONENTS or widget_id.startswith("plan-server-"):'''
new='''            elif widget_id in ("stage-" + name for name in ADDONS):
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
            elif widget_id in self.EDITABLE_COMPONENTS or widget_id.startswith("plan-server-"):'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''        def selected_package_names(self) -> list[str]:'''
new='''        def selected_addons(self):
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
                    lines.append(f"  ! {name}: {plan.blocked[name]}")
                elif name in plan.already_installed:
                    lines.append(f"  ✓ {name}: already installed")
                elif name == "dockhand":
                    lines.append("  ◇ dockhand: Docker Compose deployment (host socket access)")
                elif name == "vmware":
                    lines.append("  ◇ vmware: AUR helper build, review PKGBUILD")
                else:
                    lines.append(f"  ◇ {name}: native pacman installation available")
            lines.append("Engine selection does not lock or alter these options.")
            return "\\n".join(lines)

        def _update_addon_status(self):
            if self.query("#addon-install-status"):
                self.query_one("#addon-install-status", Static).update(
                    self._optional_addon_status()
                )

''' +anchor
assert anchor in s
s=s.replace(anchor,new)

anchor='''            self.call_after_refresh(self._update_engine_status)
            self._mount_apps_tools_subcategories()'''
new='''            self.call_after_refresh(self._update_engine_status)
            self.query_one("#tab-containers .pane-scroll").mount(
                Static("Incus, Distrobox, VMware and Dockhand can be selected independently "
                       "of the chosen Docker/Podman/Kiri coexistence mode. "
                       "F5 installs supported selections after typed confirmation.",
                       classes="hint", id="addon-install-status")
            )
            self.call_after_refresh(self._update_addon_status)
            self._mount_apps_tools_subcategories()'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''            self.refresh_profile_controls()
            self.refresh_summary()
            if event.select.id == "container-mode":
                self.call_after_refresh(self._update_engine_status)'''
new='''            self.refresh_profile_controls()
            self.refresh_summary()
            if event.select.id == "container-mode":
                self.call_after_refresh(self._update_engine_status)
                self.call_after_refresh(self._update_addon_status)'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''            servers = [name for name in ("sway", "labwc", "lxqt", "i3")
                       if self.checkbox("#plan-server-" + name)]
            stage_settings = {'''
new='''            servers = [name for name in ("sway", "labwc", "lxqt", "i3")
                       if self.checkbox("#plan-server-" + name)]
            addons = self.selected_addons()
            stage_settings = {'''
assert anchor in s
s=s.replace(anchor,new)
anchor='''                             server_components=servers,
                             stage_selections=stage_settings)'''
new='''                             server_components=servers,
                             stage_selections=stage_settings,
                             container_addons=addons)'''
assert anchor in s
s=s.replace(anchor,new)

anchor='''                f"Kiri/Docker/Podman mode: {self.select_value('#container-mode')} (saved plan only)\\n"'''
new='''                f"Kiri/Docker/Podman mode: {self.select_value('#container-mode')} (saved plan only)\\n"
                f"Optional independent addons: {', '.join(self.selected_addons()) or '(none)'}\\n"'''
assert anchor in s
s=s.replace(anchor,new)

begin=s.index("        def action_install_now(self):")
end=s.index("        def action_upgrade_now(self):",begin)
replacement='''        def action_install_now(self):
            chosen = self.selected_package_names()
            addons = self.selected_addons()
            if not chosen and not addons:
                self.query_one("#status", Static).update(
                    "Select packages or optional container tools first."
                )
                return
            selected = classify(chosen, self.package_versions)
            addon_plan = plan_addons(addons, inventory=self.package_versions)
            if addon_plan.blocked:
                text = "; ".join(f"{name}: {reason}"
                                 for name, reason in addon_plan.blocked.items())
                self.query_one("#status", Static).update(
                    "Cannot install selection: " + text
                )
                return
            missing = list(dict.fromkeys(selected.missing + addon_plan.pacman))
            if len(missing) > 48:
                self.query_one("#status", Static).update(
                    "Select no more than 48 missing native packages per transaction."
                )
                return
            if not missing and not addon_plan.aur and not addon_plan.compose:
                self.query_one("#status", Static).update(
                    "All selected software already installed; :upgrade is a "
                    "separate full-system update action."
                )
                return
            if not addons:
                self.push_screen(
                    ConfirmInstall(missing),
                    lambda approved: (
                        self.exit({"action": "install_packages", "packages": missing})
                        if approved else self.query_one("#status", Static).update(
                            "Installation cancelled; nothing changed."
                        )
                    )
                )
                return
            self.push_screen(
                ConfirmAddonInstall(missing, addons, addon_plan),
                lambda approved: (
                    self.exit({
                        "action": "install_bundle",
                        "packages": selected.missing,
                        "addons": addons,
                    }) if approved else self.query_one("#status", Static).update(
                        "Addon installation cancelled; nothing changed."
                    )
                )
            )

'''
s=s[:begin]+replacement+s[end:]
anchor='''            if cmd in {"plan", "preview", "upgrade-plan"}:'''
s=s.replace(anchor,'''            if cmd == "addons":
                self.query_one("#status", Static).update(
                    self._optional_addon_status().replace("\\n", " | ")
                )
                return
''' +anchor)
anchor='''                    plan = classify(names, self.package_versions)
                    if cmd == "upgrade-plan":'''
s=s.replace(anchor,'''                    plan = classify(names, self.package_versions)
                    addon_plan = plan_addons(
                        self.selected_addons(), inventory=self.package_versions
                    )
                    if cmd == "upgrade-plan":''')
anchor='''                    elif plan.missing:
                        message = (f"INSTALL {len(plan.missing)} MISSING; "'''
s=s.replace(anchor,'''                    elif plan.missing or addon_plan.pacman or addon_plan.aur or addon_plan.compose or addon_plan.blocked:
                        message = (
                            f"INSTALL {len(plan.missing)} NOT INSTALLED APPS; "
                            f"SKIP {len(plan.installed)} INSTALLED; "
                            f"ADDONS pacman={addon_plan.pacman}, AUR={addon_plan.aur}, "
                            f"Dockhand={addon_plan.compose}, blocked={addon_plan.blocked}; "
                            f"COMMAND: "
                        ) + (" ".join(command(profile, list(dict.fromkeys(plan.missing + addon_plan.pacman))))
                             if plan.missing or addon_plan.pacman else "none")
                    elif False:
                        message = (f"INSTALL {len(plan.missing)} NOT INSTALLED; "''')
# the elif False branch intentionally never executes and must be removed cleanly.
begin=s.index("                    elif False:")
end=s.index("                    else:",begin)
s=s[:begin]+s[end:]
s=s.replace('''                    ":summary  :plan (missing only)  :upgrade-plan  :upgrade (full Syu)  "''',
'''                    ":apps-tools  :summary  :plan  :addons  :upgrade-plan  :upgrade  "''')
anchor='''    if isinstance(response, dict) and response.get("action") == "upgrade_packages":
        return {"action": "upgrade_packages", "packages": list(response["packages"])}
    return None'''
new='''    if isinstance(response, dict) and response.get("action") == "upgrade_packages":
        return {"action": "upgrade_packages", "packages": list(response["packages"])}
    if isinstance(response, dict) and response.get("action") == "install_bundle":
        return {"action": "install_bundle",
                "packages": list(response["packages"]),
                "addons": list(response["addons"])}
    return None'''
assert anchor in s
s=s.replace(anchor,new)
p.write_text(s)
print("Patched independent optional addon switches, safe install flow, and saved selections")
