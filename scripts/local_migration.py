"""Copy recognized project documentation into the workspace output safely."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path, PurePosixPath
import re
from urllib.parse import quote, unquote, urlsplit
import uuid

from artifacts import apply_output, index_bytes, managed_prior
from command import VERSION, path_parts
from workspace import (
    EVIDENCE, INDEX, MANIFEST, OWNER, digest, freshness, inventory, json_bytes,
    linked, registry_metadata, safe_join, secret_guard, within,
)


ARTIFACT = re.compile(
    r"(?:reports/[^/]+\.md|diagrams/(?:traces/[^/]+/)?[^/]+\.(?:mmd|drawio|svg|png)|"
    r"traces/[^/]+/(?:report\.md|flow(?:-\d+)?\.(?:mmd|drawio|svg|png)))\Z"
)
LOCAL_LINK = re.compile(r"(\]\(\s*)(<[^>\r\n]+>|[^\s)]+)|(^[ \t]*\[[^\]\r\n]+\]:[ \t]*)(<[^>\r\n]+>|[^\s]+)", re.M)
TEXT_SUFFIXES = {".md", ".txt", ".mmd", ".drawio", ".svg", ".json"}


def active_artifact(path):
    if ARTIFACT.fullmatch(path):
        return path
    suffix = path.partition("/")[2]
    return suffix if ARTIFACT.fullmatch(suffix) else None


def legacy_files(source):
    """Read regular documentation artifacts and prior history without following links."""
    for directory, folders, filenames in os.walk(source, followlinks=False):
        parent = Path(directory)
        folders[:] = sorted(name for name in folders if not name.startswith(".") and not linked(parent / name))
        for name in sorted(filenames):
            loc = parent / name
            if linked(loc) or not loc.is_file() or name.startswith("."):
                continue
            relative = loc.relative_to(source).as_posix()
            if loc.suffix.lower() not in TEXT_SUFFIXES | {".png"}:
                continue
            if loc.suffix.lower() == ".json" and name not in {MANIFEST, Path(EVIDENCE).name}:
                continue
            path_parts(relative)
            yield relative, loc


def selector_base(components, source):
    """Use the most specific discovered owner of the legacy directory."""
    owners = [
        (len(path_parts(entry["path"], dot=True)), entry)
        for entry in components
        if entry.get("available", True) and within(PurePosixPath(entry["path"]), PurePosixPath(source))
    ]
    return max(owners, key=lambda entry: entry[0])[1] if owners else None


def add_prefix(base, relative):
    if not isinstance(relative, str):
        raise ValueError("A legacy source reference must be workspace-relative.")
    parent = PurePosixPath(base)
    path = PurePosixPath(*path_parts(relative, dot=True))
    return (path if within(parent, path) else parent / path).as_posix()


def legacy_workspace(root, source, manifest):
    configured = manifest.get("workspace", {}).get("output")
    if manifest.get("registry_schema"):
        parts = path_parts(configured)
        relative = source.relative_to(root).parts
        if len(relative) <= len(parts) or relative[-len(parts):] != tuple(parts):
            raise ValueError("The legacy destination does not match its recorded output path.")
        return PurePosixPath(*relative[:-len(parts)])
    return PurePosixPath(source.parent.relative_to(root).as_posix())


def legacy_ids(root, sources):
    identities = {}
    for relative in sources:
        try:
            source = safe_join(root, relative)
            manifest, _ = inventory(source)
            base = legacy_workspace(root, source, manifest)
        except (ValueError, OSError):
            continue
        for entry in manifest.get("components", []):
            path = (base / entry["path"]).as_posix()
            identities.setdefault(os.path.normcase(path), set()).add(entry["id"])
    return {path: next(iter(ids)) for path, ids in identities.items() if len(ids) == 1}


def rewrite_markdown(blob, root, source, target, mapping):
    def update(link):
        prefix, label = (link.group(1), link.group(2)) if link.group(1) else (link.group(3), link.group(4))
        angles = label.startswith("<") and label.endswith(">")
        url = label[1:-1] if angles else label
        try:
            parsed = urlsplit(url)
        except ValueError:
            return link.group()
        if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith(("/", "\\")):
            return link.group()
        loc = (source.parent / unquote(parsed.path)).resolve()
        if not within(root, loc):
            return link.group()
        dest = mapping.get(loc, loc)
        rebased = quote(Path(os.path.relpath(dest, target.parent)).as_posix(), safe="/")
        if parsed.query:
            rebased += "?" + parsed.query
        if parsed.fragment:
            rebased += "#" + parsed.fragment
        return prefix + (f"<{rebased}>" if angles else rebased)

    return LOCAL_LINK.sub(update, blob.decode("utf-8")).encode()


def queue_file(output, changes, relative, blob):
    """Reserve only absent paths, with a no-op for identical previous copies."""
    target = safe_join(output, relative)
    if relative in changes:
        return "same" if changes[relative] == blob else "conflict"
    if target.exists():
        return "same" if target.is_file() and target.read_bytes() == blob else "conflict"
    if any(item.exists() and not item.is_dir() for item in target.parents if within(output, item)):
        return "conflict"
    changes[relative] = blob
    return "copy"


def source_metadata(metadata, component, base, origin, raw_digest, blob):
    entry = dict(metadata)
    if metadata.get("component"):
        entry["migration_component"] = metadata["component"]
    entry["component"] = component["id"]
    if "sections_by_component" in entry:
        sections = dict.fromkeys(
            section for covered in entry["sections_by_component"].values() for section in covered
        )
        entry["sections_by_component"] = {component["id"]: list(sections)}
    entry["digest"] = digest(blob)
    entry["migration_origin"] = origin
    entry["migration_digest"] = raw_digest
    entry["verification"] = "migrated; verification pending"
    entry["sources"] = {add_prefix(base, ref): fingerprint
                        for ref, fingerprint in metadata.get("sources", {}).items()}
    profile = dict(metadata.get("profile", {}))
    profile["scope"] = add_prefix(base, profile.get("scope", "."))
    entry["profile"] = profile
    if artifact_suffix := Path(origin).suffix[1:]:
        if artifact_suffix != "md":
            entry["artifact_format"] = "mermaid" if artifact_suffix == "mmd" else artifact_suffix
            entry["rendering_status"] = "migrated; not re-rendered"
    return entry


def migrated_registry(source_manifest, source_files, blobs, mapped, base, key, additions):
    for relative, value in blobs.items():
        if not (relative == EVIDENCE or relative.endswith("/" + EVIDENCE)) or relative.startswith("history/"):
            continue
        metadata = source_files.get(relative, {})
        if digest(value) != metadata.get("digest"):
            # A hand-edited registry is preserved in the history snapshot.
            continue
        try:
            registry = json.loads(value)
        except ValueError:
            continue  # The original registry is still in the copied snapshot.
        if not isinstance(registry, dict) or not isinstance(registry.get("entries"), list):
            continue
        for position, old in enumerate(registry["entries"]):
            if not isinstance(old, dict) or not isinstance(old.get("artifacts"), list):
                continue
            targets = {}
            for path in old.get("artifacts", []):
                if isinstance(path, str) and path in mapped:
                    artifact, evidence = mapped[path]
                    targets.setdefault(evidence, []).append(artifact)
            for evidence, artifacts in targets.items():
                record = {**old, "artifacts": artifacts,
                          "id": f"legacy:{key}:{relative}:{old.get('id', position)}",
                          "run": f"legacy:{key}:{old.get('run', source_manifest.get('run', 'unknown'))}"}
                if old.get("path"):
                    try:
                        record["path"] = add_prefix(base, old["path"])
                    except ValueError:
                        continue
                additions.setdefault(evidence, []).append(record)


def collect_source(context, relative_source, changes, ownership, manuals, additions, notices):
    root, output = context["root"], context["output"]
    source = safe_join(root, relative_source)
    if source == output or within(output, source) or within(source, output):
        raise ValueError("Migration source and destination must be separate documentation directories.")
    try:
        source_manifest, source_files = inventory(source)
        base = legacy_workspace(root, source, source_manifest)
    except (ValueError, OSError) as error:
        notices.append(f"{relative_source}: unreadable registry, source preserved. {error}")
        return
    if not source_manifest:
        notices.append(f"{relative_source}: no recognized manifest, source preserved for manual review.")
        return
    blobs = {}
    for relative, path in legacy_files(source):
        try:
            value = path.read_bytes()
            if path.suffix.lower() in TEXT_SUFFIXES:
                secret_guard(value.decode("utf-8"))
        except (UnicodeError, ValueError):
            notices.append(f"{relative_source}/{relative}: skipped unreadable or sensitive documentation.")
            continue
        blobs[relative] = value
    source_key = digest(relative_source.encode())[:12]
    snapshot = digest(json_bytes([[path, digest(value)] for path, value in blobs.items()]))[:12]
    archive = f"history/legacy-{source_key}-{snapshot}"
    old_components = source_manifest.get("components", [])
    owners = {}
    destinations = {}
    pending = {}
    occupied_names = {name.casefold() for name in changes}
    already_present = set()
    for relative, blob in blobs.items():
        canonical = active_artifact(relative) if not relative.startswith("history/") else None
        if canonical is None:
            destinations[relative] = f"{archive}/{relative}"
            continue
        old_id = source_files.get(relative, {}).get("component")
        folder = relative.partition("/")[0] if canonical != relative else ""
        candidates = [item for item in old_components if item["id"] == old_id or item["prefix"] == folder]
        component = selector_base(context["components"], (base / candidates[0]["path"]).as_posix()) if len(candidates) == 1 else None
        if not candidates:
            component = selector_base(context["components"], base.as_posix())
        if len(candidates) > 1 and context["classification"] == "frontend-only":
            component = selector_base(context["components"], (base / candidates[0]["path"]).as_posix())
        if component is None:
            destinations[relative] = f"{archive}/{relative}"
            notices.append(f"{relative_source}/{relative}: no unique component owner; copied to history.")
            continue
        owners[relative] = component
        folder = component["prefix"]
        destination = f"{folder}/{canonical}" if folder else canonical
        target = safe_join(output, destination)
        origin = f"{relative_source}/{relative}"
        prior = ownership.get(destination) or manuals.get(destination) or {}
        if (prior.get("migration_origin") == origin and prior.get("migration_digest") == digest(blob)
                and target.is_file() and digest(target.read_bytes()) == prior.get("digest")):
            destinations[relative] = destination
            already_present.add(relative)
        elif target.exists() or destination.casefold() in occupied_names:
            destinations[relative] = f"{archive}/{relative}"
            notices.append(f"Collision at {destination}. Legacy copy kept at {destinations[relative]}.")
        else:
            destinations[relative] = pending[relative] = destination
            occupied_names.add(destination.casefold())
    mapping = {safe_join(source, rel): safe_join(output, dest) for rel, dest in destinations.items()}
    mapped = {}
    for relative, destination in destinations.items():
        if relative in already_present:
            mapped[relative] = (destination, owners[relative]["evidence_path"])
            continue
        original = blobs[relative]
        blob = original
        if relative in pending and relative.endswith(".md"):
            blob = rewrite_markdown(blob, root, safe_join(source, relative), safe_join(output, destination), mapping)
        result = queue_file(output, changes, destination, blob)
        if result == "conflict":
            notices.append(f"Protected archive collision at {destination}; original preserved.")
            continue
        if relative not in pending:
            continue
        component = owners[relative]
        mapped[relative] = (destination, component["evidence_path"])
        prior = source_files.get(relative, {})
        if prior.get("digest") == digest(original) and prior.get("section") != "metadata":
            ownership[destination] = source_metadata(prior, component, base, f"{relative_source}/{relative}", digest(original), blob)
            ownership[destination]["evidence"] = component["evidence_path"]
        else:
            manuals[destination] = source_metadata(
                {"section": "manual"}, component, base, f"{relative_source}/{relative}", digest(original), blob,
            )
            if blob != original:
                exact = f"{archive}/{relative}"
                if queue_file(output, changes, exact, original) == "conflict":
                    notices.append(f"Protected archive collision at {exact}; original preserved.")
    migrated_registry(source_manifest, source_files, blobs, mapped, base, source_key, additions)


def migrate(context, data, files, dry_run):
    root, output = context["root"], context["output"]
    components = context["components"]
    classification = context["classification"]
    ownership = {rel: dict(entry) for rel, entry in files.items()}
    manuals = dict(data.get("manual_artifacts", {}))
    changes, additions = {}, {}
    notices = list(context.get("limitations", []))
    for relative_source in context["legacy_outputs"]:
        collect_source(context, relative_source, changes, ownership, manuals, additions, notices)
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
    originals = dict.fromkeys(changes)
    for relative, records in additions.items():
        old = managed_prior(output, ownership, relative)
        saved = json.loads(old)["entries"] if old else []
        previous = {item["id"] for item in saved}
        new = [record for record in records if record["id"] not in previous]
        if not new:
            continue
        changes[relative] = json_bytes({"schema": 1, "entries": saved + new})
        originals[relative] = old
        ownership[relative] = {"section": "metadata", "timestamp": stamp, "run": run,
                               "digest": digest(changes[relative])}
    legacy_system = context.get("legacy_system", False)
    needs_marking = bool(data) and legacy_system and not data.get("legacy_system")
    if changes or needs_marking:
        statuses = freshness(
            root, output, files, context["git"], component_git=context.get("component_git", {}),
            legacy_system=legacy_system,
        )
        for relative in changes.keys() & ownership.keys():
            if ownership[relative]["section"] != "metadata":
                statuses[relative] = "migrated; verification pending"
        for relative, metadata in manuals.items():
            path = safe_join(output, relative)
            statuses[relative] = ("migrated manual (protected)" if relative in changes else
                                  "missing" if not path.is_file() else
                                  "migrated manual (protected)" if digest(path.read_bytes()) == metadata["digest"] else
                                  "manually changed")
        index_metadata = {**ownership, **manuals}
        project = data.get("project_name", root.name)
        previous_components = {item["id"]: item for item in data.get("components", [])}
        components = [dict(component) for component in components]
        for component in components:
            component["git"] = context.get("component_git", {}).get(component["id"])
            prior = previous_components.get(component["id"], {}).get("generation_timestamp")
            dates = [meta["timestamp"] for meta in ownership.values()
                     if meta.get("component") == component["id"] and isinstance(meta.get("timestamp"), str)]
            if prior or dates:
                component["generation_timestamp"] = max(dates + [prior] if prior else dates)
        originals[INDEX] = managed_prior(output, ownership, INDEX)
        changes[INDEX] = index_bytes(
            project, stamp, {"scope": "."}, index_metadata, statuses, notices, components, classification,
        )
        ownership[INDEX] = {"section": "metadata", "timestamp": stamp, "run": run,
                            "digest": digest(changes[INDEX])}
        manifest = {
            **data, "owner": OWNER, "skill_version": VERSION, "project_name": project,
            **registry_metadata(root, output, data, project, run, stamp, ["migrate"], "."),
            "classification": classification,
            "components": components, "generation_timestamp": stamp, "legacy_system": legacy_system,
            "run": run, "files": ownership, "manual_artifacts": manuals,
            "generated_paths": sorted({*ownership, *manuals, MANIFEST}),
            "verification_status": statuses,
            "migration_sources": sorted(set(data.get("migration_sources", [])) | set(context["legacy_outputs"])),
            "known_limitations": list(dict.fromkeys(data.get("known_limitations", []) + notices)),
        }
        changes[MANIFEST] = json_bytes(manifest)
        for relative in (INDEX, MANIFEST, *additions):
            if relative in changes:
                secret_guard(changes[relative].decode())
    archived = []
    if changes and not dry_run:
        prior = safe_join(output, MANIFEST).read_bytes() if data else None
        archived = apply_output(output, changes, originals, prior, run)
    return {
        "workspace": str(root), "output_path": str(output), "dry_run": dry_run, "routing": context["routing"],
        "legacy_outputs": context["legacy_outputs"],
        "planned": sorted(changes), "written": [] if dry_run else sorted(changes),
        "archived": archived, "limitations": notices,
    }
