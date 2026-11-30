# Caelestia source CLI build / toolkit integration

## Why source build was added

Three Caelestia rice installations on denia failed when the AUR
caelestia-cli package could not be installed, and the toolkit then
called an existing ~/.local/bin/caelestia executable. That executable
was part of an unrelated local development checkout and its version
command could not access /usr/lib/caelestia/version.

The toolkit no longer treats an arbitrary PATH entry as a verified CLI.

## Installed on denia (8 November 2026)

The official CLI was checked out from:
https://github.com/caelestia-dots/cli

Release: v1.1.3
Git revision: 82265df3665b40184e8bdc2165541e072c5a4971

Source checkout:
~/.local/share/cmd-cachyos-stack/rices/caelestia-cli-src

Source-built wheel:
~/.local/share/cmd-cachyos-stack/rices/caelestia-cli-wheels/caelestia-1.1.3-py3-none-any.whl

Verified isolated executable:
~/.local/share/cmd-cachyos-stack/rices/caelestia-cli-venv/bin/caelestia

The wheel was compiled with the system's python-build / hatchling
toolchain, then installed into a separate venv (with system-site
packages for python-pillow and python-materialyoucolor).

The installer uses the exact path to the verified CLI, not command -v
or the stale ~/.local/bin/caelestia file.

## CLI controls

Read-only inspection:

    yaya-cachy-cli --config ~/.config/cmd-cachyos-stack/selection.yaml caelestia-status

Build/reuse source CLI without installing shell or dotfiles:

    yaya-cachy-cli caelestia-build-cli

Force an upstream v1.1.3 rebuild:

    yaya-cachy-cli caelestia-build-cli --force

The TUI's Caelestia stage uses build_caelestia_cli, backs up the
desktop files, then delegates to the upstream CLI with the selected
AUR helper. Only triggering the actual rice stage launches Caelestia's
installer, which can install AUR dependencies and change desktop files.

## Remaining blockers for a full Caelestia rice installation

- quickshell-git (providing qs) is not currently installed.
- /usr/lib/caelestia is root-owned and not traversable by the user.
  Repair its ownership/mode only after inspecting its contents and
  package ownership; do not recursively chmod arbitrary directories.
- The authorized remote command process reports XDG_CURRENT_DESKTOP=COSMIC.
  The user's interactive Hyprland session must be checked independently.

These are not fixed by merely building the Python CLI. Do not claim
the full shell or Hyprland rice has been installed.

Official shell source: https://github.com/caelestia-dots/shell
The shell needs quickshell-git and the Qt/CMake dependencies described
there. After a successful compatible shell build and safe system
installation, test its version helper and graphical process.

## Safety and reproducibility

The source build does NOT:
- modify /usr/lib/caelestia or the old CLI wrapper;
- install/replace the Hyprland or COSMIC session;
- run caelestia install;
- delete or overwrite user desktop config.

A forced build pulls the official repository metadata, checks out
v1.1.3, logs the precise commit, compiles a new wheel, and verifies
the isolated CLI's install --help command.
