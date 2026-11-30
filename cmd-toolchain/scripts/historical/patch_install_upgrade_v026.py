#!/usr/bin/env python3
from pathlib import Path
p = Path.home() / "Projects/cmd-toolset/cmd-toolchain-cachy/classic_ui.py"
s = p.read_text()
s = s.replace(
    "    from more_themes import register_extra_themes\n    register_extra_themes(original_themes)",
    "    from more_themes import register_extra_themes\n    from upgrade_modal import ConfirmSystemUpgrade\n    register_extra_themes(original_themes)"
)
begin = s.index("        def action_install_now(self):")
end = s.index("        def action_reload_catalog(self):", begin)
s = s[:begin] + '''        def action_install_now(self):
            selected = self.selected_package_names()
            if not selected:
                self.query_one("#status", Static).update(
                    "Select packages first; installation cancelled."
                )
                return
            plan = classify(selected, self.package_versions)
            if not plan.missing:
                self.query_one("#status", Static).update(
                    f"All {len(plan.installed)} selected packages are already installed. "
                    "Use :upgrade for a confirmed system-wide upgrade."
                )
                return
            if len(plan.missing) > 48:
                self.query_one("#status", Static).update(
                    f"{len(plan.missing)} packages missing; select 48 or fewer per installation."
                )
                return
            missing = plan.missing
            self.push_screen(
                ConfirmInstall(missing),
                lambda approved: (
                    self.exit({"action": "install_packages", "packages": missing})
                    if approved
                    else self.query_one("#status", Static).update(
                        "Installation cancelled; no system modifications."
                    )
                )
            )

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

''' + s[end:]
begin=s.index('''            if cmd in {"plan", "preview"}:''')
end=s.index('''            if cmd in {"rice", "hyprland", "rice-preview"}''',begin)
s=s[:begin]+'''            if cmd in {"plan", "preview", "upgrade-plan"}:
                from cmd_toolchain.install import command
                try:
                    names = self.selected_package_names()
                    plan = classify(names, self.package_versions)
                    if cmd == "upgrade-plan":
                        message = ("FULL SYSTEM UPGRADE: " + " ".join(pacman_upgrade_command(names))
                                   if names else "Select packages first")
                    elif plan.missing:
                        message = (f"INSTALL {len(plan.missing)} MISSING; "
                                   f"SKIP {len(plan.installed)} INSTALLED: "
                                   + " ".join(command(profile, plan.missing)))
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
                    ":summary  :plan (missing only)  :upgrade-plan  :upgrade (full Syu)  "
                    ":theme NAME  :save  :quit; F5 installs missing"
                )
                return
''' +s[end:]
old='''    if isinstance(response, dict) and response.get("action") == "install_packages":
        return list(response["packages"])
    return None'''
new='''    if isinstance(response, dict) and response.get("action") == "install_packages":
        return list(response["packages"])
    if isinstance(response, dict) and response.get("action") == "upgrade_packages":
        return {"action": "upgrade_packages", "packages": list(response["packages"])}
    return None'''
assert old in s
s=s.replace(old,new)
p.write_text(s)
print("Installed missing-only Textual F5 and independently confirmed full system-upgrade action")
