"""Terminal-style optional container addon confirmation, theme inherited."""
from cmd_toolchain.tui_textual import ConfirmInstall

class ConfirmAddonInstall(ConfirmInstall):
    # Textual CSS type selectors match the concrete screen class rather than
    # an inherited base type. Reuse all active-theme styling, changing only
    # the selector name, so upgrades/addons match the same CLI prompt.
    CSS = ConfirmInstall.CSS.replace("ConfirmInstall", "ConfirmAddonInstall")
    def __init__(self, packages, addons, plan):
        super().__init__(
            packages,
            heading="CMD-TOOLSET  /  CONTAINER INSTALL REVIEW",
            preview_command="container and package installation preview",
            caution="Docker socket access may grant host control; APPLY required.",
            action_text="INSTALL",
        )
        self.addons = list(addons)
        self.plan = plan
        self.plan_items = (
            ["Native packages: " + (", ".join(packages) or "(none)"),
             "Container / VM addons: " + (", ".join(self.addons) or "(none)")]
            + (["REVIEW: VMware requires an interactive AUR build. Inspect PKGBUILD."]
               if plan.aur else [])
            + (["REVIEW: Dockhand runs as a container with access to the Docker "
                 "socket (host-management privileges); it binds only to "
                 "127.0.0.1:3000."] if plan.compose else [])
            + ["Engine coexistence mode stays unchanged.",
               "Incus services are not initialized automatically.",
               "VMware kernel modules are not modified or enabled."]
        )
