from . import Stage


class IncusStage(Stage):
    name = "incus"
    label = "Incus containers and virtual machines"
    order = 21

    def run(self):
        return self.application.virtualization.install_incus()
