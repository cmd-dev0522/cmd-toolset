# CMD Toolset
A bulk installer, bulk configurator and dynamic system control CLI/TUI.

- main: universal cmd-toolchain, common catalogs, runtime and maintenance scripts.
- cachy: main plus CachyOS extension and original classic UI.
- athena: main plus Athena/WSL/container extension.

Run `bash cmd-toolchain/scripts/bootstrap.sh` to prepare isolated runtimes.
Mise owns Node, pnpm and Rust; Pixi owns Python and CMD Toolset dependencies.
Use `cd cmd-toolchain && pixi run cli doctor` or `pixi run tui`.
System packages remain managed by their native provider; installation plans require explicit approval.

Extensions are optional sibling directories, detected by OS. Merge main into
each extension branch to propagate core updates. Do not merge extension branches
back into main. For concurrent development, use separate Git worktrees.
Historical patches are archived under cmd-toolchain/scripts/historical.
Full prior documentation is in cmd-toolchain/HISTORY.md.
