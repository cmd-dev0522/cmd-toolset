from cmdtoolkit.stages import Stage


class OmniGetStage(Stage):
    name = "omniget"
    label = "OmniGet installer"
    order = 90

    def run(self):
        return self.application.special.install_omniget()
