# CMD CachyOS Toolkit: Rice safety

**2026-11-14 update:** The supported user-scoped profile switching system is documented in MULTI_USER_RICING.md. Historical notes below predate the profile manager. Noctalia packages and shared rice dependencies are no longer uninstalled when changing a rice.

## Verified protection

The TUI allows only one Hyprland rice checkbox at a time. The CLI
now checks the same rules in cmdtoolkit/core/rice_policy.py and refuses
to start with a hand-edited YAML that enables multiple rice stages.

The check covers built-in rice options as well as external modules that
identify as Hyprland rices. It runs before plan, stages, verify, or
install. The TUI can open and repair an invalid YAML selection; it
refuses to save until the conflict is corrected.

## What remains unimplemented

Unchecking a rice is not an uninstall operation. The current toolkit
does not automatically uninstall the previous rice, clean its old
Hyprland/Quickshell dotfiles, or restore a display manager. It only
has explicit Noctalia package removal in HyprlandManager.install_base.

A safe rice replacement workflow requires:
1. Discover the currently active/installed rice and its version.
2. Back up dotfiles, services, package changes, and session configuration.
3. Dry-run the old rice's own uninstall workflow, where it exists.
4. Confirm the cleanup list. Do not delete shared user config blindly.
5. Execute and verify the uninstall, install the new rice, test login.
6. Restore the backups or system snapshot after failure.

Ryoku upstream documents ryoku-shell-install --uninstall and --dry-run.
The Illogical Impulse project has an uninstall subcommand in its setup.
Caelestia and Ambxst cleanup must be inspected against current releases
before integrating a destructive command.

## Tests

Run the non-destructive test:

    /home/denia/.local/share/cmd-cachy/venv/bin/python tests/test_rice_conflict_guard.py

The test uses temporary YAML/Stage modules and does not modify installed
desktop components. Real rice installs, switches, and rollback are still
unverified on fresh CachyOS.
## Adopting an already installed Hyprland desktop

CMD CachyOS Toolkit now supports an existing Hyprland installation without
removing or reinstalling the compositor and without deleting COSMIC or
other desktop sessions.

The Hyprland base stage calls HyprlandManager.ensure_base, which:
- Detects installed Hyprland through the system package database.
- Reuses the existing installation when present.
- Installs only missing supporting packages with pacman --needed.
- Leaves ~/.config/hypr and ~/.config/quickshell untouched during base setup.
- Rejects conflicting installed Noctalia packages for manual review
  instead of silently removing them from an existing Hyprland setup.
- Preserves the previous behavior of provisioning a complete base on a
  new system without Hyprland.

Read-only inventory command:

    yaya-cachy-cli --config ~/.config/cmd-cachyos-stack/selection.yaml hyprland-status

The Hyprland Shells section of the TUI also displays the detected
installation and any missing support packages.

Before an explicitly selected rice installation invokes upstream scripts,
the toolkit archives existing Hyprland, Quickshell, Waybar, Rofi, Wofi,
hyprlock, hypridle, and Caelestia configuration paths if present.
Backup files are stored under:

    ~/.local/state/cmd-cachyos-stack/rice-backups/

The backups are timestamped, mode 0600, and are not applied automatically.
They are preparation for manual recovery, NOT a tested automated rollback.
Existing rice cleanup or switching is still not implemented; do not
assume that installing a different rice removes the previous one.

Never test a fresh rice install on a daily-use desktop without a
working system snapshot or an independent disposable CachyOS VM.

The non-destructive tests in tests/test_hyprland_existing.py cover:
existing/base reuse, missing dependencies, Noctalia conflict refusal,
fresh-base behavior, backup preservation, and safe stage dispatch.
