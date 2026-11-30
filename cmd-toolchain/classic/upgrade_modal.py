"""Full Arch system-upgrade confirmation with shared terminal theme."""
from cmd_toolchain.tui_textual import ConfirmInstall

class ConfirmSystemUpgrade(ConfirmInstall):
    # Textual CSS type selectors match the concrete screen class rather than
    # an inherited base type. Reuse all active-theme styling, changing only
    # the selector name, so upgrades/addons match the same CLI prompt.
    CSS = ConfirmInstall.CSS.replace("ConfirmInstall", "ConfirmSystemUpgrade")
    """Same typed APPLY gate, explicit full system upgrade warnings."""
    def __init__(self, packages):
        super().__init__(
            packages,
            heading="CMD-TOOLSET  /  FULL SYSTEM UPGRADE REVIEW",
            preview_command="sudo pacman -Syu --needed -- <selected packages>",
            caution="WARNING: -Syu upgrades ALL available Arch packages, not only the selection.",
            action_text="UPGRADE",
        )
        self.plan_items = [
            "FULL SYSTEM UPGRADE: sudo pacman -Syu --needed",
            "ALL available system packages are upgraded, not only these selections.",
            "Already-current packages are skipped; missing packages may be installed.",
            *["pacman: " + str(package) for package in packages],
        ]
