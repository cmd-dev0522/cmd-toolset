# CMD Toolset core

`cmd-toolset` — interactive Textual TUI, original CMD-Cachy layout on CachyOS.
`cmd-toolset-cli` — headless installer, repository inspection and engine modes.
CachyOS and Athena are automatically detected sibling extensions, not CLIs.

The old CMD-Cachy Textual app is **kept separate**, source-identical to
`cmd-cachy-latest.zip` under `../cmd-rice-experimental/cmd-cachy-legacy/`.
`../cmd-toolchain-cachy/classic_ui.py` adapts package selection safely and
disables obsolete rice/stage installers. Original theme/color-picker assets are
preserved. See `TUI_USAGE.md` for classic keys and current limits.

`cmd-toolset-cli install ...` previews by default; `--apply` performs the
approved install. The Textual framework is an optional dependency that need
not be installed for headless CLI use. No default rice installation exists.
