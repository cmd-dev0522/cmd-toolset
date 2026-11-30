from cmdtoolkit.stages import Stage


class I3Stage(Stage):
    name = "i3"
    label = "i3 X11 window manager"
    order = 30

    def run(self):
        return self.application.display.install_i3()
