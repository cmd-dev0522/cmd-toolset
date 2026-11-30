# cmd-cachy

Built-in Caelestia, End-4, Ambxst and Ryoku installer setup: [BUILTIN_RICE_SETUP.md](BUILTIN_RICE_SETUP.md).

Per-user multi-rice switching and shared dependency handling: [MULTI_USER_RICING.md](MULTI_USER_RICING.md).

`cmd-cachy` is an opinionated but configurable CachyOS provisioning toolkit for both desktop and server systems.

The project uses one Python backend with two canonical frontends:

- `cmd-cachy` launches the Textual TUI.
- `cmd-cachy-cli` provides the scriptable/non-interactive CLI.

The canonical commands are permanent. Prefix-based names and arbitrary command phrases are aliases only.

## Core policy

CachyOS and its Arch base remain the owners of the operating system. Additional repositories and package systems are layers, not replacements for the base distribution.

The intended routing is:

- base/system packages: CachyOS and normal Arch repositories;
- cybersecurity: Athena, with BlackArch configured as a required Athena companion;
- selected games/desktop utilities: Garuda, with Chaotic-AUR required by the Garuda layer;
- binary AUR fallback: Chaotic-AUR;
- source AUR fallback: enabled `paru` and/or `yay`;
- compatibility/isolation: Nix, Pixi, mise, and Flatpak according to feature selection.

Garuda is globally restricted to Sync/Search use. `cmd-cachy` temporarily enables it only for explicitly curated packages and blocks Garuda kernel/system-integration package families.

## Frontends

### Textual TUI

Run:

```bash
cmd-cachy
```

Before the TUI starts, `cmd-cachy` verifies that `sudo` is installed and that the current user can authenticate with `sudo -v`. The TUI itself continues to run as the normal user. If Python Textual is not importable, the launcher installs the official `python-textual` package through pacman using sudo, re-checks the import, and then starts the TUI. No `make`, pip install, or virtual environment bootstrap is required.

The recommended first run from a clone is:

```bash
git clone <repo-url> cmd-cachy
cd cmd-cachy
./cmd_cachy.py
```

`cmd-cachy-cli` does not depend on Textual. Planning, validation, and other non-mutating CLI operations can run without sudo; system-changing CLI operations still require root/sudo.

The TUI configures:

- Desktop, Server, or Custom profile;
- desktop/server display sessions;
- additional repositories;
- paru/yay;
- Flatpak;
- Nix, Pixi, and mise;
- Docker/Podman policy;
- Distrobox, Incus, Dockhand, and VMware;
- selected tool groups;
- command prefix;
- optional arbitrary command phrase.

The selection is saved under `~/.config/cmd-cachyos-stack/selection.yaml`. Choosing Install hands the same configuration to `cmd-cachy-cli` with elevated privileges.

### Scriptable CLI

Use `cmd-cachy-cli` in scripts and automation:

```bash
cmd-cachy-cli plan
cmd-cachy-cli stages
cmd-cachy-cli config show
sudo cmd-cachy-cli --install all
cmd-cachy-cli validate
cmd-cachy-cli verify
```

Examples:

```bash
sudo cmd-cachy-cli --profile desktop --install all
```

```bash
sudo cmd-cachy-cli \
  --profile server \
  --display-mode headless \
  --install all
```

```bash
sudo cmd-cachy-cli \
  --profile server \
  --display-mode wayland \
  --server-wayland-components sway,labwc \
  --install all
```

```bash
sudo cmd-cachy-cli \
  --profile server \
  --display-mode x11 \
  --server-x11-components lxqt,i3 \
  --install all
```

## Profiles

### Desktop

Desktop is the default profile.

Default display sessions:

- COSMIC
- Hyprland

Graphical workstation applications such as browsers, OBS, Kdenlive, GIMP/Krita, WinBoat, Ghostty, Flameshot, and similar GUI packages are eligible only for the Desktop profile unless the user switches to Custom. Server-safe CLI variants such as FFmpeg and headless LibreOffice are classified separately.

### Server

Server defaults to headless operation.

Available display modes:

- `headless`: no DE/WM stages;
- `wayland`: Sway and/or labwc;
- `x11`: LXQt and/or i3.

Five server-safe tool categories are enabled by default and can be independently disabled:

- `development`: terminal/development CLI stack plus `code-server`;
- `media`: FFmpeg/ffprobe and future headless media tooling;
- `office_cli`: LibreOffice available for `--headless` automation/conversion;
- `security`: Athena/BlackArch-backed security tooling;
- `containers`: Docker, Podman, Incus, Distrobox, Dockhand, and optional VMware stage controls.

Graphical workstation entries remain omitted even when a lightweight server display stack is selected. Distrobox and Dockhand remain valid in headless mode; VMware stays opt-in.

Server-category CLI overrides use Boolean pairs:

```bash
--server-development / --no-server-development
--server-media / --no-server-media
--server-office-cli / --no-server-office-cli
--server-security / --no-server-security
--server-containers / --no-server-containers
```

### Custom

Custom bypasses the normal Desktop/Server profile restrictions and relies on explicit stage/package selections. It is intended for users extending or heavily changing the default policy.

## Additional repository and package features

All of these are enabled by default:

- Athena + BlackArch;
- Chaotic-AUR;
- Garuda;
- paru;
- yay;
- Flatpak + Flathub;
- Nix;
- Pixi;
- mise.

CLI Boolean options can override them:

```bash
--athena / --no-athena
--chaotic-aur / --no-chaotic-aur
--garuda / --no-garuda
--paru / --no-paru
--yay / --no-yay
--flatpak / --no-flatpak
--nix / --no-nix
--pixi / --no-pixi
--mise / --no-mise
```

Dependency rules:

- enabling Athena configures BlackArch as part of the Athena security layer;
- enabling Garuda forces Chaotic-AUR on;
- disabling Garuda does not require disabling Chaotic-AUR.

## Runtime/environment policy

The base installer intentionally does not install system-level Go or Rust toolchains by default.

- Nix is the general compatibility/alternate package layer.
- Pixi is the project-environment isolation layer, especially for Python and project-scoped language/tool dependencies.
- mise is the user/runtime version manager for Node, Rust, Go, and other runtime families when global user-level runtimes are needed.

This keeps project/runtime versions from unnecessarily replacing CachyOS system packages.

## Docker and Podman

Docker Desktop is not installed.

Two explicit modes are supported.

### `docker+podman` — default

```text
docker -> native Docker Engine
podman -> native Podman
```

Installed container tooling includes native Docker Engine, Docker Compose, Docker Buildx, Podman, and Podman Compose. `podman-docker` is removed if present so Podman cannot take over the `docker` command accidentally.

### `docker=podman` — explicit takeover

```text
docker -> podman-docker compatibility command
podman -> Podman
```

Native Docker Engine/Compose/Buildx packages are removed/disabled before `podman-docker` is installed.

Choose with:

```bash
--container-mode docker+podman
```

or:

```bash
--container-mode docker=podman
```

`--docker-podman` is retained as an alias for the same option.

Distrobox is always explicitly configured with `container_manager="podman"`; it never changes the host `docker` command policy.

## Dockhand

Dockhand is an enabled-by-default stage. Its deployment definition is kept at repository root:

```text
dockhand/
├── compose.yaml
├── .env.example
└── README.md
```

The installed deployment lives under `/opt/dockhand`, with mutable data under `/var/lib/dockhand`.

- in `docker+podman` mode Dockhand uses `/var/run/docker.sock` for its local environment;
- in `docker=podman` mode the installer enables the Podman socket and maps `/run/podman/podman.sock` into Dockhand as the local Docker-compatible API.

Additional Docker or Podman environments can be registered in Dockhand independently of the host CLI policy.

## Other virtualization

Enabled by default:

- Docker + Podman;
- Distrobox using rootless Podman;
- Incus;
- Dockhand.

VMware is present but disabled by default. Its stage installs only the required packages and running-kernel headers; it does not automatically enable VMware networking/USB services.

## Command customization

The canonical commands always remain:

```text
cmd-cachy
cmd-cachy-cli
```

### Prefix family

The default prefix is `cmd`.

Changing it to `mdc` creates:

```text
mdc-cachy
mdc-cachy-cli
mdc-motd
mdc-role
mdc-tui-init
```

Example:

```bash
sudo cmd-cachy-cli --prefix mdc
```

### Arbitrary command phrase

A separate `command_phrase` can be any safe executable-style name such as:

```text
mdc-set
cmd-set
asd-set
qwe-rty
```

For `command_phrase: "qwe-rty"`, aliases are:

```text
qwe-rty      -> Textual TUI
qwe-rty-cli  -> scriptable CLI
```

Example:

```bash
sudo cmd-cachy-cli --command-phrase qwe-rty
```

Prefix and command phrase are independent. For example:

```bash
sudo cmd-cachy-cli --prefix mdc --command-phrase qwe-rty
```

keeps the canonical commands and adds both the `mdc-*` family and the `qwe-rty` aliases.

The installer records aliases it owns and refuses to overwrite unrelated executables in `/usr/local/bin`.

## Stages

Major stages include:

```text
repositories
native_packages
containers
incus
distrobox
dockhand
vmware
cosmic
hyprland
sway
labwc
lxqt
i3
extended_apps
security_packages
nerd_fonts
flathub
surrealdb
herdr
omniget
integrations
services
post_validate
post_verify
```

Profile filtering happens before stage execution.

## External Python stages

External stages remain supported. Create a stage template with:

```bash
cmd-cachy-cli stage-template my_stage
```

or point to additional stage directories with repeated `--stage-path` options.

## Repository layout

```text
cmd-cachyos-stack/
├── cmd_cachy.py
├── cmd_cachy_cli.py
├── cmdtoolkit/
│   ├── cli/
│   ├── core/
│   ├── integrations/
│   ├── managers/
│   ├── plugins/
│   ├── shells/
│   ├── stages/
│   └── tui/
├── config/
├── dockhand/
├── extras/
└── tests/
```

## Validation

Static validation:

```bash
python3 -m compileall -q cmd_cachy.py cmd_cachy_cli.py cmdtoolkit tests/static_selftest.py
python3 tests/static_selftest.py
python3 cmd_cachy_cli.py stages
python3 cmd_cachy_cli.py plan
python3 cmd_cachy_cli.py --profile server --display-mode headless plan
git diff --check
sha256sum -c SHA256SUMS
```

Live installation tests that modify repositories, packages, services, containers, or desktop sessions must be performed on a CachyOS host or disposable VM.
