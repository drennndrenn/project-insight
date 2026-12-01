"""Artifact validation, evidence registration and output preservation."""

import base64
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import tempfile
import uuid
from xml.etree import ElementTree

from command import VERSION, path_parts
from workspace import (
    EVIDENCE, INDEX, MANIFEST, OWNER, digest, file_digest, freshness, json_bytes, linked,
    read_json, safe_join, secret_guard, source_path,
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


def artifact_blob(relative, content, mode):
    suffix = Path(relative).suffix
    if suffix == ".png":
        if not isinstance(content, dict) or set(content) != {"base64"} or not isinstance(content["base64"], str):
            raise ValueError("PNG artifacts require a base64 object.")
        blob = base64.b64decode(content["base64"], validate=True)
        if not blob.startswith(PNG_MAGIC) or blob[12:16] != b"IHDR" or not blob.endswith(b"IEND\xaeB\x60\x82"):
            raise ValueError("Invalid rendered PNG data.")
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


def eligible(plan, artifacts, mode):
    if not isinstance(artifacts, dict):
        raise ValueError("artifacts must map planned relative paths to content.")
    ownership = {}
    omissions = []
    for section, paths in plan.items():
        if paths["report"]:
            ownership[paths["report"]] = section
            if paths["report"] not in artifacts:
                raise ValueError(f"Missing requested report {paths['report']}.")
        if mode == "diagram" and not paths["diagrams"]:
            omissions.append(f"{section}: no diagram route for this selection.")
        for variant in paths["diagrams"]:
            requested, fallback = variant["requested"], variant["fallback"]
            ownership[requested] = section
            if fallback:
                ownership[fallback] = section
                if fallback in artifacts and requested in artifacts:
                    raise ValueError(f"Use either the rendered diagram or its fallback for {requested}.")
            if requested not in artifacts:
                if fallback in artifacts:
                    omissions.append(f"{requested}: rendering was not completed. Mermaid source was retained at {fallback}.")
                else:
                    omissions.append(f"{requested}: no diagram was generated. See the analysis limitations.")
    if artifacts.keys() - ownership.keys():
        raise ValueError("The payload includes artifacts outside the resolved command routes.")
    return ownership, omissions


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


def index_bytes(project, timestamp, options, files, statuses, notes):
    from urllib.parse import quote

    name = project.replace("\n", " ").replace("\r", " ")
    pieces = [f"# {name}", "", f"Last generated **{timestamp}**", "",
              f"Latest analysis scope **{options['scope']}**", "", "## Available documentation", "",
              "| Document | Scope | Verification and freshness |", "| --- | --- | --- |"]
    for rel, status in sorted(statuses.items()):
        scope = files[rel].get("profile", {}).get("scope", ".")
        label = rel.replace("|", r"\|").replace("[", r"\[").replace("]", r"\]")
        pieces.append(f"| [{label}]({quote(rel, safe='/')}) | {scope} | {status} |")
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


def replace_atomic(target, blob):
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".insight-", dir=target.parent)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(blob)
            handle.flush()
            os.fsync(handle.fileno())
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
            replace_atomic(target, data)
            written.append((relative, prior))
    except (OSError, ValueError):
        for relative, prior in reversed(written):
            target = safe_join(output, relative)
            if target.is_file() and file_digest(target) == digest(changes[relative]):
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
    ownership, omissions = eligible(plan, raw, mode)
    limitations = list_strings(payload.get("limitations", []), "limitations") + omissions
    questions = list_strings(payload.get("questions", []), "questions")
    if not raw and not limitations:
        raise ValueError("Provide requested artifacts or explain the limitation.")
    verdicts = payload.get("verification", {})
    if not isinstance(verdicts, dict) or any(verdict not in VERDICTS for verdict in verdicts.values()):
        raise ValueError("Verification verdicts must be verified, stale, or inconclusive.")
    if verdicts and "verify" not in plan:
        raise ValueError("Only --verify can supply verification verdicts.")
    for relative, verdict in verdicts.items():
        if relative not in files or files[relative]["section"] == "metadata":
            raise ValueError("Verification may reference only previously managed reports or diagrams.")
        target = safe_join(output, relative)
        if verdict == "verified" and (
            not target.is_file() or file_digest(target) != files[relative]["digest"]
        ):
            raise ValueError("A missing or edited output cannot be marked verified as originally managed.")
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    run = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:12]
    records, hashes = evidence_records(
        payload.get("evidence", []), run, raw, root, output, options, context["pins"], state["revision"],
    )
    changes = {relative: artifact_blob(relative, content, mode) for relative, content in raw.items()}
    originals = {relative: managed_prior(output, files, relative) for relative in changes}
    for key in (INDEX, EVIDENCE):
        originals[key] = managed_prior(output, files, key)
    old_evidence = []
    if originals[EVIDENCE] is not None:
        registry = read_json(safe_join(output, EVIDENCE))
        if not isinstance(registry, dict) or not isinstance(registry.get("entries"), list):
            raise ValueError("The existing evidence registry is invalid.")
        old_evidence = registry["entries"]
    for relative, verdict in verdicts.items():
        files[relative]["verification"] = verdict
        files[relative]["verified_at"] = stamp
        if verdict == "verified":
            for locator in files[relative].get("sources", {}):
                source = source_path(root, output, locator, options.get("exclude", []))
                if not source.is_file():
                    raise ValueError("A report with missing source citations cannot be marked verified.")
                files[relative]["sources"][locator] = file_digest(source)
            files[relative]["git"] = state
    profile = {key: options[key] for key in ("audience", "depth", "scope", "language", "format")}
    for relative, blob in changes.items():
        files[relative] = {
            "section": ownership[relative], "timestamp": stamp, "run": run,
            "digest": digest(blob), "profile": profile, "git": state, "sources": hashes[relative],
            "verification": "generated; verification pending",
        }
        if not relative.endswith(".md"):
            suffix = Path(relative).suffix[1:]
            files[relative]["artifact_format"] = "mermaid" if suffix == "mmd" else suffix
        if ownership[relative] == "trace":
            files[relative]["subject"] = options["trace"]
    statuses = freshness(root, output, current_files, state, options.get("exclude", []))
    for relative, verdict in verdicts.items():
        if statuses[relative] not in {"missing", "manually changed"}:
            statuses[relative] = verdict
    for relative in changes:
        statuses[relative] = files[relative]["verification"]
    project = payload.get("project_name", manifest.get("project_name", root.name))
    if not isinstance(project, str) or not project.strip():
        raise ValueError("Provide a nonempty project name.")
    changes[INDEX] = index_bytes(project, stamp, options, files, statuses, limitations)
    changes[EVIDENCE] = json_bytes({"schema": 1, "entries": old_evidence + records})
    for key in (INDEX, EVIDENCE):
        files[key] = {"section": "metadata", "timestamp": stamp, "run": run, "digest": digest(changes[key])}
    manifest_next = {
        "owner": OWNER, "skill_version": VERSION, "project_name": project,
        "generation_timestamp": stamp, "invoked_command": payload["command"],
        "selected_analysis_options": list(plan), "audience": options["audience"],
        "depth": options["depth"], "language": options["language"], "output_mode": mode,
        "diagram_format": options["format"], "analysis_scope": options["scope"],
        "git_revision": state["revision"], "working_tree_contains_changes": context["working_tree_dirty"],
        "generated_paths": sorted([*files, MANIFEST]), "run": run, "files": files,
        "verification_status": statuses, "known_limitations": limitations, "unresolved_questions": questions,
    }
    changes[MANIFEST] = json_bytes(manifest_next)
    for relative in (INDEX, EVIDENCE, MANIFEST):
        secret_guard(changes[relative].decode())
    return changes, originals, run, limitations
