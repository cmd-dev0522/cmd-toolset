# CMD CachyOS Toolkit: Hyprland shell recovery

## Findings on denia, 2026-11-08

- Hyprland 0.57.1 launches, and COSMIC Greeter stays available.
- No Noctalia packages are installed according to pacman.
- Caelestia's Lua configuration attempts to start Caelestia shell, but
  Quickshell (qs) and Waybar are missing.
- Normal workspace 1 had no windows; apps were in special workspaces.
- Ten legacy Noctalia theme files and four old references were backed up
  and removed, without touching Caelestia dotfiles.

## Backups

Legacy Noctalia themes:
~/.local/state/cmd-cachyos-stack/noctalia-cleanup/before-noctalia-clean-7q28j0ay.tar.gz

Hyprland Lua files before fallback:
~/.local/state/cmd-cachyos-stack/hypr-recovery/20261108-233741/

Existing Caelestia backup archives remain in:
~/.local/state/cmd-cachyos-stack/rice-backups/

## Usable fallback

The new login fallback is:
~/.local/share/cmd-cachyos-stack/hyprland/fallback.sh

The startup Lua config runs that script. It waits seven seconds and checks
for an active Quickshell process. If none exists, it starts Waybar if
installed, or a visible Foot recovery terminal otherwise. It never
restarts the greeter, removes a package, or overwrites the Caelestia
source tree.

Keyboard fallbacks:
- Super+Space: Fuzzel launcher
- Super+Return: Foot terminal
- Super+T: existing user terminal shortcut

The edited Lua files are under ~/.config/hypr/hyprland/. The keybindings
have a CMD_CACHY_FALLBACK_V1 marker. Compare with the archived originals
before reverting; do not blindly overwrite future rice changes.

Hyprland 0.57 uses a Lua dispatch API. Old string-style hyprctl dispatch
commands are no longer accepted in this session.

## Repeated toolkit rice installations

The toolkit has a new cmdtoolkit/managers/noctalia_cleanup.py helper for
exact-file legacy user themes and import references. It backs files up,
cleans them as the desktop user, and is idempotent.

Every explicitly selected Hyprland rice now:
1. Creates a rice configuration backup;
2. Removes conflicting Noctalia package names using pacman -R, avoiding
   recursive dependency cleanup;
3. Runs the legacy user-theme cleanup;
4. Ensures the Hyprland base is present.

The standalone base stage only removes pre-existing Noctalia from an
installed Hyprland when a rice is explicitly selected. Otherwise it
refuses to modify conflicting desktop packages automatically.

## Remaining unverified work

The full Caelestia shell and Quickshell are not installed. The existing
/usr/lib/caelestia directory is inaccessible to the normal user and
needs a careful ownership/package review before changing it.

The login-after-reboot behavior has not been verified yet, though a
live Hyprland Lua reload and fallback bindings have passed.
A real Waybar package installation was not performed.
