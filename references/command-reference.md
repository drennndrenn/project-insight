# Project Insight command reference

Start with `$project-insight` in Codex or `/project-insight` in Claude Code. In Gemini CLI, ask to use Project Insight and include the options in the prompt. Use any order, combine compatible selectors, and quote values with spaces. Options with values accept `--key=value` or `--key value`. Repeated selectors deduplicate. Repeat `--exclude` as needed. Invalid commands return an error and corrected example before analysis.

## Quick start

| Question | Read-only prompt |
| --- | --- |
| What is the project for? | `$project-insight --overview --text --no-save` |
| Which components run it? | `$project-insight --architecture --text --no-save` |
| What data moves through it? | `$project-insight --data --text --no-save` |
| What code runs for a file upload? | `$project-insight --trace="File upload" --text --no-save` |
| What technologies does it use? | `$project-insight --tools --table --no-save` |

`--data` follows information across the system. `--workflow` follows the actors, decisions, and states of a process. `--trace` follows the code for a named feature, process, or function. Without `--scope`, trace searches for the target across the resolved workspace. Use `--scope` with a workspace-relative file, directory, or component ID to narrow the starting point. [Trace procedure](advanced-analysis.md#trace)

Defaults are overview, architecture, tools, data, features and structure. Audience is developer, depth standard, output both, diagrams PNG, direction TB, scope the active workspace and language English. Evidence and static source inspection are required. Results save to one `project-insight/` directory at the workspace root.

## Output locations

Every saving command adds to the workspace-level registry and index. Run `--tools`, `--limitations`, and `--users` in separate conversations and the reports accumulate under each applicable component. Regenerating a report archives its previous managed version. Registered components keep their IDs when a later session starts inside their source directory or Git repository.

The skill classifies the workspace before applying scope. Frontend-only workspaces use `project-insight/system/`. Workspaces with backend services use registered component folders, such as `project-insight/web/` and `project-insight/api/`. A single backend uses its own component folder. Unknown workspaces use discovered component identities or flat single-project routes when no reliable grouping exists. Layout is automatic, and `--layout` is unsupported.

## Analysis selectors

Paths below are relative to the selected component folder or single-project output. Report names sit under `reports/` and diagram names under `diagrams/`. Extensions follow the requested format. Only applicable diagrams are emitted.

| Selector | What it examines | Report | Default diagrams |
| --- | --- | --- | --- |
| --overview | Purpose, users, scope, capabilities | overview.md | |
| --architecture | Boundaries, components, wiring | architecture.md | system-context.png, system-architecture.png |
| --tools | Technologies, versions and usage status | technology-stack.md | |
| --data | Ingress, transformations, persistence, exchange and errors | data-flow.md | data-flow.png |
| --database | Entities, schema, migrations and storage | database.md | database-erd.png |
| --api | Endpoints, contracts, messaging and handlers | api.md | api-sequence.png |
| --workflow | Business flows, decisions and transitions | workflow.md | workflow.png |
| --features | Capabilities and implementation status | features.md | |
| --structure | First-party directories, modules and entry points | project-structure.md | |
| --deployment | Build, infrastructure, CI/CD, and runtime | deployment.md | deployment.png |
| --integrations | External services, data exchange, failures | integrations.md | |
| --users | Roles, interactions, permissions and matrix | user-roles.md | user-interactions.png |
| --dependencies | Direct, transitive and internal relationships | dependencies.md | dependencies.png |
| --algorithms | Processing, decision rules, ML/inference | algorithms.md | algorithms.png |
| --testing | Test framework, cases and known results | testing.md | |
| --limitations | Observed constraints and unsupported cases | limitations.md | |
| --setup | Prerequisites, variables and documented commands | setup.md | |
| --onboarding | Developer orientation and reading order | onboarding.md | |
| --handover | Ownership, configuration, operations and maintenance | handover.md | |
| --glossary | Project-specific names and terms | glossary.md | |
| --faq | Evidence-backed project questions and answers | faq.md | |
| --defense | Technical and academic defense questions and answers | defense-questions.md | |
| --all | All 22 standard sections above | All standard reports | All applicable standard diagrams |

| Targeted selector | Meaning and destination |
| --- | --- |
| --trace="Feature, process, or function" | Follow the named implementation. `traces/<slug>/report.md` and applicable `diagrams/traces/<slug>/flow.png`. |
| --verify | Compare prior documentation and diagrams against current source without rewriting them. reports/verification.md. |

Select `--trace` or `--verify` explicitly, including when used with `--all`.

## Command changes in version 2.0

| Retired option | What to use |
| --- | --- |
| `--requirements` | `$project-insight --features --workflow` for existing behavior or `$request-review` for proposed requirements |
| `--changes` | `$change-report working` |
| `--compare="main..HEAD"` | `$change-report --from main --to HEAD` |
| `--audit`, `--improve`, `--risks` | `$ultimate-qa audit` |
| `--security` | `$security-privacy-review` |

`--list` and `--verify` still read existing artifacts. `--refresh` regenerates supported sections. If a shared report is replaced, its previous version is archived with the usual preservation rules.

## Output and diagram options

| Option | Values and behavior |
| --- | --- |
| --text | Markdown reports, no diagram files or embedded Mermaid |
| --diagram | Diagrams with metadata and evidence. Sections without a diagram route share one Markdown report at `reports/analysis-notes.md` under the selected output root. |
| --both | Markdown reports and applicable diagrams |
| --table | Table-oriented Markdown, no diagram files or embedded Mermaid |
| --format=png\|mermaid\|svg\|drawio | PNG is the default. Mermaid saves source and Draw.io saves editable XML. PNG and SVG use an available offline renderer, with Mermaid fallback when rendering fails. |
| --keep-source | Save Mermaid alongside a rendered PNG or SVG. Rendering failure always preserves Mermaid and is reported. |
| --type=TYPE | Select the representation for compatible selected sections. Other sections can still produce their reports. See below. |
| --level=LEVEL | DFD 0, 1, 2. Level 2 requires --focus. C4 1, 2, 3, 4. Without --type this selects DFD. Defaults are DFD 1 and C4 2. |
| --direction=TB\|LR\|BT\|RL | Layout for syntaxes that support it |

Select at most one output mode. Text and table reject diagram modifiers. An explicit diagram type needs at least one compatible selector. Diagrams can be omitted with explanation when evidence or notation does not support them. Level 4 C4 is a code view when evidence permits it.

| Diagram type | Compatible selectors |
| --- | --- |
| flowchart | architecture, data, workflow, deployment, users, dependencies, algorithms, trace |
| sequence | architecture, data, api, workflow, integrations, trace |
| erd | database, data |
| dfd | data, trace |
| c4 | architecture |
| class | architecture, database, dependencies |
| state | workflow, features, data, trace |
| activity | workflow, data, algorithms, users, trace |
| usecase | users, features, overview |
| deployment | architecture, deployment |
| network | architecture, deployment, integrations |
| ml-pipeline | algorithms, data, trace |
| context | architecture, data |
| architecture | architecture |
| component | architecture, dependencies |
| user-interaction | users |

## Audience, scope and behavior

| Option | Values and behavior |
| --- | --- |
| --audience=VALUE | developer, client, academic, management, handover |
| --depth=VALUE | basic, standard, deep |
| --workspace="path" | Explicit workspace root. Accepts an absolute path or a path relative to the working directory. |
| --scope="relative/path" | Workspace-relative source path or registered component ID. For traces, narrow the starting point and follow necessary calls inside the workspace. |
| --focus="subject" | Prioritize the named component, entity or process |
| --exclude="path-or-pattern" | Relative path or glob. Repeat as needed. Bare patterns match a path component. Double star spans directories. |
| --language="language" | Documentation language. Preserve source identifiers and technology names. |
| --output="relative/path" | Select a dedicated workspace-relative destination for this invocation. Saving in Git excludes that directory through `.gitignore`. Request the same path again to reuse its registry. |
| --no-save | Return results in chat without writing documentation or `.gitignore`. With --output, only --verify and --refresh may read prior documentation from that destination. |
| --refresh | Reinspect the selected analysis and archive replaced records when saving. Without selectors, regenerate previously known standard sections or use the defaults. |
| --evidence | Expand source locators and evidence tables. Evidence is collected in every analysis. |
| --list | List managed files and known freshness. Use with workspace and output overrides as needed. |
| --migrate | Copy recognized component-local Project Insight documentation to the central output root. Keep originals, edits, evidence, and history. |
| --dry-run | Preview migration paths and conflicts without writing. Use with --migrate. |
| --help | Show this reference without project discovery or writing files. Use alone. |
| --version | Show the installed version without project discovery or writing files. Use alone. |

The root has one `README.md` and one `manifest.json`. Components keep their own `evidence/source-references.json`. Archives use `history/<unique-run>/<original-path>`. Scope and output paths stay inside the selected workspace. Text reports use Markdown for every diagram format.

## Examples

```text
$project-insight
$project-insight --all
$project-insight --tools
$project-insight --features --scope="admin_dashboard"
$project-insight --data
$project-insight --architecture --data --tools
$project-insight --architecture --diagram --audience=client
$project-insight --overview --architecture --data --users --setup --diagram --format=png
$project-insight --data --keep-source
$project-insight --data --format=mermaid
$project-insight --data --type=dfd --level=1 --both
$project-insight --data --type=dfd --level=2 --focus="Synchronization"
$project-insight --database --diagram --format=drawio
$project-insight --tools --table
$project-insight --trace="User authentication" --depth=deep --evidence
$project-insight --trace="upload_file" --scope="apps/api/uploads.py" --text --no-save
$project-insight --trace="Offline data synchronization"
$project-insight --trace="Object detection"
$project-insight --architecture --scope="backend"
$project-insight --all --audience=academic
$project-insight --defense --audience=academic
$project-insight --verify --no-save
$project-insight --data --refresh
$project-insight --tools --no-save
$project-insight --all --output="docs/system-analysis"
$project-insight --list
$project-insight --migrate --dry-run
$project-insight --migrate
$project-insight --help
```
