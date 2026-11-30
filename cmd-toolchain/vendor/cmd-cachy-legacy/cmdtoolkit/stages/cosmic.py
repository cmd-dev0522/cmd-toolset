from cmdtoolkit.stages import Stage


class CosmicStage(Stage):
    name = "cosmic"
    label = "COSMIC desktop"
    order = 25

    def run(self):
        return self.application.display.install_cosmic()
