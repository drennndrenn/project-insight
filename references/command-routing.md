# Command routing

Run installed `scripts/project_insight.py` by absolute path with Python 3.10+. On Windows use `python`, `py -3` or an already available interpreter path, as permitted. On macOS and Linux try `python3`. It consumes one JSON object on stdin and returns JSON. In PowerShell use a literal single-quoted here-string with UTF-8 output encoding (or pass ASCII JSON with Unicode escapes). If shell quoting is unsafe, pipe an authorized temporary UTF-8 JSON file from outside the project. Never interpolate user input or generated content into shell code. Failure JSON gives an error and command example. Codex performs semantic analysis.

If no permitted Python is available, validate against the complete command reference and establish paths before any source inspection. Help and version remain available from the reference and the version in scripts/command.py. If you can establish the read boundary, deliver requested semantic analysis in chat and report that managed saves, archives and fingerprint updates need the helper. Do not install an interpreter or write around protection and approval rules.

- Parse with `{"action":"parse","command":"$project-insight --data"}`. Use the explicit command or option span attached to the skill mention. Preserve invalid tokens within the span. For a bare invocation pass `$project-insight`.
- Resolve with `{"action":"resolve","command":"...","cwd":"absolute working directory","active_workspace":"absolute Codex workspace root when known"}`. Use the command's `--workspace` option or an explicit `workspace` envelope field when the user selected a workspace. Use the initial response to establish the read boundary. Stop before writing if the project boundary is ambiguous.
- Identify components across the workspace as described in [analysis procedure](analysis-procedure.md). Resolve again with `components`, an array such as `[{"path":"apps/client","name":"client","kind":"frontend","evidence":["apps/client/src/main.ts"]}]`. Supply meaningful component names, workspace-relative roots (use `.` for a component at the workspace root), and source locators. Valid kinds are `frontend`, `backend`, `full-stack`, `shared`, `infrastructure`, and `unknown`. Use `full-stack` for a single deployable application with evidenced frontend and backend responsibilities. Include the complete census even when scope selects one component.
- Use the returned classification, component records, exact artifact paths, and output root. Use `component_plans[id].plan` for component routes. The flattened plan maps every selected route to exact output-root-relative paths. For Git analysis use the component Git context in `component_git` and the pinned pair in `comparison_commits_by_component` where applicable. `comparison_commits` holds a single pair when unambiguous. List uses the inventory in the response. Report detected legacy documentation when relevant.
- Save with the same command, workspace, and component census plus artifacts, evidence, limitations, questions, and optional verification, as defined in [output management](output-management.md). Use only paths in the plan. Record omitted diagrams and fallback reasons. No-save delivers findings in Codex.
- For migration, resolve the command for a read-only preview. Use action `save` with the same workspace and census to copy, or add `--dry-run` to preview without writing. See [output management](output-management.md).

| Selectors | Read |
| --- | --- |
| architecture, users, deployment | [architecture](architecture-analysis.md) |
| data, workflow, algorithms | [data flow](data-flow-analysis.md) |
| tools, dependencies, integrations | [technology](technology-analysis.md) |
| database, api | [database and API](database-api-analysis.md) |
| trace, changes, compare, verify | [advanced analysis](advanced-analysis.md) |
| remaining standard selectors | Applicable headings in [analysis modules](analysis-modules.md) |

For audit read supporting topics as needed. Onboarding and handover reuse overlapping evidence without emitting supporting reports. All expands to the 27 standard sections with shared discovery.
