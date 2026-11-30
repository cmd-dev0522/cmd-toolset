from cmdtoolkit.stages import Stage


class ExtendedAppsStage(Stage):
    name = "extended_apps"
    label = "Extended desktop applications and virtualization tools"
    order = 30

    def run(self):
        return self.application.packages.install_section("extended")
