"""Deterministic helper checks. These do not evaluate Codex's prose."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.dont_write_bytecode = True

from command import DEFAULT, DIAGRAMS, STANDARD, TYPES, parse, routes
from project_insight import dispatch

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


class Syntax(unittest.TestCase):
    def test_default_and_full_catalog(self):
        self.assertEqual(parse("$project-insight")["sections"], DEFAULT)
        self.assertEqual(len(STANDARD), 27)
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
        self.assertEqual(c4["architecture"]["diagrams"][0]["requested"], "diagrams/system-context.mmd")

    def test_invalid_options_fail_before_workspace_access(self):
        invalid = [
            "--dta", "--tools=no", "--text --both", "--format=x", "--table --direction=LR",
            "--scope", '--scope=""', '--scope="x', "--scope=../secret", "--output=C:/test",
            "--output=folder\\..\\escape", "--output=//server/share", "--output=con/f",
            "--output=a:stream", "--audience=expert", "--depth=fast", "--direction=up",
            "--data --level=2", "--data --type=c4", "--data --level=3", "--tools --type=erd",
            "--data --type=flowchart --level=1", "--help --all", "--list --version",
            "--compare=HEAD...main", "--compare=--bad..HEAD",
            "--tools --no-save --output=docs", "--format=svg --format=png",
        ]
        for args in invalid:
            with self.subTest(args=args), self.assertRaises(ValueError):
                dispatch({"action": "resolve", "command": "$project-insight " + args})

    def test_informational_without_a_workspace(self):
        for flag in ("--help", "--version"):
            response = dispatch({"action": "resolve", "command": f"$project-insight {flag}"})
            self.assertEqual(response["special"], flag[2:])
        meta = Path(__file__).resolve().parents[1] / "agents" / "openai.yaml"
        self.assertIn("allow_implicit_invocation: false", meta.read_text(encoding="utf-8"))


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
        artifacts.update({path["requested"]: GRAPH for item in plan.values()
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
        result = self.generate("--data --format=png", {REPORT: DOC, MERMAID: GRAPH})
        self.assertTrue(any("rendering was not completed" in item for item in result["limitations"]))
        self.assertFalse((self.output / "diagrams/data-flow.png").exists())
        plan = self.call("resolve", "--architecture --data --tools --text")["plan"]
        self.assertTrue(all(not item["diagrams"] for item in plan.values()))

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
        self.source.write_text("def intake(title):\n    return None\n", encoding="utf-8")
        result = self.call("resolve", "--list")
        self.assertEqual(result["inventory"][REPORT], "potentially outdated")
        report = "reports/verification.md"
        self.generate("--verify", {report: "# Verification\nThe old output is stale.\n"},
                      verification={REPORT: "stale", MERMAID: "stale"})
        self.assertEqual((self.output / REPORT).read_bytes(), DOC.encode())
        self.assertEqual((self.output / MERMAID).read_bytes(), GRAPH.encode())
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(manifest["verification_status"][REPORT], "stale")
        self.assertEqual(manifest["files"][REPORT]["verification"], "stale")
        self.assertEqual(self.call("resolve", "--list")["inventory"][REPORT], "stale")

    @unittest.skipUnless(shutil.which("git"), "Git is unavailable")
    def test_monorepo_git_pins_status_and_boundary(self):
        def git(*args):
            result = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, check=True)
            return result.stdout.decode().strip()

        git("init", "-q")
        git("add", self.source.name)
        git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "source")
        head = git("rev-parse", "HEAD")
        module = self.root / "apps" / "api"
        module.mkdir(parents=True)
        reply = dispatch({"action": "resolve", "command": "$project-insight --compare=HEAD..HEAD",
                          "cwd": str(module)})
        self.assertEqual(reply["comparison_commits"], [head, head])
        self.assertEqual(Path(reply["output_path"]), self.output)
        with self.assertRaisesRegex(ValueError, "did not resolve"):
            self.call("resolve", "--compare=missing..HEAD")
        self.generate("--tools", {TOOLS: DOC})
        self.generate("--data --text --output=docs/insight", {REPORT: DOC})
        self.assertEqual(self.call("resolve", "--list")["inventory"][TOOLS], "generated; verification pending")
        self.source.write_text("def intake(title):\n    return title.lower()\n", encoding="utf-8")
        self.generate("--tools", {TOOLS: DOC})
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertTrue(manifest["working_tree_contains_changes"])
        self.assertEqual(manifest["git_revision"], head)


if __name__ == "__main__":
    unittest.main(verbosity=2)
