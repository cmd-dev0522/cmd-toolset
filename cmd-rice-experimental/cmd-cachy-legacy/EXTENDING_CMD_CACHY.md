# Extending CMD-Cachy without editing the TUI

CMD-Cachy discovers Stage plugins through the same registry used by
`cmd-cachy-cli`. The TUI reads package entries from the same merged
package catalog used by the CLI. You do **not** need to edit
`cmdtoolkit/tui/app.py` when adding supported extensions.

## Supported additions

- New built-in Stage subclasses in `cmdtoolkit/stages/*.py`.
- External Stage subclasses in `~/.config/cmd-cachyos-stack/stages/*.py`
  or any directory listed in `CMD_CACHY_STAGE_PATHS`.
- Self-contained modules in
  `~/.config/cmd-cachyos-stack/modules/<module-name>/`.
- Bundled modules in `config/modules/<module-name>/`.
- Additional module search roots through `CMD_CACHY_MODULE_PATHS`
  (colon-separated paths on Linux).
- Native, extended, and security entries appended to `config/packages.json`.
- Additional native, extended, and security entries in a module's
  `module.json`.

The modules' Stage classes and package entries appear automatically when the
TUI next launches. While it is running, use **F6** or **:reload** to save
the current selections and reload the menu and catalogs.

**Settings always stays last.** New Stage categories are inserted immediately
before Settings. The **All Stages** screen shows all discovered Stage classes.

## 1. A self-contained module

Create a folder:

```bash
mkdir -p ~/.config/cmd-cachyos-stack/modules/extra-tools
```

Add `module.json`:

```json
{
  "name": "Extra Tools",
  "packages": {
    "native": [
      {
        "name": "My Utility",
        "category": "utilities",
        "tui_section": "cli",
        "candidates": ["my-utility"]
      }
    ],
    "extended": [],
    "security": []
  }
}
```

The optional `tui_section` is one of `cli`, `development`,
`system`, `apps`, `media`, `security`. Omit it to use automatic
classification from `category` and package section. New category
names are displayed within the selected TUI section.

Add `extra_tools.py` in that same folder:

```python
from cmdtoolkit.stages import Stage


class ExtraToolsStage(Stage):
    name = "extra_tools"
    label = "Extra tools setup"
    order = 700
    tui_category = "Community Tools"

    def run(self):
        self.context.runner.log("Running extra tools")
        return 0
```

`tui_category` determines the automatically appended sidebar section.
Stages without a category appear under **Extensions**.

Only install trusted Python Stage plugins: discovery imports and evaluates the
module's Python code as the invoking user. The TUI only discovers the Stage;
it does not call `run()` until an installation is explicitly requested.

## 2. Generate a Stage class from the CLI

```bash
cmd-cachy-cli stage-template my_new_stage \
  --label "My New Stage" \
  --category "Community Tools"
```

This writes a Stage class to the configured external stage folder.
The default category is **Extensions**.

## 3. Enable a new Stage safely

A newly discovered stage starts **disabled** unless it was already configured
in your saved selection. The TUI exposes the new checkbox in the appended
category and in **All Stages**.

```text
:reload
:stage my_new_stage on
:stages
```

`:stage NAME on` enables it in the TUI selection. Press **Ctrl+S** to save,
then inspect with:

```bash
cmd-cachy-cli --config ~/.config/cmd-cachyos-stack/selection.yaml plan
```

`cmd-cachy-cli stages` lists detected built-in and external Stage classes.

## 4. Changing package entries

Appending an entry to `config/packages.json` or a module's
`module.json` adds a new searchable checkbox at the next TUI
launch or reload. Package selections are saved to
`package_selections` in the YAML config and used by both the direct
CLI installation plan and package installation loops.

Existing package entries use their first candidate (or image)
as the stable selection key. Avoid duplicate first-candidate
identifiers within a section.

## 5. Removing or updating modules

Delete or replace a module's stage file, then **F6** / **:reload**.
The TUI removes entries for no-longer-registered stages from the next
saved selection. A removed package disappears from the catalog.
The CLI still uses its usual strict validation of unknown stages until
the selection has been saved again by the TUI.

## Scope

Automatic rendering covers registered Stage classes and native/extended/
security package entries. Creating an arbitrary Python file that does not
register a Stage, or adding a brand-new configuration widget schema or CLI
subcommand, does **not** magically make it an executable installer option;
those require integrating that new capability into the registry/backend first.
This prevents unregistered code from being presented as a working installer.

## Custom Rice command editor

The **Hyprland Shells** section contains a **Custom Rice** checkbox. When
selected, a multiline Bash editor appears. Enter the required installation
commands, then use Ctrl+S to save. These commands are not executed when the
config is saved; they run only when Custom Rice is enabled and Install is
explicitly started.

The toolkit stores the script in the YAML selection as
`custom_rice_commands_b64` so line breaks and shell quotes round-trip
safely. This is encoding, not encryption. The saved file is set to mode
`0600`, and the script is passed to Bash via stdin, without putting the
commands into normal command-line arguments or runner logs.

At execution time, the toolkit first validates Bash syntax and ensures the
Hyprland base is installed. The script runs under the target desktop user,
not automatically as root. Any `sudo` commands included in a script are
the module author's responsibility.

An enabled Custom Rice stage with no commands is rejected.

## Adding a separate rice to the Hyprland list

Create a Stage plugin automatically using:

```bash
cmd-cachy-cli stage-template sakura_rice \
  --label "Sakura Rice" \
  --tui-kind hyprland_rice
```

Edit the generated Python module's `run()` method to perform its desired
installation. The generated stage is only a template; it does not install
anything until you implement the installer logic.

Alternatively, an existing Stage subclass can declare:

```python
class SakuraRiceStage(Stage):
    name = "sakura_rice"
    label = "Sakura Rice"
    tui_kind = "hyprland_rice"
    order = 400

    def run(self):
        raise NotImplementedError("Implement the Sakura rice installer")
```

A Stage with `tui_kind = "hyprland_rice"`, a Hyprland rice
`tui_category`, or a `hyprland_rice_*` name is automatically inserted into
the **Hyprland Shells** rice list. No hardcoded TUI edit is required.

Only one rice can be checked at a time, including Custom Rice and rice
extensions. Every discovered rice also appears in All Stages, and Settings
remains last. Press F6 or type `:reload` to refresh a running TUI.

## User-level command prefix registration

Saving Settings in cmd-cachy automatically registers the selected prefix
and optional direct command phrase in ~/.local/bin. This works without a
full privileged install, and the resulting commands are available in Bash,
Zsh, and Fish when ~/.local/bin is on PATH.

For example, prefix yaya creates:
- yaya-cachy (TUI)
- yaya-cachy-cli (CLI)

An optional direct command phrase yaya would also create:
- yaya (TUI)
- yaya-cli (CLI)

The original cmd-cachy and cmd-cachy-cli launchers are kept. On a future
prefix change, the toolkit removes only its own previously registered
symlinks. It will refuse to overwrite unrelated commands. The alias
tracking file is saved at ~/.config/cmd-cachyos-stack/command-aliases.json.

Existing system-wide /usr/local/bin commands are not modified by the
user-level registration. Restart an existing terminal session if it has
cached a previous command lookup.

## Dynamic TUI heading

The TUI banner updates as you type the command prefix and optional direct
alias in Settings, before you save. The saved values are restored at launch.

- Default prefix cmd, no direct alias: cmd-cachy :: CMD CachyOS Toolkit
- Prefix yaya, no direct alias: yaya-cmd :: YAYA CachyOS Toolkit
- Prefix yaya, direct alias nia: nia :: YAYA CachyOS Toolkit
- Empty prefix, direct alias nia: nia :: CMD CachyOS Toolkit

An explicitly empty prefix now saves as the default cmd. The visible banner
is separate from actual registered executable aliases: shell commands
continue to follow the prefix-cachy / prefix-cachy-cli registration pattern.
