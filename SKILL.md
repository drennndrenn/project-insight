---
name: project-insight
description: Analyze and document an existing software project from source and configuration. Explicitly invoke with $project-insight for evidence-backed reports, diagrams, targeted traces, Git comparisons, or documentation verification.
---

# Project Insight

1. **Validate the prompt first.** For the exact standalone `--help` or `--version` command, use the [command reference](references/command-reference.md) or the version in `scripts/command.py` directly. Otherwise preserve option spelling and quotes and validate with the helper in [command routing](references/command-routing.md). Return its corrected example on failure. Options are prompt arguments.
2. **Establish the workspace.** Follow [analysis procedure](references/analysis-procedure.md) and [safety rules](references/safety-rules.md). Use active project context and applicable AGENTS.md. Resolve scope, output and Git arguments before inspecting source. List returns known freshness without analysis. Resolve refresh selections from metadata.
3. **Gather evidence once and draft requested deliverables.** Use the reference groups in [command routing](references/command-routing.md). Follow actual static relationships and apply [audience and depth](references/audience-modes.md). Use [evidence and validation](references/evidence-and-validation.md) for claim classification. Load [diagram standards](references/diagram-standards.md) for diagram output or verification.
4. **Deliver safely.** Use [output management](references/output-management.md) and the helper to register evidence, archive owned files and update metadata. Never write directly to final documentation paths. With no-save return results in chat. Disclose unrendered formats, omissions, uncertainty and validation gaps. List written files and protected collisions.

Never change application files, execute application code, install dependencies, change Git state or expose secrets. Prior reports are verification inputs, never implementation evidence.
