# CMD Toolset — original CMD-Cachy Textual TUI restored

The canonical commands are **cmd-toolset** (interactive Textual TUI) and
**cmd-toolset-cli** (headless package/engine CLI). CachyOS and Athena are
OS-specific extensions automatically selected by the universal core; there
are no additional user commands for the extensions.

On CachyOS, cmd-toolset now reuses the **actual original** `cmd-cachy-latest.zip`
TUI source, including its classic sidebar, colon command prompt, stage review,
dark theme editor and native terminal color picker. The code is not rewritten:
`cmd-rice-experimental/cmd-cachy-legacy/cmdtoolkit/tui/app.py` and its three
TUI companion files are byte-for-byte identical to the source archived in
ChatGPT Library on November 15, 2026.

To keep unfinished rice separate, the original UI/runtime code is isolated in
`cmd-rice-experimental/cmd-cachy-legacy/`. A safe adapter at
`cmd-toolchain-cachy/classic_ui.py` loads this interface on CachyOS. Rice
navigation is hidden, old installer/stage controls are disabled, old alias
registration is blocked, and package selection starts unchecked by default.
Only selected packages may be installed, after a typed APPLY confirmation.
The toolchain core never launches the old CMD-Cachy installer.

## Run

```bash
cmd-toolset                            # original CMD-Cachy Textual TUI
cmd-toolset --check                    # noninteractive UI diagnostic
cmd-toolset-cli doctor
cmd-toolset-cli install git mise       # plan only
cmd-toolset-cli install git mise --apply
cmd-toolset-cli engines modes
```

Classic keys: 1-9/0 jump, j/k move menu, `:` command prompt, `/` package
search, Tab focus, Space select, Ctrl+S save, F5 install (requires APPLY),
Ctrl+Q exit. `:plan` previews the selected pacman command. Classic themes and
color picker are restored. No ricing installation or greeter changes are
available in CMD Toolset.

## 2026-11-25 — Repository provisioning and post-install doctor

The **current** unified F5/`install-selected` workflow (unlike historical
v0.2.x notes below) can configure **explicitly selected** repositories after
review and typed `APPLY`. Ctrl+S still only saves per-user preferences.

1. F5 previews all repository changes, signing-key bootstrap, requested
   packages and any required **full** `pacman -Syu` system upgrade. No root
   command runs merely because a checkbox was toggled or saved.
2. Upon confirmation, the installer pre-verifies the Athena/BlackArch
   bootstrap, configures selected Chaotic-AUR and Athena/BlackArch repositories,
   and places optional Garuda in **Sync/Search-only** mode (not an ordinary
   installation or upgrade source). Pacman config backups are created before
   modifications. Chaotic's documented key and keyring are used; signatures
   are not disabled. A full system upgrade follows new pacman repositories.
3. Paru/Yay, Flatpak, and Nix are package managers, not extra pacman
   repositories. Missing official packages are installed as selected;
   optional Flathub is set as a **per-user** remote and the Nix multi-user
   socket is enabled only if explicitly selected. Nix single-user bootstrap
   remains deferred for manual review rather than running an unreviewed script.
4. After a confirmed install attempt, the read-only package/repository doctor
   prints actual PASS/MISSING results—even after an installation failure.
   The doctor reports missing optional components rather than marking saved
   selections as already configured.

To apply previously **saved repository choices only**, without repeating the
full curated application installation, use:

```bash
# Read-only preview and status
denia-cli repo-setup plan
denia-cli doctor

# After reviewing the plan, authorize system repository changes
# (may run a full system upgrade when new pacman repositories are enabled)
denia-cli repo-setup apply --apply --confirm APPLY
```

This action uses sudo interactively when needed. Run it from the local
terminal: the remote Desktop Commander connection prohibits privileged
operations. No root actions were run while developing this change.

## Per-user installation

The application source lives under `~/Projects/cmd-toolset/` for denia.
Textual 8.2.8 is in a private Python virtual environment at
`~/.local/share/cmd-toolset/venv`, requiring no sudo or system Python changes.
`~/.local/bin/cmd-toolset` and `cmd-toolset-cli` remain the only installed
commands. Another Linux user needs their own Mise/Python virtual environment
or a separately approved root-owned shared executable. `cmd`'s home was not
modified.

The user settings file is `~/.config/cmd-toolset/tui.json` (0600), while the
legacy theme/color picker continues to use its original per-user theme file.
Package installs are global pacman operations and require explicit
administrator authorization. No packages were installed during this UI repair.

**Limitations:** original non-package provisioning stages are read-only until
ported to the new backend; older TUI default selections are intentionally not
run automatically. On Athena, the existing Textual fallback remains available
until the original classic shell is fully generalized for that OS.

## Prefix and direct alias commands (restored 2026-11-21)

In the original Textual Settings page, **Command prefix** and **Direct
command alias** now create real user-owned links in ~/.local/bin on Save, as
the old CMD-Cachy tool did. Example saved settings on denia:

- Prefix `yaya` → `yaya-toolset` / `yaya-toolset-cli` (new names)
- Original legacy prefix → `yaya-cachy` / `yaya-cachy-cli`
- Historic alternative → `yaya-cmd` / `yaya-cmd-cli`
- Direct alias `denia` → `denia` (Textual TUI) / `denia-cli` (CLI)

The permanent `cmd-toolset` and `cmd-toolset-cli` commands never change.
Aliases are ordinary executable symlinks, visible to Fish/Bash/Zsh whenever
~/.local/bin is on PATH; do not use sudo to register them. The state record
is kept at ~/.config/cmd-toolset/command-aliases.json (private 0600).
Previously registered aliases are removed safely on rename, but unrelated
commands and the second Linux user's files are never touched. The TUI
refuses to overwrite an occupied name.

`cmd-toolset-cli aliases status` inspects saved names;
`cmd-toolset-cli aliases sync` re-registers shortcuts from TUI settings.

## v0.2.5 — Manager/Mise, Kiri and editable profiles

The original CMD-Cachy Textual UI is reused byte-for-byte, with an adapter
that keeps unsupported rice and provisioning **execution** disabled. The
following legitimate configuration controls are restored:

- `CLI / TUI` → `MANAGER`: Mise now appears alongside Pixi, Nix, paru and yay.
  Its real package name is `mise`; it is not a duplicate.
- `Containers / VMs`: all four Kiri+Docker+Podman engine modes, readiness
  for each selected engine, and a clear warning when Kiri is not installed.
  Ctrl+S stages the selected mode to the user's existing container-engines
  config. It does NOT install Kiri, replace Docker, migrate volumes or restart
  any daemon. Kiri's official Linux packages are beta .deb/.rpm builds;
  a vetted native CachyOS package has not been verified.
- `Profile`: Desktop/Server/Custom, server display mode, COSMIC/Hyprland,
  Sway/labwc/LXQt/i3 planning checkboxes can be edited and saved. They are
  persisted in the user's private `~/.config/cmd-toolset/tui.json` and do
  NOT execute the old stage/rice/greeter installer.

The TUI retains the original themes, color picker, command prompt, package
selection and aliases. `cmd-toolset-cli` remains the independent headless
command. No other Linux user is modified.

## v0.2.6 — reactive profiles, Summary, 14 themes, installed-aware packages

The original CMD-Cachy Textual TUI is retained. The Cachy extension adapter
adds reactive, per-user controls:

- Profile `Desktop`: COSMIC and Hyprland visible; server display selector
  hidden (not merely disabled).
- Profile `Server`: desktop group hidden; show Server Display Mode. `Headless`
  shows no graphical choices; `Wayland` shows Sway and labwc; `X11` shows
  LXQt and i3. These four available server sessions are dynamically filtered.
- Profile `Custom`: desktop group plus appropriate server options visible.
  Current session choices are saved in `~/.config/cmd-toolset/tui.json`.
- The original `all 24 stages` sidebar section is now `summary / stage plans`.
  The `stage-search` input filters the 24 staged options by name/category;
  checkboxes are editable and their 0600 per-user preferences persist. Stage
  choices are planning metadata ONLY; unsupported old installers and rice
  stages remain disconnected.
- 8 validated high-contrast dark palettes added to the original 6: Nord,
  Dracula, Catppuccin, Tokyo, Solarized, Ocean, Cyber and Rose. Total: 14.
  Original `app.py`, themes and color picker files are unchanged.
- Package catalog labels use local `pacman -Q` inventory: green
  `✓ INSTALLED <version>` or `○ MISSING`; no unverified online upgrade claims.
- F5 / `:install` prepares only selected missing packages and requires typed
  APPLY confirmation. `:plan` previews missing vs installed. `:upgrade-plan`
  previews `sudo pacman -Syu --needed ...`; `:upgrade` prompts separately for
  typed APPLY and explicitly upgrades **the entire Arch system**, not just
  the selected packages. Max 48 package names per transaction.

Headless CLI commands:

```bash
cmd-toolset-cli packages status git mise btop
cmd-toolset-cli install git mise                    # plan only
cmd-toolset-cli install git mise --upgrade-system   # full system upgrade plan
cmd-toolset-cli install git mise --upgrade-system --apply
```

**No pacman/AUR installs or system upgrades were performed during migration.**
The legacy OS installer, repo actions, greeter changes and rice provisioning
still do not execute. Kiri remains optional/uninstalled. Per-user alias
`denia`, prefix `yaya`, user package selections and the other user `cmd`
remain untouched.

## v0.2.7 — Apps and Tools, Security, independently installable container add-ons

The original Python Textual implementation remains source-identical to the
latest CMD-Cachy legacy archive. Its Cachy adapter now provides **one**
Apps and Tools sidebar category, with a dropdown for: CLI / TUI, Development,
System Tools, Desktop Apps, Media / Office, and Server Tools. Server Tools is
NOT a separate sidebar entry; it displays installable server packages such as
PostgreSQL, Nginx, Caddy, Traefik and OpenSSH and the historic developer tools.
The services sidebar entry remains distinct. The old `summary / stage plans`
label is now exactly `summary`. All existing program/package IDs are preserved.

Missing package badges are now shown as `○ NOT INSTALLED`; already-installed
packages still show a green check and their local pacman version.

Security has 11 new official-Cachy-repo choices (optional and unchecked):
Bandit (Python/Odoo static analysis), Gitleaks (secret detection), Trivy
(container/dependency/IaC scanning), Arch Audit, Lynis, ClamAV, Fail2ban,
OpenSCAP, auditd (`audit`), RKHunter, and Nmap. This is a practical stack
for Odoo-related development and operations, not a claim that Odoo runs every
listed tool. Semgrep and pip-audit are not falsely offered as native pacman
packages; separate Python environments would be required. No security daemon
is enabled simply by selecting a tool.

Incus, Distrobox, VMware Workstation and Dockhand are **independent checkboxes**
on the original Containers / VMs page, whether or not a Docker/Podman/Kiri
coexistence mode is selected. All default to unchecked for safety; selections
are written to this user's `~/.config/cmd-toolset/tui.json` and also reflected
in the editable Summary. The original package-install F5 action can install
these alongside selected regular packages after typing APPLY. Supported paths:

- Incus: official Arch/Cachy package `incus` via pacman. Does not initialize
  daemon or change groups/service start modes.
- Distrobox: official `distrobox` package via pacman. Does not choose/change
  a Docker/Podman runtime automatically.
- VMware: interactive AUR `vmware-workstation` via `paru`/`yay`, with PKGBUILD
  review. If no AUR helper is available the UI warns and blocks installation.
- Dockhand: self-hosted Docker Compose service, pinned image
  `fnsys/dockhand:v1.0.43`, with UI bound to `127.0.0.1:3000`. Docker API and
  Compose must actually run; F5 warns that exposing Docker's socket gives
  extensive host-level control. Existing user Compose file is never replaced
  if different. It will not silently install/replace Docker or other engines.

If any selected addon lacks prerequisites, F5 reports blockers before
performing anything; installable addons remain individually toggleable. A
confirmation dialog requires typing APPLY before any package manager or Docker
command runs. No installation or service is triggered by Ctrl+S (Save).

Read-only headless inspection:

```bash
cmd-toolset-cli addons status
cmd-toolset-cli addons plan --addon incus --addon distrobox
cmd-toolset-cli addons plan --addon vmware --addon dockhand
cmd-toolset-cli packages status bandit gitleaks trivy incus distrobox
```

Canonical commands remain `cmd-toolset` (original Textual TUI) and
`cmd-toolset-cli` (headless). Per-user `denia` and `yaya-*` aliases and the
other Linux user's configuration remain independent.

## v0.2.8 — Curated Apps and Athena Cyber Security Roles

The CachyOS classic Textual UI now displays **Curated Apps** as the single
sidebar category for CLI / TUI, Development, System Tools, Desktop Apps,
Media / Office and Server Tools. The original `:apps-tools` alias remains
available; `:curated-apps` is the preferred command. The original legacy
Textual source is not modified.

The Security page includes 12 official Athena OS cybersecurity **tool profiles**
(not Linux login/group roles), with independent per-user checkboxes. Ctrl+S
writes `athena_roles` to the private `~/.config/cmd-toolset/tui.json`
preferences file (mode 0600). Upstream editable role definitions remain owned
by `cyber-toolkit` in `~/.config/cyber-toolkit/roles`; CMD Toolset does not
change them. Multiple selected roles are supported.

The repository policy remains strictly opt-in: CMD Toolset never imports Athena
signing keys, enables Athena or BlackArch repositories, or modifies
`pacman.conf` automatically. If `cyber-toolkit`, sudo, pacman or required
repository sections are absent, installing roles is blocked with an actionable
diagnostic. Saving role preferences and previewing a plan never changes packages.

Read-only inspection:

```bash
cmd-toolset-cli roles list
cmd-toolset-cli roles status
cmd-toolset-cli roles plan blue web
```

Explicit install, **only after reviewing Athena/BlackArch trust and upstream
roles**, with the upstream CLI already installed:

```bash
cmd-toolset-cli roles install blue web        # preview; no install
cmd-toolset-cli roles install blue web --apply # invoke sudo cyber-toolkit blue, web
```

The TUI provides an **Install selected Athena roles** button with a separate
typed APPLY confirmation and the same prerequisites check. Role installation
can bring in large groups of security tools; it is never part of the ordinary
Curated Apps F5 package selection. No automatic role removal or unsafe
shared-package uninstallation is provided. This version does not install
Athena, cyber-toolkit or BlackArch on behalf of the user.

Official reference: https://athenaos.org/en/resources/pentesting-tools/

## v0.2.9 — lowercase curated apps, complete summary, CLI-style Athena roles, repository setup

The sidebar label is exactly **`curated apps`** (lowercase), with six
selectable subcategories: CLI / TUI, development, system tools, desktop apps,
media / office, Server tools. Their grouped package counts and the active
category are displayed at the top of the console. All canonical catalog
packages are discoverable through `cmd-toolset-cli catalog list`.

The **summary** now shows the original 24 editable stage plans **plus every
curated package/tool/app** grouped by stable stage number and categorized by
command group and subgroup. Canonical and summary checkbox values are synced
both ways. Original virtualization packages, special stage components and
non-pacman images appear as marked stage-specific descriptions instead of
unsafe standalone installer checkboxes. Summary is mounted on demand to avoid
slowing the normal Textual startup. Search filters both stages and packages.

All builtin and future curated apps, server applications and security tools
are registered through one `catalog_registry.py` module. Extension data lives
in `cmd-toolchain-cachy/config/catalog_extensions/*.json` (schema documented
in its README). All future package entries must declare command group,
subcategory and stage ID. New stage IDs require an explicit, unique `stage_number` >=25,
so existing stages remain numbered consistently; they do not activate
unsupported installer code. Security
and server additions are declarative, not hardcoded into the UI.

In **repositories**, `Enable repository setup` gates seven optional toggles:
Chaotic AUR, Athena + BlackArch, Garuda, Paru, Yay, Flatpak and Nix.
`Configure Flatpak` becomes visible only when Flatpak is selected.
Selecting Nix exposes a single-user/multi-user install scope selector.
All choices persist privately in `~/.config/cmd-toolset/tui.json`.
Repository setup and Nix installation remain **PLAN ONLY**: no repository
keys, pacman.conf, Flathub remote, Nix daemon or system packages change
from a checkbox or Save. CLI plans:

```bash
cmd-toolset-cli repo-setup status
cmd-toolset-cli repo-setup plan
cmd-toolset-cli catalog list --group cli
cmd-toolset-cli catalog list --group server
cmd-toolset-cli catalog list --stage 22
```

On Security, the old GUI Athena role installer button is **removed**.
Use the original bottom colon-command prompt instead:
`:roles`, `:roles plan`, `:roles install`, and exactly
`:roles install APPLY` for a guarded install when upstream prerequisites
are satisfied. The CLI remains `cmd-toolset-cli roles plan` and
`cmd-toolset-cli roles install ... --apply`.
No Athena/BlackArch repositories are automatically enabled.

The original archived legacy CMD-Cachy TUI, aliases, themes, color picker,
Kiri/Docker/Podman modes and independently selectable Incus/VMware/Distrobox/
Dockhand remain available; the old rice executor is still isolated.

## v0.2.10 — full curated apps navigation, editable services, unified summary

This release fixes issues identified after visually inspecting the v0.2.9
repository page and live TUI on the `denia` CachyOS device.

**curated apps** (lowercase sidebar label) now has a persistent six-row
keyboard/mouse navigation list, with live counts for all six groups. The
existing dropdown remains available. The six views contain the original
package catalog and declarative extensions, including **CLI / TUI**,
**development**, **system tools**, **desktop apps**, **media / office**,
and **Server tools**. Server tools now also mirrors server-capable entries
from Security; those selections synchronize with canonical package controls.
Non-native external images are distinguished from pacman packages and are
saved as **plan only**, never included in the native F5 install transaction.

**repositories** are now a single-column CLI-style sequence: the editable
**Enable repository setup** gate, Chaotic AUR, Athena + BlackArch, Garuda,
Paru, Yay, Flatpak, conditional Configure Flatpak, and Nix. Nix sits in a
separate vertically aligned configuration block immediately followed by its
single-user/multi-user selector when selected. Nix no longer appears in the
Services page or native curated catalog. Repository selection changes only
the private saved plan; no keyring, remote, daemon, or pacman.conf changes.

**services** includes independent editable saved-plan switches for
SurrealDB, Herdr, OmniGet, shell integrations, services/cache refresh,
post-install validate and verify. Pixi and mise environment switches are
also editable and saved. The old Nix checkbox is hidden. These plan switches
never execute the old service provisioning pipeline.

**summary** mirrors existing configuration controls in a single page. A
**Stage filter** and a **Group filter** work independently alongside the
search bar. The view shows all 24 legacy stages, the curated package catalog,
Athena roles, seven repository toggles/Flatpak configuration/Nix scope,
Services selections, profile/desktop/server session selectors, container
engine mode, themes and their hex fields, command prefix/alias, and optional
non-pacman images and stage tools. Editable checkboxes use the original
CLI-like `[X]` Textual style. Changes synchronize in both directions with
their original controls. Advanced stage tools with no supported installer are
clearly labeled **plan only** and saved under stable ID values. All changes
are per-user; Ctrl+S only saves settings and user aliases.

Future packages live in
`cmd-toolchain-cachy/config/catalog_extensions/*.json`: declare their
command group, category, existing stage ID, or a permanent, unique new
stage_number >=25. The shared registry produces canonical package checkboxes,
server mirrors, CLI inventory, and summary by stage, avoiding multiple
unrelated manually maintained catalogs. Changes are validated before loading.

TUI commands: `denia`, `:curated-apps`, `:server`, `:summary`,
`:roles plan`, `:repo-setup`. CLI inspection:
`cmd-toolset-cli catalog list --group server`,
`cmd-toolset-cli repo-setup plan`.

**System-impact boundaries:** no installs, Nix daemon configuration,
repository activation, greeter modifications or legacy stage execution occur
by merely opening, toggling, filtering or saving these controls. Native
package installs and independently selected Incus/VMware/Distrobox/Dockhand
use existing separate confirmation workflows, with prerequisite checks.

## v0.2.11 — Nix alignment, single curated apps filter, unified Athena installation

The `repositories` Textual page now places Nix in the **same single-column
Grid** as the other seven options; the Nix single/multi-user selector appears
directly below that Grid when selected. There is no separate indented Nix
container. The `curated apps` page now uses only its existing six-option
Select dropdown; the duplicate six-row OptionList and redundant category
heading were removed. The six existing groups and all package catalogs remain.

### Athena roles are installable end to end after authorization

A selected Athena role participates in **F5** alongside native packages and
independent container add-ons. Unlike v0.2.10, missing cyber-toolkit and
missing Athena/BlackArch repositories are **installation prerequisites**, not
hard blockers. The TUI summarizes the exact steps in a typed-`APPLY`
confirmation modal. On approval, the same `installation_pipeline.py`
backend used by the headless CLI runs the following sequence:

1. Validate requested role IDs and host prerequisites.
2. Download Athena's official mirrorlist via HTTPS, validate HTTPS servers,
   download the official BlackArch bootstrap over HTTPS, verify a **pinned**
   published SHA-1 checksum (and compute SHA-256 for diagnostics); stop
   before any sudo action if a download or checksum fails.
3. Back up `/etc/pacman.conf`. Import the Athena signing key and **verify its
   complete 40-hex fingerprint**, locally sign only the verified key, install
   Athena's validated mirrorlist, and add a signature-required pacman
   repository section. Execute the checksum-pinned BlackArch bootstrap in a
   private temporary directory. Do not re-add either repository if already
   configured.
4. If repositories were newly added or cyber-toolkit is missing, run
   `sudo pacman -Syu --needed cyber-toolkit`. **This is a full Arch host
   upgrade**, not just a toolkit package installation. It is prominently
   disclosed before confirmation; on an already-provisioned host, it is
   skipped for subsequent role assignments.
5. Run `sudo cyber-toolkit ROLE` for each selected Athena role, then the
   remaining selected native packages and supported container add-ons.

Upstream official references:
https://athenaos.org/en/configuration/repositories/
https://athenaos.org/en/resources/pentesting-tools/
https://athenaos.org/en/getting-started/download/
https://blackarch.org/downloads.html

BlackArch currently publishes a SHA-1 checksum for its bootstrap script.
CMD Toolset pins the reviewed script checksum and **fails closed** if upstream
changes; the pin must be reviewed/updated in a later release. This is less
strong than a signed artifact and should not be presented as equivalent to
a modern authenticated signature. No downloaded scripts are piped directly
into root shells.

### Consistent headless and interactive installation

```bash
# Inspect, never install:
cmd-toolset-cli roles plan blue web
cmd-toolset-cli roles install blue web
cmd-toolset-cli install-selected

# Apply ONLY with explicit authorization:
cmd-toolset-cli roles install blue web --apply --confirm APPLY
cmd-toolset-cli install-selected --apply --confirm APPLY
```

`install-selected` reads the saved per-user TUI package, container-addon and
Athena role selections. Its default mode is a **read-only plan**; the
`--apply --confirm APPLY` combination is mandatory for execution. The
Textual TUI's **F5** collects the current unsaved selections and uses the same
backend only after the typed `APPLY` modal. Its `:roles install APPLY`
console command also invokes the same Athena bootstrap routine.

Checkbox toggles, Ctrl+S saves, repository setup previews, and normal program
startup do **not** enable repositories or install any packages. No host package
operations were run while creating/testing the release. The existing system
backup/rollback safeguards apply to local project files; third-party
bootstrap/pacman operations are not guaranteed to be automatically reversible.

## v0.2.12 — lazy Summary and faster theme switching

The first visit to **summary** no longer mounts over one hundred package
checkboxes and every stage panel. It immediately presents the 24 original
editable stage switches, general configuration, Stage filter, Group filter,
and search. Select a particular stage, group, or search text to load the
matching detailed checkboxes on demand. At most four detailed stage panels
remain mounted simultaneously; older ones are removed from the widget tree
while preserving changes in the canonical package selections and saved
plan-only settings. Use \`:summary load-all\` only when the full expanded
list is truly required (slower and more resource intensive).

Textual performance fixes: theme changes no longer register the custom
theme for ordinary preset switches, do not refresh all CSS when selecting
an already-applied preset, skip unchanged color Input assignments, and
suppress redundant Input.Changed synchronization during programmatic
palette updates. Summary controls are exempt from the original Profile
control disabling loop and must remain editable after profile changes.
Stage filtering skips display writes when visibility is unchanged.

These UI optimizations do not modify installation backend behavior and
do not run installers, repositories, daemon changes or rice scripts.

## v0.2.13 — separate container engines and deferred add-ons

The old combined **Docker / Podman** check is replaced in the original
Textual **containers / VMs** screen by **Docker Engine**, **Podman Engine**,
and **Kiri Engine (Arch source build; deferred)**, each with an independent
checkbox. The four existing container API routing modes remain in the dropdown
and do **not** automatically install engines. Existing v0.2.12 configurations
load with no implicit engine selections; checking or changing an engine never
modifies containers, docker contexts, sockets, or system services.

Selections are saved per-user as `container_engines` in
`~/.config/cmd-toolset/tui.json`. CLI `install-selected` and TUI F5 use
the same implementation and include the native packages for the selected
engines, in addition to the native curated apps, Athena roles, and independent
Incus / VMware / Distrobox / Dockhand options:

- Docker: `docker`, `docker-compose`, `docker-buildx`
- Podman: `podman`, `podman-compose`, `slirp4netns`, `fuse-overlayfs`
- Kiri: saved separately, **deferred on Arch/CachyOS**. As of 2026-11-22
  upstream supplies .deb/.rpm and Rust source builds, but not an official Arch
  pacman package. See https://docs.runkiri.com/linux/. Never automatically
  install an unverified package, convert RPM/DEB, or start its systemd service.

The installation planner now reports unavailable *optional* add-ons under
`deferred` instead of putting them in global `blockers`. For example, if
Dockhand is selected and Docker Compose or its API is unavailable, Dockhand is
**DEFERRED**; independently runnable packages and add-ons still proceed after
explicit APPLY confirmation. Deferred components never reach the executor.
Installing Docker packages does not automatically start Docker, grant socket
access or deploy Dockhand; rerun installation later once Docker Compose and
the intended Docker service are ready. A plan with **only** deferred or already
installed choices performs no system action and states that nothing is runnable.

Select a stage in Summary to lazily load the **Docker**, **Podman**, and
**Kiri** mirrors, and edit those from the same underlying selections. Summary's
24 stage switches remain independent from engine package selections, so
selecting the Containers stage never silently installs Docker.

CLI usage:

```bash
cmd-toolset-cli install-selected                     # preview, no side effects
cmd-toolset-cli install-selected --apply --confirm APPLY
```

The installer did not run on denia while this release was developed.

## v0.2.14 — generic security catalog category names

Security catalog extensions now use `code_review` (Bandit, Gitleaks) and `supply_chain` (Trivy) rather than `odoo_code_review` and `odoo_supply_chain`. These are general-purpose security tools, not Odoo-only utilities. The registry, CLI inventory, Security TUI subgroup labels, and lazy Summary retain the same package IDs and stage numbers. Kali Purple tool inventory was researched separately; it has **not** been automatically added to the CachyOS catalog or installed. Package availability and approved installation methods require separate Arch/AUR verification before future integration.

## v0.2.15 — Kali Purple 141-tool catalog + guarded source build fallback

CMD Toolset now includes a validated `kali_purple_tools.json` manifest containing
**141 distinct Kali Purple tool targets** from the 2026-11-22 published-index
audit (direct Identify/Protect/Detect/Respond/Recover, expanded Forensics and
featured services). The six source-audit research files are also included in
the source release for independent review. Each manifest item stores its
Kali Purple group(s), audited provider match, upstream URL where applicable,
and a safe-installation strategy.

### Source resolution and extension

When a Kali Purple tool is selected, the shared resolver chooses:
**reviewed official Arch mapping** → **BlackArch** → **Chaotic-AUR** →
**Nixpkgs** → **approved immutable source-build recipe**. A source that is
merely listed in GitHub does **not** automatically get a build recipe.
Missing repository setup or missing Nix are reported as *DEFERRED*, not
silently enabled or replaced. An unreviewed application, source alias,
Kali-specific cryptsetup hook or multi-service product is likewise deferred.
The existing system package selections, engine choices, Athena cyber roles
and independent Incus/VMware/Distrobox/Dockhand execution remain separate.

The packaged manifest is extensible (schema 1, at least 141 checked entries).
Add future tools with a unique lowercase canonical ID and valid Purple
group; CLI and Security TUI selectors enumerate the manifest rather than
needing manually maintained lists. New source recipes require an explicit
verified allowlist entry in `kali_purple.py`; never use arbitrary JSON
shell strings as installers.

### Source builds currently executable

Three **pinned GitHub Python source recipes** are executable after explicit
review confirmation: `python3-dfdatetime`,
`python3-dfvfs`, and `python3-dfwinreg`.
Each is fetched from an immutable Git commit, checked against the selected
commit, installed inside an independent Python virtual environment under
`~/.local/share/cmd-toolset/kali-purple/<tool>/`, import-tested, then
published with a managed receipt. The private source folder can be removed
by the new managed uninstall command. No root privileges are used for
these recipes. They were **not built on denia during development**; upstream
Python build code and its dependencies still execute as the current user
if the user explicitly applies them. For stronger security, run these
recipes using a disposable unprivileged VM/container.

Native Arch mappings for `7zip`, `pst-utils` (the `libpst`
package), `rkhunter` and `upx-ucl` (the `upx` package) are
available. The `unrar | unar` alternative requires an explicit choice,
not a blind automatic install. Other aliases and native source builds remain
review-required until equivalence, dependency and build instructions can
be verified. Large stacks (Malcolm, DefectDojo, Arkime, Wazuh, GVM,
TheHive/Elastic) are listed as **service deployment candidates**, not
single pacman or makepkg transactions. TheHive's old GitHub source is archived.

### CLI workflows (read-only by default)

```bash
cmd-toolset-cli kali list --group detect
cmd-toolset-cli kali list --source unverified
cmd-toolset-cli kali plan 7zip amass python3-dfdatetime arkime
cmd-toolset-cli kali select python3-dfdatetime arkime
cmd-toolset-cli kali status
cmd-toolset-cli kali select arkime --remove
cmd-toolset-cli kali install python3-dfdatetime
# Execute ONLY when source and dependencies are reviewed:
cmd-toolset-cli kali install python3-dfdatetime --apply --confirm APPLY --review-sources
# Preview saved package + Kali + Athena + engine/addon selections:
cmd-toolset-cli install-selected
# Execute saved choices, including source build when explicitly reviewed:
cmd-toolset-cli install-selected --apply --confirm APPLY --review-sources
# Source build uninstall only (never deletes unrecognized directories):
cmd-toolset-cli kali uninstall python3-dfdatetime
cmd-toolset-cli kali uninstall python3-dfdatetime --apply --confirm APPLY
```

### TUI workflows

Open **Security → Kali Purple** or enter `:kali`. The NIST category
selector and tool dropdown dynamically filter all manifest records while
rendering only one live checkbox. Changing a checkbox updates the user's
pending selection; **Ctrl+S** saves it. The **Summary** Security stage lazily
provides a separate full-catalog dropdown and toggle for all 141 tools. **F5** includes runnable Kali provider/source
actions in its typed-APPLY confirmation, listing full Git commit pins for
source builds and reasons for all deferred tools. Confirmation then hands
off to the **same** CLI installer after Textual exits, so sudo interaction
and diagnostics run in the terminal.

The installer never clones/builds a source, updates a Nix profile, changes
pacman repositories, installs packages, or deletes managed sources during
preview, selection, or saving. Not all 43 unmatched tools are automatically
buildable: three have implemented pinned Python recipes, 11 native sources
have research notes for later reviewed build adapters, and larger services
require independent container deployment recipes.

## v0.2.16 — Kali Purple TUI stability and bounded selectors

Fixed the v0.2.15 UI issue where both Security > Kali Purple and
Summary > Security packages mounted dropdowns with all 141 packages,
triggering expensive Textual redraws and delayed/stale selection events.
Both screens now use the same pure kali_picker.py data model:

- 14 visible tool choices per page, never an all-at-once 141-item option list.
- Category filter: All, Identify, Protect, Detect, Respond, Recover,
  Forensics, Featured and Selected tools.
- Independent search (name, canonical ID, repository, category).
- Page dropdown and Page N / total / matching / selected display.
- Initial focus on an already-selected tool, including later pages.
- Empty search unchecks and disables the tool checkbox without clearing
  previously saved selections.
- Stale asynchronous selection events ignored when choices change.
- Security and Summary share one canonical selection set; Ctrl+S saves.
- Summary security filter includes the Kali Purple picker.
- Status and help show Kali Purple selection count and :kali command.

These are interface and performance fixes, not an installation migration.
Source build allowlist, confirmation requirements, saved configuration
schema, installed package lists and repo settings remain unchanged.
The v0.2.15 archive is retained for rollback. The original legacy Textual
UI source is not modified.

Usage: run denia, open Security > Kali Purple (top), search/filter,
select a page and a tool, check Include, and press Ctrl+S. Summary > Security
packages exposes the same editor. F5 only previews until confirmation.

## v0.2.17 — one native on/off switch per Kali Purple tool

The old Kali Purple tool dropdown plus a single "Include selected tool"
checkbox has been replaced with visible, independent Textual Switch controls.
The switch list covers all 141 audited tools using **14 rows per page** so
the TUI does not mount 141 controls on startup.

- Security > Kali Purple: choose group, search, or page; switch each tool
  ON or OFF directly, without first selecting it in a dropdown.
- Summary > Security packages: same individual switch list, lazily loaded.
- Both views share the same per-user selection set. Ctrl+S persists it.
- "Selected tools" category shows selected applications only.
- No-results page hides all 14 switch rows; searching or paging does not
  mutate saved selections.
- Programmatic redraws set reactive switch state without generating user
  change events and only modify a value if its assigned tool or canonical
  selection changed. This prevents queued user clicks from being overwritten.
- All package installation/source-build confirmation and safety rules are
  unchanged. No repositories, services, or packages are modified by editing
  the switches.

A regression test covers all 141 IDs through 11 paged views, initial
selected tool, persisted settings, Security and Summary switch synchronization,
and toggling after searching. The original CMD-CachyOS Textual source and
v0.2.16 release are retained as rollback.

## v0.2.18 — Kali Purple uses the original app checkbox controls

Kali Purple Security and Summary now use the SAME NavigationCheckbox
component and checkmark styling as all other app, engine and installation
selections. The sliding Textual Switches from v0.2.17 have been removed.
There is one checkable row per visible tool, not one checkbox for a selected
dropdown option. All 141 audited tools remain accessible with category
filter, tool-name search and 14 rows/page.

Checked states are saved per user (Ctrl+S) in the same selection model used
by CLI and F5. A direct toggle updates the shared live selection in Security
and Summary. Changed messages from Textual are ignored if stale, while
programmatic updates synchronize the correct checked CSS state without
emitting another change. Empty pages hide unneeded checkbox rows.

No new package installations, repository changes or services are authorized
by using the checkboxes. v0.2.17 remains in Releases for rollback.

## v0.2.19 — Kali Purple category/page labels, descriptions and install details

Fixes the Security screenshot where the category dropdown showed Respond
but the page selector still said "Page 1 / 11" (the filtered list had
only six entries and should display "Page 1 / 1"). The problem was
Textual's Select keeping an old visual label when an option's **text**
changed but its selected numeric value stayed 0. The renderer now updates
the active SelectCurrent prompt as well as the underlying options, and
keeps the Security and lazy Summary category headings in sync:
"Kali Purple / Respond — Incident response and investigation · 6 matching".

All 141 audited tools have short reviewed purpose descriptions stored in
kali_purple_tools.json, and the checkbox labels now mirror normal curated
apps: TOOL — SHORT DESCRIPTION (INSTALL SOURCE/PACKAGE) STATUS.
Rows display a confirmed pacman installed version, missing package,
provider (Arch, BlackArch, Chaotic-AUR, Nix), source-build method or
unreviewed/deferred source/alias/service status. A tooltip offers the
full purpose, available provider mappings, upstream URL and review note.
The Nix profile is not scanned at TUI startup; when Nix exists and a
tool isn't found in pacman, its Nix installation state is explicitly
**UNKNOWN**, not misleadingly "NOT INSTALLED".

The full tool source and package mappings are unchanged from the previous
audited manifest. Tools with unreviewed aliases, missing package repositories
or unsupported standalone builds remain deferred by the installer.
F5 uses the existing reviewed installation plan/typed APPLY confirmation.
Ctrl+S saves checkboxes but does not install software. No catalog-UI
interaction changes system package repositories or services.

The snapshot scripts in cmd-toolchain/scripts/update_kali_purple_descriptions.py and
cmd-toolchain/scripts/refine_kali_purple_descriptions.py generate the descriptive metadata
offline from official Kali tool pages and 141 curated concise labels. Run
the refinement script after source refresh. The manifest generation script
preserves existing descriptions and no longer hardcodes denia's path.

## v0.2.20 — theme-aware CLI-style install/upgrade confirmations

The F5 installer review no longer uses a hard-coded #72c5ff border or
#151c25 background. It inherits the live Textual theme primary, surface,
background and foreground colors for every dark preset (including Cyber Lime,
Amber, Forest and custom palette choices). The new modal uses an ASCII
terminal border, a compact header, a command-like review line, a vertically
scrollable action list, a prompt for uppercase APPLY, and one-line EXECUTE
and CANCEL actions rather than large default three-row GUI buttons.

- The preview contains one numbered line per selected action, marking
  deferred items with ! and sensitive upgrades/source builds with *.
- F5 lists ALL native packages rather than hiding all but the first eight
  behind "... plus N", so the scrollable preview can be reviewed completely.
- Press Esc or CANCEL to close without installing anything. EXECUTE only
  succeeds when the input equals the exact uppercase text APPLY.
  Pressing Enter with APPLY entered is supported; other input is rejected.
- The original user setting and current in-memory selections are unchanged
  until the user confirms. The existing CLI installer, safeguard and
  package-provider logic are untouched.
- Full system upgrades and optional container addons share the same
  theme-aware terminal look. The Arch-wide -Syu upgrade warning and Docker
  socket/localhost Dockhand warning are preserved.

The base modal CSS uses Textual's runtime $primary, $background, $surface
and $foreground theme roles instead of hard-coded colors; each concrete
subclass reuses that same stylesheet with its own Textual type selector.
The button labels intentionally avoid square-bracket Rich markup, and a
zero row-padding override makes actions readable within one terminal row.

Run 'denia', choose a theme, press F5 and inspect the terminal-style review.
Nothing installs unless the explicit APPLY confirmation is submitted.

## v0.2.21 — Games under Apps and Tools, cleaner footer

Adds Games as the seventh subcategory in the existing single Apps and Tools
sidebar section (CLI/TUI, Development, System tools, Desktop apps,
Media/Office, Games, Server tools). This is NOT a new top-level command or
a numbered installation stage, so the original 24 stages stay stable.
The new Games page reuses NavigationCheckbox and the existing grouped
package catalog, search, installed/not-installed labels, Ctrl+S saves,
searchable lazy Summary mirrors and F5 typed-APPLY installation preview.

The 24 optional native CachyOS/Arch packages are checked against denia's
enabled pacman repository sync DBs:

* Launchers: Steam, Lutris, Heroic Games Launcher, Prism Launcher.
* Proton/Wine: Proton-CachyOS SLR, Proton-CachyOS Native (experimental),
  ProtonUp-Qt, ProtonPlus, Protontricks, umu-launcher, Wine, Winetricks.
* Performance: Gamescope, GameMode, lib32-GameMode, MangoHud,
  lib32-MangoHud, GOverlay.
* Emulation: RetroArch, Libretro Core Info, Dolphin, ScummVM.
* Controllers: steam-devices (Steam Input udev rules).
* Bundles: cachyos-gaming-meta (broad dependency bundle, explicit opt-in).

Valve Proton and official Steam Play compatibility versions are handled by
Steam itself, not installed as a pacman package called proton. GE-Proton
is installed per user using ProtonUp-Qt or ProtonPlus after installing the
manager. Proton-CachyOS SLR is the recommended Steam Linux Runtime build;
the native variant is experimental and not an interchangeable replacement.
Steam requires multilib with matching 32-bit GPU drivers.
Bottles/AUR-only entries are not falsely presented as native pacman installs.
All selections are OFF by default unless already explicitly saved.

The bottom hotkey line no longer says Rice excluded; the underlying
restriction against executing legacy rice stages is unchanged.

CLI (read-only): cmd-toolset-cli catalog list --group games
TUI: denia > Apps and Tools > Games or type :games / :gaming.
The game catalog is declarative in
cmd-toolchain-cachy/config/catalog_extensions/games.json.
No system packages, services, repositories or keys were modified in
implementing the UI.

## v0.2.22 — Games page reliability, search counts and readable guidance

Corrects defects reproduced visually in the v0.2.21 Games UI:
- The displayed Games help text swallowed the literal [multilib] token
  because Rich markup parsing was enabled. Games help Static widgets now
  use markup=False so required Arch repository names stay readable.
- Searching "proton" displayed six checkboxes but still showed
  "COMPATIBILITY / 8 gaming tools". Games now updates each group's visible
  matching count, its visibility and the "Showing N of 24" status
  consistently; an empty search shows a clear "No matches" message.
- Games was inserted asynchronously into Textual's ContentSwitcher just
  before original on_mount accessed package controls. Its mount is now
  awaited before calling the legacy on_mount, avoiding startup races where
  Games widgets were missing from the initial selection/summaries.
- Groups are ordered for browsing: Launchers (Steam), Compatibility
  (Proton/Wine), Performance, Emulation, Controllers, optional Bundles.
- Search only changes visibility, never checkbox values. Games selections
  survive category filtering and Summary navigation; F5 uses the same
  explicit selections and typed-APPLY confirmation as other apps.

The same package IDs and 24-manifest Games list from v0.2.21 are retained.
No apps, repo keys, drivers, services or packages are installed by this
source change. Ctrl+S continues to write only the current user's settings.
Regression coverage: cmd-toolchain/tests/test_games_ui_v0222.py
