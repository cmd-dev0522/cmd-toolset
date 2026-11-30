# CMD CachyOS — built-in rice installer repairs (2026-11-15)

This update fixes four rice **adapters**. It does not replace the per-user
profile subsystem or install any unreviewed upstream bootstrap script.

## Current command workflow

Run as the target Linux user (not root):

    cmd-cachy-cli rice dependencies --to caelestia
    cmd-cachy-cli rice setup --to caelestia --confirm
    cmd-cachy-cli rice verify --to caelestia
    cmd-cachy-cli rice switch --to caelestia --confirm

Substitute end4, ambxst, or ryoku as appropriate. The final built-in rice
stage now invokes 'rice setup', not a blind config copy or a live switch.
Setup returns nonzero when dependencies or runtime verification fail.
It may request approval for AUR transactions. The running desktop,
login manager and other users' rice profiles are not modified.

The new setup action combines:
1. A sourced per-user profile, reused if already present.
2. A package preflight that accepts installed dependencies and reports
   missing or too-old packages.
3. An interactive paru/yay transaction for missing packages, with no
   --noconfirm, removals or implicit downgrades.
4. A per-user native build for supported shells.
5. A static validation of QML, binaries and dependency state.
6. No automatic launch/login; the user explicitly switches after checks.

## Caelestia

Source: caelestia-dots/caelestia and caelestia-dots/shell, independently.
The standalone CLI lives in a private Python virtual environment.
The shell's native CMake components install to a user-specific prefix.
The user environment.d file supplies CAELESTIA_LIB_DIR and QML_IMPORT_PATH
after login. Setup requires the actual quickshell-git package (not simply
a virtual provider), complete Qt dependencies and the version helper.

**denia conflict:** noctalia-qs currently supplies qs and advertises
Quickshell compatibility, but it is not the Git build needed by Caelestia.
The installer blocks an automatic replacement. Do not force-install a
conflicting package on the daily-use machine. An isolated Quickshell
runtime or deliberate system-level migration is required.

## End-4 / Illogical Impulse

Official Git repository: end-4/dots-hyprland.
The actual dotfiles live under dots/.config. The upstream shell's
rounded-polygon QML Git submodule must be fetched recursively.
The setup copies only rice-owned directories into the user's saved
profile and verifies the shell and submodule before activation.
It does NOT run ./setup install or ./setup uninstall, which change
system packages and user files outside the selected profile.

End-4 additionally ships local Arch PKGBUILD/metapackage recipes,
including its pinned Quickshell and MicroTeX builds. Those special
packages are not automatically installed or replaced by this patch.
They require an explicit upstream package-build review. Static
readiness is not equivalent to a successful graphical login.

## Ambxst

Source: Axenide/Ambxst. The user's profile uses the upstream Lua
include pattern. The Go backend is compiled to ~/.local/bin/ambxst,
and the separate axctl source is compiled to ~/.local/bin/axctl.
Its shell_repo marker points to the official checkout so the runtime
can locate shell assets. Existing binaries are reused rather than
overwritten. The installer never runs the upstream one-liner, which
can change system services and install binaries into /usr/local/bin.

Install the shared Go, Quickshell and Qt dependencies, then run setup.
The live generated Ambxst config and auto-start still need a successful
graphical login test; the installer does not claim that merely copying
a Lua include proves a working session.

## Ryoku

Ryoku is a signed, packaged **desktop conversion**, not a collection
of independent Hyprland dotfiles. The official installer can modify
pacman repositories, packages, services and existing desktop components.
It cannot safely run under the ordinary per-user rice setup.

When Ryoku's own signed desktop packages are already installed,
cmd-cachy can adopt /usr/share/ryoku/config into a per-user profile.
On a fresh CachyOS system, first review Ryoku's own documented
--dry-run and perform any full system conversion on a disposable
machine with verified rollback. The toolkit refuses to claim that
simply installing Hyprland supplies the entire Ryoku runtime.

## Verification

Tests include source layouts for Caelestia, End-4, Ambxst and
package-backed Ryoku; correct final-stage dispatch; multi-user isolation;
Noctalia provider conflict protection; rollback; and TUI/CLI policies.

The project-only source backup made before these changes:
~/.local/share/cmd-cachy/backups/source-before-four-rice-installers-20261115

Limitations: no complete native runtime builds or real graphical logins
were performed on denia in this task. System Snapper rollback remains
unverified for the pinned root Btrfs subvolume; the existing COSMIC
greeter has not been changed.
