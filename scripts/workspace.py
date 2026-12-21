"""Workspace boundaries, read-only Git metadata, and managed inventory."""

import fnmatch
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import uuid

from command import RESERVED, path_parts

OWNER = "project-insight:managed:v1"
MANIFEST = "manifest.json"
INDEX = "README.md"
EVIDENCE = "evidence/source-references.json"
DEFAULT_OUTPUT = "project-insight"
REGISTRY_SCHEMA = 1
COMPONENT_ID = re.compile(r"[a-zA-Z0-9_-]{1,80}\Z")
RESERVED_IDS = {"system", "reports", "diagrams", "evidence", "traces", "history", DEFAULT_OUTPUT}
KINDS = {"frontend", "backend", "full-stack", "shared", "infrastructure", "unknown"}
EXCLUDED = {
    ".git", ".venv", "venv", "node_modules", "dist", "build", "target", "vendor",
    "__pycache__", "project-insight", ".cache", ".idea", ".tox", ".pytest_cache",
}
HASH = re.compile(r"[a-f0-9]{64}\Z")
SECRETS = re.compile(
    r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
    r"sk-(?:proj-)?[A-Za-z0-9_-]{20,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{12,})\b|"
    r"\b[a-z][a-z0-9+.-]*://[^\s/<>'\"@]+:[^\s/<>'\"@]+@"
)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def file_digest(path):
    return digest(path.read_bytes())


@contextmanager
def save_lock(path):
    key = digest(os.path.normcase(str(path)).encode())
    lock = Path(tempfile.gettempdir()) / f"project-insight-{key}.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError(f"Another Project Insight save is using {path.name!r}. Retry after it completes.") from None
    try:
        os.close(fd)
        yield
    finally:
        lock.unlink(missing_ok=True)


def secret_guard(data):
    if SECRETS.search(data):
        raise ValueError("A generated payload resembles a credential. Remove sensitive values before saving.")


def git(directory, *args):
    try:
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
            env.pop(key, None)
        return subprocess.run(
            ["git", "--no-optional-locks", "-C", str(directory), *args],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, timeout=30,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None


def git_text(directory, *args):
    result = git(directory, *args)
    if result is None or result.returncode:
        return None
    return result.stdout.decode("utf-8", errors="replace").strip()


def linked(path):
    try:
        entry = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(entry.st_mode) or bool(
        getattr(entry, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def within(parent, child):
    return child == parent or parent in child.parents


def safe_join(root, relative, *, dot=False):
    target = root
    for part in path_parts(relative, dot=dot):
        target = target / part
        if linked(target):
            raise ValueError(f"Refusing a linked workspace path: {relative!r}.")
    if not within(root, target.resolve()):
        raise ValueError(f"Path escapes the active workspace: {relative!r}.")
    return target


def repo_root(directory):
    repo = git_text(directory, "rev-parse", "--show-toplevel")
    return Path(repo).resolve() if repo else None


def registry_parents(cwd, forbidden, selected_output):
    """Find ancestors with a registry that actually owns the invocation path."""
    matches, unreadable = [], []
    for parent in cwd.parents:
        if parent in forbidden or parent == Path(parent.anchor):
            break
        if any(part.lower() in EXCLUDED for part in cwd.relative_to(parent).parts):
            continue
        for relative in dict.fromkeys((DEFAULT_OUTPUT, selected_output)):
            output = parent / relative
            if not output.exists() and not linked(output):
                continue
            try:
                output = output_path(parent, {"output": relative})
                if relative == DEFAULT_OUTPUT and not (output / MANIFEST).exists() and any(output.iterdir()):
                    unreadable.append(parent)
                    continue
                data, _ = inventory(output, root=parent)
            except (ValueError, OSError):
                if relative == DEFAULT_OUTPUT:
                    unreadable.append(parent)
                continue
            for item in data.get("components", []):
                component = safe_join(parent, item["path"], dot=True)
                if within(component, cwd) and (component != parent or (
                    item.get("available", True) and repo_root(cwd) == repo_root(parent)
                )):
                    matches.append((parent, component))
    return matches, unreadable


def workspace(cwd, explicit, active=None, *, git_fallback=True, selected_output=DEFAULT_OUTPUT):
    if not isinstance(cwd, str) or not Path(cwd).is_absolute():
        raise ValueError("Provide the absolute working directory.")
    cwd = Path(cwd).resolve(strict=True)
    if not cwd.is_dir():
        raise ValueError("The working directory must be a directory.")
    forbidden = {Path.home().resolve(), *((Path.home() / name).resolve()
                                         for name in ("Desktop", "Documents", "Downloads"))}
    candidate = explicit if explicit is not None else active
    root = None
    if candidate is not None:
        if not isinstance(candidate, str):
            raise ValueError("Provide the active workspace root as a path.")
        if Path(candidate).is_absolute():
            root = Path(candidate).resolve(strict=True)
        elif explicit is not None:
            root = safe_join(cwd, candidate, dot=True).resolve(strict=True)
        else:
            raise ValueError("Provide the absolute active workspace root.")
        if not root.is_dir() or (explicit is None and not within(root, cwd)):
            raise ValueError("The active Codex workspace must contain the working directory.")
    if explicit is None:
        matches, unreadable = registry_parents(cwd, forbidden, selected_output)
        current_registry = any((cwd / relative / MANIFEST).exists() or linked(cwd / relative / MANIFEST)
                               for relative in {DEFAULT_OUTPUT, selected_output})
        # Some hosts launch a new session with the component itself as its active root.
        # A parent registry that owns that active root establishes the broader workspace.
        established = {parent for parent, component in matches
                       if (root is None or within(component, root)) and (not current_registry or component != parent)}
        if len(established) > 1:
            candidates = ", ".join(str(path) for path in sorted(established))
            raise ValueError(f"Several Project Insight workspaces contain this component: {candidates}. Specify --workspace.")
        if established:
            root = established.pop()
        elif not current_registry and any(root is None or within(parent, root) and parent != root for parent in unreadable):
            raise ValueError("An ancestor has an unreadable Project Insight registry. Specify --workspace before proceeding.")
        elif root is None and current_registry:
            root = cwd
    if root is None:
        root = (repo_root(cwd) if git_fallback else None) or cwd
    if root in forbidden or root == Path(root.anchor):
        raise ValueError("The workspace boundary is ambiguous. Select the intended project directory.")
    repo = root if repo_root(root) == root else None
    return root, repo


def output_path(root, options):
    relative = options["output"]
    parts = path_parts(relative)
    if any(part.lower() in EXCLUDED - {"project-insight"} for part in parts):
        raise ValueError("Choose an output directory outside Git metadata, caches and build artifacts.")
    target = safe_join(root, relative)
    if target.exists() and not target.is_dir():
        raise ValueError("The output path must be a directory.")
    if target.exists() and (target / ".git").exists():
        raise ValueError("The output directory is a repository boundary.")
    for parent in target.parents:
        if parent == root:
            break
        if (parent / ".git").exists():
            raise ValueError("The output path crosses a nested repository boundary.")
        if (parent / MANIFEST).is_file():
            try:
                data = read_json(parent / MANIFEST)
            except (ValueError, OSError):
                continue
            if isinstance(data, dict) and data.get("owner") == OWNER:
                raise ValueError("Choose a destination outside the existing Project Insight directory.")
    return target


def read_json(path):
    if linked(path) or not path.is_file():
        raise ValueError(f"Expected a regular file at {path.name}.")
    return json.loads(path.read_text(encoding="utf-8"))


def inventory(output, *, root=None):
    path = safe_join(output, MANIFEST)
    if not path.exists():
        return {}, {}
    data = read_json(path)
    if not isinstance(data, dict) or data.get("owner") != OWNER or not isinstance(data.get("files"), dict):
        raise ValueError("An existing manifest is not recognized as Project Insight metadata.")
    registry = data.get("workspace", {})
    schema = data.get("registry_schema")
    if not isinstance(registry, dict) or registry.get("root", ".") != ".":
        raise ValueError("The existing Project Insight manifest has an incompatible workspace root.")
    if schema is not None:
        if (type(schema) is not int or schema != REGISTRY_SCHEMA
                or not re.fullmatch(r"[a-f0-9]{32}", str(registry.get("id")))):
            raise ValueError("The existing Project Insight registry has an incompatible schema or workspace identity.")
        parts = path_parts(registry.get("output"))
        if root is not None and (safe_join(root, "/".join(parts)) != output):
            raise ValueError("The registry output does not match the selected workspace and destination.")
    validate_components(data, root, output)
    if not isinstance(data.get("analysis_history", []), list):
        raise ValueError("The existing Project Insight registry has invalid analysis history.")
    files = data["files"]
    manuals = data.get("manual_artifacts", {})
    if not isinstance(manuals, dict) or files.keys() & manuals.keys():
        raise ValueError("The existing Project Insight manifest has invalid manual artifact records.")
    seen = set()
    for rel, metadata in (*files.items(), *manuals.items()):
        if (not re.fullmatch(r"(?:(?:[a-zA-Z0-9_-]{1,80}/)?(?:reports/[^/]+\.md|"
                             r"diagrams/(?:traces/[^/]+/)?[^/]+\.(?:mmd|drawio|svg|png)|"
                             r"traces/[^/]+/(?:report\.md|flow(?:-\d+)?\.(?:mmd|drawio|svg|png))|"
                             r"evidence/source-references\.json)|README\.md)", rel)
                or not isinstance(metadata, dict) or not isinstance(metadata.get("section"), str)
                or not HASH.fullmatch(str(metadata.get("digest")))):
            raise ValueError("The existing Project Insight manifest has invalid file ownership records.")
        normalized = "/".join(path_parts(rel)).casefold()
        if normalized in seen:
            raise ValueError("The existing Project Insight manifest has colliding artifact paths.")
        seen.add(normalized)
        safe_join(output, rel)
        sources = metadata.get("sources", {})
        if not isinstance(sources, dict):
            raise ValueError("The existing Project Insight manifest has invalid source fingerprints.")
        for source in sources:
            path_parts(source)
    return data, files


def validate_components(data, root, output):
    components = data.get("components", [])
    if not isinstance(components, list):
        raise ValueError("The existing Project Insight registry has invalid components.")
    ids, paths = set(), set()
    for item in components:
        if not isinstance(item, dict):
            raise ValueError("The existing Project Insight registry has an invalid component record.")
        key = item.get("id")
        name = item.get("name")
        if (not isinstance(key, str) or not COMPONENT_ID.fullmatch(key) or key.upper() in RESERVED
                or key.casefold() in RESERVED_IDS or key.casefold() in ids
                or not isinstance(name, str) or not name.strip() or any(ord(c) < 32 for c in name)
                or item.get("kind") not in KINDS):
            raise ValueError("The existing Project Insight registry has an invalid component identity.")
        location = "/".join(path_parts(item.get("path"), dot=True)) or "."
        path_key = os.path.normcase(location)
        if location != item["path"] or path_key in paths:
            raise ValueError("The existing Project Insight registry has an invalid component source path.")
        ids.add(key.casefold())
        paths.add(path_key)
        prefix = item.get("prefix")
        if prefix not in {"", "system", key} or item.get("evidence_path") != (f"{prefix}/{EVIDENCE}" if prefix else EVIDENCE):
            raise ValueError("The existing Project Insight registry has an invalid component documentation path.")
        safe_join(output, prefix or ".", dot=True)
        evidence = item.get("evidence")
        if not isinstance(evidence, list):
            raise ValueError("The existing Project Insight registry has invalid component evidence.")
        for relative in (location, *evidence, item.get("git_root") or "."):
            parts = path_parts(relative, dot=True)
            if any(part.lower() in EXCLUDED for part in parts):
                raise ValueError("Registered component paths must refer to project source.")
            if root is not None and within(output, safe_join(root, relative, dot=True)):
                raise ValueError("A registered component path is inside the documentation directory.")


def registry_metadata(root, output, data, project, run, stamp, sections, scope):
    identity_source = data
    if not data.get("registry_schema") and output != root / DEFAULT_OUTPUT:
        try:
            default = output_path(root, {"output": DEFAULT_OUTPUT})
            identity_source, _ = inventory(default, root=root)
        except (ValueError, OSError):
            pass  # An explicitly selected custom output can have its own valid registry.
    workspace_id = (identity_source["workspace"]["id"] if identity_source.get("registry_schema") else
                    uuid.uuid5(uuid.NAMESPACE_URL, root.as_uri()).hex)
    history = data.get("analysis_history", [])
    if not history and data.get("run") and data.get("generation_timestamp"):
        history = [{"run": data["run"], "timestamp": data["generation_timestamp"],
                    "sections": data.get("selected_analysis_options", []), "scope": data.get("analysis_scope", ".")}]
    return {
        "registry_schema": REGISTRY_SCHEMA,
        "workspace": {"id": workspace_id, "name": project, "root": ".",
                      "output": output.relative_to(root).as_posix()},
        "analysis_history": [*history, {
            "run": run, "timestamp": stamp, "sections": sections, "scope": scope,
        }],
    }


def managed_root(path):
    if not path.is_dir() or linked(path):
        return False
    manifest = path / MANIFEST
    if linked(manifest) or not manifest.is_file():
        return False
    try:
        data = read_json(manifest)
        return isinstance(data, dict) and data.get("owner") == OWNER
    except (ValueError, OSError):
        return False


def glob_match(relative, pattern):
    """Match whole path components. A double star can span directories."""
    components = relative.split("/")
    rules = pattern.replace("\\", "/").split("/")

    def match(remaining, parts):
        if not remaining:
            return not parts
        if remaining[0] == "**":
            return match(remaining[1:], parts) or bool(parts and match(remaining, parts[1:]))
        return bool(parts and fnmatch.fnmatchcase(parts[0], remaining[0]) and match(remaining[1:], parts[1:]))

    if len(rules) == 1:
        return any(fnmatch.fnmatchcase(part, rules[0]) for part in components)
    return any(match(rules, components[:length]) for length in range(1, len(components) + 1))


def generated_path(root, output, path):
    if within(output, path) or any(part.lower() in EXCLUDED for part in path.relative_to(root).parts):
        return True
    return any(managed_root(parent) for parent in (path, *path.parents) if parent != root and within(root, parent))


def source_path(root, output, relative, excludes):
    path = safe_join(root, relative)
    if generated_path(root, output, path):
        raise ValueError(f"Evidence must reference project source: {relative!r}.")
    parts = path.relative_to(root).parts
    if any(glob_match("/".join(parts), pattern) for pattern in excludes):
        raise ValueError(f"Evidence path was excluded: {relative!r}.")
    name = path.name.lower()
    if (name.startswith(".env") and not name.endswith((".example", ".sample", ".template"))
            or name in {".netrc", ".npmrc", "credentials", "id_rsa", "id_ed25519"}
            or name.endswith((".pem", ".key", ".pfx", ".p12"))):
        raise ValueError("Use evidence that describes secret handling without reading secret files.")
    return path


def revision_pair(repo, comparison):
    if not repo:
        raise ValueError("--compare needs a Git repository.")
    result = []
    for name in comparison.split(".."):
        oid = git_text(repo, "rev-parse", "--verify", "--end-of-options", f"{name}^{{commit}}")
        if not oid or not re.fullmatch(r"[a-f0-9]{40,64}", oid):
            raise ValueError("A comparison revision did not resolve to a local Git commit.")
        result.append(oid)
    return result


def git_state(repo, root, output=None):
    if repo is None:
        return {"revision": None, "dirty": None, "status_fingerprint": None}
    locations = {output, root / "project-insight"} if output is not None else set()
    specs = [f":(top,literal,exclude){path.relative_to(repo).as_posix()}"
             for path in sorted(locations) if within(repo, path)]
    base = [".", *specs]
    revision = git_text(repo, "rev-parse", "--verify", "HEAD")
    # Disable fsmonitor and skip optional index writes. Use stable NUL-delimited status.
    result = git(root, "-c", "core.fsmonitor=false", "status", "--porcelain=v1",
                 "-z", "--untracked-files=all", "--no-renames", "--", *base)
    if result is None or result.returncode:
        return {"revision": revision, "dirty": None, "status_fingerprint": None}
    status = result.stdout
    if output is not None:
        checked = {}
        source_entries = []
        for entry in status.split(b"\0"):
            if not entry:
                continue
            path = repo / os.fsdecode(entry[3:])
            for parent in path.parents:
                if parent == root or not within(root, parent):
                    source_entries.append(entry + b"\0")
                    break
                if parent not in checked:
                    checked[parent] = managed_root(parent)
                if checked[parent]:
                    break
        status = b"".join(source_entries)
    return {"revision": revision, "dirty": bool(status), "status_fingerprint": digest(status)}


def artifact_git(metadata, state, component_git):
    if "sections_by_component" in metadata:
        return {key: component_git.get(key, state) for key in metadata["sections_by_component"]}
    return component_git.get(metadata.get("component"), state)


def freshness(root, output, files, state, excludes=(), *, component_git=None, legacy_system=False):
    result = {}
    fingerprints = {}
    for rel, meta in files.items():
        if meta["section"] == "metadata":
            continue
        path = safe_join(output, rel)
        if not path.is_file():
            result[rel] = "missing"
            continue
        if file_digest(path) != meta["digest"]:
            result[rel] = "manually changed"
            continue
        if legacy_system and rel.startswith("system/"):
            result[rel] = "legacy layout"
            continue
        if meta.get("verification") == "stale":
            result[rel] = "stale"
            continue
        if meta.get("git") != artifact_git(meta, state, component_git or {}):
            result[rel] = "potentially outdated"
            continue
        sources = meta.get("sources", {})
        for source in sources:
            if source not in fingerprints:
                try:
                    evidence = source_path(root, output, source, excludes)
                    fingerprints[source] = file_digest(evidence) if evidence.is_file() else None
                except (ValueError, OSError):
                    fingerprints[source] = None
        if any(fingerprints[source] != value for source, value in sources.items()):
            result[rel] = "potentially outdated"
        else:
            result[rel] = meta.get("verification", "generated; verification pending")
    return result
