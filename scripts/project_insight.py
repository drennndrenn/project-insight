"""JSON protocol used internally by the installed Project Insight skill."""

import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from artifacts import apply_output, publish
from command import EXAMPLE, VERSION, parse
from components import describe, legacy_roots, plan_for, targets
from ignore_output import protect_output
from workspace import (
    DEFAULT_OUTPUT, MANIFEST, digest, file_digest, freshness, generated_path, git_state, inventory, json_bytes,
    output_path, revision_pair, safe_join, save_lock, secret_guard, within, workspace,
)


def resolve(payload, parsed):
    options = parsed["options"]
    relative_output = options.get("output", DEFAULT_OUTPUT)
    root, repo = workspace(
        payload.get("cwd"), options.get("workspace", payload.get("workspace")),
        payload.get("active_workspace"), git_fallback=payload.get("git_fallback") is not False,
        selected_output=relative_output,
    )
    output = output_path(root, {"output": relative_output})
    install = Path(__file__).resolve().parents[1]
    if within(install, root) or within(install, output) or within(output, install):
        raise ValueError("Project documentation belongs in the active project, outside the skill installation.")
    return {"root": root, "repo": repo, "output": output, "parsed": parsed}


def resolve_scope(root, output, parsed, components):
    options = parsed["options"]
    value = options.get("scope", ".")
    identities = [item for item in components if item["id"].casefold() == value.casefold()
                  and item.get("available", True)]
    path = safe_join(root, value, dot=True)
    scope = safe_join(root, identities[0]["path"], dot=True) if identities else path
    if identities and path.exists() and path != scope:
        raise ValueError("The scope matches both a component identifier and a different source path. Use the component source path.")
    sections = set(parsed.get("sections", []))
    if not scope.exists() and not (sections and sections <= {"compare", "changes"}):
        raise ValueError("The requested --scope does not exist in the active workspace.")
    if generated_path(root, output, scope):
        raise ValueError("Choose a source scope outside generated output, caches and repository metadata.")
    return scope


def inspect(payload, context):
    root, repo, output = context["root"], context["repo"], context["output"]
    parsed = context["parsed"]
    options, special = parsed["options"], parsed["special"]
    transient = options.get("no-save") and not (options.get("verify") or options.get("refresh"))
    discovery = payload.get("discovery") is True and payload["action"] == "resolve" and not special
    data, files = inventory(output, root=root)
    prior = data.get("components", [])
    if not isinstance(prior, list):
        raise ValueError("Invalid recorded component inventory.")
    if special == "list":
        classification, components = data.get("classification", "unknown"), prior
        legacy = []
    else:
        preferred_ids = None
        if special == "migrate":
            from local_migration import legacy_ids
            legacy = legacy_roots(root, output, [], discover=True)
            preferred_ids = legacy_ids(root, legacy)
        classification, components = describe(root, output, payload.get("components"), prior,
                                              options.get("exclude", []), preferred_ids)
        if special != "migrate":
            legacy = legacy_roots(root, output, components)
    scope = root if discovery else resolve_scope(root, output, parsed, components)
    if "scope" in options and not discovery:
        # Keep workspace-relative paths in report metadata even when requested by ID.
        options["scope"] = scope.relative_to(root).as_posix()
    if transient:
        files = {}
    state = git_state(repo, root, output)
    component_git, repos, pins = {}, {}, {}
    for item in components:
        component_root = safe_join(root, item["path"], dot=True)
        component_repo = safe_join(root, item["git_root"], dot=True) if item.get("git_root") is not None else None
        if component_repo and component_root.is_dir() and component_repo.is_dir():
            repos[item["id"]] = component_repo
        component_git[item["id"]] = git_state(repos.get(item["id"]), component_root, output)
    if classification == "frontend-only":
        if len(component_git) == 1:
            component_git["system"] = next(iter(component_git.values()))
        else:
            component_git["system"] = {
                "revision": None, "dirty": any(item["dirty"] for item in component_git.values()),
                "status_fingerprint": digest(json_bytes(component_git)),
            }
    limitations = []
    if classification == "unknown":
        limitations.append("Workspace classification is uncertain. Documentation follows the identified components.")
    selected = [] if special or discovery else targets(root, scope, components, classification)
    if not special and not discovery and not selected:
        raise ValueError("The scope does not intersect a discovered component. Provide its reviewed component root.")
    git_sections = set(parsed.get("sections", [])) & {"compare", "changes"}
    if git_sections and not discovery:
        suitable = False
        for item in selected:
            member_repos = [(key, repos[key]) for key in item.get("members", [item["id"]]) if key in repos]
            if not member_repos:
                item["unavailable_git"] = git_sections
                limitations.append(f"{item['name']}: selected Git operations require a local repository.")
                continue
            suitable = True
            if "compare" in git_sections:
                for key, component_repo in member_repos:
                    pins[key] = revision_pair(component_repo, options["compare"])
        if not suitable:
            if payload.get("components") is not None or payload.get("action") == "save":
                raise ValueError("The requested Git analysis needs a Git repository within the selected workspace.")
            limitations.append("Complete the workspace census to locate repositories for the requested Git analysis.")
            selected = []
    plan, groups = plan_for(parsed, files, selected)
    legacy_system = classification not in {"unknown", "frontend-only"} and safe_join(output, "system").is_dir()
    if legacy_system:
        limitations.append("Existing system/ documentation is a legacy layout and was preserved.")
    context.update(
        scope=scope, git=state, component_git=component_git, components=components, classification=classification,
        pins=[oid for pair in pins.values() for oid in pair],
        comparison_commits_by_component=pins, plan=plan, component_plans=groups,
        legacy_outputs=legacy, legacy_system=legacy_system, limitations=limitations,
        inventory=lambda: (data, files),
    )
    context["routing"] = digest(json_bytes([str(root), str(output), str(scope), classification, plan]))
    return data, files


def response(context, data, files):
    parsed, output = context["parsed"], context["output"]
    statuses = freshness(context["root"], output, files, context["git"], parsed["options"].get("exclude", []),
                         component_git=context["component_git"], legacy_system=context["legacy_system"])
    for key, meta in files.items():
        if meta["section"] == "metadata":
            path = safe_join(output, key)
            statuses[key] = ("missing" if not path.is_file() else
                             "metadata" if file_digest(path) == meta["digest"] else "manually changed")
    transient = parsed["options"].get("no-save") and not (parsed["options"].get("verify") or parsed["options"].get("refresh"))
    if transient:
        data = {}
    for key, meta in data.get("manual_artifacts", {}).items():
        path = safe_join(output, key)
        statuses[key] = ("missing" if not path.is_file() else
                         "migrated manual (protected)" if file_digest(path) == meta["digest"] else "manually changed")
    if data:
        statuses[MANIFEST] = "metadata"
    comparisons = context["comparison_commits_by_component"]
    return {
        "workspace": str(context["root"]), "scope_path": str(context["scope"]),
        "routing": context["routing"],
        "git_root": str(context["repo"]) if context["repo"] else None,
        "output_path": str(output), "comparison_commits": next(iter(comparisons.values())) if len(comparisons) == 1 else [],
        "comparison_commits_by_component": comparisons,
        "git": context["git"], "component_git": context["component_git"],
        "components": context["components"], "classification": context["classification"],
        "legacy_outputs": context["legacy_outputs"], "legacy_system": context["legacy_system"],
        "limitations": context["limitations"], "inventory": statuses, "previous_run": data.get("run"),
        "plan": None if parsed["special"] else context["plan"], "component_plans": context["component_plans"],
    }


def save(payload, context):
    root, output = context["root"], context["output"]
    with save_lock(output):
        data, files = inspect(payload, context)
        routing = context["routing"]
        if payload.get("routing", routing) != routing:
            raise ValueError("Workspace or artifact routing changed after planning. Resolve again before saving.")
        if context["parsed"]["special"] == "migrate":
            from local_migration import migrate
            preview = migrate(context, data, files, True)
            if not preview["planned"]:
                return {**preview, "dry_run": False}
        with protect_output(root, output, data, files) as ignore_status:
            if ignore_status == "added":
                data, files = inspect(payload, context)
                if context["routing"] != routing:
                    raise ValueError("Artifact routing changed during the save. Resolve again before saving.")
            if context["parsed"]["special"] == "migrate":
                return {**migrate(context, data, files, False), "gitignore": ignore_status}
            context["working_tree_dirty"] = git_state(context["repo"], root)["dirty"]
            manifest = safe_join(output, MANIFEST)
            prior = manifest.read_bytes() if data else None
            changes, originals, run, limitations = publish(payload, context)
            archive = apply_output(output, changes, originals, prior, run)
            return {"workspace": str(root), "output_path": str(output),
                    "written": sorted(key for key, value in changes.items() if value is not None),
                    "archived": archive, "limitations": limitations, "gitignore": ignore_status}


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
    if action == "save" and (parsed["special"] == "list" or parsed["options"].get("no-save")):
        raise ValueError("This invocation does not save documentation.")
    context = resolve(payload, parsed)
    if parsed["special"] == "migrate" and (action == "resolve" or parsed["options"].get("dry-run")):
        from local_migration import migrate
        return migrate(context, *inspect(payload, context), True)
    if action == "save":
        return save(payload, context)
    return response(context, *inspect(payload, context))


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
