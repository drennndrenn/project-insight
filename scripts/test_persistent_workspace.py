"""Exercise the real stdin protocol across fresh Python processes with fixture content."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import unquote

from command import ANALYSIS_NOTES
from test_project_insight import DOC, GRAPH, png_fixture


HELPER = Path(__file__).with_name("project_insight.py")
REPORTS = {
    "tools": "technology-stack.md", "improve": "recommendations.md",
    "limitations": "limitations.md", "users": "user-roles.md",
}


def snapshot(root):
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*") if path.is_file()}


class PersistentWorkspace(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.fixture = Path(temporary.name)
        self.root = self.fixture / "workspace"
        self.root.mkdir()
        self.output = self.root / "project-insight"
        self.components = []
        for relative, name, kind, source in (
            ("apps/portal", "user_app", "frontend", "export const tasks = () => fetch('/api/tasks');"),
            ("apps/console", "admin_dashboard", "frontend", "export const staff = () => fetch('/api/staff');"),
            ("services/api", "backend", "backend", "routes = {'/api/tasks': list, '/api/staff': list}"),
        ):
            file = self.root / relative / ("entry.js" if kind == "frontend" else "server.py")
            file.parent.mkdir(parents=True)
            file.write_text(source + "\n", encoding="utf-8")
            self.components.append({"path": relative, "name": name, "kind": kind,
                                    "evidence": [file.relative_to(self.root).as_posix()]})
        self.source = self.components[-1]["evidence"][0]
        (self.root / "workspace.json").write_text('{"apps": ["apps/*", "services/*"]}\n', encoding="utf-8")

    def call(self, action, args, cwd=None, *, failure=None, **payload):
        payload.update(action=action, command=f"$project-insight {args}", cwd=str(cwd or self.root))
        process = subprocess.run([sys.executable, "-B", str(HELPER)], input=json.dumps(payload).encode(),
                                 capture_output=True, check=False, timeout=35)
        result = json.loads(process.stdout)
        if failure:
            self.assertEqual(process.returncode, 2, result)
            self.assertRegex(result["error"], failure)
        else:
            self.assertEqual(process.returncode, 0, result)
            self.assertTrue(result["ok"])
        return result

    def generate(self, args, cwd=None, *, doc=DOC, fallback=False, failure=None, **context):
        planned = self.call("resolve", args, cwd, **context)
        artifacts = {}
        for route in planned["plan"].values():
            if route["report"]:
                artifacts[route["report"]] = doc
            for diagram in route["diagrams"]:
                if fallback:
                    artifacts[diagram["fallback"]] = GRAPH
                else:
                    artifacts[diagram["requested"]] = png_fixture()
        source = context.get("components", [{}])[0].get("evidence", [self.source])[0]
        saved = self.call("save", args, cwd, failure=failure, routing=planned["routing"], artifacts=artifacts,
                          evidence=[{"claim": "A fixture entry point exists.", "status": "VERIFIED",
                                     "path": source, "artifacts": list(artifacts)}], **context)
        if not failure:
            self.assertEqual(Path(saved["output_path"]), Path(planned["output_path"]))
            self.assertTrue(all((Path(saved["output_path"]) / path).is_file() for path in artifacts))
        return saved

    def manifest(self, output=None):
        return json.loads(((output or self.output) / "manifest.json").read_bytes())

    def assert_links_exist(self):
        for document in [self.output / "README.md", *self.output.glob("*/reports/*.md"),
                         *self.output.glob("*/traces/*/report.md")]:
            for href in re.findall(r"\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
                self.assertTrue((document.parent / unquote(href)).is_file(), (document, href))

    def test_shared_diagram_report_spans_components_and_requires_full_verification_scope(self):
        args = "--overview --setup --users --diagram"
        doc = "# Analysis notes\n\n" + "\n\n".join(
            f"## {item['name']}\n\n### Overview\n\n{item['kind']}\n\n### Setup\n\nSetup notes."
            for item in self.components
        )
        result = self.generate(args, components=self.components, doc=doc)
        self.assertEqual([path for path in result["written"] if path.endswith(".md")],
                         ["README.md", ANALYSIS_NOTES])
        self.assertEqual((self.output / ANALYSIS_NOTES).read_text(encoding="utf-8"), doc)
        metadata = self.manifest()["files"][ANALYSIS_NOTES]
        coverage = {item["name"]: ["overview", "setup"] for item in self.components}
        self.assertEqual(metadata["sections_by_component"], coverage)
        self.assertEqual(set(metadata["git"]), set(coverage))
        self.assertEqual(metadata["evidence"], "evidence/source-references.json")
        self.assert_links_exist()
        self.generate("--verify --scope=backend", verification={ANALYSIS_NOTES: "verified"},
                      failure="Verification is limited to the selected components")
        self.generate("--verify", verification={ANALYSIS_NOTES: "verified"})
        self.assertEqual(self.call("resolve", "--list")["inventory"][ANALYSIS_NOTES], "verified")
        scoped = self.call("resolve", "--refresh --diagram --scope=backend")["plan"]
        self.assertEqual(set(scoped), {"overview", "setup", "users"})

    @unittest.skipUnless(shutil.which("git"), "Git is unavailable")
    def test_sequential_invocations_and_nested_git_restore_registry(self):
        api = self.root / "services/api"
        portal = self.root / "apps/portal"
        console = self.root / "apps/console"
        for repository in (api, portal):
            subprocess.run(["git", "init", "-q", str(repository)], capture_output=True, check=True)
        for args in (["add", "server.py"], ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                                             "commit", "-qm", "Fixture source"]):
            subprocess.run(["git", "-C", str(api), *args], capture_output=True, check=True)
        sources = snapshot(self.root)
        self.call("resolve", "--tools --no-save", discovery=True)
        self.call("save", "--tools --no-save", failure="does not save")
        self.assertEqual(snapshot(self.root), sources)

        self.generate("--tools", components=self.components, active_workspace=str(self.root))
        first = self.manifest()
        tools = {path: entry for path, entry in first["files"].items() if path.endswith(REPORTS["tools"])}
        self.assertEqual(len(tools), 3)
        self.assertEqual(first["workspace"]["output"], "project-insight")
        self.generate("--improve", portal)
        self.generate("--limitations", api, active_workspace=str(api))
        self.generate("--users")
        accumulated = self.manifest()
        self.assertEqual(accumulated["workspace"]["id"], first["workspace"]["id"])
        self.assertEqual(len(accumulated["analysis_history"]), 4)
        self.assertEqual(accumulated["classification"], "full-stack")
        self.assertEqual({path: accumulated["files"][path] for path in tools}, tools)
        for component in ("user_app", "admin_dashboard", "backend"):
            self.assertEqual({path.name for path in (self.output / component / "reports").iterdir()},
                             set(REPORTS.values()))
            self.assertTrue((self.output / component / "diagrams/user-interactions.png").is_file())

        options = '--improve --scope="admin_dashboard"'
        other = {path: contents for path, contents in snapshot(self.output).items()
                 if path.startswith(("backend/", "user_app/")) or path in tools}
        # A later census uses a different name for the same source directory.
        renamed = {**self.components[1], "name": "dashboard"}
        updated = self.generate(options, console, doc="# Revised recommendations\n", components=[renamed])
        target = "admin_dashboard/reports/recommendations.md"
        self.assertEqual({path for path in updated["written"] if "/reports/" in path}, {target})
        self.assertEqual((self.output / target).read_text(encoding="utf-8"), "# Revised recommendations\n")
        archive = [path for path in updated["archived"] if path.endswith(target)]
        self.assertEqual(len(archive), 1)
        self.assertEqual((self.output / archive[0]).read_text(encoding="utf-8"), DOC)
        self.assertEqual({path: (self.output / path).read_bytes() for path in other}, other)

        (self.output / target).write_text("# Manual edit\n", encoding="utf-8")
        before_collision = snapshot(self.output)
        self.generate(options, console, failure="Protected manual or edited")
        self.assertEqual(snapshot(self.output), before_collision)
        self.generate("--risks --audit", api)
        self.generate("--verify --scope=admin_dashboard", console)
        self.generate("--changes --scope=backend", api)
        self.generate("--compare=HEAD..HEAD --scope=backend", api)
        comparison = self.manifest()["files"]["backend/reports/comparison.md"]
        self.assertEqual(comparison["comparison_commits"]["backend"], [comparison["source_revisions"]["backend"]] * 2)
        self.generate('--trace="Staff records" --scope=admin_dashboard', console)
        self.assertTrue((self.output / "admin_dashboard/diagrams/traces/staff-records/flow.png").is_file())
        self.generate("--users --diagram --scope=admin_dashboard", console, fallback=True)
        self.assertTrue((self.output / "admin_dashboard/diagrams/user-interactions.png").is_file())
        self.assertTrue((self.output / "admin_dashboard/diagrams/user-interactions.mmd").is_file())
        self.assertEqual(set(self.root.rglob("project-insight")), {self.output})
        self.assertFalse((self.output / "system").exists())
        self.assertEqual({path: (self.root / path).read_bytes() for path in sources}, sources)
        self.assert_links_exist()

    def test_combined_selectors_custom_output_and_list(self):
        combined = "--tools --improve --limitations --users"
        self.generate(combined, components=self.components)
        ordinary = self.manifest()
        self.generate("--tools --output=docs/review", components=self.components)
        self.generate('--improve --output=docs/review --scope="admin_dashboard"', self.root / "apps/console")
        alternative = self.root / "docs/review"
        self.assertEqual(self.manifest(alternative)["workspace"]["output"], "docs/review")
        self.assertEqual(ordinary["workspace"]["id"], self.manifest(alternative)["workspace"]["id"])
        default_listing = self.call("resolve", "--list", self.root / "apps/console")
        self.assertEqual(Path(default_listing["output_path"]), self.output)
        self.assertEqual(set(default_listing["inventory"]), set(ordinary["generated_paths"]))
        scoped = self.call("resolve", "--refresh --scope=admin_dashboard")
        self.assertEqual(set(scoped["plan"]), {"tools", "improve", "limitations", "users"})
        for component in ("user_app", "admin_dashboard", "backend"):
            self.assertEqual({path.name for path in (self.output / component / "reports").iterdir()},
                             set(REPORTS.values()))
        self.assert_links_exist()

    def test_frontend_only_and_routing_change_guard(self):
        self.generate("--tools", components=self.components[:2])
        self.assertEqual(self.manifest()["classification"], "frontend-only")
        self.assertTrue((self.output / "system/reports/technology-stack.md").is_file())
        planned = self.call("resolve", "--improve", self.root / "apps/console")
        self.call("save", "--improve", self.root / "apps/console", workspace=str(self.root / "apps/console"),
                  routing=planned["routing"], failure="routing changed")
        self.assertEqual(set(self.root.rglob("project-insight")), {self.output})

    def test_ambiguous_and_invalid_parent_registries_fail_before_writes(self):
        self.generate("--tools", components=self.components)
        parent = self.root / "apps"
        nested = {"path": "console", "name": "console", "kind": "frontend", "evidence": ["console/entry.js"]}
        self.generate("--tools", parent, workspace=str(parent), components=[nested])
        self.call("resolve", "--improve", parent / "console", failure="Several Project Insight workspaces")
        manifest = self.output / "manifest.json"
        data = self.manifest()
        data["components"][0]["prefix"] = "../outside"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        before = snapshot(self.root)
        self.call("save", "--improve", failure="invalid component documentation path")
        self.call("resolve", "--improve", parent / "portal", failure="unreadable Project Insight registry")
        self.assertEqual(snapshot(self.root), before)

    def test_unrelated_registry_does_not_claim_an_unregistered_project(self):
        self.generate("--tools", components=self.components)
        unrelated = self.root / "unrelated"
        unrelated.mkdir()
        result = self.call("resolve", "--tools", unrelated)
        self.assertEqual(Path(result["workspace"]), unrelated)
        self.assertFalse((unrelated / "project-insight").exists())

        # Historical registrations still apply when a component returns at the same path.
        source = self.root / "apps/console/entry.js"
        content = source.read_bytes()
        source.unlink()
        source.parent.rmdir()
        self.generate("--improve")
        source.parent.mkdir()
        source.write_bytes(content)
        result = self.call("resolve", "--users --scope=admin_dashboard", source.parent)
        self.assertEqual(Path(result["output_path"]), self.output)
        self.assertEqual(set(result["component_plans"]), {"admin_dashboard"})

    @unittest.skipUnless(shutil.which("git"), "Git is unavailable")
    def test_registered_working_directory_precedes_an_outer_git_root(self):
        subprocess.run(["git", "init", "-q", str(self.fixture)], capture_output=True, check=True)
        self.generate("--tools", active_workspace=str(self.root), components=self.components)
        self.generate("--improve")
        self.assertTrue((self.output / "backend/reports/recommendations.md").is_file())
        self.assertFalse((self.fixture / "project-insight").exists())

    def test_migration_preserves_legacy_ids_and_evidence_across_nested_components(self):
        legacy_root = self.root / "apps"
        legacy_components = [
            {**item, "path": item["path"].removeprefix("apps/"),
             "name": "customer" if item["name"] == "user_app" else "staff_console",
             "kind": "full-stack", "evidence": [item["evidence"][0].removeprefix("apps/")]}
            for item in self.components[:2]
        ]
        legacy = legacy_root / "project-insight"
        self.generate("--tools", legacy_root, workspace=str(legacy_root), components=legacy_components)
        before = snapshot(self.root)
        preview = self.call("resolve", "--migrate --dry-run", components=self.components)
        self.assertIn("apps/project-insight", preview["legacy_outputs"])
        self.assertEqual(snapshot(self.root), before)
        migrated = self.call("save", "--migrate", components=self.components, routing=preview["routing"])
        self.assertEqual(migrated["written"], preview["planned"])
        for component in ("customer", "staff_console"):
            report = f"{component}/reports/technology-stack.md"
            self.assertIn(report, migrated["written"])
            self.assertEqual((self.output / report).read_bytes(), (legacy / report).read_bytes())
            evidence = json.loads((self.output / component / "evidence/source-references.json").read_bytes())
            self.assertEqual(evidence["entries"][0]["path"], "apps/portal/entry.js")
            self.assertEqual(evidence["entries"][0]["artifacts"], [report])
        self.assertEqual({path: (self.root / path).read_bytes() for path in before}, before)
        self.assert_links_exist()


if __name__ == "__main__":
    unittest.main(verbosity=2)
