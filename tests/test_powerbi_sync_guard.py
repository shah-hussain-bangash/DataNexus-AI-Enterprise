import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboards.powerbi import PowerBI_GitHub_Sync as watcher


MODEL_FILE = watcher.MODEL + "/definition/model.tmdl"
PANEL_FILE = watcher.REPORT + "/definition/pages/allData/visuals/recent/visual.json"


class PowerBISyncGuardTests(unittest.TestCase):
    def test_prepare_normalizes_a_renamed_authoring_project(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "One_View.pbip").write_text(json.dumps({
                "artifacts": [{"report": {"path": watcher.REPORT}}],
            }), encoding="utf-8")
            (root / watcher.REPORT).mkdir()
            table = root / MODEL_FILE
            table.parent.mkdir(parents=True)
            table.write_text(
                "model Model\nref expression DataNexusRoot\nref expression PowerBIDataRoot\n",
                encoding="utf-8",
            )
            (root / watcher.PARAMETERS).write_text(
                r'expression DataNexusRoot = "C:\Users\author\private-data"', encoding="utf-8"
            )
            (root / "Update_DataNexus_Overview.py").write_text("previous version", encoding="utf-8")

            prepared = watcher.prepare(root)

            self.assertEqual(set(prepared), {watcher.ENTRY, MODEL_FILE, watcher.PARAMETERS})
            self.assertNotIn("private-data", prepared[watcher.PARAMETERS])
            self.assertEqual(prepared[MODEL_FILE].count("ref expression DataNexusRoot"), 1)
            self.assertEqual(prepared[MODEL_FILE].count("ref expression PowerBIDataRoot"), 1)

    def fake_sync(self, files, responses):
        calls = []
        with TemporaryDirectory() as folder:
            state = Path(folder)
            (state / "checkout" / ".git").mkdir(parents=True)

            def git(checkout, *args):
                calls.append(args)
                return responses[args]

            with patch.object(watcher, "git", side_effect=git):
                with self.assertRaisesRegex(ValueError, "missing tracked|outside the Power BI project"):
                    watcher.sync(files, state)
        self.assertTrue(calls)
        self.assertFalse(any(args[0] in {"add", "commit", "push"} for args in calls))

    def baseline_responses(self):
        prefix = watcher.PREFIX
        return {
            ("remote", "get-url", "origin"): watcher.URL,
            ("branch", "--show-current"): "main",
            ("fetch", "origin", "main"): "",
            ("ls-tree", "-r", "--name-only", "origin/main", "--", prefix):
                f"{prefix}/{watcher.ENTRY}\n{prefix}/{PANEL_FILE}\n{prefix}/README.md",
        }

    def test_stale_authoring_source_blocks_pending_push(self):
        self.fake_sync({watcher.ENTRY: "{}"}, self.baseline_responses())

    def test_pending_commit_cannot_replace_support_files(self):
        responses = self.baseline_responses()
        prefix = watcher.PREFIX
        responses.update({
            ("rev-list", "--count", "origin/main..HEAD"): "1",
            ("rev-list", "--count", "HEAD..origin/main"): "0",
            ("ls-tree", "-r", "--name-only", "HEAD", "--", prefix):
                f"{prefix}/{watcher.ENTRY}\n{prefix}/{PANEL_FILE}",
            ("diff", "--name-only", "origin/main..HEAD"): f"{prefix}/Update_DataNexus_Overview.py",
        })
        self.fake_sync({watcher.ENTRY: "{}", PANEL_FILE: "{}"}, responses)
