---
name: project-insight
description: Analyze and document an existing software project from source and configuration. Use on explicit request for Project Insight reports, diagrams, targeted traces, Git comparisons, or documentation verification.
---

# Project Insight

1. **Validate the prompt first.** Use this workflow when the user explicitly requests Project Insight. For standalone `--help` or `--version`, use the [command reference](references/command-reference.md) or the helper's version. Otherwise preserve option spelling and quotes and validate with the helper in [command routing](references/command-routing.md). Return its corrected example on failure.
2. **Resolve the workspace and load its registry.** Use the helper in [command routing](references/command-routing.md) before choosing a source or documentation directory. Follow [analysis procedure](references/analysis-procedure.md) and [safety rules](references/safety-rules.md). Read applicable AGENTS.md and reuse the registered component IDs and paths. Classify across the workspace before applying scope. For migration, use the copy or preview workflow in [output management](references/output-management.md).
3. **Gather evidence once and draft requested deliverables.** Use [command routing](references/command-routing.md), [audience and depth](references/audience-modes.md), and [evidence and validation](references/evidence-and-validation.md). In `--diagram` mode, draft one shared Markdown report for all routes pointing to `reports/analysis-notes.md`. Trace connections between components and distinguish them from the component under analysis. Follow [diagram standards](references/diagram-standards.md) for PNG rendering, format overrides, and fallback.
4. **Save incrementally.** Use the same helper plan for every report, diagram, trace, or verification write. The helper checks or adds the output rule in the workspace `.gitignore` when saving in Git. [Output management](references/output-management.md) covers exclusions, evidence, archives and the index. Link to the shared Markdown report in the delivery and keep its findings in the file. With `--no-save`, return results in chat. Report written files, any ignore rule added, protected collisions and validation gaps.

The helper owns all documentation and ignore-rule writes. Keep application files and the Git index read-only. Prior reports are verification inputs. Implementation claims require source evidence.
