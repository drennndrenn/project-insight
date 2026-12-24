"""Deterministic helper checks. These do not evaluate Codex's prose."""

import base64
import json
from pathlib import Path
import re
import shutil
import subprocess
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

sys.dont_write_bytecode = True

from command import ANALYSIS_NOTES, DEFAULT, DIAGRAMS, STANDARD, TYPES, parse, routes
from project_insight import dispatch
from workspace import digest, save_lock

README = "README.md"
REPORT = "reports/data-flow.md"
TOOLS = "reports/technology-stack.md"
MERMAID = "diagrams/data-flow.mmd"
GRAPH = "flowchart TB\n  A[Client] -->|title| B[Intake]\n"
DOC = "# Intake\nThe client sends a title to intake.\n"
DRAWIO = (
    '<mxfile><diagram><mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
    '<mxCell id="a" parent="1" vertex="1" value="Client"/>'
    '<mxCell id="b" parent="1" vertex="1" value="Intake"/>'
    '<mxCell id="e" parent="1" edge="1" source="a" target="b" value="title"/>'
    '</root></mxGraphModel></diagram></mxfile>'
)


def png_fixture():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    blob = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0\xff\xaa\x11\xaa\xff\xff")) + chunk(b"IEND", b""))
    return {"base64": base64.b64encode(blob).decode()}


class Syntax(unittest.TestCase):
    def test_default_and_full_catalog(self):
        self.assertEqual(parse("$project-insight")["sections"], DEFAULT)
        self.assertEqual(len(STANDARD), 22)
        self.assertEqual(set(routes(parse("$project-insight --all"), {})), set(STANDARD))
        for selector in STANDARD:
            route = routes(parse(f"$project-insight --{selector}"), {})[selector]
            self.assertTrue(route["report"].endswith(f"/{STANDARD[selector]}.md"))
            self.assertEqual(len(route["diagrams"]), len(DIAGRAMS.get(selector, ())))

    def test_order_quotes_repeats_and_types(self):
        a = parse('$project-insight --data --tools --data --focus="Work item" --scope="apps\\back end"')
        b = parse('$project-insight --scope "apps\\back end" --tools --focus "Work item" --data')
        self.assertEqual(a, b)
        self.assertEqual(a["options"]["focus"], "Work item")
        for kind, selectors in TYPES.items():
            route = routes(parse(f"$project-insight --{selectors.split()[0]} --diagram --type={kind}"), {})
            self.assertTrue(next(iter(route.values()))["diagrams"], kind)
        c4 = routes(parse("$project-insight --architecture --type=c4 --level=1"), {})
        self.assertEqual(c4["architecture"]["diagrams"][0]["requested"], "diagrams/system-context.png")

    def test_claude_prefix_preserves_options_and_errors(self):
        options = ' --trace="Submit order" --depth=deep --output="docs/system analysis"'
        self.assertEqual(parse("/project-insight" + options), parse("$project-insight" + options))
        self.assertEqual(parse("/project-insight --help")["special"], "help")
        with self.assertRaisesRegex(ValueError, "Option --dta is unknown"):
            parse("/project-insight --dta")

    def test_invalid_options_fail_before_workspace_access(self):
        invalid = [
            "--dta", "--tools=no", "--text --both", "--format=x", "--table --direction=LR",
            "--scope", '--scope=""', '--scope="x', "--scope=../secret", "--output=C:/test",
            "--output=folder\\..\\escape", "--output=//server/share", "--output=con/f",
            "--output=a:stream", "--audience=expert", "--depth=fast", "--direction=up",
            "--data --level=2", "--data --type=c4", "--data --level=3", "--tools --type=erd",
            "--data --type=flowchart --level=1", "--help --all", "--list --version",
            "--trace", '--trace=""',
            "--tools --no-save --output=docs", "--format=svg --format=png",
        ]
        for args in invalid:
            with self.subTest(args=args), self.assertRaises(ValueError):
                dispatch({"action": "resolve", "command": "$project-insight " + args})

    def test_informational_without_a_workspace(self):
        for flag in ("--help", "--version"):
            response = dispatch({"action": "resolve", "command": f"$project-insight {flag}"})
            self.assertEqual(response["special"], flag[2:])
            self.assertEqual(response["version"], "2.0.0")
        meta = Path(__file__).resolve().parents[1] / "agents" / "openai.yaml"
        self.assertIn("allow_implicit_invocation: false", meta.read_text(encoding="utf-8"))

    def test_retired_options_return_replacement_before_workspace_resolution(self):
        cases = {
            "--audit": "$ultimate-qa audit", "--improve": "$ultimate-qa audit",
            "--risks": "$ultimate-qa audit", "--security": "$security-privacy-review",
            "--requirements": "$project-insight --features --workflow",
            "--changes": "$change-report working", "--compare=HEAD..HEAD": "$change-report --from main --to HEAD",
        }
        for flag, replacement in cases.items():
            with self.subTest(flag=flag):
                with self.assertRaisesRegex(ValueError, "was retired.*" + re.escape(replacement)):
                    dispatch({"action": "resolve", "command": f"$project-insight --all {flag}"})
        result = subprocess.run(
            [sys.executable, "-B", str(Path(__file__).with_name("project_insight.py"))],
            input=json.dumps({"action": "resolve", "command": "/project-insight --compare HEAD..HEAD"}).encode(),
            capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["example"], "/change-report --from main --to HEAD")


class Files(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.root.mkdir()
        self.output = self.root / "project-insight"
        self.source = self.root / "intake.py"
        self.source.write_text("def intake(title):\n    return title.strip()\n", encoding="utf-8")
        self.before = self.source.read_bytes()

    def call(self, action, args="", **extra):
        return dispatch({"action": action, "command": f"$project-insight {args}",
                         "cwd": str(self.root), **extra})

    def generate(self, args, artifacts, **extra):
        record = {"claim": "Intake accepts a title.", "status": "VERIFIED", "path": "intake.py",
                  "symbol": "intake", "lines": [1, 2], "artifacts": list(artifacts)}
        return self.call("save", args, artifacts=artifacts, evidence=[record], **extra)

    def test_route_and_save_default(self):
        plan = self.call("resolve")["plan"]
        artifacts = {item["report"]: DOC for item in plan.values()}
        artifacts.update({path["requested"]: png_fixture() for item in plan.values()
                          for path in item["diagrams"]})
        saved = self.generate("", artifacts)
        self.assertEqual(set(saved["written"]) - set(artifacts),
                         {"README.md", "manifest.json", "evidence/source-references.json"})
        self.assertEqual(Path(saved["output_path"]), self.output)
        self.assertEqual(self.source.read_bytes(), self.before)

    def test_selectivity_preservation_and_archives(self):
        self.generate("--tools", {TOOLS: DOC})
        self.assertEqual({path.name for path in (self.output / "reports").iterdir()},
                         {"technology-stack.md"})
        self.generate("--data", {REPORT: DOC, MERMAID: GRAPH})
        original = (self.output / REPORT).read_bytes()
        saved = self.generate("--data --refresh --audience=client", {REPORT: DOC + "\nPlain text.\n", MERMAID: GRAPH})
        archived = [self.output / rel for rel in saved["archived"] if rel.endswith(REPORT)]
        self.assertEqual(len(archived), 1)
        self.assertEqual(archived[0].read_bytes(), original)
        self.assertEqual((self.output / TOOLS).read_text(encoding="utf-8"), DOC)
        self.assertEqual(self.source.read_bytes(), self.before)
        plan = self.call("resolve", "--refresh")["plan"]
        self.assertEqual(set(plan), {"tools", "data"})
        self.assertEqual(json.loads((self.output / "manifest.json").read_text())["files"][REPORT]["profile"]["audience"],
                         "client")

    def test_manual_collisions_leave_files_unchanged(self):
        manual = self.output / TOOLS
        manual.parent.mkdir(parents=True)
        manual.write_text("Manual report", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Protected manual"):
            self.generate("--tools", {TOOLS: DOC})
        self.assertEqual(manual.read_text(), "Manual report")
        self.assertFalse((self.output / "manifest.json").exists())
        self.generate("--data", {REPORT: DOC, MERMAID: GRAPH})
        edited = self.output / REPORT
        edited.write_text("Edited by owner", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Protected manual or edited"):
            self.generate("--data", {REPORT: DOC, MERMAID: GRAPH})
        self.assertEqual(edited.read_text(), "Edited by owner")
        self.assertFalse((self.output / "history").exists())

    def test_modes_drawio_and_unavailable_rendering(self):
        self.generate("--data --diagram --format=drawio", {"diagrams/data-flow.drawio": DRAWIO})
        self.assertFalse((self.output / REPORT).exists())
        self.generate("--tools --table", {TOOLS: "| Tool | Use |\n| --- | --- |\n| Python | Runtime |\n"})
        with self.assertRaisesRegex(ValueError, "Mermaid blocks"):
            self.generate("--data --text", {REPORT: "# Text\n\x60\x60\x60mermaid\n" + GRAPH})
        result = self.generate("--data --format=png", {
            REPORT: DOC + "![Diagram](../diagrams/data-flow.png)\n", MERMAID: GRAPH,
        })
        self.assertTrue(any("rendering was not completed" in item for item in result["limitations"]))
        self.assertFalse((self.output / "diagrams/data-flow.png").exists())
        self.assertIn("[Diagram](../diagrams/data-flow.mmd)", (self.output / REPORT).read_text())
        self.assertNotIn("data-flow.png", (self.output / REPORT).read_text())
        plan = self.call("resolve", "--architecture --data --tools --text")["plan"]
        self.assertTrue(all(not item["diagrams"] for item in plan.values()))

    def test_diagram_mode_saves_one_markdown_report_for_sections_without_diagrams(self):
        args = "--overview --architecture --data --users --setup --diagram --format=png"
        components = [{"path": ".", "name": "Client", "kind": "frontend", "evidence": ["intake.py"]}]
        planned = self.call("resolve", args, components=components)
        plan = planned["plan"]
        self.assertEqual(plan["overview"]["report"], ANALYSIS_NOTES)
        self.assertEqual(plan["setup"]["report"], ANALYSIS_NOTES)
        self.assertTrue(all(plan[section]["report"] is None for section in ("architecture", "data", "users")))
        artifacts = {diagram["requested"]: png_fixture() for item in plan.values() for diagram in item["diagrams"]}
        self.assertEqual(len(artifacts), 4)
        with self.assertRaisesRegex(ValueError, "Missing requested report"):
            self.generate(args, artifacts, routing=planned["routing"], components=components)
        doc = "# Analysis notes\n\n## Overview\n\nPublic site.\n\n## Setup\n\nRun the dev server.\n"
        artifacts[ANALYSIS_NOTES] = doc
        saved = self.generate(args, artifacts, routing=planned["routing"], components=components)
        self.assertEqual({path for path in saved["written"] if path.endswith(".md")}, {README, ANALYSIS_NOTES})
        self.assertFalse(saved["limitations"])
        self.assertEqual((self.output / ANALYSIS_NOTES).read_text(encoding="utf-8"), doc)
        manifest = json.loads((self.output / "manifest.json").read_bytes())
        self.assertEqual(manifest["files"][ANALYSIS_NOTES]["sections_by_component"], {"system": ["overview", "setup"]})
        self.assertIn(f"]({ANALYSIS_NOTES})", (self.output / README).read_text(encoding="utf-8"))
        refreshed = self.call("resolve", "--refresh --diagram")["plan"]
        self.assertEqual(set(refreshed), set(plan))

    def test_diagram_mode_reports_text_only_and_type_excluded_sections(self):
        doc = "# Notes\n\n## Setup\n\nConfiguration.\n"
        self.generate("--setup --diagram --output=docs/insight", {ANALYSIS_NOTES: doc})
        original = (self.root / "docs/insight" / ANALYSIS_NOTES).read_bytes()
        args = "--architecture --setup --diagram --type=usecase --users --format=png --output=docs/insight"
        diagram = "diagrams/user-interactions.mmd"
        plan = self.call("resolve", args)["plan"]
        self.assertEqual(plan["architecture"]["report"], ANALYSIS_NOTES)
        self.assertIsNone(plan["users"]["report"])
        saved = self.generate(args, {ANALYSIS_NOTES: doc + "\n## Architecture\n\nPublic views.\n", diagram: GRAPH})
        archived = [path for path in saved["archived"] if path.endswith(ANALYSIS_NOTES)]
        self.assertEqual(len(archived), 1)
        self.assertEqual((self.root / "docs/insight" / archived[0]).read_bytes(), original)
        self.assertTrue(any("rendering was not completed" in item for item in saved["limitations"]))
        note = self.root / "docs/insight" / ANALYSIS_NOTES
        note.write_text("Owner edit", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Protected manual or edited"):
            self.generate(args, {ANALYSIS_NOTES: doc, diagram: GRAPH})
        self.assertEqual(note.read_text(encoding="utf-8"), "Owner edit")
        with self.assertRaisesRegex(ValueError, "does not save"):
            self.generate("--setup --diagram --no-save", {ANALYSIS_NOTES: doc})

    def test_no_save_or_help_writes_nothing(self):
        snapshot = list(self.root.iterdir())
        self.call("resolve", "--tools --no-save")
        with self.assertRaises(ValueError):
            self.generate("--tools --no-save", {TOOLS: DOC})
        self.call("resolve", "--help")
        self.call("resolve", "--list")
        self.call("resolve", "--data --refresh --no-save")
        self.assertEqual(list(self.root.iterdir()), snapshot)

    def test_secrets_exclusion_and_output_not_evidence(self):
        (self.root / ".env").write_text("TOKEN=fixture-secret", encoding="utf-8")
        for source, mod in ((".env", ""), ("intake.py", "--exclude=*.py")):
            with self.assertRaises(ValueError):
                self.call("save", f"--tools {mod}", artifacts={TOOLS: DOC}, evidence=[
                    {"claim": "source", "status": "VERIFIED", "path": source, "artifacts": [TOOLS]}
                ])
        with self.assertRaisesRegex(ValueError, "credential"):
            self.generate("--tools", {TOOLS: "postgres://user:fakepass@example.invalid/db"})
        self.assertFalse(self.output.exists())
        self.generate("--tools", {TOOLS: DOC})
        with self.assertRaisesRegex(ValueError, "project source"):
            self.call("save", "--data", artifacts={REPORT: DOC}, evidence=[
                {"claim": "existing report", "status": "VERIFIED",
                 "path": f"project-insight/{TOOLS}", "artifacts": [REPORT]}
            ])

    def test_scope_custom_output_and_second_project(self):
        backend = self.root / "apps" / "back end"
        backend.mkdir(parents=True)
        result = self.call("resolve", '--tools --scope="apps/back end" --output="docs/system analysis"')
        self.assertEqual(Path(result["scope_path"]), backend)
        self.assertEqual(Path(result["output_path"]), self.root / "docs" / "system analysis")
        with self.assertRaisesRegex(ValueError, "does not exist"):
            self.call("resolve", "--tools --scope=missing")
        second = Path(self.temp.name) / "project two"
        second.mkdir()
        result = dispatch({"action": "resolve", "command": "$project-insight --tools", "cwd": str(second)})
        self.assertEqual(Path(result["output_path"]), second / "project-insight")

    def test_link_escape(self):
        target = Path(self.temp.name) / "outside"
        target.mkdir()
        try:
            (self.root / "escape").symlink_to(target, target_is_directory=True)
        except OSError as error:
            if sys.platform != "win32" or getattr(error, "winerror", None) != 1314:
                raise
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(self.root / "escape"), str(target)],
                           check=True, capture_output=True)
        for argument in ("--scope=escape", "--output=escape/new"):
            with self.assertRaisesRegex(ValueError, "linked workspace"):
                self.call("resolve", f"--tools {argument}")

    def test_verification_records_stale_without_rewriting(self):
        self.generate("--data", {REPORT: DOC, MERMAID: GRAPH})
        original = (self.output / REPORT).read_bytes()
        self.source.write_text("def intake(title):\n    return None\n", encoding="utf-8")
        result = self.call("resolve", "--list")
        self.assertEqual(result["inventory"][REPORT], "potentially outdated")
        report = "reports/verification.md"
        self.generate("--verify", {report: "# Verification\nThe old output is stale.\n"},
                      verification={REPORT: "stale", MERMAID: "stale"})
        self.assertEqual((self.output / REPORT).read_bytes(), original)
        self.assertEqual((self.output / MERMAID).read_bytes(), GRAPH.encode())
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(manifest["verification_status"][REPORT], "stale")
        self.assertEqual(manifest["files"][REPORT]["verification"], "stale")
        self.assertEqual(self.call("resolve", "--list")["inventory"][REPORT], "stale")

    def test_refresh_and_verify_preserve_retired_artifacts(self):
        self.generate("--tools --diagram", {ANALYSIS_NOTES: DOC})
        manifest_path = self.output / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        notes = manifest["files"][ANALYSIS_NOTES]
        notes["sections_by_component"][next(iter(notes["sections_by_component"]))].append("risks")
        comparison = "reports/comparison.md"
        comparison_bytes = b"# Earlier comparison\n"
        (self.output / comparison).write_bytes(comparison_bytes)
        old_metadata = {key: value for key, value in notes.items() if key != "sections_by_component"}
        manifest["files"][comparison] = {
            **old_metadata, "section": "compare", "digest": digest(comparison_bytes),
            "comparison_commits": {"project": ["a" * 40, "b" * 40]},
            "git": self.call("resolve", "--list")["git"],
        }
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        self.assertEqual(self.call("resolve", "--list")["inventory"][comparison], "generated; verification pending")
        refreshed = self.call("resolve", "--refresh --diagram")["plan"]
        self.assertEqual(set(refreshed), {"tools"})
        saved = self.generate("--refresh --diagram", {ANALYSIS_NOTES: "# Refreshed technology stack\n"})
        archived_notes = next(path for path in saved["archived"] if path.endswith(ANALYSIS_NOTES))
        self.assertEqual((self.output / archived_notes).read_text(encoding="utf-8"), DOC)
        self.generate("--verify", {"reports/verification.md": DOC}, verification={comparison: "inconclusive"})
        self.assertEqual((self.output / comparison).read_bytes(), comparison_bytes)
        metadata = json.loads(manifest_path.read_bytes())["files"][comparison]
        self.assertEqual(metadata["comparison_commits"], manifest["files"][comparison]["comparison_commits"])
        self.assertEqual(self.call("resolve", "--list")["inventory"][comparison], "inconclusive")

    @unittest.skipUnless(shutil.which("git"), "Git is unavailable")
    def test_monorepo_git_status_and_boundary(self):
        def git(*args):
            result = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, check=True)
            return result.stdout.decode().strip()

        git("init", "-q")
        git("add", self.source.name)
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "source")
        head = git("rev-parse", "HEAD")
        module = self.root / "apps" / "api"
        module.mkdir(parents=True)
        reply = dispatch({"action": "resolve", "command": "$project-insight --tools",
                          "cwd": str(module)})
        self.assertEqual(reply["git"]["revision"], head)
        self.assertEqual(Path(reply["output_path"]), self.output)
        self.generate("--tools", {TOOLS: DOC})
        self.generate("--data --text --output=docs/insight", {REPORT: DOC})
        self.assertEqual(self.call("resolve", "--list")["inventory"][TOOLS], "generated; verification pending")
        self.source.write_text("def intake(title):\n    return title.lower()\n", encoding="utf-8")
        self.generate("--tools", {TOOLS: DOC})
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertTrue(manifest["working_tree_contains_changes"])
        self.assertEqual(manifest["git_revision"], head)


@unittest.skipUnless(shutil.which("git"), "Git is unavailable")
class GitOutput(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ignore = self.root / ".gitignore"
        self.git("init", "-q")
        (self.root / "intake.py").write_text("def intake(): pass\n", encoding="utf-8")

    def git(self, *args, cwd=None, check=True):
        return subprocess.run(["git", "-C", str(cwd or self.root), *args], check=check, capture_output=True)

    def call(self, action="save", options="--tools", cwd=None, **fields):
        artifacts = {TOOLS: DOC}
        evidence = [{"claim": "Intake exists.", "status": "VERIFIED", "path": "intake.py", "artifacts": [TOOLS]}]
        return dispatch({"action": action, "command": "/project-insight " + options, "cwd": str(cwd or self.root),
                         "artifacts": artifacts, "evidence": evidence, **fields})

    def test_default_and_custom_rules_are_literal_and_idempotent(self):
        unchanged = b"# Existing rules\r\n/cache/"
        self.ignore.write_bytes(unchanged)
        self.assertEqual(self.call()["gitignore"], "added")
        self.assertEqual(self.call()["gitignore"], "already ignored")
        options = '--tools --output="docs/system analysis [draft]"'
        self.assertEqual(self.call(options=options)["gitignore"], "added")
        self.assertEqual(self.call(options=options)["gitignore"], "already ignored")
        self.assertEqual(self.ignore.read_bytes(), unchanged + b"\r\n/project-insight/\r\n"
                         b"/docs/system analysis \\[draft\\]/\r\n")
        for relative in ("project-insight/manifest.json", "docs/system analysis [draft]/manifest.json"):
            self.git("check-ignore", "--", relative)
        for neighbor in ("another/project-insight/manifest.json", "docs/system analysis d/manifest.json"):
            self.assertEqual(self.git("check-ignore", "--", neighbor, check=False).returncode, 1)
        self.assertEqual(self.git("ls-files").stdout, b"")
        self.assertEqual(self.call("resolve", "--list")["inventory"][TOOLS], "generated; verification pending")

    def test_subdirectory_scope_keeps_ignore_rule_inside_workspace(self):
        repo_ignore = b"/cache/\n"
        self.ignore.write_bytes(repo_ignore)
        app = self.root / "apps/intake"
        app.mkdir(parents=True)
        (app / "intake.py").write_text("def intake(): pass\n", encoding="utf-8")
        self.assertEqual(self.call(workspace=str(app), cwd=app)["gitignore"], "added")
        self.assertEqual((app / ".gitignore").read_bytes(), b"/project-insight/\n")
        self.assertEqual(self.ignore.read_bytes(), repo_ignore)
        self.git("check-ignore", "--", "apps/intake/project-insight/manifest.json")

    def test_tracked_or_unrelated_output_stops_before_writing(self):
        self.ignore.write_bytes(b"/cache/\n")
        output = self.root / "docs"
        output.mkdir()
        notes = output / "notes.txt"
        notes.write_text("Keep visible", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unrelated files"):
            self.call(options="--tools --output=docs")
        self.git("add", "docs/notes.txt")
        with self.assertRaisesRegex(ValueError, "contains tracked files"):
            self.call(options="--tools --output=docs")
        self.assertEqual(self.ignore.read_bytes(), b"/cache/\n")
        self.assertEqual(notes.read_text(), "Keep visible")
        self.assertFalse((output / "manifest.json").exists())

    def test_first_save_failure_rolls_back_ignore_edit(self):
        for old in (None, b"/cache/"):
            if old is not None:
                self.ignore.write_bytes(old)
            with patch("project_insight.apply_output", side_effect=OSError("write failed")):
                with self.assertRaisesRegex(OSError, "write failed"):
                    self.call()
            if old is None:
                self.assertFalse(self.ignore.exists())
            else:
                self.assertEqual(self.ignore.read_bytes(), old)
            self.assertFalse((self.root / "project-insight").exists())

    def test_failed_save_preserves_a_concurrent_user_edit(self):
        def edit_then_fail(*args):
            self.ignore.write_bytes(self.ignore.read_bytes() + b"/user-rule/\n")
            raise OSError("write failed")

        with patch("project_insight.apply_output", side_effect=edit_then_fail):
            with self.assertRaisesRegex(OSError, "gitignore also changed"):
                self.call()
        self.assertTrue(self.ignore.read_bytes().endswith(b"/user-rule/\n"))

    def test_an_existing_effective_rule_stays_byte_identical(self):
        old = b"# Keep private output here\n/private-docs/"
        self.ignore.write_bytes(old)
        result = self.call(options="--tools --output=private-docs/insight")
        self.assertEqual(result["gitignore"], "already ignored")
        self.assertEqual(self.ignore.read_bytes(), old)

    def test_read_only_and_noop_migration_leave_gitignore_absent(self):
        for options in ("--help", "--version", "--list", "--tools --no-save", "--migrate --dry-run"):
            self.call("resolve", options)
        self.assertEqual(self.call(options="--migrate")["written"], [])
        self.assertFalse(self.ignore.exists())

    def test_concurrent_destinations_share_gitignore_lock(self):
        with save_lock(self.ignore), self.assertRaisesRegex(ValueError, "Another Project Insight save"):
            self.call(options="--tools --output=docs/insight")
        self.assertFalse(self.ignore.exists())
        self.assertFalse((self.root / "docs").exists())


class ComponentWorkspace(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "workspace"
        self.root.mkdir()
        self.output = self.root / "project-insight"
        self.components = []
        self.source = {}

    def component(self, folder, kind, name=None):
        directory = self.root / folder
        directory.mkdir(parents=True, exist_ok=True)
        text = {
            "frontend": "export const tasks = () => fetch('/api/tasks');\n",
            "backend": "routes = {'GET /api/tasks': lambda: {'tasks': []}}\n",
            "shared": "def normalize(value): return value.strip()\n",
            "full-stack": "routes = {'GET /': lambda: '<main>Tasks</main>', 'GET /api/tasks': lambda: []}\n",
        }[kind]
        source = directory / ("entry.js" if kind == "frontend" else "entry.py")
        source.write_text(text, encoding="utf-8")
        self.source[source] = source.read_bytes()
        self.components.append({"name": name or directory.name, "path": folder, "kind": kind,
                                "evidence": [source.relative_to(self.root).as_posix()]})
        return directory

    def call(self, action, args="", **options):
        return dispatch({"action": action, "command": f"$project-insight {args}",
                         "cwd": str(self.root), "components": self.components, **options})

    def generated(self, args, **context):
        planned = self.call("resolve", args, **context)
        artifacts = {}
        for route in planned["plan"].values():
            if route["report"]:
                artifacts[route["report"]] = "# Dispatch\nThe client requests tasks from the service.\n"
            for variant in route["diagrams"]:
                rel = variant["requested"]
                artifacts[rel] = {
                    ".png": png_fixture(), ".mmd": GRAPH, ".drawio": DRAWIO,
                    ".svg": '<svg xmlns="http://www.w3.org/2000/svg"><text x="4" y="15">Tasks</text></svg>',
                }[Path(rel).suffix]
                if variant["keep_source"]:
                    artifacts[variant["fallback"]] = GRAPH
        report = self.call("save", args, artifacts=artifacts, evidence=[
            {"claim": "The component entry point implements its declared responsibility.",
             "status": "VERIFIED", "path": item["evidence"][0], "artifacts": list(artifacts)}
            for item in self.components
        ], **context)
        self.assertTrue(all((Path(report["output_path"]) / relative).is_file() for relative in report["written"]))
        self.assertEqual({path: path.read_bytes() for path in self.source}, self.source)
        return planned, report

    def test_frontend_only_workspace_has_one_system_view(self):
        self.component("apps/portal", "frontend")
        self.component("apps/admin", "frontend")
        self.component("packages/common", "shared")
        planned, saved = self.generated("--architecture --data")
        self.assertEqual(planned["classification"], "frontend-only")
        self.assertEqual(set(planned["component_plans"]), {"system"})
        self.assertIn("system/diagrams/system-context.png", saved["written"])
        self.assertIn("system/evidence/source-references.json", saved["written"])
        self.assertIn("](../diagrams/data-flow.png)",
                      (self.output / "system/reports/data-flow.md").read_text(encoding="utf-8"))
        self.assertIn("](system/diagrams/data-flow.png)", (self.output / "README.md").read_text(encoding="utf-8"))
        self.assertFalse(list(self.output.rglob("*.mmd")))

    def test_backend_only_and_integrated_application_do_not_use_system(self):
        with self.subTest("backend"):
            self.component("services/intake", "backend")
            plan, _ = self.generated("--tools")
            self.assertEqual(plan["classification"], "backend-only")
            self.assertTrue((self.output / "intake/reports/technology-stack.md").exists())
        with self.subTest("integrated web"):
            self.components.clear()
            self.component(".", "full-stack", name="console")
            plan, _ = self.generated("--architecture --text --output=combined-role")
            self.assertEqual(plan["classification"], "full-stack")
            self.assertTrue((self.root / "combined-role/console/reports/architecture.md").exists())
            self.assertFalse((self.root / "combined-role/system").exists())

    def test_full_stack_scoped_refresh_and_component_evidence(self):
        self.component("apps/mobile", "frontend")
        self.component("services/api", "backend")
        self.component("services/notifications", "backend")
        self.generated("--architecture --data --tools")
        before = {path: path.read_bytes() for path in (self.output / "api").rglob("*") if path.is_file()}
        first = self.generated("--data --keep-source --scope=apps/mobile")[0]
        self.assertEqual(first["classification"], "full-stack")
        self.assertEqual(set(first["component_plans"]), {"mobile"})
        self.assertTrue((self.output / "mobile/diagrams/data-flow.mmd").exists())
        self.generated("--data --scope=apps/mobile")
        self.assertFalse((self.output / "mobile/diagrams/data-flow.mmd").exists())
        self.assertTrue(list((self.output / "history").glob("*/mobile/diagrams/data-flow.mmd")))
        self.assertFalse((self.output / "system").exists())
        self.assertTrue((self.output / "notifications/reports/architecture.md").exists())
        self.assertEqual({path: path.read_bytes() for path in before}, before)
        manifest = json.loads((self.output / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["diagram_rendering"]["mobile/diagrams/data-flow.png"]["status"], "rendered")
        self.assertTrue(all(item["generation_timestamp"] for item in manifest["components"]))
        evidence = json.loads((self.output / "mobile/evidence/source-references.json").read_text(encoding="utf-8"))
        self.assertTrue(any(item["path"] == "services/api/entry.py" for item in evidence["entries"]))

    @unittest.skipUnless(shutil.which("git"), "Git is unavailable")
    def test_independent_repos_and_duplicate_names_use_active_workspace(self):
        front = self.component("apps/portal", "frontend")
        a = self.component("services/core/api", "backend")
        b = self.component("services/edge/api", "backend")
        for directory in (front, a, b):
            subprocess.run(["git", "init", "-q", str(directory)], check=True, capture_output=True)
        context = {"cwd": str(a), "active_workspace": str(self.root)}
        plan, _ = self.generated("--data --output=docs/analysis --format=drawio", **context)
        output = self.root / "docs/analysis"
        duplicate_ids = [item["id"] for item in plan["components"] if item["name"] == "api"]
        self.assertEqual(len(set(duplicate_ids)), 2)
        self.assertTrue(all((output / name / "diagrams/data-flow.drawio").exists() for name in duplicate_ids))
        self.assertEqual(sum(item["git_root"] is not None for item in plan["components"]), 3)
        self.assertFalse((a / "docs").exists())
        self.assertFalse((b / "project-insight").exists())
        self.assertFalse((output / "system").exists())
        scopes = self.call("resolve", "--structure", **context)
        self.assertEqual(Path(scopes["workspace"]), self.root)
        self.assertEqual(set(scopes["component_plans"]), {"portal", *duplicate_ids})
        self.assertEqual(set(scopes["component_git"]), set(scopes["component_plans"]))

    def test_explicit_formats_and_keep_source_conflicts(self):
        self.component("apps/portal", "frontend")
        for fmt, suffix in (("mermaid", "mmd"), ("svg", "svg"), ("drawio", "drawio")):
            _, saved = self.generated(f"--data --diagram --format={fmt} --output=out-{fmt}")
            self.assertIn(f"system/diagrams/data-flow.{suffix}", saved["written"])
        for args in ("--keep-source --text", "--keep-source --format=mermaid",
                     "--layout=combined", "--dry-run"):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.call("resolve", args)
        with self.assertRaisesRegex(ValueError, "Invalid or empty rendered PNG"):
            content = base64.b64decode(png_fixture()["base64"])[:-4] + b"bad!"
            from artifacts import artifact_blob
            artifact_blob("diagram.png", {"base64": base64.b64encode(content).decode()}, "diagram")


if __name__ == "__main__":
    unittest.main(verbosity=2)
