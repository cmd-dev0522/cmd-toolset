"""High-contrast dark themes for the Textual interface only.

Extend PRESETS to add built-in palettes without touching the CLI or installer.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from textual.theme import Theme

DEFAULT_PRESET = "graphite"
COLOR_ROLES = (
    ("bg", "Terminal background"),
    ("sidebar", "Sidebar background"),
    ("surface", "Section background"),
    ("text", "Primary text"),
    ("muted", "Secondary text"),
    ("accent", "Accent / headings"),
    ("border", "Borders / dividers"),
    ("selection", "Selection background"),
    ("selection_text", "Selection text"),
    ("input_bg", "Input background"),
    ("status_bg", "Status bar background"),
)

PRESETS = {
    "graphite": ("Graphite Mono", {
        "bg":"#090b0e", "sidebar":"#101317", "surface":"#151b20",
        "text":"#ecf2f6", "muted":"#b2c4d1", "accent":"#7ed0ff",
        "border":"#597181", "selection":"#223748",
        "selection_text":"#f2f8ff", "input_bg":"#101820",
        "status_bg":"#15212a",
    }),
    "midnight": ("Midnight Ink", {
        "bg":"#080e1c", "sidebar":"#0c182a", "surface":"#122037",
        "text":"#e6f4ff", "muted":"#a9c4df", "accent":"#72c5ff",
        "border":"#426784", "selection":"#193b65",
        "selection_text":"#f4fbff", "input_bg":"#101b31",
        "status_bg":"#132840",
    }),
    "amber": ("Obsidian Amber", {
        "bg":"#100d09", "sidebar":"#1b1510", "surface":"#231c15",
        "text":"#fff0d7", "muted":"#d6ba91", "accent":"#ffc776",
        "border":"#806143", "selection":"#50351e",
        "selection_text":"#fff4e1", "input_bg":"#24190d",
        "status_bg":"#2c2013",
    }),
    "forest": ("Deep Forest", {
        "bg":"#07120f", "sidebar":"#0a1c17", "surface":"#102820",
        "text":"#e4f9ed", "muted":"#a2d2bb", "accent":"#8eecc6",
        "border":"#417c67", "selection":"#194638",
        "selection_text":"#eafff3", "input_bg":"#0d241b",
        "status_bg":"#112d24",
    }),
    "violet": ("Violet Terminal", {
        "bg":"#0e0a19", "sidebar":"#19102a", "surface":"#211936",
        "text":"#f1eaff", "muted":"#c9b5e7", "accent":"#d2a8ff",
        "border":"#705b95", "selection":"#362658",
        "selection_text":"#f4ecff", "input_bg":"#1a1230",
        "status_bg":"#241b3b",
    }),
    "crimson": ("Crimson Noir", {
        "bg":"#150b0e", "sidebar":"#230e15", "surface":"#2c1721",
        "text":"#ffe9ee", "muted":"#e6adbb", "accent":"#ff9bb5",
        "border":"#9a5066", "selection":"#512335",
        "selection_text":"#fff0f3", "input_bg":"#26141b",
        "status_bg":"#311823",
    }),
}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
DARK_ROLES = ("bg","sidebar","surface","selection","input_bg","status_bg")

def luminance(value: str) -> float:
    rgb = [int(value[i:i+2],16)/255 for i in (1,3,5)]
    linear = [x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in rgb]
    return 0.2126*linear[0]+0.7152*linear[1]+0.0722*linear[2]

def contrast(a: str,b: str) -> float:
    bright,dark=sorted((luminance(a),luminance(b)),reverse=True)
    return (bright+0.05)/(dark+0.05)

def validate_palette(colors: dict[str,str]) -> dict[str,str]:
    allowed={name for name,_ in COLOR_ROLES}
    if not isinstance(colors,dict) or set(colors)!=allowed:
        raise ValueError("Color roles required: "+", ".join(sorted(allowed)))
    result={}
    for role,color in colors.items():
        if not isinstance(color,str) or not HEX.fullmatch(color):
            raise ValueError(f"{role}: use #RRGGBB")
        result[role]=color.lower()
    for role in DARK_ROLES:
        if luminance(result[role]) > 0.105:
            raise ValueError(f"{role}: dark-only colors required")
    for role in ("bg","sidebar","surface","input_bg","status_bg"):
        if contrast(result["text"],result[role]) < 7:
            raise ValueError(f"Primary text needs 7:1 contrast on {role}")
        if contrast(result["muted"],result[role]) < 4.5:
            raise ValueError(f"Secondary text needs 4.5:1 contrast on {role}")
        if contrast(result["accent"],result[role]) < 4.5:
            raise ValueError(f"Accent needs 4.5:1 contrast on {role}")
    if contrast(result["selection_text"],result["selection"]) < 7:
        raise ValueError("Selection text needs 7:1 contrast")
    return result

for _key,(_label,_palette) in PRESETS.items():
    validate_palette(_palette)

def textual_theme(name: str, colors: dict[str,str]) -> Theme:
    colors=validate_palette(colors)
    variables={"cmd-"+role.replace("_","-"):value for role,value in colors.items()}
    return Theme(
        name="cmd-"+name,
        primary=colors["accent"],secondary=colors["muted"],
        accent=colors["accent"],foreground=colors["text"],
        background=colors["bg"],surface=colors["surface"],
        panel=colors["sidebar"],dark=True,variables=variables,
    )

class TuiThemeStore:
    def __init__(self,home:Path):
        self.path=Path(home)/".config/cmd-cachyos-stack/tui-theme.json"

    def load(self) -> tuple[str,dict[str,str],str]:
        try:
            data=json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return DEFAULT_PRESET,dict(PRESETS[DEFAULT_PRESET][1]),""
        except (OSError,json.JSONDecodeError) as error:
            return DEFAULT_PRESET,dict(PRESETS[DEFAULT_PRESET][1]),f"Invalid theme file: {error}"
        try:
            if not isinstance(data,dict) or data.get("version")!=1:
                raise ValueError("unsupported format")
            preset=data.get("preset")
            if preset=="custom":
                return "custom",validate_palette(data["colors"]),""
            if preset not in PRESETS:
                raise ValueError("unknown preset")
            return preset,dict(PRESETS[preset][1]),""
        except (ValueError,KeyError,TypeError) as error:
            return DEFAULT_PRESET,dict(PRESETS[DEFAULT_PRESET][1]),f"Invalid theme: {error}"

    def save(self,preset:str,colors:dict[str,str])->Path:
        valid=validate_palette(colors)
        if preset!="custom" and preset not in PRESETS:
            raise ValueError("Unknown theme preset")
        self.path.parent.mkdir(parents=True,exist_ok=True)
        temp=self.path.with_name(self.path.name+".tmp")
        temp.write_text(json.dumps({
            "version":1,"preset":preset,
            "colors":valid if preset=="custom" else {},
        },indent=2)+"\n",encoding="utf-8")
        temp.chmod(0o600)
        temp.replace(self.path)
        return self.path
