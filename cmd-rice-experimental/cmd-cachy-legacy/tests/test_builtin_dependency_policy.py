#!/usr/bin/env python3
"""Protected dependency transactions must not displace other user rices."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cmdtoolkit.managers.rice_profiles import UserRiceProfiles
from cmdtoolkit.managers.rice_lifecycle import RiceSafetyError


with tempfile.TemporaryDirectory(prefix="rice-dependency-") as tmp:
    home = Path(tmp)
    calls = []

    def pacman(command, **kwargs):
        calls.append(command)
        if command[:2] == ["pacman", "-Q"] and command[-1] in ("quickshell-git", "quickshell", "noctalia-qs"):
            return SimpleNamespace(returncode=0, stdout="noctalia-qs 1.0\n")
        return SimpleNamespace(returncode=1, stdout="")

    with patch("cmdtoolkit.managers.rice_profiles.pwd.getpwnam",
               lambda name: SimpleNamespace(pw_uid=os.geteuid(), pw_dir=str(home))), \
         patch("cmdtoolkit.managers.rice_profiles.subprocess.run", pacman):
        user = UserRiceProfiles(SimpleNamespace(context=SimpleNamespace(user="tester")))
        user.requirements = lambda name: {
            "rice": name, "missing": ["quickshell-git"],
            "installed": {}, "upgrade": [],
        }
        try:
            user.install_shared_dependencies("caelestia", confirmed=True)
        except RiceSafetyError as error:
            assert "noctalia-qs" in str(error)
        else:
            raise AssertionError("Caelestia dependency installer replaced Noctalia provider")
        assert all("-S" not in command for command in calls)
        print("PASS: existing Noctalia Quickshell provider blocks destructive replacement")

        provider = UserRiceProfiles.requirements(user, "caelestia")
        assert "quickshell-git" in provider["missing"]
        print("PASS: virtual Noctalia provider cannot satisfy exact quickshell-git")

        calls.clear()
        try:
            user.install_shared_dependencies("ryoku", confirmed=True)
        except RiceSafetyError as error:
            assert "full packaged desktop conversion" in str(error)
        else:
            raise AssertionError("Unsafe Ryoku global conversion was allowed")
        assert not calls
        print("PASS: Ryoku cannot be installed with an ordinary AUR transaction")

print("ALL SHARED DEPENDENCY GUARDS PASSED")
