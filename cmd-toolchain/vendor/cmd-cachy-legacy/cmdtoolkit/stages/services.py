from cmdtoolkit.stages import Stage


class ServicesStage(Stage):
    name = "services"
    label = "Services and desktop/font cache refresh"
    order = 110

    def run(self):
        return self.application.services.configure()
