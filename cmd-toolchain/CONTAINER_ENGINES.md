# CMD Toolchain: Kiri, Docker and Podman

**Status:** all four requested coexistence profiles, explicit local engine routing, live Docker checks, and simulated Kiri API tests implemented. Kiri is not installed on denia; beta real-engine verification remains pending.

Kiri (https://github.com/libracoder/kiri and https://docs.runkiri.com/) is a separate Docker-API-compatible container engine. It does NOT require uninstalling Docker or Podman. Its Linux socket is `/run/kiri/docker.sock` and its own images/volumes live under `/var/lib/kiri`. Current public releases are beta 0.2.x. Official Linux packages are deb/rpm, tested on Ubuntu/Fedora. An official CachyOS/Arch package and production compatibility are not verified. Do not pipe an unverified install script into a privileged shell.

## Supported modes

| Mode (exact syntax) | Alias | Enabled engines | Docker-compatible role |
|---|---|---|---|
| `kiri+docker+podman` | all-separate | Kiri, Docker, Podman | Docker |
| `kiri+docker==podman` | podman-as-docker | Kiri, Podman | Podman |
| `kiri+podman` | kiri-and-podman | Kiri, Podman | None |
| `kiri==docker+podman` | kiri-as-docker | Kiri, Podman | Kiri |

The == notation means which engine offers Docker-compatible behavior, NOT sharing stores or simultaneously managing the same container. Podman can use its native CLI without a service, but a Podman Docker API replacement requires Podman's active API socket.

## Commands

```bash
cmd-toolset-cli engines modes
cmd-toolset-cli engines doctor
cmd-toolset-cli engines plan 'kiri+docker+podman'
cmd-toolset-cli engines plan 'kiri+docker==podman'
cmd-toolset-cli engines plan 'kiri+podman'
cmd-toolset-cli engines plan 'kiri==docker+podman'

# Stage a preferred mode in ~/.config/cmd-toolchain/container-engines.json
cmd-toolset-cli engines set 'kiri+docker+podman'

# Explicit routing; no fallback to the default Docker engine
cmd-toolset-cli engines run --engine docker -- ps
cmd-toolset-cli engines run --engine podman -- ps
cmd-toolset-cli engines run --engine kiri -- ps
cmd-toolset-cli engines run --engine docker-api -- ps
cmd-toolset-cli engines run --engine kiri --dry-run -- ps
```

The toolchain does not install or stop daemons, alter global Docker contexts, replace /var/run/docker.sock, migrate volumes, or rebind container ports. On Linux, the independent sockets are Docker /var/run/docker.sock, Kiri /run/kiri/docker.sock, and rootless Podman /run/user/<uid>/podman/podman.sock. The Podman API socket can be enabled explicitly with `systemctl --user start podman.socket` after verifying Podman configuration. Kiri can be installed explicitly on Arch/CachyOS via reviewed AUR packages; no service starts automatically.

## CMD Manager Athena integration

The generic spawner accepts extra engine sockets only when explicitly mounted by an operator. The Odoo control UI itself never mounts engine sockets. Authenticated restricted endpoints include:

- GET `/engines` (configuration and socket visibility)
- GET `/engines/{engine}/instances` or `/engines/{engine}/workloads`
- POST `/engines/{engine}/instances` (requires the child image in that engine store)
- POST `/engines/{engine}/instances/{name}/start` or `/stop`
- DELETE `/engines/{engine}/instances/{name}`

Manager CLI:

```bash
cd ~/Projects/cmd-toolset/cmd-manager-athena
docker compose exec manager cmd-manager-athena engines
docker compose exec manager cmd-manager-athena instances --engine docker
docker compose exec manager cmd-manager-athena instances --engine kiri
docker compose exec manager cmd-manager-athena spawn smoke --engine kiri
```

Configure the optional Compose override using only ready and responding sockets:

```bash
cd ~/Projects/cmd-toolset/cmd-manager-athena
python3 scripts/engine-overlay.py --mode 'kiri+docker+podman' --write
# Preview and inspect first; only deliberately apply when extra API sockets work:
docker compose -f compose.yaml -f .engine.compose.yaml config
docker compose -f compose.yaml -f .engine.compose.yaml up -d --no-build spawner
```

Current denia overlay registers only Docker: Kiri is missing, and Podman's API socket is inactive. The mode is staged, not an applied production migration. Kiri, Podman and Docker images/volumes/networks remain separate; the same image tag does not imply the image exists in all engines.

Per-engine child bind roots: legacy Docker `instances/<child>/`, Kiri `instances/kiri/<child>/` and Podman `instances/podman/<child>/`. The parent manager still runs on Docker and preserves PostgreSQL and Odoo volumes. Modes replacing Docker require a separate, tested migration of the *parent* stack, its persistent data, Compose network, image builds, and roll-back plan before disabling Docker. Do not claim mode selection performs that migration.

## Status and limitations

Automated tests cover mode routing, no-fallback guarantees, private config, real and simulated Unix API pings, per-engine mount separation and generated Compose overlays. Docker Engine API is tested live. Native Podman is installed; its rootless Docker-compatible API socket was started for this session. A disposable Alpine 3.21 Podman container ran and was removed successfully. Kiri isn't installed: real Kiri networking, volumes, API compatibility, healthchecks and restarts have NOT been validated. Kiri remains experimental and should not receive production databases until those tests pass.

Official documentation: https://docs.runkiri.com/linux/ and https://docs.runkiri.com/security/


## Docker daemon and user permissions

Run cmd-toolset-cli engines docker-access for read-only diagnostics, or use :docker-access inside the classic TUI. If
Docker is installed but its socket is absent, the plan recommends enabling
docker.service. If the socket is permission denied and the current account
is not in the docker group, it recommends sudo usermod -aG docker USER.
If the account has been added but the login session is stale, log out and
back in (or start a new shell using newgrp docker). Docker group membership
is root-equivalent. Never make the Docker socket world-writable.
The toolset does not execute privileged repairs automatically.

## Arch/CachyOS Kiri packages (community AUR)

Both kiri-bin and kiri-desktop-bin are available at version 0.2.2-1 as
reviewed on 2026-11-26. They are alternatives; do not install both.
The former uses the upstream RPM; the latter uses the upstream Debian
archive. Both preserve the existing system docker command.

Default CMD Toolset F5 selection: kiri-bin via paru (preferred) or yay.
Typed APPLY and interactive AUR recipe review are required. The toolset
checks for the kiri executable after install and does not enable the service.

Manual alternatives:

    paru -S --aur --needed --review kiri-bin
    # OR
    paru -S --aur --needed --review kiri-desktop-bin

After installation, diagnose Kiri access with cmd-toolset-cli engines kiri-access
(or :kiri-access in the classic CMD Toolset TUI). If the Kiri system
service is stopped and the current user is not in the kiri group, review
these commands on Denia:

    sudo systemctl enable --now kiri.service
    sudo usermod -aG kiri cmd

Replace cmd with the actual account name on other computers. Log out and
back in after group changes, then verify:

    kiri ps
    cmd-toolset-cli engines kiri-access
    cmd-toolset-cli engines run --engine kiri -- ps

The diagnostic prints only the steps needed for the current service and
group state; it never executes sudo or changes the Docker context.

Kiri group membership is root-equivalent. Do not switch the global Docker
context or replace /var/run/docker.sock. Use explicit engine routing.
The AUR is community-maintained; inspect the package recipe on each update.
https://aur.archlinux.org/packages/kiri-bin
https://aur.archlinux.org/packages/kiri-desktop-bin
