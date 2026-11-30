# Contributing

`cmd-cachy` uses one Python backend for the Textual TUI and the scriptable CLI. New functionality should be implemented in shared managers/stages rather than separately in each frontend.

## Frontend contract

- `cmd-cachy` is the interactive Textual frontend.
- `cmd-cachy-cli` is the automation/script frontend.
- Both must consume the same `ToolkitConfig` and `ToolkitApplication` behavior.
- `cmd-cachy` and `cmd-cachy-cli` are permanent canonical commands.
- Prefix and command-phrase names are aliases only.

## Profile contract

Desktop and Server belong in the same repository and backend.

Desktop defaults to COSMIC + Hyprland. Server defaults headless and may select Sway/labwc for Wayland or LXQt/i3 for X11. Server-safe packages should use `server_category` metadata (`development`, `media`, `office_cli`, `security`, or `containers`) when category filtering applies. Graphical workstation packages should carry profile/capability metadata instead of being hard-coded into frontend logic.

## Runtime contract

Do not add system-level language runtimes merely for developer convenience. Prefer mise for user/global runtime versions, Pixi for project environments, and Nix for compatibility packages unless a host-level package is technically required.

## Container contract

Default mode is native Docker + native Podman. Never add `podman-docker` to that mode. The takeover mode may install `podman-docker` only after native Docker conflicts are removed.

Distrobox must remain explicitly configured for Podman.

## Stage development

Create a stage skeleton with:

```bash
python3 cmd_cachy_cli.py stage-template example
```

or:

```bash
cmd-cachy-cli stage-template example
```

External stages must inherit `cmdtoolkit.Stage` and declare `name`, `label`, and `order`.

## Validation

Before submitting changes run:

```bash
python3 -m compileall -q cmd_cachy.py cmd_cachy_cli.py cmdtoolkit tests/static_selftest.py
python3 tests/static_selftest.py
python3 cmd_cachy_cli.py stages
python3 cmd_cachy_cli.py plan
python3 cmd_cachy_cli.py --profile server --display-mode headless plan
git diff --check
```

Regenerate `SHA256SUMS` after the final content is stable.
