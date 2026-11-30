#!/usr/bin/env python3
"""Non-destructive CLI/TUI rice conflict validation."""
import asyncio
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path("/home/denia/.local/share/cmd-cachy/source")
sys.path.insert(0,str(ROOT))
from cmdtoolkit.core.application import ToolkitApplication
from cmdtoolkit.core.rice_policy import RiceSelectionConflict
from cmdtoolkit.tui.app import CmdCachyApp
from textual.widgets import Checkbox

base=(ROOT/"config/stages.yaml").read_text()

def switch(src,name,value):
    old=f"  {name}: false"
    assert old in src,old
    return src.replace(old,f"  {name}: true") if value else src

def command(path,*args,env=None):
    e=os.environ.copy()
    if env:e.update(env)
    return subprocess.run(
        [sys.executable,str(ROOT/"cmd_cachy_cli.py"),"--config",str(path),*args],
        cwd=ROOT,env=e,capture_output=True,text=True
    )

async def main():
    with tempfile.TemporaryDirectory(prefix="rice-conflict-") as td:
        home=Path(td)
        file=home/"stages.yaml"
        one=switch(base,"hyprland_caelestia",True)
        file.write_text(one)
        good=command(file,"plan")
        assert good.returncode==0,(good.stdout[-500:],good.stderr)
        print("PASS: one selected rice is accepted")
        both=switch(one,"hyprland_ryoku",True)
        file.write_text(both)
        for args in (
            ("plan",),("stages",),("verify",),("install",),
            ("install","--stage","hyprland_caelestia")
        ):
            r=command(file,*args)
            output=r.stdout+r.stderr
            assert r.returncode != 0,(args,output[-1000:])
            assert "Only one Hyprland rice" in output
            assert "hyprland_caelestia" in output and "hyprland_ryoku" in output
            assert "START STAGE" not in output
            print("PASS: CLI blocks multi-rice before execution",args)
        prev=os.environ.get("HOME")
        os.environ["HOME"]=td
        try:
            selection=home/".config/cmd-cachyos-stack/selection.yaml"
            selection.parent.mkdir(parents=True)
            selection.write_text(both)
            ui=CmdCachyApp(ROOT)
            async with ui.run_test(size=(115,35)) as pilot:
                await pilot.pause()
                try:
                    ui.save_selection()
                except RiceSelectionConflict:
                    pass
                else:
                    raise AssertionError("Conflicted TUI saved configuration")
                ui.query_one("#stage-hyprland_ryoku",Checkbox).value=False
                await pilot.pause()
                valid=ui.save_selection()
                assert valid.exists()
                print("PASS: TUI opens bad YAML, rejects conflicts, saves after correction")
                await pilot.press("ctrl+q")
        finally:
            if prev is None:os.environ.pop("HOME",None)
            else:os.environ["HOME"]=prev
        plugin=home/"plugins"
        plugin.mkdir()
        (plugin/"custom.py").write_text(
            "from cmdtoolkit.stages import Stage\n"
            "class TestRice(Stage):\n"
            "    name='user_sakura'\n"
            "    label='Sakura'\n"
            "    tui_kind='hyprland_rice'\n"
            "    def run(self):\n"
            "        raise RuntimeError('must never install')\n"
        )
        lines=one.splitlines()
        lines.insert(lines.index("stages:")+1,"  user_sakura: true")
        file.write_text("\n".join(lines)+"\n")
        p=command(file,"plan",env={"CMD_CACHY_STAGE_PATHS":str(plugin)})
        assert p.returncode!=0,(p.stdout,p.stderr)
        assert "Only one Hyprland rice" in p.stdout+p.stderr
        assert "user_sakura" in p.stdout+p.stderr
        print("PASS: dynamic external rice plugins are protected")
asyncio.run(main())
