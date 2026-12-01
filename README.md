# Project Insight

Project Insight is an explicit-invocation Codex skill that turns an existing software project into evidence-backed documentation. It reads source code, configuration, and Git metadata across languages and frameworks. Use it to orient developers, explain a system to clients or managers, prepare academic documentation, or hand a project over to its next maintainers.

## Install and run

Clone the skill into your Codex user-level skills directory. Managed saves use Python 3.10+ and workspace write access. Git analysis requires Git.

```sh
git clone https://github.com/drennndrenn/project-insight.git "$HOME/.agents/skills/project-insight"
```

Open the project you want to document and enter one of these prompts in Codex. Options are interpreted by the skill.

| Prompt | Result |
| --- | --- |
| `$project-insight` | Overview, architecture, stack, data flow, features, and project structure |
| `$project-insight --all` | All 27 standard sections, including APIs, databases, workflows, deployment, security, testing, requirements, setup, onboarding, and handover |
| `$project-insight --architecture --data --scope="backend"` | Selected sections for one part of a project |
| `$project-insight --trace="User authentication" --depth=deep` | Trace an implementation through its entry points, data operations, and failure paths |
| `$project-insight --changes` or `$project-insight --compare="main..HEAD"` | Review working-tree changes or compare two local Git revisions |
| `$project-insight --list`, `--verify`, or `--refresh` | List saved documentation, check it against current source, or regenerate selected sections |
| `$project-insight --tools --no-save` | Return a technology inventory in Codex without writing files |

Choose an audience, depth, language, scope, or focus. Output can be Markdown, tables, diagrams, or both. PNG is the default diagram format. Use `--keep-source` to retain Mermaid alongside a successful render. If rendering fails, the skill saves Mermaid and reports the failure. Mermaid, editable Draw.io, and SVG are also available. [Full command reference](references/command-reference.md)

## Evidence and file handling

By default, reports, diagrams, an index, a manifest, and source references are saved under `project-insight/` in the active workspace. Frontend-only workspaces use `system/`. Full-stack and backend workspaces use component folders under one index and manifest, including when components have independent Git repositories. Findings cite source and distinguish verified facts, inferences, and unknowns. Refreshes archive replaced managed files and protect manual edits. Inspection is static and leaves application files and Git state untouched. The skill excludes secrets and generated documentation from ordinary analysis.

Use `$project-insight --migrate --dry-run` to preview copies of older component-level documentation, then `$project-insight --migrate` to copy it while preserving the originals.
