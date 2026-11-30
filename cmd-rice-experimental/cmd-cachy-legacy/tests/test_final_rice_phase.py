#!/usr/bin/env python3
"""Final rice phase: ordering and failure gate, no installs or root actions."""
from __future__ import annotations

import asyncio
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

ROOT=Path("/home/denia/.local/share/cmd-cachy/source")
sys.path.insert(0,str(ROOT))
from cmdtoolkit.core.application import ToolkitApplication
from cmdtoolkit.core.rice_policy import is_rice_stage
from cmdtoolkit.tui.app import CmdCachyApp

async def main():
    with tempfile.TemporaryDirectory(prefix="cmd-final-rice-") as td:
        h=Path(td)
        original=Path("/home/denia/.config/cmd-cachyos-stack/selection.yaml")
        config=h/"test.yaml"
        config.write_text(original.read_text(),encoding="utf-8")
        modules=h/"modules"
        modules.mkdir()
        (modules/"low_order.py").write_text(
            "from cmdtoolkit.stages import Stage\n"
            "class AfterInstallRice(Stage):\n"
            "    name='test_final_phase_rice'\n"
            "    label='Final phase rice test'\n"
            "    order=-10000\n"
            "    tui_kind='hyprland_rice'\n"
            "    tui_category='Hyprland Shells'\n"
            "    def run(self):\n"
            "        raise RuntimeError('Real stage must never execute')\n",
            encoding="utf-8",
        )
        app=ToolkitApplication(ROOT,config_path=config,stage_paths=[modules])
        stages=app.stages()
        rice=[stage for stage in stages if is_rice_stage(stage)]
        core=[stage for stage in stages if not is_rice_stage(stage)]
        assert rice and core
        assert all(not is_rice_stage(s) for s in stages[:-len(rice)])
        assert all(is_rice_stage(s) for s in stages[-len(rice):])
        assert stages[-len(rice)].name=="test_final_phase_rice"
        assert max(stages.index(s) for s in core)<min(stages.index(s) for s in rice)
        assert stages.index(next(s for s in stages if s.name=="post_verify")) < min(stages.index(s) for s in rice)
        print("PASS: all built-in + external rices execute LAST, ignoring plugin order=-10000")
        print("PHASES: core",len(core),"rice",len(rice))

        log=[]
        app.require_root=lambda:None
        app.repositories.arch_like=lambda:(True,"mocked CachyOS (no system changes)")
        app.context.runner.log=lambda msg:log.append(msg)
        executed=[]
        def record(stage,enabled):
            if enabled:executed.append(stage.name)
            return 0
        app.run_stage=record
        assert app.install()==0
        assert executed[-1]=="hyprland_caelestia"
        assert all(not is_rice_stage(s) for s in core)
        print("PASS: simulated successful full install ends in enabled Caelestia rice")

        executed.clear()
        def failing(stage,enabled):
            if enabled:
                executed.append(stage.name)
            return 1 if enabled and stage.name=="post_verify" else 0
        app.run_stage=failing
        assert app.install()==1
        assert "hyprland_caelestia" not in executed,executed
        assert any("SKIP STAGE hyprland_caelestia" in line for line in log)
        print("PASS: failure in validation/verification prevents any rice modification")

        prior=os.environ.get("HOME")
        os.environ["HOME"]=td
        try:
            ui=CmdCachyApp(ROOT)
            assert ui.stage_groups().__class__ is not None
            groups=list(ui.stage_groups())
            assert groups[-1][0]=="FINAL PHASE / Hyprland ricing",groups
            assert "hyprland_caelestia" in groups[-1][1]
            assert "hyprland" not in groups[-1][1]
            print("PASS: TUI All Stages lists rice as the final phase")
        finally:
            if prior is None:os.environ.pop("HOME",None)
            else:os.environ["HOME"]=prior
    print("ALL FINAL-RICING-PHASE TESTS PASSED")

asyncio.run(main())
