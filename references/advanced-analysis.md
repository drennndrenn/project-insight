# Tracing and documentation verification

Resolve these selectors through the same workspace registry and save plan as standard reports. Use the centralized output for artifacts and honor the workspace and source safety rules.

## Trace

`--trace` takes one feature, process, or function. Search for entry points or definitions using the target name, route, domain terms, or nearby tests and configuration. With no `--scope`, search across the resolved workspace. A workspace-relative file, directory, or registered component narrows where the trace starts. Follow relevant calls into other files and components inside the workspace when the outcome depends on them. Honor exclusions throughout.

If multiple plausible targets remain, list their workspace-relative paths and symbols and ask which to trace before drafting or saving. Offer a scoped command for each plausible match. If no target can be established, report what you searched and what remains unknown. Omit diagrams for unverified paths.

- For a named function, start at its definition. Follow relevant calls, conditions, returns, errors and side effects. Include the caller only where it explains the function's inputs or how its result is handled. Leave unrelated definitions out.
- For a feature or process, start with the evidenced trigger, such as a UI action, route, incoming event, or scheduled task. Follow validation, authorization, transformations, storage and outbound calls to the observable outcome. If work is queued, explain the immediate response and follow the registered worker when it determines the final outcome.
- Trace the main path and branches that materially change the result. `--depth=deep` expands the implementation details, failure branches, and relevant edge cases. At an external service, identify the evidenced request, response, and failure handling. Mark unavailable implementation or runtime evidence as unknown.

Record the selected target, starting source, ordered steps with source locators, alternate outcomes, and evidence gaps. Use one evidence pass for the report and representative sequence or flow diagram. Label cross-component handoffs with the data or event and cite both ends where visible. Use the helper's existing component and trace paths. Explain the relevant segment and handoffs in each component report. If the helper requires a report for a selected component where you find no relevant path, record that scope result and omit its diagram.

## Verify

Read managed artifacts and their evidence and generation metadata from the selected output. Compare their claims, citations and diagrams with current source, scoped if requested. Look for missing evidence, altered or removed implementation, changed dependencies and inconsistent diagram relationships. Fingerprints triage candidates, but verification requires semantic checks. For saved historical comparisons, assess claims in their recorded revisions using available local Git objects. If a required snapshot is unavailable, mark the affected verification inconclusive. Write only the verification report and shared metadata. Record verified, stale or inconclusive for each actually assessed artifact. Existing generated reports and diagrams remain untouched. If no prior files exist, record that fact.
