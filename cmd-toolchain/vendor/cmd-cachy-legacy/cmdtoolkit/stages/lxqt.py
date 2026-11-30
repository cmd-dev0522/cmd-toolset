from cmdtoolkit.stages import Stage


class LxqtStage(Stage):
    name = "lxqt"
    label = "LXQt lightweight desktop"
    order = 29

    def run(self):
        return self.application.display.install_lxqt()
