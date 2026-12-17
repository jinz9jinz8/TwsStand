import os
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import build_runs as runs


class BuildRunsTest(unittest.TestCase):
    def test_filename(self):
        with TemporaryDirectory() as tmp, patch.object(runs, "OUTPUT", Path(tmp)):
            for char in '<>:"/\\|?*\x00\x1f':
                with self.subTest(char=char):
                    folder = runs.reserve(f"試作{char}a_b.1")
                    self.assertIn("-試作-a_b.1-", folder.name)

    def test_isolation(self):
        with (TemporaryDirectory() as tmp,
              patch.object(runs, "OUTPUT", Path(tmp)),
              patch.object(runs, "datetime") as clock,
              patch.object(runs, "branch_name", return_value="try/roundFront"),
              patch.dict(os.environ, {}, clear=True)):
            clock.now.return_value = datetime(2026, 12, 16, 10, 5, 2, tzinfo=runs.JST)
            first = runs.reserve("try/roundFront")
            self.assertEqual(first.name, "20261216-100502-try-roundFront-001")
            with self.assertRaises(FileNotFoundError):
                runs.current()
            runs.finish(first, {"branch": "try/roundFront"})
            second = runs.reserve("try/roundFront")
            self.assertTrue(second.name.endswith("-002"))
            self.assertEqual(runs.current(), first)
            runs.finish(second, {"branch": "try/roundFront"})
            other = runs.reserve("try-roundFront")
            runs.finish(other, {"branch": "try-roundFront"})
            self.assertEqual(runs.current(), second)
            os.environ["TWS_BUILD_DIR"] = str(first)
            self.assertEqual(runs.current(), first)

    def test_build_metadata(self):
        with (TemporaryDirectory() as tmp,
              patch.object(runs, "ROOT", Path(tmp)),
              patch.object(runs, "OUTPUT", Path(tmp) / "output"),
              patch.dict(os.environ)):
            # Gitのない配布物でも生成できる。
            with patch.object(runs, "git", return_value=""):
                _, info = runs.start()
                self.assertEqual(info, dict(branch="no-git", tags=[], commit=None, dirty=None))

            for ref, tagged in [("v0.0.9", True), ("HEAD", False)]:
                with self.subTest(ref=ref), patch.object(runs, "git") as git:
                    commit = "a" * 40
                    git.side_effect = ["main", commit, ref if tagged else "", " M README.md"]
                    _, info = runs.start()
                    git.assert_any_call("tag", "--points-at", commit)
                    self.assertEqual(info["tags"], [ref] if tagged else [])
                    self.assertTrue(info["dirty"])
