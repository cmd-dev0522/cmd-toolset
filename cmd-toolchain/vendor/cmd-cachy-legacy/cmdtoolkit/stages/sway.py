from cmdtoolkit.stages import Stage


class SwayStage(Stage):
    name = "sway"
    label = "Sway Wayland compositor"
    order = 27

    def run(self):
        return self.application.display.install_sway()
