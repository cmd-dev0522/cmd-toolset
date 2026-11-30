"""The final doctor runs even when a confirmed TUI installation fails."""
# -*- coding: utf-8 -*-
import io
import types
import unittest
from unittest.mock import patch

from cmd_toolchain import tui
from cmd_toolchain.tui_model import Settings


class FakeTTY(io.StringIO):
    def isatty(self):
        return True


class TuiFinalDoctorTests(unittest.TestCase):
    def test_failed_install_reports_doctor(self):
        action={"action":"install_selection","packages":["git"],
                "addons":[],"roles":[],"engines":[],"kali_tools":[],
                "repo_setup_enabled":True,"repo_sources":["chaotic_aur"],
                "configure_flatpak":False,"nix_scope":"single-user",
                "post_verify":True}
        module=types.SimpleNamespace(
            classic_available=lambda: True,
            run_original_classic=lambda *a: action)
        loader=types.SimpleNamespace(exec_module=lambda *a: None)
        spec=types.SimpleNamespace(loader=loader)
        state=Settings()
        report={"checks":[{"name":"Chaotic","status":"MISSING",
                           "description":"not configured"}],
                "passed":0,"missing":1}
        with (patch.object(tui.sys,"stdin",FakeTTY()),
              patch.object(tui.sys,"stdout",FakeTTY()),
              patch.object(tui.sys,"stderr",io.StringIO()),
              patch.object(tui,"read_settings",return_value=state),
              patch.object(tui,"load_catalog",return_value=[]),
              patch("cmd_toolchain.tui_textual.CMDToolsetTextual") as generic,
              patch.object(tui.importlib.util,"spec_from_file_location",
                           return_value=spec),
              patch.object(tui.importlib.util,"module_from_spec",
                           return_value=module),
              patch("cmd_toolchain.installation_pipeline.install_selection",
                    side_effect=RuntimeError("simulated failed pacman")) as installer,
              patch("cmd_toolchain.post_install_doctor.report",
                    return_value=report) as doctor,
              patch("cmd_toolchain.post_install_doctor.print_report") as display):
            generic.return_value.run.return_value = action
            code=tui.main([])
        self.assertEqual(code,1)
        installer.assert_called_once()
        doctor.assert_called_once()
        display.assert_called_once_with(report)


if __name__=="__main__":
    unittest.main()
