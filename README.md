# Project Insight

Project Insight helps you understand an existing software project from its source and configuration. Use it in Codex, Claude Code, or Gemini CLI to learn what the system does, follow its data, and find the code behind a feature.

## Quick start

Open the project you want to understand and try a command. These examples return results in chat.

| What you want to understand | Codex prompt |
| --- | --- |
| What the project does and who uses it | `$project-insight --overview --text --no-save` |
| Which components do the work | `$project-insight --architecture --text --no-save` |
| Where information enters, changes, and is stored | `$project-insight --data --text --no-save` |
| What happens when someone uploads a file | `$project-insight --trace="File upload" --text --no-save` |
| Which technologies are used and where | `$project-insight --tools --table --no-save` |

`--data` maps inputs, transformations, stores, and outputs. `--workflow` explains the actors, decisions, and states in a business process. `--trace` follows one named feature, process, or function through the source. Without `--scope`, it looks for that target across the resolved workspace. To choose a particular definition, pass its workspace-relative file as `--scope`, for example `$project-insight --trace="upload_file" --scope="apps/api/uploads.py" --depth=deep --no-save`.

Run `$project-insight` for the standard saved bundle of overview, architecture, stack, data flow, features, and project structure. Use `--all` for the full documentation catalog. [Command reference](references/command-reference.md)

## Install and run

Clone the complete skill folder into your agent's user-level skills directory. Codex and Gemini CLI can share one copy in `~/.agents/skills`. Managed saves use Python 3.10+ and workspace write access. Git supports workspace detection, freshness checks, and ignore-rule verification.

```sh
git clone https://github.com/drennndrenn/project-insight.git "$HOME/.agents/skills/project-insight"
# Claude Code uses its own discovery directory.
git clone https://github.com/drennndrenn/project-insight.git "$HOME/.claude/skills/project-insight"
```

Open the project you want to document and invoke the skill in your agent.

| Agent | Example prompt |
| --- | --- |
| Codex | `$project-insight --architecture --data` |
| Claude Code | `/project-insight --architecture --data` |
| Gemini CLI | `Use the project-insight skill with --architecture --data.` |

If Gemini CLI is already running, use `/skills reload` to discover the new skill. The examples below use the Codex prefix. The same options work in Claude Code and Gemini CLI.

Choose an audience, depth, language, scope, or focus. Each diagram subject gets one complete view with labeled boundaries, flows, and relevant alternate paths. PNG is the default. Choose SVG for zooming and Draw.io for editing, or use `--keep-source` to retain Mermaid alongside a render. If rendering fails, the skill saves the complete Mermaid source and reports the failure. [Full command reference](references/command-reference.md)

## Evidence and file handling

Reports, diagrams, and evidence are saved under `project-insight/` by default. In Git, managed saves verify that this folder or the dedicated `--output` folder is ignored and add a scoped `.gitignore` rule if needed. Tracked output is protected. Use `--no-save` to keep the results in chat and make no workspace writes.

Frontend-only workspaces use `system/`. Full-stack and backend workspaces use component folders under one index and manifest, including when components have independent Git repositories. Findings cite source and distinguish verified facts, inferences, and unknowns. Refreshes archive replaced managed files and protect manual edits. Application files and the Git index are read-only during analysis.

Use `--list` to see saved documentation, `--verify --no-save` to check it in chat, or `--refresh` to regenerate supported sections. In version 2.0, Git change walkthroughs, proposal reviews, and audits belong to their respective skills. Existing reports remain available. [Command changes in version 2.0](references/command-reference.md#command-changes-in-version-20)

Use `$project-insight --migrate --dry-run` to preview copies of older component-level documentation, then `$project-insight --migrate` to copy it while preserving the originals.
