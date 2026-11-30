#!/usr/bin/env python3
"""Final built-in rice stage must invoke setup and never auto-switch a desktop."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cmdtoolkit.core.application import ToolkitApplication


class Stage:
    name = "hyprland_caelestia"
    label = "Caelestia"
    tui_kind = "hyprland_rice"


class Runner:
    def __init__(self):
        self.events = []

    def log(self, value):
        self.events.append(value)


stage = Stage()
runner = Runner()
app = ToolkitApplication.__new__(ToolkitApplication)
app.context = SimpleNamespace(
    runner=runner, user="alice",
    root=ROOT, config=SimpleNamespace(path=ROOT / "config/stages.yaml")
)
app.registry = SimpleNamespace(names=lambda: [stage.name], stages=lambda: [stage])
app.debug = False
invocations = []


def finished(command, **kwargs):
    invocations.append(command)
    return SimpleNamespace(returncode=0)


with patch("subprocess.run", finished):
    assert app.run_stage(stage, True) == 0

assert len(invocations) == 1
command = invocations[0]
assert "setup" in command and "switch" not in command
assert "--confirm" in command
assert "hyprland_caelestia" in command
print("PASS: full installation invokes explicit setup, never live rice switch")


def failed(command, **kwargs):
    invocations.append(command)
    return SimpleNamespace(returncode=1)


with patch("subprocess.run", failed):
    assert app.run_stage(stage, True) == 1
assert any("incomplete" in event.lower() for event in runner.events)
print("PASS: failure to set up the rice fails the installation stage")
print("ALL BUILT-IN SETUP DISPATCH TESTS PASSED")
