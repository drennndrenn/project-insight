# Diagram standards

Build an evidence-linked inventory of actors, components, stores, decisions and connections before writing. Give each planned subject one complete diagram. Lead the eye from the entry point through the main path, then place supporting paths alongside the step they belong to. Group nodes by real system or deployment boundaries and attach each data transfer, API call, dependency, or transition to a short verb and the data or outcome it carries. Use the same boundaries and facts as the report. Keep IDs stable and labels plain.

At standard depth, show the main path, its handoffs, affected stores, and meaningful decisions or alternate outcomes. Deep diagrams add evidenced protocols, data operations, failures, and retries at the steps they affect. Basic and client views group technical details in plain language. Use explicit branch outcomes and annotate inferred relationships in words. Distinguish shapes and groups with labels so color alone carries no meaning.

Write a short title and description that identify the subject and reading direction. Use `accTitle` and `accDescr` where the Mermaid notation supports them. Give each report image meaningful alt text and a nearby caption explaining the main path and any symbols. For diagram-only requests, include the reading notes with the evidence or delivery. Preserve the planned filename for the full diagram and its matching source.

PNG is the default deliverable. Use generous spacing, a high-contrast light palette and unobstructed edge labels. Inspect the exported diagram at a readable zoom level for clipping, crossed labels and confusing arrow directions. Use a larger canvas for dense views. If the local PNG size limit is reached, deliver the complete Mermaid fallback. SVG is available through `--format=svg` for zooming.

| Need | Preferred representation |
| --- | --- |
| Context, architecture, components, dependencies, deployment, network, user interaction | Mermaid flowchart with labeled boundary groups, native C4 when requested, or corresponding editable Draw.io shapes |
| DFD | Diagram labeled by level with explicit external entities, processes, stores, and named directed data edges. Mermaid flowchart is a DFD representation and lacks native DFD notation. |
| Entity relationships | Mermaid erDiagram or Draw.io ERD. Cite cardinality and identify inferred constraints. |
| Sequence, class, state | Mermaid sequenceDiagram, classDiagram, stateDiagram-v2 or appropriate editable Draw.io |
| Activity and use cases | Clearly labeled approximation using Mermaid flowchart, or Draw.io with applicable UML shapes and relationships |
| Machine learning pipeline | Flowchart of evidence-backed preprocessing, execution, postprocessing and output |

Default direction is TB. Use direction only where supported by syntax, such as Mermaid flowcharts and class diagrams. Mention ignored direction when a requested notation cannot express it. For Draw.io, place nodes to follow the requested layout where meaningful.

C4 selects Level 1 system context, Level 2 containers (default), Level 3 components, or Level 4 supported code relationships. Use native C4 syntax when compatible, and a labeled Mermaid class or component view for code-level relationships if meaningful. Report any notation limitation. Do not infer unexplored systems or dependencies. Default DFD is Level 1. A Level 2 DFD must name its Level 1 parent and preserve boundary flows.

- **Mermaid:** Save raw syntax without Markdown fences. Use a locally available syntax parser or renderer when feasible. The helper checks declarations and disallows executable directives, which does not provide full grammar validation.
- **Draw.io:** Generate uncompressed, editable XML locally using an mxGraphModel with distinct coordinates, valid cell identifiers, and linked edges. Give groups space for labels and route connectors around nodes. Validate XML, connection references, labels and geometry. Keep the nodes editable.
- **PNG and SVG:** Prefer an existing offline renderer such as Mermaid CLI. If a trusted local browser and standalone Mermaid JavaScript bundle are available, `scripts/render_mermaid.py` can render offline. Send JSON on stdin with `source`, `format`, and the absolute `browser` and `bundle` paths when using an available browser and bundle from outside the project. Pass the returned `artifact` field to the managed save helper. The browser renderer uses a temporary profile and denies external content. Do not install dependencies or use an online renderer. Verify that PNG output is non-empty, structurally valid, and readable. Use PNG base64 in the save envelope. If rendering is unavailable or fails, submit the planned Mermaid fallback and report why. When rendering succeeds, include the planned Mermaid file only with `--keep-source`. Link text reports to the actual delivered files. With no-save, present an in-chat artifact where available, or provide source and explain the delivery limitation.

Review all diagram objects and edges against the evidence. Check syntax and links when supported. If a diagram has no meaningful representation or the relevant finding is unverified, record the omission instead of filling an empty chart.
