from __future__ import annotations


class DisplayManager:
    def __init__(self, context):
        self.context = context
        self.runner = context.runner

    def install_packages(self, label, packages):
        self.runner.log(f"Installing display stack: {label}")
        self.runner.run(["pacman", "-S", "--needed", "--noconfirm", *packages])
        return 0

    def install_cosmic(self):
        return self.install_packages("COSMIC", ["cosmic"])

    def install_sway(self):
        return self.install_packages(
            "Sway",
            ["sway", "swaybg", "swayidle", "swaylock", "waybar", "wmenu", "xdg-desktop-portal-wlr", "xorg-xwayland"],
        )

    def install_labwc(self):
        return self.install_packages("labwc", ["labwc", "bemenu", "xorg-xwayland"])

    def install_lxqt(self):
        return self.install_packages("LXQt", ["lxqt"])

    def install_i3(self):
        return self.install_packages("i3", ["i3-wm", "i3status", "i3lock", "dmenu"])
