from . import Stage


class ContainersStage(Stage):
    name = "containers"
    label = "Docker and Podman container runtimes"
    order = 21

    def run(self):
        return self.application.virtualization.install_containers()
