#!/usr/bin/env python3
"""Read-only TUI preview and no greeter modifications (Textual headless test)."""
from __future__ import annotations
import asyncio
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path("/home/denia/.local/share/cmd-cachy/source")
sys.path.insert(0,str(ROOT))
from cmdtoolkit.tui.app import CmdCachyApp
from textual.widgets import Static,Checkbox
from textual.widgets import ContentSwitcher

async def main():
    system_greeter=Path("/etc/systemd/system/display-manager.service")
    target_before=system_greeter.resolve(strict=False)
    config=Path("/home/denia/.config/hypr/hyprland.lua")
    config_before=config.read_bytes() if config.exists() else b""
    with TemporaryDirectory(prefix="cmd-rice-ui-") as td:
        previous=os.environ.get("HOME")
        os.environ["HOME"]=td
        try:
            app=CmdCachyApp(ROOT)
            async with app.run_test(size=(110,37)) as pilot:
                await pilot.pause()
                app.run_command("hyprland")
                await pilot.pause()
                assert app.query_one("#tabs",ContentSwitcher).current=="tab-hyprland"
                view=str(app.query_one("#rice-preview",Static).render())
                assert "FINAL PHASE" in view
                assert "FINAL PHASE" in view
                if not app.query_one("#stage-hyprland_caelestia",Checkbox).value:
                    app.query_one("#stage-hyprland_caelestia",Checkbox).value=True
                    await pilot.pause()
                view=str(app.query_one("#rice-preview",Static).render())
                assert "Caelestia" in view,view
                assert "post_validate" in view
                assert "greeter" in view.lower()
                print("PASS: read-only final-phase preview visible and updates on rice selection")
                app.run_command("stages")
                await pilot.pause()
                groups=list(app.stage_groups())
                assert groups[-1][0]=="FINAL PHASE / Hyprland ricing"
                print("PASS: all-stage TUI lists final ricing after general installation")
                await pilot.press("ctrl+q")
        finally:
            if previous is None:os.environ.pop("HOME",None)
            else:os.environ["HOME"]=previous
    assert system_greeter.resolve(strict=False)==target_before
    assert (config.read_bytes() if config.exists() else b"")==config_before
    print("PASS: COSMIC greeter service and original Hyprland configuration unchanged")
asyncio.run(main())
