---
name: project-insight
description: Analyze and document an existing software project from source and configuration. Explicitly invoke with $project-insight for evidence-backed reports, diagrams, targeted traces, Git comparisons, or documentation verification.
---

# Project Insight

1. **Validate the prompt first.** For the exact standalone `--help` or `--version` command, use the [command reference](references/command-reference.md) or the version in `scripts/command.py` directly. Otherwise preserve option spelling and quotes and validate with the helper in [command routing](references/command-routing.md). Return its corrected example on failure. Options are prompt arguments.
2. **Establish and classify the workspace.** Follow [analysis procedure](references/analysis-procedure.md) and [safety rules](references/safety-rules.md). Use the selected project root and applicable AGENTS.md. Identify meaningful components from implementation evidence across the workspace before narrowing the analysis scope. Resolve the component plans and Git arguments before detailed inspection. List reports known freshness. For migration, use the copy or preview workflow in [output management](references/output-management.md).
3. **Gather evidence once and draft requested deliverables.** Use [command routing](references/command-routing.md), [audience and depth](references/audience-modes.md), and [evidence and validation](references/evidence-and-validation.md). Trace connections between components and distinguish them from the component under analysis. Follow [diagram standards](references/diagram-standards.md) for PNG rendering, format overrides, and fallback.
4. **Deliver safely.** Use [output management](references/output-management.md) and the helper to register evidence, archive owned files and update metadata. Never write directly to final documentation paths. With no-save return results in chat. Disclose unrendered formats, omissions, uncertainty and validation gaps. List written files and protected collisions.

Never change application files, execute application code, install dependencies, change Git state or expose secrets. Prior reports are verification inputs, never implementation evidence.
