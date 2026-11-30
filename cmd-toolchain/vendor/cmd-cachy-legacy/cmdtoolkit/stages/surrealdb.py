from cmdtoolkit.stages import Stage


class SurrealDBStage(Stage):
    name = "surrealdb"
    label = "SurrealDB upstream installer"
    order = 70

    def run(self):
        return self.application.special.install_surrealdb()
