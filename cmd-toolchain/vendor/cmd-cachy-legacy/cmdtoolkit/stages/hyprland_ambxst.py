from cmdtoolkit.stages import Stage


class HyprlandAmbxstStage(Stage):
    name = "hyprland_ambxst"
    label = "Hyprland rice trigger: Ambxst"
    order = 29

    def run(self):
        return self.application.rice_command("setup", target=self.name, confirmed=True)
