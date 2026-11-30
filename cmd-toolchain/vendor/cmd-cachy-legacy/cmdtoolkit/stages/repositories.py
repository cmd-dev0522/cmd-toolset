from cmdtoolkit.stages import Stage


class RepositoriesStage(Stage):
    name = "repositories"
    label = "Repositories and mirror/key setup"
    order = 10

    def run(self):
        return self.application.repositories.setup()
