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
            "ID=ubuntu\nID_LIKE=debian":("debian","nix","ubuntu"),
            "ID=kali\nID_LIKE=debian":("debian","nix","kali"),
            "ID=debian":("debian","nix","debian"),
            "ID=cachyos\nID_LIKE=arch":("arch","pacman","cachyos"),
            "ID=endeavouros\nID_LIKE=arch":("arch","pacman","endeavouros"),
            "ID=arch":("arch","pacman","arch"),
            "ID=athena":("arch","pacman","athena")
        }
        for text,expected in inputs.items():
            profile=detect(parse_os_release(text))
            self.assertEqual((profile.family,profile.provider,profile.variant),expected)

    def test_repo_guardrails(self):
        cachy=detect({"ID":"cachyos"})
        athena=detect({"ID":"athena"})
        self.assertTrue(validate(cachy,"garuda"))
        with self.assertRaises(ValueError):
            validate(athena,"garuda")
        with self.assertRaises(ValueError):
            validate(athena,"archstrike")
        self.assertEqual(next(r for r in inventory(athena) if r["name"]=="archstrike")["status"],"retired")

    def test_no_side_effects_by_default(self):
        ubuntu=detect({"ID":"ubuntu"})
        arch=detect({"ID":"arch"})
        self.assertEqual(command(ubuntu,["git"])[0:3],["nix","profile","install"])
        self.assertEqual(command(arch,["git"])[0:3],["sudo","pacman","-S"])
        self.assertFalse(execute(command(arch,["git"]))["executed"])
        with self.assertRaises(ValueError):
            command(ubuntu,["git"],"pacman")
        with self.assertRaises(ValueError):
            command(arch,["git;rm","foo"])
if __name__=="__main__":unittest.main()
