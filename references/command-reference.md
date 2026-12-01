# Project Insight command reference

Start a Codex prompt with `$project-insight`. These options belong in the prompt. Use any order, combine compatible selectors, and quote values with spaces. Options with values accept `--key=value` or `--key value`. Repeated selectors deduplicate. Repeat --exclude as needed. Invalid commands return an error and corrected example before analysis.

Defaults are overview, architecture, tools, data, features and structure. Audience is developer, depth standard, output both, diagrams Mermaid, direction TB, scope the active project and language English. Evidence and static source inspection are required. Results save automatically to project-insight/ in the active project.

## Analysis selectors

Paths below are relative to the output directory. Report names sit under reports/ and default diagram names under diagrams/. Diagram names use .mmd by default and adapt their extension to the requested format. Only applicable diagrams are emitted.

| Selector | What it examines | Report | Default diagrams |
| --- | --- | --- | --- |
| --overview | Purpose, users, scope, capabilities | overview.md | |
| --architecture | Boundaries, components, wiring | architecture.md | system-context.mmd, system-architecture.mmd |
| --tools | Technologies, versions and usage status | technology-stack.md | |
| --data | Ingress, transformations, persistence, exchange and errors | data-flow.md | data-flow.mmd |
| --database | Entities, schema, migrations and storage | database.md | database-erd.mmd |
| --api | Endpoints, contracts, messaging and handlers | api.md | api-sequence.mmd |
| --workflow | Business flows, decisions and transitions | workflow.md | workflow.mmd |
| --features | Capabilities and implementation status | features.md | |
| --structure | First-party directories, modules and entry points | project-structure.md | |
| --deployment | Build, infrastructure, CI/CD, and runtime | deployment.md | deployment.mmd |
| --security | Static defensive assessment and trust boundaries | security.md | |
| --integrations | External services, data exchange, failures | integrations.md | |
| --users | Roles, interactions, permissions and matrix | user-roles.md | user-interactions.mmd |
| --dependencies | Direct, transitive and internal relationships | dependencies.md | dependencies.mmd |
| --algorithms | Processing, decision rules, ML/inference | algorithms.md | algorithms.mmd |
| --testing | Test framework, cases, results and gaps | testing.md | |
| --requirements | Observable functional and nonfunctional requirements | requirements.md | |
| --limitations | Confirmed constraints and potential concerns | limitations.md | |
| --risks | Impact, severity, uncertainty and mitigation | risks.md | |
| --improve | Prioritized recommendations and trade-offs | recommendations.md | |
| --audit | Consolidated architecture and technical report | audit.md | |
| --setup | Prerequisites, variables and documented commands | setup.md | |
| --onboarding | Developer orientation and reading order | onboarding.md | |
| --handover | Ownership, configuration, operations and maintenance | handover.md | |
| --glossary | Project-specific names and terms | glossary.md | |
| --faq | Evidence-backed project questions and answers | faq.md | |
| --defense | Technical and academic defense questions and answers | defense-questions.md | |
| --all | All 27 standard selectors above | All standard reports | All applicable standard diagrams |

| Targeted selector | Meaning and destination |
| --- | --- |
| --trace="Feature or process" | Follow the named implementation. traces/<slug>/report.md and applicable flow.mmd. |
| --changes | Staged, unstaged and relevant untracked changes. reports/changes.md. Requires Git. |
| --compare="revisionA..revisionB" | Compare two local Git commits. reports/comparison.md. |
| --verify | Compare prior documentation and diagrams against current source without rewriting them. reports/verification.md. |

All does not select targeted or Git routes. Combine them explicitly when required.

## Output and diagram options

| Option | Values and behavior |
| --- | --- |
| --text | Markdown reports, no diagram files or embedded Mermaid |
| --diagram | Diagrams with metadata and evidence, no full reports. Explain routes without meaningful diagrams. |
| --both | Markdown reports and applicable diagrams |
| --table | Table-oriented Markdown, no diagram files or embedded Mermaid |
| --format=mermaid\|drawio\|svg\|png | Diagram file format only. Draw.io is editable XML. SVG or PNG requires an available renderer, otherwise retain Mermaid and report rendering incomplete. |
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
| --scope="relative/path" | Directory, module, application or file within the workspace. Dependencies outside scope may be identified when needed. |
| --focus="subject" | Prioritize the named component, entity or process |
| --exclude="path-or-pattern" | Relative path or glob. Repeat as needed. Bare patterns match a path component. Double star spans directories. |
| --language="language" | Documentation language. Preserve source identifiers and technology names. |
| --output="relative/path" | Override the workspace-relative save directory. With --list or --verify, select the inventory destination. |
| --no-save | Return results in Codex without creating documentation. With --output, only --verify and --refresh may read prior documentation from that destination. |
| --refresh | Reinspect the selected analysis and archive replaced records when saving. Without selectors, regenerate previously known standard sections or use the defaults. |
| --evidence | Expand source locators and evidence tables. Evidence is collected in every analysis. |
| --list | List managed files and known freshness. Accepts only --output. |
| --help | Show this reference without project discovery or writing files. Use alone. |
| --version | Show the installed version without project discovery or writing files. Use alone. |

Common files are README.md, manifest.json and evidence/source-references.json. Archives use history/<unique-run>/<original-path>. Text and Markdown remain Markdown regardless of diagram format. Scope and output paths must stay within the active workspace. Markdown with complex processes should preserve their structure even under --table.

## Examples

```text
$project-insight
$project-insight --all
$project-insight --tools
$project-insight --data
$project-insight --architecture --data --tools
$project-insight --architecture --diagram --audience=client
$project-insight --data --type=dfd --level=1 --both
$project-insight --data --type=dfd --level=2 --focus="Synchronization"
$project-insight --database --diagram --format=drawio
$project-insight --tools --table
$project-insight --trace="User authentication" --depth=deep --evidence
$project-insight --trace="Offline data synchronization"
$project-insight --trace="Object detection"
$project-insight --architecture --scope="backend"
$project-insight --all --audience=academic
$project-insight --security --risks --improve
$project-insight --defense --audience=academic
$project-insight --changes
$project-insight --compare="main..HEAD"
$project-insight --verify
$project-insight --data --refresh
$project-insight --tools --no-save
$project-insight --all --output="docs/system-analysis"
$project-insight --list
$project-insight --help
```
