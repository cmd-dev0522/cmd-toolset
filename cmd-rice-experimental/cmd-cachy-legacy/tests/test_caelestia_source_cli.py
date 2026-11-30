#!/usr/bin/env python3
"""Read-only Caelestia source CLI and installer dispatch checks.

Never invokes an actual Caelestia install, pacman, sudo, or changes Hyprland.
"""
from pathlib import Path
from types import SimpleNamespace
import os
import sys

ROOT=Path("/home/denia/.local/share/cmd-cachy/source")
sys.path.insert(0,str(ROOT))
from cmdtoolkit.core.application import ToolkitApplication
from cmdtoolkit.managers.hyprland import HyprlandManager

context=SimpleNamespace(
    user="denia",
    user_home=lambda: Path("/home/denia"),
    runner=SimpleNamespace(log=lambda message: None, run=lambda cmd, **kwargs: SimpleNamespace(returncode=0)),
)
manager=HyprlandManager(context,None,None)
binary=manager.build_caelestia_cli()
assert binary.is_file()
assert str(binary).endswith("caelestia-cli-venv/bin/caelestia")
print("PASS: source-built CLI reused (no reinstall or pacman changes)")
status=manager.caelestia_source_status()
assert status["source_cli"]==str(binary)
assert status["inaccessible_shell_dir"] is True
import shutil
assert status["quickshell"] == (shutil.which("qs") or "")
print("PASS: read-only detection of old root-owned shell path and actual Quickshell command")
events=[]
class SafeRunner:
    def log(self,message):
        events.append(("log",message))
    def run(self,command,**kwargs):
        events.append(("run",command,kwargs))
        return SimpleNamespace(returncode=0)
fake=SafeRunner()
manager.runner=fake
manager.packages=SimpleNamespace(
    aur_helper=lambda:"paru",
    install_entry=lambda e: (_ for _ in ()).throw(AssertionError("Must not use failed AUR CLI fallback")),
)
manager.prepare_rice=lambda name:(events.append(("backup",name)),events.append(("ensure_base",)))
manager.build_caelestia_cli=lambda force=False:binary
result=manager.install_caelestia()
assert result==0
assert ("ensure_base",) in events
assert ("backup","caelestia") in events
commands=[item for item in events if item[0]=="run"]
assert len(commands)==1,commands
run=commands[0]
assert run[1]==[str(binary),"install","--aur-helper","paru","--noconfirm"],run
assert run[2]["user"]=="denia"
print("PASS: installer dispatch uses only isolated source CLI and target user")

real=ToolkitApplication(ROOT,config_path=Path("/home/denia/.config/cmd-cachyos-stack/selection.yaml"))
assert real.hyprland.caelestia_source_status()["source_cli"]==str(binary)
print("PASS: real toolkit application identifies isolated Caelestia build")
