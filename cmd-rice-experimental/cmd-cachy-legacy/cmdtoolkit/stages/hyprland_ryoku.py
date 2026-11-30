from cmdtoolkit.stages import Stage


class HyprlandRyokuStage(Stage):
    name = "hyprland_ryoku"
    label = "Hyprland rice trigger: Ryoku"
    order = 27

    def run(self):
        return self.application.rice_command("setup", target=self.name, confirmed=True)
