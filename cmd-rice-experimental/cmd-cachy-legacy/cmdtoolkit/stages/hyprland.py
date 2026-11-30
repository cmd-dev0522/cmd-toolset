from cmdtoolkit.stages import Stage


class HyprlandStage(Stage):
    name = "hyprland"
    label = "Hyprland base (preserve desktop and greeter)"
    order = 26

    def run(self):
        return self.application.hyprland.ensure_base()
