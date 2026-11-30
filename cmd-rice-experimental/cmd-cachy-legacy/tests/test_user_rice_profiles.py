#!/usr/bin/env python3
"""Mock/home-only integration tests for user-scoped rice profiles."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cmdtoolkit.managers.rice_lifecycle import RiceSafetyError
from cmdtoolkit.managers.rice_profiles import UserRiceProfiles


def file(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


with tempfile.TemporaryDirectory(prefix="cmd-rice-users-") as temporary:
    sandbox = Path(temporary)
    homes = {name: sandbox / name for name in ("alice", "bob")}
    for home in homes.values():
        home.mkdir(mode=0o700)
    file(homes["alice"] / ".config/hypr/hyprland.lua", "CAELESTIA=true\n")
    file(homes["alice"] / ".config/quickshell/caelestia/shell.qml", "original QML\n")
    file(homes["bob"] / ".config/hypr/hyprland.lua", "BOB=true\n")

    def fake_getpwnam(username):
        return SimpleNamespace(pw_uid=os.geteuid(), pw_dir=str(homes[username]))

    def fake_app(username):
        return SimpleNamespace(context=SimpleNamespace(user=username))

    end4 = sandbox / "source-end4"
    file(end4 / ".config/hypr/hyprland.lua", "END4=true\n")
    file(end4 / ".config/quickshell/ii/shell.qml", "end4 QML\n")
    file(end4 / ".config/quickshell/ii/modules/common/widgets/shapes/sample.qml", "shape\n")

    with patch("cmdtoolkit.managers.rice_profiles.pwd.getpwnam", fake_getpwnam):
        alice = UserRiceProfiles(fake_app("alice"))
        bob = UserRiceProfiles(fake_app("bob"))
        assert alice.list()["profiles"] == []
        assert alice.list()["active"] == "untracked"
        assert alice.import_current("hyprland_caelestia", confirmed=True)
        native = homes["alice"] / ".local/share/cmd-cachyos-stack/rice-profiles/caelestia/runtime/lib/caelestia/version"
        file(native, "#!/bin/sh\necho test\n")
        native.chmod(0o755)
        cli = homes["alice"] / ".local/share/cmd-cachyos-stack/rices/caelestia-cli-venv/bin/caelestia"
        file(cli, "#!/bin/sh\n")
        cli.chmod(0o755)
        assert alice.list()["active"] == "caelestia"
        assert alice.install_from_directory("hyprland_illogical_impulse", end4, confirmed=True)
        assert alice.list()["profiles"] == ["caelestia", "end4"]
        assert bob.import_current("end4", confirmed=True)
        assert bob.list()["profiles"] == ["end4"]

        with patch.object(alice, "_hyprland_session_running", lambda: False), \
             patch("cmdtoolkit.managers.rice_profiles.shutil.which", side_effect=lambda name: "/usr/bin/" + name), \
             patch.object(alice, "requirements", lambda name: {"rice": name, "installed": {"quickshell-git": "quickshell-git 1.0"}, "missing": [], "upgrade": []}):
            result = alice.activate("end4", confirmed=True)
            assert "Activated end4" in result
            assert (homes["alice"] / ".config/hypr/hyprland.lua").read_text() == "END4=true\n"
            assert not (homes["alice"] / ".config/quickshell/caelestia").exists()
            assert (homes["alice"] / ".local/share/cmd-cachyos-stack/rice-profiles/caelestia/quickshell/caelestia/shell.qml").read_text() == "original QML\n"
            assert (homes["bob"] / ".config/hypr/hyprland.lua").read_text() == "BOB=true\n"
            assert alice.list()["active"] == "end4"
            assert bob.list()["active"] == "end4"
            print("PASS: Alice can switch without touching Bob's rice or system libraries")

            # Later changes to the live profile must survive switching away.
            file(homes["alice"] / ".config/hypr/hyprland.lua", "END4_EDITED=true\n")
            with patch("cmdtoolkit.managers.rice_profiles.shutil.which", side_effect=lambda name: "/usr/bin/" + name), \
                 patch.object(alice, "requirements", lambda name: {"rice": "caelestia", "installed": {"quickshell-git": "quickshell-git 1.0"}, "missing": [], "upgrade": []}):
                assert "Activated caelestia" in alice.rollback(confirmed=True)
            env_file = homes["alice"] / ".config/environment.d/90-cmd-cachy-rice.conf"
            assert "CAELESTIA_LIB_DIR=" in env_file.read_text()
            assert (homes["alice"] / ".config/hypr/hyprland.lua").read_text() == "CAELESTIA=true\n"
            assert (homes["alice"] / ".local/share/cmd-cachyos-stack/rice-profiles/end4/hypr/hyprland.lua").read_text() == "END4_EDITED=true\n"
            assert (homes["bob"] / ".config/hypr/hyprland.lua").read_text() == "BOB=true\n"
            print("PASS: rollback selects previous user rice, preserving End-4 edits")

            with patch.object(alice, "_hyprland_session_running", lambda: True):
                try:
                    alice.activate("end4", confirmed=True)
                except RiceSafetyError as exc:
                    assert "Log out" in str(exc)
                else:
                    raise AssertionError("Changing live Hyprland config must be blocked")
            assert alice.list()["active"] == "caelestia"
            print("PASS: live Hyprland session refuses unsafe rice switching")

            try:
                alice.remove("caelestia", confirmed=True)
            except RiceSafetyError as exc:
                assert "active" in str(exc)
            else:
                raise AssertionError("Active rice was removed")
            assert "Archived inactive profile" in alice.remove("end4", confirmed=True)
            assert alice.list()["profiles"] == ["caelestia"]
            assert (homes["bob"] / ".config/hypr/hyprland.lua").read_text() == "BOB=true\n"
            print("PASS: remove archives only an inactive user profile, not packages")

        # No installed source should ever execute an upstream shell installer.
        try:
            bob.install_from_directory("ambxst", sandbox / "missing", confirmed=True)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("Missing source unexpectedly installed")

print("ALL MULTI-USER RICE PROFILE TESTS PASSED (isolated temp homes)")
