# CMD CachyOS Toolkit — final post-install rice phase

**2026-11-14 update:** Final-phase rice stages now prepare user-specific saved profiles instead of running destructive legacy installers. Read MULTI_USER_RICING.md for the current switching and shared-library policy. The older description below is retained for historical context.

## Behavior after restoring the working COSMIC snapshot (2026-11-08)

CMD CachyOS Toolkit now executes all selected Hyprland rice installers in a
FINAL execution phase, after the base/system, package, desktop support,
service, post_validate and post_verify stages.

This is enforced by the shared StageRegistry, not by editing five hardcoded
stage order values. Dynamically registered Stage plugins with
tui_kind = "hyprland_rice" (or recognized rice category/naming) are also
forced into that final phase, regardless of their order number.

The stage order is identical in the TUI, the CLI's plan/stages displays,
and the execution loop. The Hyprland Shells selection interface remains
near the beginning for ease of configuration; within All Stages, every
rice is displayed in the final group.

If any earlier enabled installation or critical validation stage returns
failure, all enabled rice stages are SKIPPED. The install returns failure.
The toolkit does not attempt desktop modifications after an incomplete base
setup.

## Noctalia and base safety

Installing/reusing the Hyprland base no longer removes Noctalia packages
or leftover themes. It preserves existing desktop sessions and greeter
configuration. Noctalia presence in pre-rice verification is a warning,
not an early failure.

Only an explicitly selected final rice's prepare_rice step may:
- back up known user desktop configuration paths;
- remove the named Noctalia packages with pacman -R;
- back up and clean exact legacy Noctalia user themes/import references;
- ensure remaining Hyprland base support packages.

Source/build preflight occurs BEFORE prepare_rice. For Caelestia, the
source-built CLI must pass verification before any desktop cleanup.
Illogical Impulse, Ryoku and Ambxst must retrieve/check their upstream
installer entry points before they start cleanup. Custom Rice validates
its Bash syntax first.

The toolkit's own rice preparation never switches greeters or restarts
the display manager. Upstream installers may modify system/session files;
those cannot be presumed safe without an isolated VM acceptance test.

## Read-only preview

CLI:
    yaya-cachy-cli \
      --config ~/.config/cmd-cachyos-stack/selection.yaml \
      rice-preview

TUI:
    yaya-cachy
    [3] Hyprland Shells
    POST-INSTALL RICE PREVIEW

The preview updates when selecting a rice and displays prior config
markers, Noctalia cleanup information, phase ordering and limitations.
It makes no filesystem/package/session changes.

Existing selection still enables Caelestia. If you do not want a full
install to launch it at the end, uncheck Caelestia in the TUI and save.

## Important remaining work / acceptance criteria

- Complete, successful real rice installation on disposable CachyOS VM.
- First login test and greeter stability after installation and reboot.
- Verified install, uninstall, transition and rollback for each rice.
- Safe system-level snapshot/rollback integration; current rice backups
  are user-dotfile archives, not full system rollback.
- Quickshell/Caelestia shell dependencies and old /usr/lib/caelestia
  permissions must be checked in the restored snapshot.
- Source-built Caelestia CLI wheel previously succeeded, but after the
  snapshot restore the installed CLI currently fails install --help and
  system Python build dependencies are missing. No fourth full rice
  installation was run.

## Regression tests

tests/test_final_rice_phase.py
tests/test_rice_preflight.py
tests/test_rice_preview_ui.py
tests/test_hyprland_existing.py
tests/test_noctalia_migration.py
tests/test_rice_conflict_guard.py

All are non-destructive mocks/headless tests; none execute a real rice
installer or touch COSMIC greeter.
