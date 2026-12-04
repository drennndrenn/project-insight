---
name: project-insight
description: Analyze and document an existing software project from source and configuration. Explicitly invoke with $project-insight for evidence-backed reports, diagrams, targeted traces, Git comparisons, or documentation verification.
---

# Project Insight

1. **Validate the prompt first.** For the exact standalone `--help` or `--version` command, use the [command reference](references/command-reference.md) or the version in `scripts/command.py` directly. Otherwise preserve option spelling and quotes and validate with the helper in [command routing](references/command-routing.md). Return its corrected example on failure. Options are prompt arguments.
2. **Resolve the workspace and load its registry.** Use the helper in [command routing](references/command-routing.md) before choosing a source or documentation directory. Follow [analysis procedure](references/analysis-procedure.md) and [safety rules](references/safety-rules.md). Read applicable AGENTS.md and reuse the registered component IDs and paths. Classify across the workspace before applying scope. For migration, use the copy or preview workflow in [output management](references/output-management.md).
3. **Gather evidence once and draft requested deliverables.** Use [command routing](references/command-routing.md), [audience and depth](references/audience-modes.md), and [evidence and validation](references/evidence-and-validation.md). Trace connections between components and distinguish them from the component under analysis. Follow [diagram standards](references/diagram-standards.md) for PNG rendering, format overrides, and fallback.
4. **Save incrementally.** Use the same helper plan for every report, diagram, trace, or verification write. [Output management](references/output-management.md) covers evidence, archives and the accumulated index. Never write directly to final documentation paths. With no-save return results in chat. Disclose unrendered formats, omissions, uncertainty and validation gaps. List written files and protected collisions.

Never change application files, execute application code, install dependencies, change Git state or expose secrets. Prior reports are verification inputs, never implementation evidence.
