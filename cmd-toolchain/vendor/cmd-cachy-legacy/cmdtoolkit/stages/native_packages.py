from cmdtoolkit.stages import Stage


class NativePackagesStage(Stage):
    name = "native_packages"
    label = "Native CachyOS/Arch packages"
    order = 20

    def run(self):
        return self.application.packages.install_section("native")
