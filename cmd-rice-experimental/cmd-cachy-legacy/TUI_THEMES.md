# CMD CachyOS Toolkit — TUI Themes

The terminal UI supports **dark-only, high-contrast** color palettes.
This feature affects **cmd-cachy / yaya-cachy TUI only**, never
cmd-cachy-cli / yaya-cachy-cli or installer stages.

## Open the theme editor

1. Launch cmd-cachy or your configured TUI command.
2. Choose **tui themes** in the left menu (immediately before Settings).
3. Pick a preset, or type your own #RRGGBB values.
4. The whole TUI previews valid colors as you edit.
5. Press **Ctrl+S** while in Themes, or click **[save theme]**.
   This saves only theme preferences, **not** the installer configuration.

Other controls:
- **[revert]** reloads the last saved theme.
- :themes or :theme opens the section.
- :theme graphite / midnight / amber / forest / violet / crimson
  changes the current preset (preview only until saved).
- :theme save saves the theme without affecting the CLI or installer.
- :theme revert restores the last saved theme.
- j/k navigates the left command list; Tab focuses fields;
  clicking palette fields and select menus is supported.

## Built-in presets

All preset backgrounds are dark:
- graphite — Graphite Mono (default, near-black + icy blue).
- midnight — Midnight Ink (deep navy + bright blue).
- amber — Obsidian Amber (black/brown + warm amber).
- forest — Deep Forest (deep green/black + aqua mint).
- violet — Violet Terminal (purple-black + violet).
- crimson — Crimson Noir (red-black + rose).

## Custom colors

Editing any color value switches the active theme to Custom after validation.

The editable roles are:
- bg — main terminal background
- sidebar — left menu background
- surface — titles / compact action backgrounds
- text — primary text
- muted — secondary text
- accent — section headings / highlighted text
- border — separators and pane edges
- selection — selected menu / focused checkbox background
- selection_text — selected menu text
- input_bg — form and search backgrounds
- status_bg — command and status bar backgrounds

Only six-digit CSS hex colors (#RRGGBB) are accepted.
All background roles must remain dark (relative luminance <= 0.105).
Primary text must have WCAG-like contrast >=7:1 on all main surfaces;
muted text and accent >=4.5:1, selected text >=7:1 on selection.

If a color is invalid or low-contrast, the preview stays on the
last valid colors and saving reports the problem.

## File and manual customization

File: ~/.config/cmd-cachyos-stack/tui-theme.json

The theme file is separate from selection.yaml and is written with
restricted permissions (0600). It uses JSON format:

{
  "version": 1,
  "preset": "custom",
  "colors": {
    "bg": "#090b0e",
    "sidebar": "#101317",
    "surface": "#151b20",
    "text": "#ecf2f6",
    "muted": "#b2c4d1",
    "accent": "#7ed0ff",
    "border": "#597181",
    "selection": "#223748",
    "selection_text": "#f2f8ff",
    "input_bg": "#101820",
    "status_bg": "#15212a"
  }
}

Edit this file while cmd-cachy is closed to manually define a custom
palette. Start the TUI again to apply it. The CLI never imports this file.

If you prefer to extend the built-in presets programmatically,
add your named palette to PRESETS in
cmdtoolkit/tui/themes.py. Only colors passing validation will be accepted.

If the JSON is damaged or contains light/low-contrast colors, the TUI
falls back to Graphite Mono rather than crashing or switching to a
light theme.

## Notes

The terminal emulator's own window chrome, font, transparency, and
terminal-wide ANSI colors are controlled by the terminal emulator.
The TUI theme changes Textual UI colors only.

## Terminal-native color picker

Every theme color role has both a normal editable `#RRGGBB` field and a
clickable, keyboard-focusable **[pick]** control. The field and the pick
control have their selected color as their actual background.

Press Tab to focus a [pick] control, then Enter or Space to open it;
or click it with a mouse. The picker supports:

- 56 visible color swatches (48 hue/brightness choices and 8 grays).
  Click a swatch, or Tab to it and press Enter/Space, to select it.
- Hue (0–359°), Saturation (0–100%) and Brightness (0–100%) controls
  for fine-grained HSV adjustments.
- Exact #RRGGBB entry inside the picker; it is not rounded when
  you accept it, even if the HSV selectors round their displayed values.
- **[use color]** / Ctrl+Enter to accept and **[cancel]** / Esc to discard.

The existing hex input can still be edited directly without opening
the picker. Choosing a color updates the corresponding hex input; no
installer packages or command-line configuration is changed.

The field background *and* the sample background match the exact valid
hex value. The foreground text is calculated as the RGB inverse; if the
exact inverse has less than 4.5:1 contrast, black or white (whichever
contrasts better) is used instead. This keeps the hex characters readable,
including very bright, near-gray, and very dark input colors.

A swatch selection may be brighter than the high-contrast dark-only
requirements for the entire theme. Such a value remains visible in its
individual colored input, but the whole TUI does not apply or save the
invalid palette until it satisfies theme validation.

Theme preferences remain in
`~/.config/cmd-cachyos-stack/tui-theme.json`, independently of the
regular toolkit YAML and CLI.
