from . import Stage


class DistroboxStage(Stage):
    name = "distrobox"
    label = "Distrobox with rootless Podman"
    order = 22

    def run(self):
        return self.application.virtualization.install_distrobox()
