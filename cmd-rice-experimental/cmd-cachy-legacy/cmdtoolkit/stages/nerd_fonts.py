from cmdtoolkit.stages import Stage


class NerdFontsStage(Stage):
    name = "nerd_fonts"
    label = "Complete Nerd Fonts group"
    order = 50

    def run(self):
        return self.application.packages.install_nerd_fonts()
