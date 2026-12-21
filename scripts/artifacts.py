"""Artifact validation, evidence registration and output preservation."""

import base64
from datetime import datetime, timezone
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import struct
import tempfile
import uuid
from xml.etree import ElementTree
import zlib
from urllib.parse import quote

from command import ANALYSIS_NOTES, VERSION, path_parts
from workspace import (
    EVIDENCE, INDEX, MANIFEST, OWNER, artifact_git, digest, file_digest, freshness, json_bytes,
    read_json, registry_metadata, safe_join, secret_guard, source_path,
)

STATUS = {"VERIFIED", "INFERRED", "UNKNOWN", "NOT APPLICABLE"}
VERDICTS = {"verified", "stale", "inconclusive"}
MERMAID = re.compile(
    r"(?:flowchart|graph|sequenceDiagram|erDiagram|classDiagram(?:-v2)?|"
    r"stateDiagram(?:-v2)?|C4Context|C4Container|C4Component|C4Dynamic|C4Deployment)\b"
)
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def list_strings(value, name):
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise ValueError(f"{name} must be an array of nonempty strings.")
    return value


def xml(blob):
    if re.search(rb"<!\s*(?:DOCTYPE|ENTITY)", blob, re.IGNORECASE):
        raise ValueError("Diagram XML must not declare document types or entities.")
    try:
        return ElementTree.fromstring(blob)
    except ElementTree.ParseError as error:
        raise ValueError("Diagram XML is malformed.") from error


def validate_png(blob):
    if not blob.startswith(PNG_MAGIC):
        raise ValueError("Invalid rendered PNG signature.")
    offset, pixels = len(PNG_MAGIC), 0
    image = zlib.decompressobj()
    while offset + 12 <= len(blob):
        size, kind = struct.unpack_from(">I4s", blob, offset)
        stop = offset + 12 + size
        if stop > len(blob):
            break
        data = blob[offset + 8:stop - 4]
        if zlib.crc32(kind + data) != struct.unpack_from(">I", blob, stop - 4)[0]:
            break
        if offset == len(PNG_MAGIC):
            if kind != b"IHDR" or size != 13 or not all(struct.unpack_from(">II", data)):
                break
        if kind == b"IDAT":
            try:
                while data:
                    pixels += len(image.decompress(data, 1024 * 1024))
                    if pixels > 128 * 1024 * 1024 or image.unused_data:
                        raise ValueError("Invalid or oversized rendered PNG image data.")
                    data = image.unconsumed_tail
            except zlib.error as error:
                raise ValueError("Invalid rendered PNG compression.") from error
        if kind == b"IEND" and size == 0 and stop == len(blob) and pixels and image.eof:
            return
        offset = stop
    raise ValueError("Invalid or empty rendered PNG data.")


def artifact_blob(relative, content, mode):
    suffix = Path(relative).suffix
    if suffix == ".png":
        if not isinstance(content, dict) or set(content) != {"base64"} or not isinstance(content["base64"], str):
            raise ValueError("PNG artifacts require a base64 object.")
        blob = base64.b64decode(content["base64"], validate=True)
        validate_png(blob)
        return blob
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"Artifact {relative} needs nonempty text.")
    secret_guard(content)
    blob = content.encode()
    if suffix == ".md" and mode in {"text", "table"} and re.search(r"(?im)^\s*(?:\x60{3,}|~{3,})\s*mermaid\b", content):
        raise ValueError("Text and table modes must not contain Mermaid blocks.")
    if suffix == ".mmd":
        first = next((line.strip() for line in content.splitlines()
                      if line.strip() and not line.lstrip().startswith("%%")), "")
        if not MERMAID.match(first) or re.search(r"(?im)^\s*click\b|%%\{|<script\b", content):
            raise ValueError("Mermaid needs a supported diagram declaration and no executable directives.")
    if suffix in {".drawio", ".svg"}:
        tree = xml(blob)
        if suffix == ".svg":
            if tree.tag.rsplit("}", 1)[-1] != "svg":
                raise ValueError("Rendered SVG must have an SVG document element.")
            for element in tree.iter():
                if element.tag.rsplit("}", 1)[-1] in {"script", "iframe"} or any(
                    key.rsplit("}", 1)[-1].lower().startswith("on") for key in element.attrib
                ):
                    raise ValueError("SVG may not contain scripts, iframes or event handlers.")
        else:
            models = [tree] if tree.tag == "mxGraphModel" else tree.findall("diagram/mxGraphModel")
            if tree.tag not in {"mxfile", "mxGraphModel"} or not models:
                raise ValueError("Draw.io needs an editable, uncompressed mxGraphModel.")
            for model in models:
                root = model.find("root")
                nodes = root.findall("mxCell") if root is not None else []
                ids = {node.get("id") for node in nodes}
                if len(ids) != len(nodes) or None in ids or not {"0", "1"} <= ids:
                    raise ValueError("Draw.io cells require unique IDs and base layers 0 and 1.")
                if any(node.get(key) not in ids for node in nodes for key in ("source", "target", "parent") if key in node.attrib):
                    raise ValueError("Draw.io connections must reference existing cells.")
    return blob


def variants(diagram, artifacts):
    yield diagram
    primary, fallback = diagram["requested"], diagram["fallback"]
    if primary not in artifacts and fallback not in artifacts:
        return
    stem, suffix = posixpath.splitext(primary)
    parts = {match.group(1) for path in artifacts
             if (match := re.fullmatch(re.escape(stem) + r"-([2-9]|[1-9]\d+)\.(?:"
                                       + re.escape(suffix[1:]) + (r"|mmd" if fallback else "") + ")", path))}
    for number in sorted(parts, key=int):
        yield {**diagram, "requested": f"{stem}-{number}{suffix}",
               "fallback": f"{stem}-{number}.mmd" if fallback else None}


def eligible(plan, artifacts):
    if not isinstance(artifacts, dict):
        raise ValueError("artifacts must map planned relative paths to content.")
    ownership = {}
    omissions, rendering, links = [], {}, {}
    for paths in plan.values():
        report = paths["report"]
        if report and report not in artifacts:
            raise ValueError(f"Missing requested report {report}.")
        if report == ANALYSIS_NOTES:
            shared = ownership.setdefault(report, {
                "section": "analysis-notes", "evidence_path": EVIDENCE, "sections_by_component": {},
            })
            shared["sections_by_component"].setdefault(paths["component"], []).append(paths["section"])
        elif report:
            ownership[report] = paths
        for variant in (part for diagram in paths["diagrams"] for part in variants(diagram, artifacts)):
            requested, fallback = variant["requested"], variant["fallback"]
            ownership[requested] = paths
            if fallback:
                ownership[fallback] = paths
                if fallback in artifacts and requested in artifacts and not variant["keep_source"]:
                    raise ValueError(f"Use either the rendered diagram or its fallback for {requested}.")
                if requested in artifacts and variant["keep_source"] and fallback not in artifacts:
                    raise ValueError(f"--keep-source needs the Mermaid source {fallback}.")
            actual = requested if requested in artifacts else fallback if fallback in artifacts else None
            status = "omitted"
            if actual == requested:
                status = ("rendered" if fallback else
                          "editable" if requested.endswith(".drawio") else "source only")
            else:
                if fallback in artifacts:
                    status = "fallback"
                    omissions.append(f"{requested}: rendering was not completed. Mermaid source was retained at {fallback}.")
                else:
                    omissions.append(f"{requested}: no diagram was generated. See the analysis limitations.")
            rendering[requested] = {
                "component": paths["component"], "requested_format": Path(requested).suffix[1:].replace("mmd", "mermaid"),
                "actual_format": Path(actual).suffix[1:].replace("mmd", "mermaid") if actual else None,
                "status": status, "path": actual,
                "source": fallback if fallback in artifacts else None,
            }
            if paths["report"] and actual:
                links.setdefault(paths["report"], []).append(actual)
    if artifacts.keys() - ownership.keys():
        raise ValueError("The payload includes artifacts outside the resolved command routes.")
    return ownership, omissions, rendering, links


def evidence_records(raw, run, artifacts, root, output, options, pins, head):
    if not isinstance(raw, list):
        raise ValueError("Provide claim evidence as an array.")
    records = []
    hashes = {path: {} for path in artifacts}
    cache = {}
    for line in raw:
        if not isinstance(line, dict) or line.keys() - {
            "claim", "status", "artifacts", "path", "symbol", "lines", "revision", "note",
        }:
            raise ValueError("Evidence entries use the documented claim schema.")
        claim, status = line.get("claim"), line.get("status")
        paths = list_strings(line.get("artifacts"), "Evidence artifacts")
        if not isinstance(claim, str) or not claim.strip() or status not in STATUS:
            raise ValueError("Each evidence entry needs a claim and a supported evidence status.")
        if not paths or set(paths) - artifacts.keys():
            raise ValueError("Evidence must refer to artifacts in this run.")
        relative = line.get("path")
        if relative is None and status in {"VERIFIED", "INFERRED"}:
            raise ValueError("Verified and inferred claims need source evidence.")
        if relative is not None:
            relative = "/".join(path_parts(relative))
            source = source_path(root, output, relative, options.get("exclude", []))
            revision = line.get("revision")
            if revision is None:
                if relative not in cache:
                    if not source.is_file():
                        raise ValueError(f"Evidence source is missing: {relative!r}.")
                    blob = source.read_bytes()
                    cache[relative] = (digest(blob), len(blob.splitlines()))
                for path in paths:
                    hashes[path][relative] = cache[relative][0]
            else:
                if revision not in set(pins) | {head}:
                    raise ValueError("Historical evidence requires an allowed pinned Git commit ID.")
        if "revision" in line and (relative is None or not isinstance(line["revision"], str)):
            raise ValueError("A historical revision requires a source path and a pinned commit ID.")
        if "lines" in line:
            numbers = line["lines"]
            if (not isinstance(numbers, list) or len(numbers) != 2
                    or any(type(x) is not int or x < 1 for x in numbers) or numbers[0] > numbers[1]):
                raise ValueError("Evidence lines must be an inclusive [start, end] range.")
            if relative in cache and "revision" not in line and numbers[1] > cache[relative][1]:
                raise ValueError(f"Evidence line range exceeds the length of {relative!r}.")
        for key in ("symbol", "note"):
            if key in line and not isinstance(line[key], str):
                raise ValueError("Evidence symbols and notes must be strings.")
        entry = {**line, "id": f"{run}:{len(records) + 1}", "run": run}
        if relative:
            entry["path"] = relative
        records.append(entry)
    linked_paths = {path for record in records for path in record["artifacts"]}
    if artifacts.keys() - linked_paths:
        raise ValueError("Every saved report or diagram requires associated evidence.")
    return records, hashes


def index_bytes(project, timestamp, options, files, statuses, notes, components=(), classification="unknown"):
    name = project.replace("\n", " ").replace("\r", " ")
    pieces = [f"# {name}", "", f"Last generated **{timestamp}**", "",
              f"Latest analysis scope **{options['scope']}**", "", f"Classification **{classification}**",
              "", "## Components", ""]
    for item in components:
        pieces.append(f"- {item['name']} ({item['kind']}) — `{item['path']}`")
    pieces.extend(["", "## Available documentation", "",
                   "| Document | Scope | Verification and freshness |", "| --- | --- | --- |"])
    for rel, status in sorted(statuses.items()):
        scope = files[rel].get("profile", {}).get("scope", ".")
        label = rel.replace("|", r"\|").replace("[", r"\[").replace("]", r"\]")
        document = label if status == "missing" else f"[{label}]({quote(rel, safe='/')})"
        pieces.append(f"| {document} | {scope} | {status} |")
    if not statuses:
        pieces.append("| None generated | | |")
    if notes:
        pieces.extend(["", "## Latest limitations", "", *[f"- {note}" for note in notes]])
    return ("\n".join(pieces) + "\n").encode()


def managed_prior(output, files, relative):
    target = safe_join(output, relative)
    if not target.exists():
        return None
    if not target.is_file():
        raise ValueError(f"Protected output collision at {relative}.")
    blob = target.read_bytes()
    if relative not in files or digest(blob) != files[relative]["digest"]:
        raise ValueError(f"Protected manual or edited file at {relative}. Choose a separate --output.")
    return blob


def linked_by_prior_report(output, retired, changes, files):
    for relative in files:
        if relative in changes or relative == INDEX or not relative.endswith(".md"):
            continue
        path = safe_join(output, relative)
        if not path.is_file():
            continue
        link = posixpath.relpath(retired, str(PurePosixPath(relative).parent))
        content = path.read_text(encoding="utf-8", errors="replace")
        if link in content or quote(link, safe="/") in content:
            return True
    return False


def replace_atomic(target, blob, *, mode=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".insight-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(blob)
            handle.flush()
            os.fsync(handle.fileno())
        if mode is not None:
            os.chmod(temporary, mode)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)


def apply_output(output, changes, originals, manifest_original, run):
    """Archive originals first, publish manifest last, and roll back ordinary failures."""
    archive_files, written = [], []
    try:
        for relative, old in originals.items():
            if old is None:
                continue
            archive = safe_join(output, f"history/{run}/{relative}")
            archive.parent.mkdir(parents=True, exist_ok=True)
            with archive.open("xb") as handle:
                archive_files.append(archive)
                handle.write(old)
        if manifest_original is not None:
            archive = safe_join(output, f"history/{run}/{MANIFEST}")
            archive.parent.mkdir(parents=True, exist_ok=True)
            with archive.open("xb") as handle:
                archive_files.append(archive)
                handle.write(manifest_original)
        for relative, data in changes.items():
            target = safe_join(output, relative)
            prior = manifest_original if relative == MANIFEST else originals[relative]
            current = target.read_bytes() if target.is_file() else None
            if current != prior or (target.exists() and current is None):
                raise ValueError(f"Output changed during this run: {relative}.")
            if data is None:
                target.unlink()
            else:
                replace_atomic(target, data)
            written.append((relative, prior))
    except (OSError, ValueError):
        for relative, prior in reversed(written):
            target = safe_join(output, relative)
            change = changes[relative]
            if ((change is None and not target.exists()) or
                    (change is not None and target.is_file() and file_digest(target) == digest(change))):
                if prior is None:
                    target.unlink()
                else:
                    replace_atomic(target, prior)
        for item in reversed(archive_files):
            item.unlink(missing_ok=True)
        raise
    return [item.relative_to(output).as_posix() for item in archive_files]


def publish(payload, context):
    root, output = context["root"], context["output"]
    parsed, plan, state = context["parsed"], context["plan"], context["git"]
    options, mode = parsed["options"], parsed["mode"]
    manifest, current_files = context["inventory"]()
    files = {key: dict(value) for key, value in current_files.items()}
    raw = payload.get("artifacts", {})
    ownership, omissions, rendering, links = eligible(plan, raw)
    limitations = list_strings(payload.get("limitations", []), "limitations") + context["limitations"] + omissions
    questions = list_strings(payload.get("questions", []), "questions")
    if not raw and not limitations:
        raise ValueError("Provide requested artifacts or explain the limitation.")
    verdicts = payload.get("verification", {})
    if not isinstance(verdicts, dict) or any(verdict not in VERDICTS for verdict in verdicts.values()):
        raise ValueError("Verification verdicts must be verified, stale, or inconclusive.")
    verify_components = {route["component"] for route in plan.values() if route["section"] == "verify"}
    if verdicts and not verify_components:
        raise ValueError("Only --verify can supply verification verdicts.")
    for relative, verdict in verdicts.items():
        if relative not in files or files[relative]["section"] == "metadata":
            raise ValueError("Verification may reference only previously managed reports or diagrams.")
        covered_components = files[relative].get("sections_by_component", [files[relative].get("component")])
        if options["scope"] != "." and not verify_components.issuperset(covered_components):
            raise ValueError("Verification is limited to the selected components.")
        target = safe_join(output, relative)
        if verdict == "verified" and (
            not target.is_file() or file_digest(target) != files[relative]["digest"]
        ):
            raise ValueError("A missing or edited output cannot be marked verified as originally managed.")
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
    records, hashes = evidence_records(
        payload.get("evidence", []), run, raw, root, output, options,
        [*context["pins"], *(entry["revision"] for entry in context["component_git"].values())],
        state["revision"],
    )
    changes = {relative: artifact_blob(relative, content, mode) for relative, content in raw.items()}
    fallback_to_primary = {detail["path"]: requested for requested, detail in rendering.items()
                           if detail["status"] == "fallback"}
    for report, diagram_paths in links.items():
        additions = []
        body = raw[report]
        for diagram in diagram_paths:
            location = quote(posixpath.relpath(diagram, str(PurePosixPath(report).parent)), safe="/")
            label = PurePosixPath(diagram).stem.replace("-", " ").capitalize()
            image = "!" if diagram.endswith((".png", ".svg")) else ""
            if diagram in fallback_to_primary:
                primary = quote(posixpath.relpath(fallback_to_primary[diagram], str(PurePosixPath(report).parent)), safe="/")
                body = re.sub(r"!?\[([^\]\n]*)\]\(" + re.escape(primary) + r"\)",
                              lambda match: f"[{match[1]}]({location})", body)
            if f"]({location})" not in body:
                additions.append(f"{image}[{label}]({location})")
        if additions:
            body += "\n\n## Diagrams\n\n" + "\n\n".join(additions) + "\n"
        changes[report] = body.encode()
    originals = {relative: managed_prior(output, files, relative) for relative in changes}
    originals[INDEX] = managed_prior(output, files, INDEX)
    evidence_by_file = {}
    for record in records:
        by_registry = {}
        for relative in record["artifacts"]:
            by_registry.setdefault(ownership[relative]["evidence_path"], []).append(relative)
        for registry, paths in by_registry.items():
            evidence_by_file.setdefault(registry, []).append({**record, "artifacts": paths})
    for relative, additions in evidence_by_file.items():
        originals[relative] = managed_prior(output, files, relative)
        registry = read_json(safe_join(output, relative)) if originals[relative] is not None else {"entries": []}
        if not isinstance(registry, dict) or not isinstance(registry.get("entries"), list):
            raise ValueError("The existing evidence registry is invalid.")
        evidence_by_file[relative] = json_bytes({"schema": 1, "entries": registry["entries"] + additions})
    for relative, verdict in verdicts.items():
        files[relative]["verification"] = verdict
        files[relative]["verified_at"] = stamp
        if verdict == "verified":
            for locator in files[relative].get("sources", {}):
                source = source_path(root, output, locator, options.get("exclude", []))
                if not source.is_file():
                    raise ValueError("A report with missing source citations cannot be marked verified.")
                files[relative]["sources"][locator] = file_digest(source)
            files[relative]["git"] = artifact_git(files[relative], state, context["component_git"])
    profile = {key: options[key] for key in ("audience", "depth", "scope", "language", "format")}
    for relative, blob in changes.items():
        route = ownership[relative]
        component = route.get("component")
        covered = route.get("sections_by_component", {component: [route["section"]]})
        members = {
            member
            for component_id in covered
            for member in context["component_plans"][component_id].get("members", [component_id])
        }
        generation_revisions = {member: context["component_git"].get(member, state)["revision"] for member in members}
        files[relative] = {
            "section": route["section"], "component": component, "timestamp": stamp, "run": run,
            "digest": digest(blob), "profile": profile, "git": artifact_git(route, state, context["component_git"]),
            "sources": hashes[relative], "evidence": route["evidence_path"],
            "source_revisions": generation_revisions,
            "verification": "generated; verification pending",
        }
        if "sections_by_component" in route:
            files[relative]["sections_by_component"] = covered
        if any("compare" in sections for sections in covered.values()):
            files[relative]["comparison_commits"] = {
                member: pair for member, pair in context["comparison_commits_by_component"].items()
                if member in members
            }
        if not relative.endswith(".md"):
            suffix = Path(relative).suffix[1:]
            files[relative]["artifact_format"] = "mermaid" if suffix == "mmd" else suffix
        if route["section"] == "trace":
            files[relative]["subject"] = options["trace"]
    old_rendering = manifest.get("diagram_rendering", {})
    for requested, entry in rendering.items():
        actual, source, status = entry["path"], entry["source"], entry["status"]
        if actual:
            files[actual]["rendering_status"] = status
            files[actual]["requested_format"] = entry["requested_format"]
        if source and source != actual:
            files[source]["rendering_status"] = "source retained"
            files[source]["requested_format"] = entry["requested_format"]
        prior_source = old_rendering.get(requested, {}).get("source")
        retired = prior_source if status == "rendered" and not source else requested if status == "fallback" else None
        if not retired or retired in changes or retired not in files:
            continue
        if linked_by_prior_report(output, retired, changes, {**files, **manifest.get("manual_artifacts", {})}):
            continue
        previous = files[retired]
        expected = {"fallback", "source retained"} if retired == prior_source else {"rendered"}
        if previous.get("rendering_status") not in expected or previous.get("component") != entry["component"]:
            continue
        try:
            prior = managed_prior(output, files, retired)
        except ValueError:
            limitations.append(f"Previous diagram {retired} has manual edits and was preserved.")
            continue
        if prior is not None:
            originals[retired] = prior
            changes[retired] = None
        del files[retired]
    statuses = freshness(root, output, current_files, state, options.get("exclude", []),
                         component_git=context["component_git"], legacy_system=context["legacy_system"])
    for relative, verdict in verdicts.items():
        if statuses[relative] not in {"missing", "manually changed", "legacy layout"}:
            statuses[relative] = verdict
    for relative in changes:
        if relative in files:
            statuses[relative] = files[relative]["verification"]
        else:
            statuses.pop(relative, None)
    project = payload.get("project_name", manifest.get("project_name", root.name))
    if not isinstance(project, str) or not project.strip():
        raise ValueError("Provide a nonempty project name.")
    manual = manifest.get("manual_artifacts", {})
    for relative, item in manual.items():
        path = safe_join(output, relative)
        statuses[relative] = ("missing" if not path.is_file() else "migrated manual (protected)"
                              if file_digest(path) == item["digest"] else "manually changed")
    prior_components = {component["id"]: component for component in manifest.get("components", [])}
    generated = {
        component_id for path, route in ownership.items() if path in raw
        for component_id in route.get("sections_by_component", [route.get("component")])
    }
    system_members = set(context["component_plans"].get("system", {}).get("members", []))
    components = []
    for item in context["components"]:
        previous = prior_components.get(item["id"], {})
        components.append({
            **item, "git": context["component_git"].get(item["id"]),
            "generation_timestamp": stamp if item["id"] in generated or (
                "system" in generated and item["id"] in system_members
            ) else previous.get("generation_timestamp"),
        })
    changes[INDEX] = index_bytes(project, stamp, options, {**files, **manual}, statuses, limitations,
                                 components, context["classification"])
    changes.update(evidence_by_file)
    for key in (INDEX, *evidence_by_file):
        files[key] = {"section": "metadata", "timestamp": stamp, "run": run, "digest": digest(changes[key])}
    sections = list(dict.fromkeys(route["section"] for route in plan.values()))
    manifest_next = {
        **manifest, "owner": OWNER, "skill_version": VERSION, "project_name": project,
        **registry_metadata(root, output, manifest, project, run, stamp, sections, options["scope"]),
        "classification": context["classification"],
        "components": components, "legacy_outputs": context["legacy_outputs"],
        "legacy_system": context["legacy_system"],
        "generation_timestamp": stamp, "invoked_command": (
            payload["command"].replace(options["workspace"], "<workspace>")
            if options.get("workspace") else payload["command"]
        ),
        "selected_analysis_options": sections,
        "audience": options["audience"],
        "depth": options["depth"], "language": options["language"], "output_mode": mode,
        "diagram_format": options["format"], "diagram_rendering": {**old_rendering, **rendering},
        "analysis_scope": options["scope"],
        "git_revision": state["revision"], "working_tree_contains_changes": context["working_tree_dirty"],
        "generated_paths": sorted([*files, *manual, MANIFEST]), "run": run, "files": files,
        "verification_status": statuses, "known_limitations": limitations, "unresolved_questions": questions,
    }
    changes[MANIFEST] = json_bytes(manifest_next)
    for relative in (INDEX, *evidence_by_file, MANIFEST):
        secret_guard(changes[relative].decode())
    return changes, originals, run, limitations
