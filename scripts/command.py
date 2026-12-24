"""Argument grammar and output routing for Project Insight prompts."""

import re
import unicodedata
from pathlib import PureWindowsPath

VERSION = "2.0.0"
SKILL = "$project-insight"
EXAMPLE = '$project-insight --data --type=dfd --level=1'
STANDARD = {
    "overview": "overview", "architecture": "architecture", "tools": "technology-stack",
    "data": "data-flow", "database": "database", "api": "api", "workflow": "workflow",
    "features": "features", "structure": "project-structure", "deployment": "deployment",
    "integrations": "integrations", "users": "user-roles", "dependencies": "dependencies",
    "algorithms": "algorithms", "testing": "testing", "limitations": "limitations",
    "setup": "setup", "onboarding": "onboarding", "handover": "handover",
    "glossary": "glossary", "faq": "faq", "defense": "defense-questions",
}
DEFAULT = ["overview", "architecture", "tools", "data", "features", "structure"]
ADVANCED = {"verify": "verification"}
RETIRED = {
    "audit": "$ultimate-qa audit",
    "improve": "$ultimate-qa audit",
    "risks": "$ultimate-qa audit",
    "security": "$security-privacy-review",
    "requirements": "$project-insight --features --workflow",
    "changes": "$change-report working",
    "compare": "$change-report --from main --to HEAD",
}
ANALYSIS_NOTES = "reports/analysis-notes.md"
DIAGRAMS = {
    "architecture": ("system-context", "system-architecture"),
    "data": ("data-flow",), "database": ("database-erd",), "api": ("api-sequence",),
    "workflow": ("workflow",), "deployment": ("deployment",), "users": ("user-interactions",),
    "dependencies": ("dependencies",), "algorithms": ("algorithms",), "trace": ("flow",),
}
TYPES = {
    "flowchart": "architecture data workflow deployment users dependencies algorithms trace",
    "sequence": "architecture data api workflow integrations trace",
    "erd": "database data", "dfd": "data trace", "c4": "architecture",
    "class": "architecture database dependencies", "state": "workflow features data trace",
    "activity": "workflow data algorithms users trace", "usecase": "users features overview",
    "deployment": "architecture deployment", "network": "architecture deployment integrations",
    "ml-pipeline": "algorithms data trace", "context": "architecture data",
    "architecture": "architecture", "component": "architecture dependencies",
    "user-interaction": "users",
}
MODES = {"text", "diagram", "both", "table"}
SPECIAL = {"help", "version", "list", "migrate"}
ENUMS = {
    "format": "mermaid drawio svg png", "audience": "developer client academic management handover",
    "depth": "basic standard deep", "direction": "TB LR BT RL",
}
VALUES = set(ENUMS) | {"type", "level", "scope", "focus", "exclude", "language", "output", "trace", "workspace"}
FLAGS = set(STANDARD) | set(ADVANCED) | MODES | SPECIAL | {
    "all", "refresh", "no-save", "evidence", "keep-source", "dry-run",
}
RESERVED = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{n}" for p in ("COM", "LPT") for n in "123456789¹²³"}


class RetiredOption(ValueError):
    def __init__(self, key, prefix):
        self.example = prefix + RETIRED[key][1:]
        super().__init__(f"Option --{key} was retired in Project Insight 2.0. For example, use {self.example}.")


def path_parts(value, *, pattern=False, dot=False):
    """Apply a portable relative-path grammar before access to the filesystem."""
    if not isinstance(value, str) or not value:
        raise ValueError("A nonempty relative workspace path is required.")
    path = value.replace("\\", "/")
    if dot and path == ".":
        return ()
    if path.startswith("/"):
        raise ValueError(f"Absolute paths are outside the command scope: {value!r}.")
    parts = tuple(part for part in path.rstrip("/").split("/") if part != ".")
    if not parts and not dot:
        raise ValueError("Choose a relative path below the workspace root.")
    for part in parts:
        invalid = '<>:"|' if pattern else '<>:"|?*'
        if (not part or part in {".", ".."} or part.endswith((" ", "."))
                or any(ch in invalid or ord(ch) < 32 for ch in part)
                or part.split(".")[0].upper() in RESERVED):
            raise ValueError(f"Use a safe relative workspace path for {value!r}.")
    if PureWindowsPath(path).is_absolute():
        raise ValueError(f"Absolute paths are outside the command scope: {value!r}.")
    return parts


def tokens(command):
    """Keep backslashes literal so quoted Windows paths survive prompt parsing."""
    if not isinstance(command, str) or any(ord(ch) < 32 and ch not in "\t\n\r" for ch in command):
        raise ValueError("Provide a Project Insight command as text.")
    result, word = [], []
    quote = None
    for char in command.strip():
        if quote:
            if char == quote:
                quote = None
            else:
                word.append(char)
        elif char in {"'", '"'}:
            quote = char
        elif char.isspace():
            if word:
                result.append("".join(word))
                word.clear()
        else:
            word.append(char)
    if quote:
        raise ValueError("Close the quoted option value.")
    if word:
        result.append("".join(word))
    return result


def parse(command):
    words = tokens(command)
    if not words or words[0] not in {SKILL, "/project-insight"}:
        raise ValueError(f"Start the prompt command with {SKILL} or /project-insight.")
    options = {}
    index = 1
    while index < len(words):
        token = words[index]
        index += 1
        if not token.startswith("--"):
            raise ValueError(f"Unexpected argument {token!r}. Quote values that contain spaces.")
        key, eq, value = token[2:].partition("=")
        if key in RETIRED:
            raise RetiredOption(key, words[0][0])
        if key in FLAGS and not eq:
            options[key] = True
            continue
        if key not in VALUES:
            message = "does not take a value" if key in FLAGS else "is unknown"
            raise ValueError(f"Option --{key} {message}.")
        if not eq and index < len(words) and not words[index].startswith("--"):
            value = words[index]
            index += 1
        if not value.strip() or value.startswith("--"):
            raise ValueError(f"Option --{key} requires a value.")
        if key == "exclude":
            options.setdefault(key, [])
            if value not in options[key]:
                options[key].append(value)
        elif key in options and options[key] != value:
            raise ValueError(f"Conflicting values for --{key}.")
        else:
            options[key] = value
    specials = sorted(SPECIAL & options.keys())
    if specials:
        allowed = {
            "list": {"list", "output", "workspace"},
            "migrate": {"migrate", "dry-run", "output", "workspace"},
        }.get(specials[0], set(specials[:1]))
        if options.keys() - allowed:
            raise ValueError("--help and --version stand alone. --list accepts --output and --workspace. --migrate also accepts --dry-run.")
        if "output" in options:
            options["output"] = "/".join(path_parts(options["output"]))
        return {"special": specials[0], "options": options}
    if options.get("dry-run"):
        raise ValueError("--dry-run requires --migrate.")
    modes = MODES & options.keys()
    if len(modes) > 1:
        raise ValueError("Use one output mode: --text, --diagram, --both, or --table.")
    mode = next(iter(modes), "both")
    if mode in {"text", "table"} and {"format", "type", "level", "direction", "keep-source"} & options.keys():
        raise ValueError("Diagram options require --both or --diagram. Or omit the diagram options.")
    for key, allowed in ENUMS.items():
        if key in options and options[key] not in allowed.split():
            raise ValueError(f"--{key} must be one of {allowed}.")
    if options.get("keep-source") and options.get("format", "png") not in {"png", "svg"}:
        raise ValueError("--keep-source requires PNG or SVG output.")
    for key in ("scope", "output"):
        if key in options:
            options[key] = "/".join(path_parts(options[key], dot=key == "scope")) or "."
    if "exclude" in options:
        options["exclude"] = list(dict.fromkeys(
            "/".join(path_parts(value, pattern=True)) for value in options["exclude"]
        ))
    if options.get("no-save") and "output" in options and not (options.get("verify") or options.get("refresh")):
        raise ValueError("--output sets a save destination. With --no-save use it only to read prior output for --verify or --refresh.")
    kind = options.get("type")
    if kind is not None and kind not in TYPES:
        raise ValueError(f"Unknown diagram type {kind!r}. Use --help for available types.")
    if "level" in options:
        kind = kind or "dfd"
        allowed = {"dfd": ("0", "1", "2"), "c4": ("1", "2", "3", "4")}.get(kind, ())
        if options["level"] not in allowed:
            raise ValueError("--level accepts 0–2 for DFD and 1–4 for C4.")
        if kind == "dfd" and options["level"] == "2" and "focus" not in options:
            raise ValueError('--level=2 for DFD requires --focus="Process name".')
    if kind:
        options["type"] = kind
    sections = list(STANDARD) if options.get("all") else [k for k in STANDARD if k in options]
    sections += [k for k in (*ADVANCED, "trace") if k in options]
    if not sections and not options.get("refresh"):
        sections = DEFAULT[:]
    if kind and sections and not set(sections).intersection(TYPES[kind].split()):
        raise ValueError(f"--type={kind} requires a compatible analysis: {TYPES[kind]}.")
    options.update(
        audience=options.get("audience", "developer"), depth=options.get("depth", "standard"),
        format=options.get("format", "png"), direction=options.get("direction", "TB"),
        language=options.get("language", "English"), scope=options.get("scope", "."),
        output=options.get("output", "project-insight"),
    )
    return {"special": None, "options": options, "sections": sections, "mode": mode}


def slug(subject):
    folded = unicodedata.normalize("NFKD", subject).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")[:65].rstrip("-")
    if not base or base.upper() in RESERVED:
        base = "feature"
    return base


def routes(parsed, inventory, prior_note_sections=()):
    options, mode = parsed["options"], parsed["mode"]
    prior_sections = {meta["section"] for meta in inventory.values()} | set(prior_note_sections)
    sections = parsed["sections"] or [
        section for section in STANDARD if section in prior_sections
    ] or DEFAULT[:]
    kind = options.get("type")
    eligible = set(TYPES[kind].split()) if kind else None
    if eligible is not None and not eligible.intersection(sections):
        raise ValueError(f"--type={kind} has no compatible section in the refresh selection.")
    plan = {}
    for section in sections:
        if section == "trace":
            trace = slug(options["trace"])
            prior = [meta.get("subject") for rel, meta in inventory.items()
                     if rel.startswith((f"traces/{trace}/", f"diagrams/traces/{trace}/"))]
            if any(subject != options["trace"] for subject in prior):
                import hashlib
                suffix = hashlib.sha256(options["trace"].encode()).hexdigest()[:10]
                trace = f"{trace}-{suffix}"
            report = f"traces/{trace}/report.md"
            base = f"diagrams/traces/{trace}"
        else:
            base = "diagrams"
            stem = STANDARD.get(section) or ADVANCED[section]
            report = f"reports/{stem}.md"
        diagrams = []
        if mode in {"both", "diagram"} and (eligible is None or section in eligible):
            names = DIAGRAMS.get(section, ())
            if kind:
                if section == "architecture" and kind != "architecture":
                    names = ("system-context",) if kind == "context" or (
                        kind == "c4" and options.get("level") == "1"
                    ) else ("system-architecture",)
                elif not names:
                    names = (f"{stem}-{kind}",)
            for name in names:
                fmt = options["format"]
                ext = "mmd" if fmt == "mermaid" else fmt
                diagrams.append({"requested": f"{base}/{name}.{ext}",
                                 "fallback": f"{base}/{name}.mmd" if fmt in {"svg", "png"} else None,
                                 "keep_source": bool(options.get("keep-source"))})
        if mode == "diagram":
            report = None if diagrams else ANALYSIS_NOTES
        plan[section] = {"report": report, "diagrams": diagrams}
    return plan
