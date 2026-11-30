# Agent skills

The core catalog pins 14 upstream GitHub repositories to verified commit IDs.
Source verification is not a security or license audit. Skill bundles are
not automatically installed by install.sh, nor are their scripts executed.

```bash
cmd-toolset-cli skills list
cmd-toolset-cli skills discover humanizer
cmd-toolset-cli skills stage humanizer --path .
cmd-toolset-cli skills install STAGE_ID --agent agents --name humanizer --reviewed
```

Choose the exact path returned by discover. Before install, review the
staged SKILL.md, references, scripts, upstream license and prerequisites.
Staging and activation are per-user, under ~/.local/share/cmd-toolset/skills
and the selected agent directory. Existing skills are never overwritten.
No third-party scripts are executed or marked executable. Hidden plugin
configuration is omitted; this is not a plugin/runtime dependency installer.
Large skill bundles may need narrower selection. Agent choices: agents,
claude, codex. Handoff tracking uses the divijshrivastava/handoff-skill
candidate; this was chosen for its documented session tracking workflow.


## Default bundle (40 skills)

```bash
cmd-toolset-cli skills bundle prepare
cmd-toolset-cli skills bundle status --agent agents
cmd-toolset-cli skills bundle activate --agent agents --documentation-only --reviewed
```

Preparation fetches pinned sources once per collection, verifies existing stage
checksums, and preserves applicable upstream license/notice evidence.
The bundle contains explicit source paths so the same selection can be
reproduced under other Linux accounts without installing private toolchain copies.
Activation does not execute third-party code, install dependencies or replace
existing skills. The documentation-only mode defers script-bearing skills and
skills with known external tool prerequisites. The declared skill name must
match its selected name: Matt Pocock's handoff and the separate handoff tracking
project currently declare the same name, so the latter is deferred rather than
silently shadowing the former. License evidence is not a legal or security audit.
Each managed activation has a provenance manifest; status verifies the installed
files against the original staged content and license evidence.
