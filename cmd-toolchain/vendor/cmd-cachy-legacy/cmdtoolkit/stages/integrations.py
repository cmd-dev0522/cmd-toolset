from cmdtoolkit.stages import Stage


class IntegrationsStage(Stage):
    name = "integrations"
    label = "Toolkit commands, shell hooks and MOTD"
    order = 100

    def run(self):
        return self.application.integrations.install()
