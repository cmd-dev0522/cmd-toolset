from cmdtoolkit.stages import Stage


class DockhandStage(Stage):
    name = "dockhand"
    label = "Dockhand container management UI"
    order = 24

    def run(self):
        return self.application.virtualization.install_dockhand()
