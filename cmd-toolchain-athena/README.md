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
