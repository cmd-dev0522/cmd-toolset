from cmdtoolkit.stages import Stage


class HerdrStage(Stage):
    name = "herdr"
    label = "Herdr upstream installer"
    order = 80

    def run(self):
        return self.application.special.install_herdr()
