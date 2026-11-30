from cmdtoolkit.stages import Stage


class LabwcStage(Stage):
    name = "labwc"
    label = "labwc Wayland compositor"
    order = 28

    def run(self):
        return self.application.display.install_labwc()
