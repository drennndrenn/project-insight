# Output and preservation

Resolve one output root under the selected workspace, default `project-insight/`. All components share this root, including nested repositories. Resolve `--output` against the workspace root. Never write output directly. The helper recognizes only planned destinations and managed metadata. For `--list` read inventory without writing. With `--no-save` deliver in chat. For verification or refresh with no-save, `--output` selects the prior documentation to read.

The root has one `README.md` and one `manifest.json`. A frontend-only workspace places its documentation under `system/`. When the workspace includes a backend, each meaningful application and service gets a distinct folder, with no combined analysis. A single backend uses its component name. If classification is uncertain, report the uncertainty and use known component identities or the fallback single-project routes. Create only needed `reports/`, `diagrams/`, `evidence/`, and `traces/` directories within each route. Scope selects the relevant routes while preserving overall classification and prior files.

Send the save envelope described in command routing. Fields after the same action command/cwd/workspace are:

| Key | Value |
| --- | --- |
| project_name | Evidence-backed name when available, otherwise root folder fallback |
| artifacts | Object keyed by planned relative paths, with UTF-8 content strings. PNG uses an object with base64. |
| evidence | Claim records described in evidence-and-validation.md |
| limitations, questions | Arrays of nonempty strings. Record omitted diagrams, topology/format limits and unresolved questions. |
| verification | Optional object mapping previous artifact paths to verified, stale or inconclusive. Use only with --verify. |

Include all planned text reports. The helper adds report links to the applicable diagrams actually saved, preferring rendered PNG or SVG. For a missing rendering emit the Mermaid fallback at the path given by the plan and record why rendering failed. Use `--keep-source` to retain the matching Mermaid source for a successful PNG or SVG. For inapplicable diagrams omit the file and explain. Text and table modes omit Mermaid blocks and diagram files. Diagram-only runs omit full reports. Older unrelated outputs remain indexed.

Ownership comes from a recognized manifest and stored content digests. Edited or manual collisions abort the save without overwriting files. Report the path and use a separate authorized destination if needed. A scoped or different-audience generation archives replaced managed content. Originals and metadata are archived under history/<unique-run>/<original-path>; inventories retain unrelated records. The helper serializes its writers, publishes individual writes atomically and attempts rollback on ordinary failures. If execution is interrupted, use the retained originals and report the interrupted state. Do not automatically force a write over changed files.

A Git revision or status fingerprint change can mark artifacts potentially outdated. The root manifest records component identities, source paths, Git revisions, component generation times, requested and actual diagram formats, rendering status, evidence paths, limitations, and verification. Saved artifacts carry per-file source fingerprints, profile and verification verdict. Non-Git fingerprints track previously referenced paths. Verification examines source anew and can detect changes that fingerprints miss. New generation is pending separate verification. The index records generation-time status and `--list` recalculates known freshness.

## Copy previous outputs

Recognize existing component-local documentation and report it without moving it. Treat an existing centralized `system/` in a non-frontend-only workspace as legacy. Retain its files and mark its status. Run `$project-insight --migrate --dry-run` to preview sources, destinations and conflicts without writing files. Run `$project-insight --migrate` to copy previous outputs under the centralized root. Preserve evidence, history and manually edited files. Keep the originals and protect existing destination files. Use the helper result for actual operations, and describe any conflicts or files that require manual review. Deleting original directories requires explicit authorization and is outside the copy workflow.
