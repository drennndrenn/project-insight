"""Validate the evidence-backed workspace census and plan component artifacts."""

from pathlib import Path
import re
import unicodedata

from command import RESERVED, routes
from workspace import EVIDENCE, EXCLUDED, digest, git_text, linked, managed_root, safe_join, source_path, within

KINDS = {"frontend", "backend", "full-stack", "shared", "infrastructure", "unknown"}
ID = re.compile(r"[a-zA-Z0-9_-]{1,80}\Z")
RESERVED_IDS = {"system", "reports", "diagrams", "evidence", "traces", "history"}


def base_id(name):
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    value = re.sub(r"[^a-zA-Z0-9_-]+", "-", folded).strip("-_")[:62]
    if not value or value.upper() in RESERVED or value.casefold() in RESERVED_IDS:
        return "component"
    return value


def describe(root, output, submitted, prior, excludes):
    """Assign portable IDs to reviewed component roots; never infer roles from names."""
    if submitted is None:
        submitted = [{"path": ".", "name": root.name, "kind": "unknown", "evidence": []}]
    if not isinstance(submitted, list) or not submitted:
        raise ValueError("Provide the discovered components as a nonempty array.")
    existing = {item.get("path"): item.get("id") for item in prior if isinstance(item, dict)}
    reserved = {item.casefold() for item in existing.values() if isinstance(item, str) and ID.fullmatch(item)}
    by_path = {}
    for item in submitted:
        if not isinstance(item, dict) or set(item) - {"path", "kind", "name", "evidence"}:
            raise ValueError("Component census entries require path, kind, name and evidence.")
        target = safe_join(root, item.get("path"), dot=True)
        relative = target.relative_to(root).as_posix()
        kind, name, evidence = item.get("kind"), item.get("name"), item.get("evidence", [])
        if not target.is_dir() or within(output, target) or any(
            part.lower() in EXCLUDED for part in target.relative_to(root).parts
        ):
            raise ValueError(f"Component {relative} must be an accessible source directory.")
        if relative in by_path:
            raise ValueError(f"Duplicate component source path {relative}.")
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
        git_root = git_text(target, "rev-parse", "--show-toplevel")
        repo = Path(git_root).resolve() if git_root else None
        by_path[relative] = {
            "path": relative, "name": name.strip(), "kind": kind, "evidence": sorted(set(locators)),
            "git_root": repo.relative_to(root).as_posix() if repo and within(root, repo) else None,
        }
    by_name = {}
    for item in by_path.values():
        path = item["path"]
        candidate = base_id(Path(path).name if path != "." else item["name"])
        by_name.setdefault(candidate.casefold(), []).append((path, candidate))
    for group in by_name.values():
        for path, candidate in sorted(group):
            prior_id = existing.get(path)
            if isinstance(prior_id, str) and ID.fullmatch(prior_id) and prior_id.casefold() not in RESERVED_IDS:
                item_id = prior_id
            else:
                item_id = candidate
                if len(group) > 1 or candidate.casefold() in reserved:
                    item_id = f"{candidate}-{digest(path.encode())[:12]}"
                if item_id.casefold() in reserved:
                    raise ValueError(f"Component identifier collision at {path}.")
                reserved.add(item_id.casefold())
            by_path[path]["id"] = item_id
    components = [by_path[path] for path in sorted(by_path)]
    kinds = {item["kind"] for item in components}
    if "full-stack" in kinds or {"frontend", "backend"} <= kinds:
        classification = "full-stack"
    elif "backend" in kinds:
        classification = "backend-only" if "unknown" not in kinds else "backend with unclassified components"
    elif "frontend" in kinds and "unknown" not in kinds:
        classification = "frontend-only"
    else:
        classification = "unknown" if "unknown" in kinds else "supporting components"
    for item in components:
        item["prefix"] = item["id"]
        if classification == "frontend-only":
            item["prefix"] = "system"
        elif len(components) == 1 and item["kind"] == "unknown":
            item["prefix"] = ""
        item["evidence_path"] = prefix(item["prefix"], EVIDENCE)
    return classification, components


def prefix(base, path):
    return f"{base}/{path}" if base else path


def targets(root, scope, components, classification):
    matching = [item for item in components if within(scope, root / item["path"])
                or within(root / item["path"], scope)]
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
        plan = routes(command, own)
        for route in plan.values():
            if route["report"]:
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
    """Check component destinations, with recursive manifest discovery only for migration."""
    found = set()
    starts = [root / item["path"] for item in components]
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
                    found.add(child.relative_to(root).as_posix())
                elif discover and not child.name.startswith(".") and child.name.lower() not in EXCLUDED:
                    pending.append(child)
    return sorted(found)
