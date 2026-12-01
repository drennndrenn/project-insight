"""Workspace boundaries, read-only Git metadata, and managed inventory."""

import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess

from command import path_parts

OWNER = "project-insight:managed:v1"
MANIFEST = "manifest.json"
INDEX = "README.md"
EVIDENCE = "evidence/source-references.json"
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


def workspace(cwd, explicit, active=None, *, git_fallback=False):
    if not isinstance(cwd, str) or not Path(cwd).is_absolute():
        raise ValueError("Provide the absolute working directory.")
    cwd = Path(cwd).resolve(strict=True)
    if not cwd.is_dir():
        raise ValueError("The working directory must be a directory.")
    forbidden = {Path.home().resolve(), *((Path.home() / name).resolve()
                                         for name in ("Desktop", "Documents", "Downloads"))}
    candidate = explicit if explicit is not None else active
    if candidate is not None:
        if not isinstance(candidate, str):
            raise ValueError("Provide the active workspace root as a path.")
        if Path(candidate).is_absolute():
            root = Path(candidate).resolve(strict=True)
        elif explicit is not None:
            root = safe_join(cwd, candidate, dot=True).resolve(strict=True)
        else:
            raise ValueError("Provide the absolute active Codex workspace root.")
        if not root.is_dir() or (explicit is None and not within(root, cwd)):
            raise ValueError("The active Codex workspace must contain the working directory.")
    else:
        git_root = git_text(cwd, "rev-parse", "--show-toplevel") if git_fallback else None
        root = Path(git_root).resolve() if git_root else cwd
    if root in forbidden or root == Path(root.anchor):
        raise ValueError("The workspace boundary is ambiguous. Select the intended project directory.")
    git_root = git_text(root, "rev-parse", "--show-toplevel")
    repo = root if git_root and Path(git_root).resolve() == root else None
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


def inventory(output):
    path = safe_join(output, MANIFEST)
    if not path.exists():
        return {}, {}
    data = read_json(path)
    if not isinstance(data, dict) or data.get("owner") != OWNER or not isinstance(data.get("files"), dict):
        raise ValueError("An existing manifest is not recognized as Project Insight metadata. Choose another --output.")
    files = data["files"]
    for rel, metadata in files.items():
        if (not re.fullmatch(r"(?:(?:[a-zA-Z0-9_-]{1,80}/)?(?:reports/[^/]+\.md|"
                             r"diagrams/[^/]+\.(?:mmd|drawio|svg|png)|"
                             r"traces/[^/]+/(?:report\.md|flow(?:-\d+)?\.(?:mmd|drawio|svg|png))|"
                             r"evidence/source-references\.json)|README\.md)", rel)
                or not isinstance(metadata, dict) or not isinstance(metadata.get("section"), str)
                or not HASH.fullmatch(str(metadata.get("digest")))):
            raise ValueError("The existing Project Insight manifest has invalid file ownership records.")
        path_parts(rel)
    return data, files


def managed_root(path):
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


def source_path(root, output, relative, excludes):
    path = safe_join(root, relative)
    parts = path.relative_to(root).parts
    if within(output, path) or any(part.lower() in EXCLUDED for part in parts):
        raise ValueError(f"Evidence must reference project source: {relative!r}.")
    if any(glob_match("/".join(parts), pattern) for pattern in excludes):
        raise ValueError(f"Evidence path was excluded: {relative!r}.")
    for parent in path.parents:
        if parent == root:
            break
        if managed_root(parent):
            raise ValueError(f"Evidence crosses an excluded documentation boundary: {relative!r}.")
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
        if meta.get("git") != (component_git or {}).get(meta.get("component"), state):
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
