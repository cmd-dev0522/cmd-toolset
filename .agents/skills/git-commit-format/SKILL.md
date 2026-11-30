---
name: git-commit-format
description: Write, review, and normalize Git commit messages using the project owner's bracketed change-type convention. Use whenever preparing a commit, drafting a commit message, reviewing commit messages, or explicitly reformatting Git history.
---

# Git Commit Format

Use this exact subject structure:

```text
[TYPE] SHORT_DESC: SHORT DETAILED DESC
```

TYPE must be one of the following uppercase three- or four-character codes.

| Code | Purpose |
| --- | --- |
| ADD | Add a new feature or functional capability. |
| UPD | Update an existing feature or its stack. |
| IMP | Improve existing functionality, usability, performance, or reliability. |
| UPG | Upgrade repository requirements, dependencies, or runtime stack versions. |
| MIG | Migrate features to a new or upgraded stack or architecture. |
| REM | Remove an existing feature. |
| DEL | Delete obsolete requirements or dependencies. |
| INIT | Add non-feature files, folders, manifests, scaffolding, or preparation for future work. |
| FIX | Correct a defect in existing functionality. |
| REV | Revise or refactor existing functionality without introducing a new feature. |
| LINT | Correct formatting or lint/style issues without functional changes. |

## Writing rules

- Inspect staged changes with `git diff --cached --stat` and the relevant staged diff. Base the message on actual changes, not intended work.
- Choose one primary type. Split independent changes into separate commits when appropriate; never stage or commit unrelated user changes merely to enforce this convention.
- Use a brief, meaningful Title Case scope or short description before the colon, such as Shared Runtime or Stock Validation.
- After the colon, use a concise imperative description of what changed and, when useful, why. Do not repeat the short description verbatim.
- Put exactly one space after the closing bracket and after the first colon. Prefer a subject under 100 characters where practical; do not sacrifice clarity or invent details to meet a length limit.
- Use a single-line subject; keep optional technical explanation and existing attribution/trailer lines in the body, separated by a blank line.
- Use UPD for integration-only merges and identify the source and target branches. Use the actual dominant change type for a merge that introduces substantial new functionality.
- Use INIT for documentation-only additions, initial scaffolding, and initial repository manifests that do not add functional behavior. Use ADD for a new functional module or usable capability.
- Distinguish FIX (correct a defect), REV (revise/refactor), and IMP (improve behavior). Distinguish UPD (feature update), UPG (dependency/runtime version upgrade), and MIG (move functionality between stacks). Distinguish REM (feature removal) and DEL (requirements deletion).
- Never claim tests passed unless verified. Do not include secrets, access tokens, or unrelated private information.

## Examples

```text
[ADD] Skill Manager: Add pinned skill discovery and activation
[UPD] Skill Stack: Refresh existing runtime integration
[IMP] TUI Startup: Reduce initial screen rendering overhead
[UPG] Python Requirements: Upgrade the locked Python runtime
[MIG] Athena Runtime: Move container builds to the shared release layout
[REM] Rice Installer: Remove the obsolete desktop customization feature
[DEL] Legacy Dependencies: Drop unused Python requirements
[INIT] Repository Structure: Add manifests for future extensions
[FIX] Docker Diagnostics: Handle numeric users without passwd entries
[REV] Installation Pipeline: Separate planning from execution
[LINT] Python Formatting: Normalize imports and whitespace
[UPD] Branch Integration: Merge main into cachy
```

## History and publication

Draft or validate messages without changing history unless the user explicitly requests a rewrite. Before reformatting history, inspect all affected refs, check worktrees are clean, check published remote heads, and create a recoverable backup. Preserve file trees, authors, timestamps, commit bodies/trailers, and parent/merge topology. Rewriting changes commit IDs; signed commits need separate handling. Do not rewrite published commits or force-push without explicit authorization. Verify rewritten subjects and unchanged tree hashes before reporting success. Report any deliberately preserved published commits.

Validate the subject with this pattern:

```regex
^\[(ADD|UPD|IMP|UPG|MIG|REM|DEL|INIT|FIX|REV|LINT)\] [^:\r\n]+: [^\r\n]+$
```
