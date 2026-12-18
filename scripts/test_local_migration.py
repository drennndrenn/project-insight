"""Exercise local migration against a v1.0 documentation fixture."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

sys.dont_write_bytecode = True

from project_insight import dispatch
from workspace import EVIDENCE, OWNER, digest, inventory, json_bytes


ARTIFACT = "reports/data-flow.md"
DIAGRAM = "diagrams/data-flow.mmd"
MANUAL = "reports/notes.md"
OLDER = "history/predecessor/reports/data-flow.md"


def snapshot(root):
    return {path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*") if path.is_file()}


class Migration(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app = self.root / "apps/api"
        self.app.mkdir(parents=True)
        (self.app / "server.py").write_text("def submit(): pass\n", encoding="utf-8")
        self.legacy = self.app / "project-insight"
        self.output = self.root / "project-insight"
        state = {"revision": None, "dirty": None, "status_fingerprint": None}
        self.component = {
            "name": "API", "kind": "backend", "path": "apps/api",
            "evidence": ["apps/api/server.py"],
        }
        old = {
            ARTIFACT: b"# Data Flow\n[Diagram](../diagrams/data-flow.mmd)\n[Source](../../server.py#L1)\n",
            DIAGRAM: b"flowchart LR\n  Client --> Server\n",
            MANUAL: b"# Notes\nEdited by a maintainer.\n",
            OLDER: b"# First generation\n",
            "README.md": b"# Previously generated index\n",
            EVIDENCE: json_bytes({"schema": 1, "entries": [
                {"id": "old:1", "run": "old", "status": "VERIFIED", "claim": "A submit handler exists.",
                 "path": "server.py", "lines": [1, 1], "artifacts": [ARTIFACT, DIAGRAM]},
            ]}),
        }
        files = {
            rel: {"section": "data", "digest": digest(old[rel]), "git": state,
                  "sources": {"server.py": digest((self.app / "server.py").read_bytes())},
                  "profile": {"scope": "."}, "verification": "verified"}
            for rel in (ARTIFACT, DIAGRAM, MANUAL)
        }
        files[MANUAL]["digest"] = digest(b"Unedited content")
        files.update({rel: {"section": "metadata", "digest": digest(old[rel])}
                      for rel in ("README.md", EVIDENCE)})
        old["manifest.json"] = json_bytes({"owner": OWNER, "skill_version": "1.0.0", "run": "old", "files": files})
        for rel, value in old.items():
            path = self.legacy / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)

    def run_migration(self, dry_run):
        command = "$project-insight --migrate --dry-run" if dry_run else "$project-insight --migrate"
        return dispatch({"action": "save", "command": command, "cwd": str(self.app),
                         "workspace": str(self.root), "components": [self.component]})

    def test_dry_run_and_copy_preserve_originals_and_evidence(self):
        before = snapshot(self.root)
        preview = self.run_migration(dry_run=True)
        self.assertEqual(snapshot(self.root), before)
        self.assertFalse(self.output.exists())
        self.assertEqual(preview["written"], [])
        done = self.run_migration(dry_run=False)
        self.assertEqual(done["written"], preview["planned"])
        self.assertEqual(snapshot(self.legacy), {
            rel.removeprefix("apps/api/project-insight/"): blob for rel, blob in before.items()
            if rel.startswith("apps/api/project-insight/")
        })
        self.assertEqual((self.app / "server.py").read_bytes(), before["apps/api/server.py"])
        self.assertEqual((self.output / "api" / MANUAL).read_bytes(), (self.legacy / MANUAL).read_bytes())
        text = (self.output / "api" / ARTIFACT).read_text(encoding="utf-8")
        self.assertIn("[Diagram](../diagrams/data-flow.mmd)", text)
        self.assertIn("[Source](../../../apps/api/server.py#L1)", text)
        new_data, managed = inventory(self.output)
        self.assertIn(f"api/{MANUAL}", new_data["manual_artifacts"])
        self.assertNotIn(f"api/{MANUAL}", managed)
        self.assertIn("api/reports/notes.md", (self.output / "README.md").read_text(encoding="utf-8"))
        self.assertEqual(set(managed[f"api/{ARTIFACT}"]["sources"]), {"apps/api/server.py"})
        evidence = json.loads((self.output / "api" / EVIDENCE).read_text(encoding="utf-8"))["entries"]
        self.assertEqual(evidence[0]["path"], "apps/api/server.py")
        self.assertEqual(evidence[0]["artifacts"], [f"api/{ARTIFACT}", f"api/{DIAGRAM}"])
        copies = list((self.output / "history").glob(f"legacy-*/{OLDER}"))
        self.assertEqual([copy.read_bytes() for copy in copies], [(self.legacy / OLDER).read_bytes()])
        self.assertEqual(self.run_migration(dry_run=False)["written"], [])

    @unittest.skipUnless(shutil.which("git"), "Git is unavailable")
    def test_git_excludes_only_the_written_migration_destination(self):
        subprocess.run(["git", "-C", str(self.root), "init", "-q"], check=True, capture_output=True)
        ignore = self.root / ".gitignore"
        self.run_migration(dry_run=True)
        self.assertFalse(ignore.exists())
        self.assertEqual(self.run_migration(dry_run=False)["gitignore"], "added")
        self.assertEqual(ignore.read_bytes(), b"/project-insight/\n")
        self.assertTrue(self.legacy.exists())
        self.assertEqual(self.run_migration(dry_run=False)["written"], [])
        self.assertEqual(ignore.read_bytes(), b"/project-insight/\n")

    def test_collision_preserves_destination_and_archives_legacy_copy(self):
        dest = self.output / "api" / DIAGRAM
        dest.parent.mkdir(parents=True)
        dest.write_bytes(b"Existing diagram")
        result = self.run_migration(dry_run=False)
        self.assertEqual(dest.read_bytes(), b"Existing diagram")
        self.assertTrue(any("Collision" in notice for notice in result["limitations"]))
        copies = list((self.output / "history").glob(f"legacy-*/{DIAGRAM}"))
        self.assertEqual([copy.read_bytes() for copy in copies], [(self.legacy / DIAGRAM).read_bytes()])
        report = (self.output / "api" / ARTIFACT).read_text(encoding="utf-8")
        self.assertIn(f"../../history/{copies[0].relative_to(self.output / 'history').as_posix()}", report)
        self.assertEqual(self.run_migration(dry_run=False)["written"], [])

    def test_full_stack_marks_prior_system_report_without_editing_it(self):
        old = self.output / "system" / ARTIFACT
        old.parent.mkdir(parents=True)
        old.write_bytes(b"# Formerly generated combined flow\n")
        (self.output / "manifest.json").write_bytes(json_bytes({
            "owner": OWNER, "classification": "frontend-only",
            "files": {f"system/{ARTIFACT}": {"section": "data", "digest": digest(old.read_bytes())}},
        }))
        site = self.root / "apps/web"
        site.mkdir(parents=True)
        (site / "index.html").write_text("<main>Fixture frontend</main>", encoding="utf-8")
        result = dispatch({
            "action": "save", "command": "$project-insight --migrate",
            "cwd": str(self.app), "workspace": str(self.root),
            "components": [self.component, {
                "name": "Web", "kind": "frontend", "path": "apps/web", "evidence": ["apps/web/index.html"],
            }],
        })
        self.assertNotIn(f"system/{ARTIFACT}", result["written"])
        self.assertEqual(old.read_bytes(), b"# Formerly generated combined flow\n")
        data, _ = inventory(self.output)
        self.assertEqual(data["classification"], "full-stack")
        self.assertTrue(data["legacy_system"])
        self.assertIn("legacy", data["verification_status"][f"system/{ARTIFACT}"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
