# Command routing

Run installed `scripts/project_insight.py` by absolute path with Python 3.10+. On Windows use `python`, `py -3` or an already available interpreter path, as permitted. On macOS and Linux try `python3`. It consumes one JSON object on stdin and returns JSON. In PowerShell use a literal single-quoted here-string with UTF-8 output encoding (or pass ASCII JSON with Unicode escapes). If shell quoting is unsafe, pipe an authorized temporary UTF-8 JSON file from outside the project. Never interpolate user input or generated content into shell code. Failure JSON gives an error and command example. Codex performs semantic analysis.

If no permitted Python is available, validate against the complete command reference and establish paths before any source inspection. Help and version remain available from the reference and the version in scripts/command.py. If you can establish the read boundary, deliver requested semantic analysis in chat and report that managed saves, archives and fingerprint updates need the helper. Do not install an interpreter or write around protection and approval rules.

- Parse with `{"action":"parse","command":"$project-insight --data"}`. Use the explicit command or option span attached to the skill mention. Preserve invalid tokens within the span. For a bare invocation pass `$project-insight`.
- Resolve with `{"action":"resolve","command":"...","cwd":"absolute working directory","workspace":"absolute active project root when known"}`. Omit workspace only if the Git root or non-Git working directory is the actual project. The helper returns normalized selections, expected artifact paths, managed destinations and Git pins as applicable. List uses this response as its result.
- Save with the same command and workspace plus artifacts, evidence, limitations, questions and optional verification as defined in [output management](output-management.md). Refuses no-save and special commands. Use the resolved plan and only the eligible paths. Record omissions in limitations.

| Selectors | Read |
| --- | --- |
| architecture, users, deployment | [architecture](architecture-analysis.md) |
| data, workflow, algorithms | [data flow](data-flow-analysis.md) |
| tools, dependencies, integrations | [technology](technology-analysis.md) |
| database, api | [database and API](database-api-analysis.md) |
| trace, changes, compare, verify | [advanced analysis](advanced-analysis.md) |
| remaining standard selectors | Applicable headings in [analysis modules](analysis-modules.md) |

For audit read supporting topics as needed. Onboarding and handover reuse overlapping evidence without emitting supporting reports. All expands to the 27 standard sections with shared discovery.
