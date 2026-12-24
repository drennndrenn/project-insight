# Output and preservation

The selected workspace has one default output root at `project-insight/`. The resolver uses the same root for every selector, including separate sessions launched inside a registered component or nested Git repository. `--scope` selects source paths or registered component IDs and leaves the workspace and output roots unchanged. Explicit `--output` selects one workspace-relative registry for that invocation. Later ordinary commands use the default again. For `--list` read inventory without writing. With `--no-save` deliver in chat. For verification or refresh with no-save, `--output` selects the prior documentation to read.

On a managed save in a Git working tree, the helper verifies that the output folder is ignored. If it needs a rule, it adds one anchored directory entry in the selected workspace's `.gitignore`, for example `/project-insight/` or `/docs/system-analysis/`. A workspace selected inside a repository gets its own scoped `.gitignore`. A workspace above independent repositories saves outside those repositories. The helper preserves existing rules and file contents. It refuses tracked output and refuses to add a rule that would hide unrelated files. Select a dedicated output folder when this happens. Help, version, list, no-save, and migration previews and no-ops are read-only.

The save result's `gitignore` field reports `added`, `already ignored`, `outside Git`, or `git unavailable`. Report the workspace `.gitignore` path when a rule was added. If Git is unavailable and the workspace can still save locally, report that the exclusion was unverified. Staging an ignore change belongs to the workspace owner.

The root has one accumulated `README.md` and one `manifest.json`. The manifest registers workspace identity, the destination, component source and documentation paths, artifact ownership and analysis history. A frontend-only workspace uses `system/`. When the workspace includes a backend, each meaningful application and service uses its registered folder. A lone backend uses its own component folder. Create directories only for requested routes. Trace reports remain in `traces/` and new trace diagrams go in `diagrams/traces/`. Previously saved paths remain indexed.

Send the save envelope described in command routing. Fields after the same action command/cwd/workspace are:

| Key | Value |
| --- | --- |
| routing | Value returned by the final resolve call before drafting |
| project_name | Evidence-backed name when available, otherwise the registered name or root folder fallback |
| artifacts | Object keyed by planned relative paths, with UTF-8 content strings. PNG uses an object with base64. |
| evidence | Claim records described in evidence-and-validation.md |
| limitations, questions | Arrays of nonempty strings. Record omitted diagrams, topology/format limits and unresolved questions. |
| verification | Optional object mapping previous artifact paths to verified, stale or inconclusive. Use only with --verify. |

Include all planned text reports. In diagram mode, all sections without a diagram route share `reports/analysis-notes.md` at the output root. The manifest records the sections covered per component. A later diagram-mode run that saves this path archives the previous managed version under the usual history rules. Scoped verification can give the shared report a verdict when the selected scope covers all of its components. The helper adds report links to the applicable diagrams actually saved, preferring rendered PNG or SVG. For a missing rendering emit the Mermaid fallback at the path given by the plan and record why rendering failed. Use `--keep-source` to retain the matching Mermaid source for a successful PNG or SVG. For inapplicable diagrams omit the file and explain. Text and table modes omit Mermaid blocks and diagram files. Older unrelated outputs remain indexed.

Ownership comes from a recognized manifest and stored content digests. An existing directory with no manifest confers no ownership over its files. Invalid or incompatible manifests block the save and can be restored from known-good history. Edited or manual collisions abort the save without overwriting files. Regenerating a managed artifact archives the old version under `history/<unique-run>/<original-path>`. Unrelated reports retain their bytes and generation and verification metadata. The helper serializes its writers, publishes individual writes atomically and attempts rollback on ordinary failures. If execution is interrupted, use the retained originals and report the interrupted state.

A Git revision or status fingerprint change can mark artifacts potentially outdated. The root manifest records component identities, source paths, Git revisions, component generation times, requested and actual diagram formats, rendering status, evidence paths, limitations, and verification. Saved artifacts carry per-file source fingerprints, profile and verification verdict. Non-Git fingerprints track previously referenced paths. Verification examines source anew and can detect changes that fingerprints miss. New generation is pending separate verification. The index records generation-time status and `--list` recalculates known freshness.

Existing artifacts from retired selectors remain in the registry with their evidence and history. `--refresh` selects only supported standard sections. When it replaces shared analysis notes that covered a retired section, the previous complete report is archived under the normal history rules.

## Copy previous outputs

Recognize existing component-local documentation and report it without moving it. Treat an existing centralized `system/` in a non-frontend-only workspace as legacy. Retain its files and mark its status. Run `$project-insight --migrate --dry-run` to preview paths and conflicts without writing. Run `$project-insight --migrate` to copy documentation under the centralized root. Keep existing central IDs and reuse unambiguous legacy IDs for unregistered components. Keep the original registries and history, copy protected conflicts to history, and rebase links and evidence for active copies. If a legacy registry is invalid, leave the source in place for manual review. Deleting original directories requires explicit authorization and is outside the copy workflow.
