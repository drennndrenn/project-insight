# Project Insight

Project Insight is an Agent Skill for Codex, Claude Code, and Gemini CLI that turns existing software projects into evidence-backed documentation. It reads source code, configuration, and Git metadata across languages and frameworks. Use it to orient developers, explain a system to clients or managers, prepare academic documentation, or hand a project over to its next maintainers.

## Install and run

Clone the complete skill folder into your agent's user-level skills directory. Codex and Gemini CLI can share one copy in `~/.agents/skills`. Managed saves use Python 3.10+ and workspace write access. Git analysis and ignore-rule verification require Git.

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

| Prompt | Result |
| --- | --- |
| `$project-insight` | Overview, architecture, stack, data flow, features, and project structure |
| `$project-insight --all` | All 27 standard sections, including APIs, databases, workflows, deployment, security, testing, requirements, setup, onboarding, and handover |
| `$project-insight --architecture --data --scope="backend"` | Selected sections for one part of a project |
| `$project-insight --trace="User authentication" --depth=deep` | Trace an implementation through its entry points, data operations, and failure paths |
| `$project-insight --changes` or `$project-insight --compare="main..HEAD"` | Review working-tree changes or compare two local Git revisions |
| `$project-insight --list`, `--verify`, or `--refresh` | List saved documentation, check it against current source, or regenerate selected sections |
| `$project-insight --tools --no-save` | Return a technology inventory in chat without writing files |

Choose an audience, depth, language, scope, or focus. Each diagram subject gets one complete view with labeled boundaries, flows, and relevant alternate paths. PNG is the default. Choose SVG for zooming and Draw.io for editing, or use `--keep-source` to retain Mermaid alongside a render. If rendering fails, the skill saves the complete Mermaid source and reports the failure. [Full command reference](references/command-reference.md)

## Evidence and file handling

Reports, diagrams, and evidence are saved under `project-insight/` by default. In Git, managed saves verify that this folder or the dedicated `--output` folder is ignored and add a scoped `.gitignore` rule if needed. Tracked output is protected. Use `--no-save` to keep the results in chat and make no workspace writes.

Frontend-only workspaces use `system/`. Full-stack and backend workspaces use component folders under one index and manifest, including when components have independent Git repositories. Findings cite source and distinguish verified facts, inferences, and unknowns. Refreshes archive replaced managed files and protect manual edits. Application files and the Git index are read-only during analysis.

Use `$project-insight --migrate --dry-run` to preview copies of older component-level documentation, then `$project-insight --migrate` to copy it while preserving the originals.
