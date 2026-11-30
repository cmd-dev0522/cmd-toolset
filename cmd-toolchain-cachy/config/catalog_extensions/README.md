# CMD curated catalog extension schema

Each `*.json` file in this directory is automatically loaded by the same
catalog registry used in the classic CachyOS Textual TUI, CLI inventory and
the numbered Summary. Files are read as data only, with no executable hooks.

Example:

```json
{
  "packages": [
    {
      "name": "My terminal tool",
      "candidates": ["my-pacman-package"],
      "category": "terminal",
      "tui_section": "cli",
      "stage": "native_packages"
    }
  ]
}
```

Required fields for each entry:

- **name**: human-readable label.
- **candidates**: one native Arch/Cachy package ID; no shell commands.
- **category**: lower-case subgroup ID (e.g. `manager`, `monitoring`, `server_services`).
- **tui_section**: `cli`, `development`, `system`, `apps`, `media`,
  `server`, or `security`. The seven curated apps groups are displayed
  under one **curated apps** command; `security` stays in Security.
- **stage**: stable execution-stage ID, not arbitrary code. Examples:
  `native_packages` (03), `extended_apps` (04),
  `security_packages` (05), `containers` (13), `services` (22).
  New stage IDs must declare a separate integer `stage_number` of 25 or
  higher, unique among all extension stages. Existing stage numbers never
  shift when a new extension is added. New stages are **planning-only** until
  an installer is independently implemented and reviewed.

Optional `server_category` tags an item for the Server Tools mirror. An
entry with `tui_section: "server"` appears automatically in the Server Tools
view, using the same canonical package checkbox behind the scenes. A repeated
package ID is allowed only as a server mirror; unrelated duplicates are
rejected to avoid conflicting selectable states.

After adding a JSON file, restart CMD Toolset. No repository activation,
security-key import or package install occurs on load or Ctrl+S.

```bash
cmd-toolset-cli catalog list
cmd-toolset-cli catalog list --group server
cmd-toolset-cli catalog list --stage 3
```

The **summary** command lazy-loads a mirrored checkbox for every canonical
package, with numbered stage headers and category metadata. Editing a checkbox
in the summary updates the same package selection shown in curated apps.
The original CMD-Cachy TUI is retained without editing its archived source.
