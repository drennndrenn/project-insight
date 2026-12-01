# Diagram standards

Build a small evidence-linked inventory of nodes, connections and labels before writing the diagram. Each edge conveys a specific data transfer, call, dependency, relationship or transition. Use the same boundaries and facts as the text. Prefer simpler views for client and basic output. Keep IDs stable within a diagram and use harmless plain labels.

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
- **Draw.io:** Generate uncompressed, editable XML locally using an mxGraphModel with distinct coordinates, valid cell identifiers, and linked edges. Validate XML, connection references, labels and geometry. Do not embed a flattened image in place of editable nodes.
- **SVG and PNG:** Use an already available compatible renderer such as Mermaid CLI. If a trusted local browser and standalone Mermaid JavaScript bundle are already available, the optional `scripts/render_mermaid.py` can render offline. Use a system browser and a bundle from a trusted tool installation, outside the project. Send JSON on stdin with source, format, browser and bundle (the last two are absolute paths). Pass its artifact field to the managed save helper. It uses a temporary browser profile, denies external content, and returns an error if the installed bundle or selected notation cannot render. Do not install dependencies or use an online renderer. If rendering is unavailable or fails, submit the planned .mmd fallback and report the reason. PNG uses base64 in the helper payload. With no-save, present a supported in-chat artifact where available, or provide source and explain the delivery limitation.

Review all diagram objects and edges against the evidence. Check syntax and links when supported. If a diagram has no meaningful representation or the relevant finding is unverified, record the omission instead of filling an empty chart.
