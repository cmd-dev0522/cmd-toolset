from cmdtoolkit.stages import Stage


class SecurityPackagesStage(Stage):
    name = "security_packages"
    label = "Athena and BlackArch security-layer packages"
    order = 40

    def run(self):
        return self.application.packages.install_section("security")
