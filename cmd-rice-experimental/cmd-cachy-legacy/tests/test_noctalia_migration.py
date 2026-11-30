#!/usr/bin/env python3
"""Noctalia cleanup and explicit rice migration regression tests."""
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

root = Path("/home/denia/.local/share/cmd-cachy/source")
sys.path.insert(0, str(root))
from cmdtoolkit.managers.noctalia_cleanup import clean
from cmdtoolkit.managers.hyprland import HyprlandManager

with TemporaryDirectory(prefix="cmd-noctalia-test-") as temporary:
    home=Path(temporary)
    files={
        ".config/gtk-3.0/gtk.css": '@import url("noctalia.css");\n',
        ".config/gtk-3.0/noctalia.css": "legacy colors\n",
        ".config/kitty/themes/noctalia.conf": "foreground red\n",
        ".config/kitty/kitty.conf": "font_size 12\ninclude themes/noctalia.conf\n",
        ".config/qt6ct/qt6ct.conf": "[Appearance]\ncolor_scheme_path=/home/user/.config/qt6ct/colors/noctalia.conf\ncustom_palette=true\n",
        ".config/qt6ct/colors/noctalia.conf": "legacy palette\n",
    }
    for name,data in files.items():
        p=home/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(data,encoding="utf-8")
    before=clean(home,dry_run=True)
    assert len(before["removed"])==3 and len(before["edited"])==3
    assert all((home/name).exists() for name in files)
    after=clean(home,dry_run=False)
    assert after["backup"] is not None
    assert (home/".config/kitty/kitty.conf").read_text()=="font_size 12\n"
    assert (home/".config/qt6ct/qt6ct.conf").read_text().endswith("custom_palette=false\n")
    assert not (home/".config/gtk-3.0/noctalia.css").exists()
    with tarfile.open(after["backup"],"r:gz") as archive:
        assert set(files).issubset(archive.getnames())
    assert clean(home,dry_run=False)["backup"] is None
    print("PASS: Noctalia preview, backup, cleanup and idempotence")

class FakeRepo:
    def __init__(self, packages):
        self.packages = set(packages)
    def installed(self, name, quiet=False):
        return name in self.packages

class FakeRunner:
    def __init__(self):
        self.commands=[]
    def log(self, message):
        pass
    def run(self, command, **kwargs):
        self.commands.append(command)
        return SimpleNamespace(returncode=0)

ctx=SimpleNamespace(
    user="denia",
    user_home=lambda:Path("/tmp/cmd-noctalia-test-user"),
    config=SimpleNamespace(stages={"hyprland_caelestia":True}),
    runner=FakeRunner(),
)
mgr=HyprlandManager(ctx, FakeRepo({"noctalia-shell"}), None)
events=[]
mgr.backup_rice_config=lambda name:events.append(("backup",name))
mgr.clean_noctalia_themes=lambda:events.append(("clean",))
mgr.ensure_base=lambda:events.append(("base",))
mgr.prepare_rice("caelestia")
assert events==[("backup","caelestia"),("base",)],events
assert ctx.runner.commands==[],ctx.runner.commands
print("PASS: rice preparation preserves installed Noctalia packages and user themes")

ctx.runner.commands.clear()
events.clear()
mgr.existing_status=lambda:{
    "installed":True, "conflicts":["noctalia-shell"],"missing":[],"config_paths":[]
}
assert mgr.install_base()==0
assert events==[]
assert not ctx.runner.commands
print("PASS: Hyprland base never removes Noctalia before final rice phase")

ctx.runner.commands.clear()
events.clear()
ctx.config.stages["hyprland_caelestia"]=False
assert mgr.install_base()==0
assert not ctx.runner.commands
assert events==[]
print("PASS: no selected rice preserves existing desktop packages")
