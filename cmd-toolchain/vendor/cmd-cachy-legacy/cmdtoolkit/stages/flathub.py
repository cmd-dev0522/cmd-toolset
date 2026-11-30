from cmdtoolkit.stages import Stage


class FlathubStage(Stage):
    name = "flathub"
    label = "Flathub system remote"
    order = 60

    def run(self):
        return self.application.special.install_flathub()
