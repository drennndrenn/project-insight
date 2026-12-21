"""Validate the evidence-backed workspace census and plan component artifacts."""

import os
from pathlib import Path
import re
import unicodedata

from command import ANALYSIS_NOTES, RESERVED, routes
from workspace import (
    DEFAULT_OUTPUT, EVIDENCE, EXCLUDED, KINDS, RESERVED_IDS, digest, generated_path,
    inventory, linked, managed_root, repo_root, safe_join, source_path, within,
)


def base_id(name):
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", folded).strip("-_")[:62]
    if not value or value.upper() in RESERVED or value.casefold() in RESERVED_IDS:
        return "component"
    return value


def describe(root, output, submitted, prior, excludes, preferred_ids=None):
    """Assign portable IDs to reviewed component roots; never infer roles from names."""
    if submitted is not None and (not isinstance(submitted, list) or not submitted):
        raise ValueError("Provide the discovered components as a nonempty array.")
    existing = {os.path.normcase(item["path"]): item for item in prior}
    reserved = {item["id"].casefold() for item in prior}
    by_path = {}
    reviewed = set()
    for item in submitted or ([] if prior else [{"path": ".", "name": root.name, "kind": "unknown", "evidence": []}]):
        if not isinstance(item, dict) or set(item) - {"path", "kind", "name", "evidence"}:
            raise ValueError("Component census entries require path, kind, name and evidence.")
        target = safe_join(root, item.get("path"), dot=True)
        relative = target.relative_to(root).as_posix()
        key = os.path.normcase(relative)
        kind, name, evidence = item.get("kind"), item.get("name"), item.get("evidence", [])
        if not target.is_dir() or generated_path(root, output, target):
            raise ValueError(f"Component {relative} must be an accessible source directory.")
        if key in reviewed:
            raise ValueError(f"Duplicate component source path {relative}.")
        reviewed.add(key)
        if kind not in KINDS or not isinstance(name, str) or not name.strip() or any(ord(c) < 32 for c in name):
            raise ValueError(f"Component {relative} needs a supported kind and a display name.")
        if not isinstance(evidence, list) or (kind != "unknown" and not evidence):
            raise ValueError(f"Component {relative} needs source evidence for its classification.")
        locators = []
        for locator in evidence:
            path = source_path(root, output, locator, excludes)
            if not path.is_file() or not within(target, path):
                raise ValueError(f"Classification evidence must be a file inside component {relative}.")
            locators.append(path.relative_to(root).as_posix())
        previous = existing.get(key, {})
        if previous and kind == "unknown" and previous["kind"] != "unknown":
            continue
        by_path[key] = {
            "path": relative, "name": name.strip(), "kind": kind, "evidence": sorted(set(locators)),
        }
    by_name = {}
    for key, item in by_path.items():
        candidate = (preferred_ids or {}).get(key) or base_id(item["name"].lower())
        by_name.setdefault(candidate.casefold(), []).append((key, candidate))
    for group in by_name.values():
        for key, candidate in sorted(group):
            if key in existing:
                item_id = existing[key]["id"]
            else:
                item_id = candidate
                path = by_path[key]["path"]
                if len(group) > 1 or candidate.casefold() in reserved:
                    item_id = f"{candidate[:62]}-{digest(path.encode())[:12]}"
                if item_id.casefold() in reserved:
                    raise ValueError(f"Component identifier collision at {path}.")
                reserved.add(item_id.casefold())
            by_path[key]["id"] = item_id
    registered = {**existing, **by_path}
    components = []
    for key, item in sorted(registered.items()):
        target = safe_join(root, item["path"], dot=True)
        fallback = key == "." and item["kind"] == "unknown" and not item["evidence"] and len(registered) > 1
        available = target.is_dir() and not fallback and not generated_path(root, output, target)
        repo = repo_root(target) if available else None
        components.append({**item, "available": available,
                           "git_root": repo.relative_to(root).as_posix() if repo and within(root, repo) else None})
    active = [item for item in components if item["available"]]
    kinds = {item["kind"] for item in active}
    if "full-stack" in kinds or {"frontend", "backend"} <= kinds:
        classification = "full-stack"
    elif "backend" in kinds:
        classification = "backend-only" if "unknown" not in kinds else "backend with unclassified components"
    elif "frontend" in kinds and "unknown" not in kinds:
        classification = "frontend-only"
    else:
        classification = "unknown" if not kinds or "unknown" in kinds else "supporting components"
    for item in active:
        if classification == "frontend-only":
            item["prefix"] = "system"
        elif len(active) == 1 and item["kind"] == "unknown" and item.get("prefix", "") == "":
            item["prefix"] = ""
        else:
            item["prefix"] = item["id"]
        item["evidence_path"] = prefix(item["prefix"], EVIDENCE)
    return classification, components


def prefix(base, path):
    return f"{base}/{path}" if base else path


def targets(root, scope, components, classification):
    matching = [item for item in components if item.get("available", True) and (
        within(scope, root / item["path"]) or within(root / item["path"], scope))]
    containing = [item for item in matching if within(root / item["path"], scope)]
    enclosing = max(containing, key=lambda item: len((root / item["path"]).parts), default=None)
    matching = [item for item in matching if item is enclosing or within(scope, root / item["path"])]
    if not matching:
        return []
    if classification == "frontend-only":
        # A single view covers the frontend workspace; constituent components remain in the manifest.
        return [{**matching[0], "id": "system", "name": "Frontend workspace",
                 "members": [item["id"] for item in matching], "path": scope.relative_to(root).as_posix()}]
    return matching


def plan_for(parsed, files, selected):
    all_routes, groups = {}, {}
    for item in selected:
        base = item["prefix"]
        own = {rel.removeprefix(base + "/") if base else rel: meta
               for rel, meta in files.items()
               if (base and rel.startswith(base + "/")) or (not base and meta.get("component") in {None, item["id"]})}
        command = parsed
        if "unavailable_git" in item:
            sections = [s for s in parsed["sections"] if s not in item["unavailable_git"]]
            if not sections:
                continue
            command = {**parsed, "sections": sections}
        prior_note_sections = [
            section
            for meta in files.values()
            for section in meta.get("sections_by_component", {}).get(item["id"], [])
        ] if not command["sections"] else ()
        plan = routes(command, own, prior_note_sections)
        for route in plan.values():
            if route["report"] and route["report"] != ANALYSIS_NOTES:
                route["report"] = prefix(base, route["report"])
            for diagram in route["diagrams"]:
                for key in ("requested", "fallback"):
                    if diagram[key]:
                        diagram[key] = prefix(base, diagram[key])
        groups[item["id"]] = {**item, "plan": plan}
        for section, route in plan.items():
            key = section if len(selected) == 1 else f"{section}:{item['id']}"
            all_routes[key] = {**route, "section": section, "component": item["id"],
                               "evidence_path": item["evidence_path"]}
    return all_routes, groups


def legacy_roots(root, output, components, *, discover=False):
    """Find component-local outputs without walking generated directories or linked trees."""
    found = set()
    starts = [root / item["path"] for item in components if item.get("available", True)]
    if discover:
        starts = [root]
    visited = set()
    for start in starts:
        pending = [start]
        while pending:
            parent = pending.pop()
            if parent in visited:
                continue
            visited.add(parent)
            for child in parent.iterdir():
                if child == output or linked(child) or not child.is_dir():
                    continue
                if managed_root(child):
                    if parent == root:
                        continue  # The default or another workspace-level output, never a component duplicate.
                    relative = child.relative_to(root).as_posix()
                    try:
                        data, _ = inventory(child)
                    except (ValueError, OSError):
                        found.add(relative)
                        continue
                    if data.get("workspace", {}).get("output") != relative:
                        found.add(relative)
                elif parent != root and child.name.casefold() == DEFAULT_OUTPUT:
                    found.add(child.relative_to(root).as_posix())
                elif not child.name.startswith(".") and child.name.lower() not in EXCLUDED:
                    pending.append(child)
    return sorted(found)
