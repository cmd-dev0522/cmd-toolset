"""Single CMD Toolset CLI and automatic OS extension discovery."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cmd_toolchain.os_detect import detect
from cmd_toolchain.extensions import load, describe
from cmd_toolchain.cli import main


class TestUnifiedToolset(unittest.TestCase):
    def test_cachyos_extension_loaded_automatically(self):
        profile = detect({"ID": "cachyos", "ID_LIKE": "arch"})
        extension = load(profile)
        if extension is None:
            self.skipTest("Optional CachyOS extension repository not installed")
        self.assertEqual(extension.EXTENSION_ID, "cachyos")
        self.assertTrue(extension.doctor(profile)["package_catalog_present"])
        self.assertEqual(describe(profile, extension)["active"], "cachyos")

    def test_athena_extension_loaded_automatically(self):
        profile = detect({"ID": "athena", "ID_LIKE": "arch"})
        extension = load(profile)
        if extension is None:
            self.skipTest("Optional Athena extension repository not installed")
        self.assertEqual(extension.EXTENSION_ID, "athena")
        self.assertIn("wsl", extension.doctor(profile))

    def test_generic_arch_and_debian_have_no_extension(self):
        for identity in ("arch", "ubuntu", "kali", "debian", "endeavouros"):
            with self.subTest(identity=identity):
                profile = detect({"ID": identity})
                self.assertIsNone(load(profile))

    def test_absent_extension_does_not_break_universal_installer(self):
        with tempfile.TemporaryDirectory() as directory:
            profile = detect({"ID": "cachyos"})
            self.assertIsNone(load(profile, workspace=Path(directory)))

    def run_cli(self, profile, argv):
        out = io.StringIO()
        with patch("cmd_toolchain.cli.current", return_value=profile):
            with contextlib.redirect_stdout(out):
                main(argv)
        return json.loads(out.getvalue())

    def test_single_command_uses_cachy_extension(self):
        profile = detect({"ID": "cachyos"})
        if load(profile) is None:
            self.skipTest("Optional CachyOS extension repository not installed")
        response = self.run_cli(profile, ["garuda-plan"])
        self.assertEqual(response["repository"], "garuda")
        self.assertEqual(response["mode"], "plan-only")
        self.assertTrue(response["curated_packages"])

    def test_universal_commands_work_with_cachy_extension(self):
        profile = detect({"ID": "cachyos"})
        output = self.run_cli(profile, ["install", "git", "mise"])
        self.assertEqual(output["argv"][:4], ["sudo", "pacman", "-S", "--needed"])
        self.assertFalse(output["executed"])
        self.assertEqual(self.run_cli(profile, ["extensions"])["active"],
                         "cachyos" if load(profile) else None)

    def test_single_command_uses_athena_extension(self):
        profile = detect({"ID": "athena"})
        if load(profile) is None:
            self.skipTest("Optional Athena extension repository not installed")
        output = self.run_cli(profile, ["wsl-info"])
        self.assertIn("headless", output)
        self.assertTrue(output["headless"])

    def test_incorrect_extension_command_is_not_available(self):
        profile = detect({"ID": "cachyos"})
        with patch("cmd_toolchain.cli.current", return_value=profile):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    main(["wsl-info"])

    def test_generic_universal_command_without_extension(self):
        profile = detect({"ID": "ubuntu"})
        output = self.run_cli(profile, ["install", "git"])
        self.assertEqual(output["argv"][0:3], ["nix", "profile", "install"])
        self.assertFalse(output["executed"])


if __name__ == "__main__":
    unittest.main()
