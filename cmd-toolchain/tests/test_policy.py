import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cmd_toolchain.os_detect import parse_os_release, detect
from cmd_toolchain.repositories import inventory, validate
from cmd_toolchain.install import command, execute

class TestPolicy(unittest.TestCase):
    def test_distros(self):
        inputs={
            "ID=cachyos\nID_LIKE=arch":("arch","pacman","cachyos"),
            "ID=endeavouros\nID_LIKE=arch":("arch","pacman","endeavouros"),
            "ID=arch":("arch","pacman","arch"),
            "ID=athena":("arch","pacman","athena")
        }
        for text,expected in inputs.items():
            profile=detect(parse_os_release(text))
            self.assertEqual((profile.family,profile.provider,profile.variant),expected)

    def test_unsupported_distributions(self):
        for identity in ("ubuntu", "debian", "kali", "fedora", "rhel"):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                detect({"ID": identity})

    def test_repo_guardrails(self):
        cachy=detect({"ID":"cachyos"})
        athena=detect({"ID":"athena"})
        from unittest.mock import patch
        from types import SimpleNamespace
        with patch("cmd_toolchain.extensions.load", return_value=SimpleNamespace(EXTENSION_ID="cachyos")):
            self.assertTrue(validate(cachy,"garuda"))
        with patch("cmd_toolchain.extensions.load", return_value=None), self.assertRaises(ValueError):
            validate(cachy,"garuda")
        with self.assertRaises(ValueError):
            validate(athena,"garuda")
        with self.assertRaises(ValueError):
            validate(athena,"archstrike")
        self.assertEqual(next(r for r in inventory(athena) if r["name"]=="archstrike")["status"],"retired")

    def test_no_side_effects_by_default(self):
        arch=detect({"ID":"arch"})
        self.assertEqual(command(arch,["git"])[0:3],["sudo","pacman","-S"])
        self.assertFalse(execute(command(arch,["git"]))["executed"])
        with self.assertRaises(ValueError):
            command(arch,["git;rm","foo"])
if __name__=="__main__":unittest.main()
