#!/usr/bin/env python3
"""Legacy system safety and read-only watchdog regression tests."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cmdtoolkit.managers import rice_lifecycle as lifecycle
from cmdtoolkit.managers import rice_watchdog as watchdog

capability = lifecycle.rollback_capabilities()
assert "supported" in capability and isinstance(capability["reasons"], list)
with patch.object(lifecycle, "root_fstype", lambda: "overlay"):
    assert not lifecycle.rollback_capabilities()["supported"]
print("PASS: unsupported snapshot layouts are blocked")

app = SimpleNamespace(context=SimpleNamespace(user="denia"))
manager = lifecycle.RiceLifecycle(app)
try:
    manager._legacy_destructive_switch_disabled("hyprland_caelestia", confirmed=True)
except lifecycle.RiceSafetyError as exc:
    assert "disabled" in str(exc)
else:
    raise AssertionError("Old system-wide destructive rice switching still enabled")
print("PASS: old uninstall/reinstall switch path disabled")

with tempfile.TemporaryDirectory(prefix="cmd-rice-recovery-") as td:
    home = Path(td)
    file = home / ".config/hypr/hyprland.lua"
    file.parent.mkdir(parents=True)
    file.write_text("before\n")
    archive, saved = lifecycle.user_config_backup(home, home / "archive")
    file.write_text("after\n")
    created = home / ".config/quickshell/caelestia/shell.qml"
    created.parent.mkdir(parents=True)
    created.write_text("new shell\n")
    lifecycle.restore_user_config(home, archive, saved)
    assert file.read_text() == "before\n"
    assert not created.exists()
    assert list((home / ".local/state/cmd-cachyos-stack/rice-recovery").rglob("shell.qml"))
    print("PASS: recovery restores prior user config and quarantines new files")

    transaction = {
        "id": "MOCK", "user": "denia", "user_home": str(home),
        "previous": "", "target": "caelestia", "snapshot": 123,
        "config_archive": str(archive), "paths": saved,
        "greeter": "cosmic-greeter", "failure_checks": 0,
        "status": "pending-login",
    }
    guard = {"transaction": transaction}
    events = []
    def state_read():
        return guard
    def state_save(value):
        guard.update(value)
    common = [
        patch.object(watchdog, "load_state", state_read),
        patch.object(watchdog, "save_state", state_save),
        patch.object(watchdog, "preserved_greeter", lambda: "cosmic-greeter"),
        patch.object(watchdog, "greeter_healthy", lambda: True),
        patch.object(watchdog, "LOCK", home / "watchdog.lock"),
        patch.object(watchdog.os, "geteuid", lambda: 0),
        patch.object(watchdog, "running_processes",
                     lambda user: [("hyprland", "Hyprland"), ("qs", "qs -p caelestia")]),
    ]
    with common[0], common[1], common[2], common[3], common[4], common[5], common[6]:
        assert watchdog.check_transaction() == 0
        assert guard["transaction"]["status"] == "pending-login"
        assert watchdog.check_transaction() == 0
        assert guard["active"] == "caelestia"
        print("PASS: old watchdog commits only after two healthy checks")
        guard.clear()
        guard["transaction"] = dict(transaction, healthy_checks=0, status="pending-login")
        with patch.object(watchdog, "running_processes",
                          lambda user: [("hyprland", "Hyprland")]), \
             patch.object(watchdog, "rollback_transaction",
                          lambda trx: events.append("rollback") or "mocked"):
            for _ in range(3):
                watchdog.check_transaction()
        assert events == ["rollback"]
        assert guard["transaction"]["status"] == "rollback-pending"
        print("PASS: watchdog schedules rollback after three failed shell checks")

print("ALL LEGACY RICE SAFETY TESTS PASSED")
