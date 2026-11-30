# Test Report

Date: 2026-10-08
Version: 2026.10.08.1

## Frontends

- `cmd-cachy` is the canonical Textual TUI entrypoint.
- `cmd-cachy-cli` is the canonical scriptable CLI entrypoint.
- Canonical commands are retained when prefix aliases or an arbitrary command phrase are configured.
- Prefix aliases generate `<prefix>-cachy`, `<prefix>-cachy-cli`, `<prefix>-motd`, `<prefix>-role`, and `<prefix>-tui-init`.
- An independent `command_phrase` generates `<command-phrase>` and `<command-phrase>-cli` convenience aliases.
- TUI startup verifies `sudo` is installed and validates the current user's sudo privilege with `sudo -v` before opening the interface.
- TUI startup verifies Python Textual is importable and installs `python-textual` through pacman when it is missing.
- `cmd-cachy` and `cmd-cachy-cli` use `/usr/bin/python3` launchers so distro-managed Python dependencies resolve against the system interpreter.
- `cmd-cachy-cli` remains Textual-independent; only system-changing CLI actions require root/sudo.

## Profiles

- Desktop defaults to COSMIC + Hyprland and permits graphical workstation application groups.
- Server defaults to headless and exposes five enabled-by-default server-safe categories: Development, Media CLI, Office CLI, Security, and Containers.
- Server Wayland mode enables the selected Sway/labwc components.
- Server X11 mode enables the selected LXQt/i3 components.
- Custom profile remains available for explicit stage selection.

## Server-safe categories

- Development includes the CLI development/tooling stack and `code-server`.
- Media includes FFmpeg/ffprobe without pulling desktop media applications into Headless Server.
- Office CLI allows LibreOffice Fresh on Server for `--headless` document conversion/automation.
- Security controls the `security_packages` stage while retaining Athena + BlackArch repository policy when enabled.
- Containers controls Docker/Podman, Incus, Distrobox, Dockhand, and VMware stages as one top-level Server category; VMware remains disabled by default.
- Distrobox and Dockhand are treated as headless-capable; no local desktop is required for their core operation.

## Repositories and package policy

- CachyOS/Arch remain the base system package owner.
- Athena is the cybersecurity repository layer and includes BlackArch setup when enabled.
- Garuda is a curated supplemental application layer and requires Chaotic-AUR.
- Athena, Chaotic-AUR, Garuda, paru, yay, Flatpak, Nix, Pixi, and mise are enabled by default and can be disabled through configuration/CLI controls.
- GUI-only package entries are filtered out of server profiles while code-server, FFmpeg/ffprobe, headless LibreOffice, security tooling, and headless container tooling remain eligible.
- System Go/Rust toolchains are not part of the default native package set; mise is the runtime/version layer, Pixi is used for project environments, and Nix is retained for broader compatibility.

## Containers and virtualization

- Docker Desktop is not installed.
- Default `docker+podman` mode keeps native Docker and Podman independent and excludes `podman-docker`.
- Explicit `docker=podman` mode removes/disables native Docker ownership and installs `podman-docker` so the `docker` command intentionally targets Podman.
- Distrobox stays explicitly configured for Podman in both modes.
- Incus remains independently available.
- Dockhand is an enabled-by-default stage with its deployment definition under the repository-root `dockhand/` directory.
- VMware remains opt-in.

## Validation

- Python compilation: PASS
- Static self-test: PASS (21 checks)
- Desktop profile plan: PASS
- Server headless profile plan: PASS
- Server Wayland profile plan: PASS
- Server X11 profile plan: PASS
- Server category override/filtering plan: PASS
- Docker + Podman mode parsing: PASS
- Docker=Podman takeover mode parsing: PASS
- Repository feature dependency handling: PASS
- Prefix alias configuration: PASS
- Arbitrary command phrase configuration: PASS
- CLI help and TUI launcher help: PASS
- Automatic manifest synchronization/idempotency: PASS
- Git whitespace validation: PASS

The live package installation, repository mutation, system service activation, display-session installation, Docker/Podman socket changes, and `/usr/local` alias creation were not executed in the validation container because they modify a real CachyOS host. The Textual package is bootstrapped by `cmd-cachy` when it is missing, after sudo privilege verification. The build container did not have Textual locally, so the interactive screen itself was validated structurally rather than launched here. The prerequisite paths are covered by mocked static tests and do not mutate the validation host.
