from . import Stage


class VMwareStage(Stage):
    name = "vmware"
    label = "VMware Workstation packages only"
    order = 23

    def run(self):
        return self.application.virtualization.install_vmware()
