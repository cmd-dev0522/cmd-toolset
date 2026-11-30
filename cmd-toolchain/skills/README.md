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
