from cmdtoolkit.stages import Stage


class HyprlandCustomRiceStage(Stage):
    name = "hyprland_custom_rice"
    label = "Custom Rice"
    order = 29

    def run(self):
        return self.application.hyprland.install_custom_rice()
