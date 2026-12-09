import argparse
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import workshop
from blender_workshop.paths import workspace_path


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = (Path(self.temp.name) / "work space").resolve()
        workshop.initialize(self.root)

    def test_initialization_preserves_existing_work(self):
        file = self.root / "notes.txt"
        file.write_text("keep me")
        workshop.initialize(self.root)
        self.assertEqual(file.read_text(), "keep me")
        foreign = Path(self.temp.name) / "existing-project"
        foreign.mkdir()
        (foreign / "notes.txt").write_text("original")
        with self.assertRaises(ValueError):
            workshop.initialize(foreign)
        self.assertEqual((foreign / "notes.txt").read_text(), "original")
        self.assertFalse((foreign / ".blender-workshop.json").exists())

    def test_paths_reject_traversal_absolute_paths_and_symlink_escape(self):
        with patch.dict(os.environ, {"BW_WORKSPACE": str(self.root)}):
            self.assertEqual(Path(workspace_path("mocap/output/test.json")), self.root / "mocap/output/test.json")
            for bad in ("../outside", str(Path(self.temp.name) / "outside")):
                with self.assertRaises(ValueError):
                    workspace_path(bad)
            outside = Path(self.temp.name) / "elsewhere"
            outside.mkdir()
            (self.root / "escape").symlink_to(outside, target_is_directory=True)
            with self.assertRaises(ValueError):
                workspace_path("escape/sensitive.txt")

    def test_missing_workspace_is_actionable(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "BW_WORKSPACE"):
                workspace_path("test")

    def test_manifest_contains_only_relative_download_destinations(self):
        manifest = json.loads((self.root / "landscape/assets/download_manifest.json").read_text())
        self.assertEqual(len(manifest), 87)
        for row in manifest:
            self.assertFalse(Path(row["path"]).is_absolute())
            self.assertNotIn("..", Path(row["path"]).parts)
            self.assertTrue(row["url"].startswith("https://dl.polyhaven.org/"))

    def test_runner_uses_argument_array_and_workspace_input_only(self):
        entry = workshop.resolve_script("demo/inspect")
        source = self.root / "a scene.blend"
        source.write_bytes(b"test fixture; no Blender launched")
        args = argparse.Namespace(workspace=str(self.root), input=str(source), threads=2, blender=__file__)
        command, root = workshop.build_command(entry, args, ["argument with spaces"])
        self.assertEqual(root, self.root)
        self.assertIn(str(source), command)
        self.assertIn("--disable-autoexec", command)
        self.assertEqual(command[-2:], ["--", "argument with spaces"])
        outside = Path(self.temp.name) / "original.blend"
        outside.write_bytes(b"leave untouched")
        args.input = str(outside)
        with self.assertRaises(ValueError):
            workshop.build_command(entry, args, [])
        self.assertEqual(outside.read_bytes(), b"leave untouched")

    def test_unknown_ids_are_not_interpreted_as_paths(self):
        with self.assertRaises(ValueError):
            workshop.resolve_script("../../private-script.py")


if __name__ == "__main__":
    unittest.main()
