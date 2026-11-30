from __future__ import annotations

import shutil


class ServiceManager:
    def __init__(self, context):
        self.context = context
        self.runner = context.runner

    def configure(self):
        if self.context.config.feature_enabled("nix"):
            for unit in ("nix-daemon.socket", "nix-daemon.service"):
                probe = self.runner.run(["systemctl", "list-unit-files", unit], check=False, capture=True)
                if probe.returncode == 0 and unit in (probe.stdout or ""):
                    enabled = self.runner.run(["systemctl", "enable", "--now", unit], check=False)
                    if enabled.returncode == 0:
                        break
        if shutil.which("fc-cache"):
            self.runner.run(["fc-cache", "-f"], check=False)
        if shutil.which("update-desktop-database"):
            self.runner.run(["update-desktop-database"], check=False)
