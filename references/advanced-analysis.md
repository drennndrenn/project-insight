# Targeted and history-dependent analysis

Resolve these selectors through the same workspace registry and save plan as standard reports. Scope by workspace-relative source path or registered component ID. Use the selected component's Git context for source evidence and the centralized output for artifacts.

## Trace

Start with focused terms, routes, domain vocabulary, entry points, tests or docs. Follow actual functions, classes, calls, conditions, validation, storage, external messages, error paths and final output. Use a representative sequence or flow diagram. If the feature is not identifiable, report the searched areas and uncertainty and omit speculative diagrams. Use the slugged path from the helper to preserve prior traces.

## Changes

Use read-only Git status and staged/unstaged diffs with `--no-ext-diff --no-textconv`, and inspect relevant untracked source selectively. In a multi-repository workspace use each component's Git context and keep paths relative to the workspace in reports and evidence. Honor scope and exclusions for file content, especially untracked data and diffs that might expose secrets. Attribute staged, unstaged and untracked parts. Explain components, behavior, architecture and data changes only where traceable. Never commit, revert or stash.

## Compare

Resolve both local commit IDs in the relevant component repository before analysis. Use a two-endpoint comparison (`git diff A B`, not a merge-base diff), object-backed path listings and targeted blob inspection with pinned SHA IDs. Disable external diff and text conversion. Identify architecture, tools, features, APIs, schema, dependencies and data flow changes with relevant evidence from each revision. Record the pinned revision in historical evidence entries. Never fetch, check out or reset. Treat links and submodule pointers as boundaries.

## Verify

Read managed artifacts and their evidence and generation metadata from the selected output. Compare their claims, citations and diagrams with current source, scoped if requested. Look for missing evidence, altered or removed implementation, changed dependencies and inconsistent diagram relationships. Fingerprints triage candidates, but verification requires semantic checks. Historical comparisons retain their pinned context. Write only the verification report and shared metadata. Record verified, stale or inconclusive for each actually assessed artifact. Existing generated reports and diagrams remain untouched. If no prior files exist, record that fact.
