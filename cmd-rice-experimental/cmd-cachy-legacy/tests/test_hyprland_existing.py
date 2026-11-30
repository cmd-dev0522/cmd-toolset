#!/usr/bin/env python3
"""Safe existing-Hyprland adoption and rice backup regression tests.

All package calls are mocked; no repository, compositor, or dotfile is changed.
"""
import hashlib
import os
import pwd
import sys
import tarfile
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT=Path("/home/denia/.local/share/cmd-cachy/source")
sys.path.insert(0,str(ROOT))
from cmdtoolkit.managers.hyprland import HyprlandManager
from cmdtoolkit.stages.hyprland import HyprlandStage

class FakeRepository:
    def __init__(self, installed):
        self.packages=set(installed)
        self.queried=[]
    def installed(self,name,quiet=False):
        self.queried.append((name,quiet))
        return name in self.packages

class FakeRunner:
    def __init__(self):
        self.logs=[]
        self.calls=[]
    def log(self,message):
        self.logs.append(message)
    def run(self,command,**kwargs):
        self.calls.append((command,kwargs))
        return SimpleNamespace(returncode=0)

def build(home,installed):
    repo=FakeRepository(installed)
    runner=FakeRunner()
    ctx=SimpleNamespace(
        user=pwd.getpwuid(os.getuid()).pw_name,
        user_home=lambda:home,
        runner=runner,
    )
    return HyprlandManager(ctx,repo,None),repo,runner

def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

with tempfile.TemporaryDirectory(prefix="existing-hyprland-safe-") as t:
    home=Path(t)
    config=home/".config/hypr/hyprland.conf"
    config.parent.mkdir(parents=True)
    config.write_text("# custom working config - do not delete\nexec-once = custom-status-bar\n")
    caelestia=home/".config/quickshell/caelestia/shell.qml"
    caelestia.parent.mkdir(parents=True)
    caelestia.write_text("ShellRoot { }")
    original=(checksum(config),checksum(caelestia))
    reference=HyprlandManager.BASE_PACKAGES
    existing, repo, runner=build(home,reference)
    status=existing.existing_status()
    assert status["installed"] and not status["missing"]
    assert any("caelestia" in path for path in status["config_paths"])
    assert existing.ensure_base()==0
    assert not runner.calls,runner.calls
    assert original==(checksum(config),checksum(caelestia))
    print("PASS: fully installed Hyprland base is reused without package or file changes")
    missing=reference.copy()
    missing.remove("hyprpolkitagent")
    manager, repo, runner=build(home,missing)
    assert manager.ensure_base()==0
    assert len(runner.calls)==1
    command=runner.calls[0][0]
    assert command==["pacman","-S","--needed","--noconfirm","hyprpolkitagent"],command
    assert all("-Rns" not in line[0] for line in runner.calls)
    assert original==(checksum(config),checksum(caelestia))
    print("PASS: existing Hyprland only adds missing support, never reinstalls or uninstalls it")
    manager,repo,runner=build(home,reference+["noctalia-shell"])
    assert manager.ensure_base()==0
    assert not runner.calls
    print("PASS: Noctalia remains untouched until final rice stage (greeter safe)")
    manager,repo,runner=build(home,[])
    assert manager.ensure_base()==0
    assert runner.calls[0][0]==["pacman","-S","--needed","--noconfirm",*reference]
    print("PASS: fresh installation still provisions the full Hyprland stack")
    manager,repo,runner=build(home,reference)
    archive=manager.backup_rice_config("caelestia")
    assert archive and archive.exists() and (archive.stat().st_mode & 0o777)==0o600
    with tarfile.open(archive,"r:gz") as tar:
        names=tar.getnames()
        assert ".config/hypr/hyprland.conf" in names
        assert ".config/quickshell/caelestia/shell.qml" in names
        content=tar.extractfile(".config/hypr/hyprland.conf").read().decode()
        assert "custom-status-bar" in content
    assert original==(checksum(config),checksum(caelestia))
    print("PASS: archive preserves original Hyprland and Caelestia config unchanged")
    archive2=manager.backup_rice_config("ryoku")
    assert archive2 and archive2 != archive
    print("PASS: each selected rice creates an independent backup, no deletion")
    stub=SimpleNamespace(hyprland=SimpleNamespace(ensure_base=lambda:27),context=SimpleNamespace())
    assert HyprlandStage(stub).run()==27
    print("PASS: Hyprland Stage invokes safe ensure_base rather than fresh install_base")
print("All existing Hyprland adoption tests passed")
