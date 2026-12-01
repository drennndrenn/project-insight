"""JSON protocol used internally by the installed Project Insight skill."""

import json
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True

from artifacts import apply_output, publish
from command import EXAMPLE, VERSION, parse, routes
from workspace import (
    EVIDENCE, EXCLUDED, INDEX, MANIFEST, digest, file_digest, freshness, git_state, inventory,
    output_path, revision_pair, safe_join, secret_guard, within, workspace,
)


def resolve(payload, parsed):
    options = parsed["options"]
    root, repo = workspace(payload.get("cwd"), payload.get("workspace"))
    output = output_path(root, {"output": options.get("output", "project-insight")})
    install = Path(__file__).resolve().parents[1]
    if within(install, root) or within(install, output) or within(output, install):
        raise ValueError("Project documentation belongs in the active project, outside the skill installation.")
    if parsed["special"] == "list":
        scope = root
    else:
        scope = safe_join(root, options["scope"], dot=True)
        if not scope.exists() and not (set(parsed["sections"]) <= {"compare", "changes"} and parsed["sections"]):
            raise ValueError("The requested --scope does not exist in the active workspace.")
        if within(output, scope):
            raise ValueError("The requested scope is inside the documentation destination.")
        if any(part.lower() in EXCLUDED for part in scope.relative_to(root).parts):
            raise ValueError("Choose a source scope outside generated output, caches and repository metadata.")
        if any((directory / ".git").exists() for directory in (scope, *scope.parents)
               if directory != root and within(root, directory)):
            raise ValueError("The requested scope crosses a nested repository boundary.")
    if "changes" in parsed.get("sections", []) and repo is None:
        raise ValueError("--changes needs a Git repository.")
    pins = revision_pair(repo, options["compare"]) if "compare" in options else []
    return {"root": root, "repo": repo, "output": output, "parsed": parsed, "scope": scope, "pins": pins}


def inspect(context):
    root, repo, output = context["root"], context["repo"], context["output"]
    options = context["parsed"]["options"]
    transient = options.get("no-save") and not (options.get("verify") or options.get("refresh"))
    data, files = ({}, {}) if transient else inventory(output)
    state = git_state(repo, root, output)
    return data, files, state


def response(context, data, files, state):
    parsed = context["parsed"]
    options = parsed["options"]
    statuses = freshness(context["root"], context["output"], files, state, options.get("exclude", []))
    if any(key in files for key in (INDEX, EVIDENCE)):
        for key in (INDEX, EVIDENCE):
            if key in files:
                path = safe_join(context["output"], key)
                if not path.is_file():
                    statuses[key] = "missing"
                else:
                    statuses[key] = "metadata" if file_digest(path) == files[key]["digest"] else "manually changed"
        statuses[MANIFEST] = "metadata"
    return {
        "workspace": str(context["root"]), "scope_path": str(context["scope"]),
        "git_root": str(context["repo"]) if context["repo"] else None,
        "output_path": str(context["output"]), "comparison_commits": context["pins"],
        "git": state, "inventory": statuses, "previous_run": data.get("run"),
        "plan": None if parsed["special"] else routes(parsed, files),
    }


def save(payload, context):
    output = context["output"]
    lock_name = f"project-insight-{digest(os.path.normcase(str(output)).encode())}.lock"
    lock = Path(tempfile.gettempdir()) / lock_name
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise ValueError("This destination is locked by another Project Insight save. Retry after it completes.") from None
    try:
        os.close(fd)
        data, files, state = inspect(context)
        context.update(
            git=state, plan=routes(context["parsed"], files),
            inventory=lambda: (data, files),
            working_tree_dirty=git_state(context["repo"], context["root"])["dirty"],
        )
        manifest = safe_join(output, MANIFEST)
        prior = manifest.read_bytes() if data else None
        changes, originals, run, limitations = publish(payload, context)
        archive = apply_output(output, changes, originals, prior, run)
        return {"workspace": str(context["root"]), "output_path": str(output),
                "written": sorted(changes), "archived": archive, "limitations": limitations}
    finally:
        lock.unlink(missing_ok=True)


def dispatch(payload):
    if not isinstance(payload, dict):
        raise ValueError("Provide a JSON object.")
    action, command = payload.get("action"), payload.get("command")
    parsed = parse(command)
    secret_guard(command)
    if action == "parse":
        return {"version": VERSION, **parsed}
    if action not in {"resolve", "save"}:
        raise ValueError("Unknown helper action.")
    if parsed["special"] in {"help", "version"}:
        if action == "save":
            raise ValueError("Informational commands never save documentation.")
        return {"version": VERSION, **parsed}
    if action == "save" and (parsed["special"] or parsed["options"].get("no-save")):
        raise ValueError("This invocation does not save documentation.")
    context = resolve(payload, parsed)
    if action == "save":
        return save(payload, context)
    return response(context, *inspect(context))


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        answer = {"ok": True, **dispatch(payload)}
        code = 0
    except (ValueError, TypeError, OSError, KeyError) as error:
        message = str(error)
        try:
            secret_guard(message)
        except ValueError:
            message = "A required input contained sensitive material."
        answer = {"ok": False, "error": message, "example": EXAMPLE}
        code = 2
    sys.stdout.buffer.write((json.dumps(answer, ensure_ascii=False) + "\n").encode())
    return code


if __name__ == "__main__":
    raise SystemExit(main())
