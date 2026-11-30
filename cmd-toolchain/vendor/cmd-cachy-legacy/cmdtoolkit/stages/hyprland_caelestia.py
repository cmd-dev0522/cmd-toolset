from cmdtoolkit.stages import Stage


class HyprlandCaelestiaStage(Stage):
    name = "hyprland_caelestia"
    label = "Hyprland rice trigger: Caelestia"
    order = 28

    def run(self):
        return self.application.rice_command("setup", target=self.name, confirmed=True)
