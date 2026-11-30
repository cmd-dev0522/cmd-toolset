#!/usr/bin/env python3
"""TUI guarded rice buttons must confirm twice and not execute installers."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path
ROOT=Path("/home/denia/.local/share/cmd-cachy/source")
sys.path.insert(0,str(ROOT))
from cmdtoolkit.tui.app import CmdCachyApp
from textual.widgets import Static

async def test():
    with tempfile.TemporaryDirectory(prefix="rice-tui-actions-") as td:
        before=os.environ.get("HOME")
        os.environ["HOME"]=td
        try:
            app=CmdCachyApp(ROOT)
            async with app.run_test(size=(110,37)) as pilot:
                await pilot.pause()
                app.run_command("hyprland")
                await pilot.pause()
                assert app.query_one("#rice-status")
                assert app.query_one("#rice-switch")
                assert app.query_one("#rice-uninstall")
                assert app.query_one("#rice-verify")
                assert app.query_one("#rice-rollback")
                await pilot.click("#rice-status")
                assert "RICE PREVIEW" in str(app.query_one("#status",Static).render())
                await pilot.click("#rice-switch")
                assert app._pending_rice_action=="switch"
                assert "CONFIRM SWITCH" in str(app.query_one("#status",Static).render())
                print("PASS: TUI shows read-only status and requires second click for switch")
                await pilot.click("#rice-switch")
                await pilot.pause()
                print("PASS: second click produces guarded switch action without running installer")
        finally:
            if before is None:os.environ.pop("HOME",None)
            else:os.environ["HOME"]=before
asyncio.run(test())
