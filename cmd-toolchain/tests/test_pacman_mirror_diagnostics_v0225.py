"""Installer error diagnostics stay read-only and never change mirrors."""
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

from cmd_toolchain.install import execute, command
from cmd_toolchain.os_detect import current


class PacmanMirrorDiagnosticsTests(unittest.TestCase):
    def test_pacman_404_failure_has_actionable_guidance(self):
        argv = command(current(), ["git"])
        with patch("cmd_toolchain.install.shutil.which", return_value="/usr/bin/sudo"), \
             patch("cmd_toolchain.install.subprocess.run",
                   return_value=CompletedProcess(argv, 1)) as runner:
            with self.assertRaisesRegex(RuntimeError, "cachyos-rate-mirrors") as raised:
                execute(argv, apply=True)
        self.assertIn("sudo pacman -Syu", str(raised.exception))
        self.assertIn("will not change mirrors", str(raised.exception))
        runner.assert_called_once_with(argv, check=False)

    def test_dry_run_never_installs(self):
        argv = command(current(), ["git"])
        with patch("cmd_toolchain.install.subprocess.run") as runner:
            result = execute(argv, apply=False)
        self.assertFalse(result["executed"])
        runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
