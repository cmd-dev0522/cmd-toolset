#!/usr/bin/env python3
"""Rice installer source preflight must finish before desktop cleanup (mock only)."""
from __future__ import annotations
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT=Path("/home/denia/.local/share/cmd-cachy/source")
sys.path.insert(0,str(ROOT))
from cmdtoolkit.managers.hyprland import HyprlandManager

class FakeRunner:
    def __init__(self, events):self.events=events
    def log(self, txt):self.events.append(("log",txt))
    def run(self, command, **kw):
        self.events.append(("run",command))
        return SimpleNamespace(returncode=0)
with TemporaryDirectory(prefix="cmd-rice-preflight-") as td:
    events=[]
    home=Path(td)
    ctx=SimpleNamespace(user="denia",user_home=lambda:home,
                        runner=FakeRunner(events),
                        config=SimpleNamespace(stages={"hyprland_caelestia":True}))
    mgr=HyprlandManager(ctx,None,SimpleNamespace(aur_helper=lambda:"paru"))
    mgr.prepare_rice=lambda name:events.append(("prepare",name))
    mgr.caelestia_source_status=lambda:{
        "inaccessible_shell_dir":False,
    }
    mgr.build_caelestia_cli=lambda force=False:events.append(("build",)) or home/"caelestia"
    assert mgr.install_caelestia()==0
    assert events[0]==("build",),events
    assert events[1]==("prepare","caelestia"),events
    assert events[-1][0]=="run"
    print("PASS: build and verify CLI before any Caelestia cleanup or launch")

    events.clear()
    mgr.build_caelestia_cli=lambda force=False: (_ for _ in ()).throw(
        RuntimeError("source CLI not buildable")
    )
    try:
        mgr.install_caelestia()
        raise AssertionError("Expected source preflight failure")
    except RuntimeError as error:
        assert "source CLI" in str(error)
    assert not events,events
    print("PASS: unusable CLI aborts without backup, Noctalia removal or config changes")

    for method, expected, event_prefix in (
        ("install_ryoku","ryoku","download"),
        ("install_ambxst","ambxst","download"),
    ):
        events.clear()
        def download(url,filename):
            events.append(("download",filename))
            path=home/"payload"
            path.mkdir(exist_ok=True)
            file=path/filename
            file.write_text("echo safe\n")
            return path,file
        mgr.download_script=download
        with patch('cmdtoolkit.managers.hyprland.shutil.which', return_value='/usr/bin/fake-ambxst'):
            assert getattr(mgr,method)()==0
        assert events[0][0]=="download"
        assert events[1]==("prepare",expected)
        assert events[2][0]=="run"
        print("PASS:",method,"retrieves installer before cleanup")

    events.clear()
    target=home/"end4"
    target.mkdir(exist_ok=True)
    (target/"setup").write_text("#!/bin/sh\nexit 0\n")
    mgr.clone_or_update=lambda name,url:events.append(("clone",name)) or target
    assert mgr.install_illogical_impulse()==0
    assert events[:2]==[("clone","illogical-impulse"),("prepare","illogical-impulse")]
    print("PASS: End-4 checks source/setup before cleanup")
print("NO REAL INSTALLERS RUN")
