# CMD CachyOS Toolkit — per-user multi-rice profiles

## Architecture

The new workflow uses one *active* rice per Linux user and permits many
installed/saved profiles for that same user. User A and User B keep
independent configurations and selections. Shared pacman/AUR packages
remain installed and available to all users.

User profiles: ~/.local/share/cmd-cachyos-stack/rice-profiles/RICE/
Selection/history: ~/.local/state/cmd-cachyos-stack/rice-profiles/state.json

Only these paths are switched inside each user's ~/.config directory:
hypr, quickshell, caelestia, waybar, rofi, wofi, hyprlock, hypridle.
COSMIC and the greeter are never changed by a profile switch. Other user
accounts, system libraries, user systemd services and unrelated settings
are left alone.

When switching, the outgoing rice's latest desktop config is captured,
including edits. The live config is moved to a timestamped recovery
directory and the incoming rice is copied into place. Compiled runtimes
are preserved inside saved profiles. A failed file operation attempts to
restore the previous files. Switching is prohibited while that user's
Hyprland compositor is running.

Caelestia's per-user environment is managed only through
~/.config/environment.d/90-cmd-cachy-rice.conf. It includes the private
native library and QML plugin locations and isolated CLI PATH, if present.
The change takes effect after a fresh user session.

## Reuse system packages and check compatibility

Hyprland, Qt, Quickshell and other libraries are shared system packages.
The new rice switching path does not invoke pacman -R or upstream
uninstallers. A named user profile can be archived without removing
system packages.

The dependencies command reports packages already installed, packages
missing, and upgrades required by known minimum versions.
The deps-install command uses paru/yay -S --needed, interactively, only
after explicit confirmation. It will not silently remove packages or
downgrade a shared library.

If two rices truly need incompatible versions of a globally installed
library, both versions cannot be installed system-wide with pacman
simultaneously. Isolate the runtime or require an explicit administrator
compatibility decision; never downgrade libraries for other users.

## CLI workflow: run as the intended user, without sudo

    cmd-cachy-cli rice profiles
    cmd-cachy-cli rice import --to caelestia --confirm
    cmd-cachy-cli rice install --to end4 --confirm
    cmd-cachy-cli rice install --to ryoku --from ~/reviewed-ryoku-config --confirm
    cmd-cachy-cli rice dependencies --to caelestia
    cmd-cachy-cli rice deps-install --to caelestia --confirm
    cmd-cachy-cli rice build --to caelestia --confirm
    cmd-cachy-cli rice verify --to caelestia
    cmd-cachy-cli rice switch --to end4 --confirm
    cmd-cachy-cli rice rollback --confirm
    cmd-cachy-cli rice remove --to end4 --confirm

Import captures the existing current desktop without changing it.
Install stages a new inactive profile from official Caelestia or End-4
sources. It does NOT execute unreviewed upstream setup scripts. For
other rices, supply reviewed source configs with --from; the directory
must contain hypr/, .config/hypr/, or config/hypr/ with a valid Hyprland
entrypoint. Ryoku and Ambxst upstream scripts can change system-wide
packages/repos; the toolkit will not run them unattended.

Caelestia requires the Git variant of Quickshell plus its CLI and
native CMake-built shell. Native components are built to the selected
user's private profile prefix; the system /usr/lib directory is not
modified. An install is not marked ready until the static dependency
and executable checks pass.

The selected TUI checkbox chooses the next *active target*, not the
total number of profiles permitted for the user. The TUI now has
user-profile and shared dependency actions.

## Safety and test limits

The source-only backup made before this refactor is:
~/.local/share/cmd-cachy/backups/source-before-20261114-user-rice-profiles

The existing Snapper system-rollback check is blocked on denia because
the boot configuration pins the Btrfs root subvolume. User profile
switching uses separate user-home recovery, not a bootable system
snapshot. No real Caelestia build or actual graphical login was
performed while implementing this change; do not assume a simulated
test proves graphical operation.

Run all tests/test_*.py. The user profile tests use temporary fake
homes, verifying cross-user isolation, recovery and library reuse.
