# CMD Toolset — Arch Linux system management

CMD Toolset is a bulk installer, bulk configurator and dynamic system control CLI/TUI for Arch Linux and Arch derivatives. Debian, Ubuntu, Kali Linux and Fedora are not supported.

## Branches

- main: standalone core; signed Athena + BlackArch and Chaotic-AUR repository provisioning, Kali Purple tool catalog, Athena cyber roles, package management, configuration and system control.
- cachy: core plus restricted Garuda gaming repository.
- athena: core plus Athena/WSL/container configuration and control.

Both branches and standalone main use the shared classic Textual console; use `cmd-toolset --modern` for the lightweight fallback. The archived vendor UI is read-only and its original installer and rice execution are fenced by the current adapter.

## System-wide install

From a clean committed checkout of the appropriate branch, run as the designated ordinary maintainer:

```bash
./install.sh --plan
./install.sh
cmd-toolset
cmd-toolset-cli doctor
cmd-toolset-cli release
cmd-toolset-runtime node --version
```

The installer bootstraps missing git, Mise and Pixi via pacman, builds an isolated versioned release under /opt/cmd-toolset/releases, verifies the locked Pixi environment, and publishes one atomic current symlink. /usr/local/bin exposes the shared commands. Administrative permission is only required for initial host packages, directory provisioning and command links. No per-user venv or root-home install. Only the designated maintainer can change releases. Ordinary users retain private settings.

Upgrade: `./install.sh --update` (fast-forward Git pull and publish), or `./install.sh` after checking out a newer committed revision. Roll back: `./install.sh --rollback`. Running processes retain their old release; new invocations use current. Old releases are retained deliberately.

Existing per-user launcher symlinks from known previous installs can be migrated with `./install.sh --migrate-user` under each account. Unrelated local files and PATH shadows are reported, never overwritten. Check `type -a cmd-toolset cmd-toolset-cli`.

## Repository setup

```bash
cmd-toolset-cli repo-setup select chaotic_aur athena_blackarch
cmd-toolset-cli repo-setup plan
cmd-toolset-cli repo-setup apply --apply --confirm APPLY
cmd-toolset-cli kali list
```

Repository setup is explicit, signed and can require a full Arch upgrade. Installer bootstrap does not silently enable third-party repositories. Garuda is only offered when the CachyOS extension is active. Kali Purple refers to a tool collection, not OS support.

Mise owns Node/pnpm/Rust; Pixi owns Python and application dependencies. Native OS packages remain under pacman. Development-only commands: `cd cmd-toolchain && pixi run --locked test`.
Merge main into cachy and athena; do not merge extensions back into main.

## Agent skills

The core includes a pinned catalog of 14 upstream skill projects. Run `cmd-toolset-cli skills list` and `cmd-toolset-cli skills discover <name>` to inspect available skills. Stage and review before explicit per-user activation; see [skill management](cmd-toolchain/skills/README.md).
