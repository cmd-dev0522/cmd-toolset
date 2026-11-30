# Athena configuration and control extension

Inherits the Arch core installer, repository provisioning and Kali Purple catalog. Athena adds WSL/container-specific control and onboarding, not a second package-management implementation.

Use `cmd-toolset-cli control-status` for read-only environment, engine and configuration diagnostics.

# Athena extension for CMD Toolset

Athena Core, Docker and WSL-specific extras load automatically from
`extension.py`, with the same two user commands:

- `cmd-toolset` — interactive TUI
- `cmd-toolset-cli` — headless CLI, `wsl-info`, package and engine commands

```bash
cmd-toolset-cli extensions
cmd-toolset-cli doctor
cmd-toolset-cli wsl-info
cmd-toolset-cli engines modes
```

The Athena image and WSL user helper remain optional deployment components.
Do not install CMD-Athena Manager or any application manager inside a
generic toolchain merely to support the TUI/CLI. The historical full AI
harness and WSL image bootstrap remain separate integration work.
Ricing remains excluded.

## Shared image release

Build from the repository root on the athena branch:

```bash
docker build -f cmd-toolchain-athena/Dockerfile --build-arg CMD_RELEASE="$(git rev-parse HEAD)" -t cmd-toolset-athena:local .
docker run --rm --entrypoint cmd-toolset-cli cmd-toolset-athena:local release
```

The image uses the same /opt/cmd-toolset/current layout as the host installer.
Application releases are image-managed; rebuild the image for upgrades.


To include the optional shared AI skill runtimes, build with
`--build-arg CMD_WITH_SKILL_RUNTIMES=1`. The image verifies these commands
under numeric UID 1002 during build. Agent skills and MCP configuration
remain per-user rather than pre-installed in the image.
