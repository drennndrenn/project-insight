# Output and preservation

Resolve and save to the active workspace, default project-insight/. Never write output directly. The helper recognizes only planned report and diagram destinations, plus its index and metadata. It creates trace, diagrams and history directories only when needed. For --list read inventory without writing. With --no-save deliver in chat. On no-save verification or refresh, --output selects the prior documentation to read.

Send the save envelope described in command routing. Fields after the same action command/cwd/workspace are:

| Key | Value |
| --- | --- |
| project_name | Evidence-backed name when available, otherwise root folder fallback |
| artifacts | Object keyed by planned relative paths, with UTF-8 content strings. PNG uses an object with base64. |
| evidence | Claim records described in evidence-and-validation.md |
| limitations, questions | Arrays of nonempty strings. Record omitted diagrams, topology/format limits and unresolved questions. |
| verification | Optional object mapping previous artifact paths to verified, stale or inconclusive. Use only with --verify. |

Include all planned text reports. For a missing rendering emit the Mermaid fallback at the path given by the plan. For inapplicable diagrams omit the file and explain. For --text or --table omit Mermaid blocks and diagram files. For --diagram emit no full reports. Older unrelated outputs can remain indexed across any mode.

Ownership comes from a recognized manifest and stored content digests. Edited or manual collisions abort the save without overwriting files. Report the path and use a separate authorized destination if needed. A scoped or different-audience generation archives replaced managed content. Originals and metadata are archived under history/<unique-run>/<original-path>; inventories retain unrelated records. The helper serializes its writers, publishes individual writes atomically and attempts rollback on ordinary failures. If execution is interrupted, use the retained originals and report the interrupted state. Do not automatically force a write over changed files.

A Git revision or status fingerprint change can mark artifacts potentially outdated. Saved artifacts carry per-file source fingerprints, profile and verification verdict. Non-Git fingerprints only track previously referenced paths. Verification examines source anew and can detect new behavior that fingerprints could miss. The initial generation is pending separate verification. The index records status at generation, while --list recalculates known freshness on demand.
