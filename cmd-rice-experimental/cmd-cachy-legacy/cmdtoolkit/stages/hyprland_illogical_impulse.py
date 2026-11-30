from cmdtoolkit.stages import Stage


class HyprlandIllogicalImpulseStage(Stage):
    name = "hyprland_illogical_impulse"
    label = "Hyprland rice trigger: Illogical Impulse"
    order = 26

    def run(self):
        return self.application.rice_command("setup", target=self.name, confirmed=True)
