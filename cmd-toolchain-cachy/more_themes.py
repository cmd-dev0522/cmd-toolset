"""Extra dark Textual palettes for the original CMD-Cachy TUI.

No original files are overwritten. Each palette is checked by the original
high-contrast (7:1 text, 4.5:1 accent) theme validator.
"""
from __future__ import annotations

PALETTES = {
    # slug: (display label, original base, accent, base-bg override)
    "nord": ("Nord Aurora", "midnight", "#a9e6ff", "#08101b"),
    "dracula": ("Dracula Night", "violet", "#dcb5ff", "#100c1d"),
    "catppuccin": ("Catppuccin Twilight", "violet", "#ffc3ec", "#100e20"),
    "tokyo": ("Tokyo Night", "midnight", "#a4caff", "#0b0e1b"),
    "solarized": ("Solarized Dark Gold", "amber", "#ffe09a", "#111009"),
    "ocean": ("Deep Ocean Cyan", "forest", "#9eeaff", "#071619"),
    "cyber": ("Cyber Lime", "graphite", "#b8ff8e", "#0b1011"),
    "rose": ("Rose Quartz", "crimson", "#ffbfd9", "#130d14"),
}

def register_extra_themes(original_themes):
    presets = original_themes.PRESETS
    for slug, (label, origin, accent, background) in PALETTES.items():
        if slug in presets:
            continue
        source = dict(presets[origin][1])
        source["accent"] = accent
        source["bg"] = background
        presets[slug] = (label, original_themes.validate_palette(source))
    return tuple(PALETTES)
