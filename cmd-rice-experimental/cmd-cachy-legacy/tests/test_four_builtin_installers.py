#!/usr/bin/env python3
"""Source-layout tests for four built-in rices; no package or desktop changes."""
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
from cmdtoolkit.managers import rice_builtin_installers as builtin


def make_file(path, value="test\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


with tempfile.TemporaryDirectory(prefix="four-rices-") as temporary:
    root = Path(temporary)
    home = root / "linux-user"
    home.mkdir()
    # Use the exact layouts from the four official upstream projects.
    cae_dots = root / "caelestia"
    cae_shell = root / "caelestia-shell"
    end4 = root / "end4"
    ambxst = root / "ambxst"
    make_file(cae_dots / "hypr/hyprland.lua")
    make_file(cae_shell / "shell.qml")
    make_file(cae_shell / "components/Example.qml")
    make_file(end4 / "dots/.config/hypr/hyprland.lua")
    make_file(end4 / "dots/.config/quickshell/ii/shell.qml")
    make_file(end4 / "dots/.config/quickshell/ii/modules/common/widgets/shapes/Rounded.qml")
    make_file(ambxst / "shell.qml")
    checkouts = {
        "caelestia-dots": cae_dots,
        "caelestia-shell": cae_shell,
        "end4-dots": end4,
        "ambxst": ambxst,
    }

    def fake_checkout(owner, name, url, **options):
        assert name in checkouts
        return checkouts[name]

    with patch("cmdtoolkit.managers.rice_profiles.pwd.getpwnam",
               lambda name: SimpleNamespace(pw_uid=os.geteuid(), pw_dir=str(home))), \
         patch.object(builtin, "git_checkout", fake_checkout):
        owner = UserRiceProfiles(SimpleNamespace(context=SimpleNamespace(user="linux-user")))

        for name in ("caelestia", "end4", "ambxst"):
            assert owner.install_catalog(name, confirmed=True)
            path = owner._profile(name)[1]
            assert (path / "hypr/hyprland.lua").is_file()
            assert not (home / ".config/hypr").exists(), (
                "Preparing an inactive rice should never modify the live desktop"
            )
            print("PASS: safe built-in source layout for", name)

        end = owner._profile("end4")[1]
        assert (end / "quickshell/ii/modules/common/widgets/shapes/Rounded.qml").is_file()
        print("PASS: End-4 nested dots/.config and QML submodule preserved")

        cae = owner._profile("caelestia")[1]
        assert (cae / "quickshell/caelestia/shell.qml").is_file()
        print("PASS: Caelestia separate native shell source preserved")

        amb = owner._profile("ambxst")[1]
        assert "loadfile" in (amb / "hypr/hyprland.lua").read_text()
        print("PASS: Ambxst Hyprland Lua integration staged safely")

        try:
            owner.install_catalog("caelestia", confirmed=True)
        except RiceSafetyError as error:
            assert "already exists" in str(error)
        else:
            raise AssertionError("Existing Caelestia profile was overwritten")

        ryoku = root / "ryoku-materialized-config"
        make_file(ryoku / "hypr/hyprland.lua")
        assert owner.install_from_directory("ryoku", ryoku, confirmed=True)
        assert (owner._profile("ryoku")[1] / "hypr/hyprland.lua").is_file()
        print("PASS: existing Ryoku package materialization can be staged per user")

        # A staging-only install never modifies package databases or live files.
        assert not (home / ".config").exists()
        assert sorted(owner.list()["profiles"]) == [
            "ambxst", "caelestia", "end4", "ryoku"
        ]
        assert owner.list()["active"] == "untracked"

print("ALL FOUR-RICE SOURCE TESTS PASSED")
