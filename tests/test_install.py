"""Installer checks that need no GPU, network or Joi checkout."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.entry import ROOT

# isort: split
sys.path.insert(0, str(ROOT / "scripts"))
import setup_runtime  # noqa: E402


class InstallTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_python_choice(self):
        with patch.dict(os.environ, {"JOI_PYTHON311": "missing-python"}):
            with self.assertRaisesRegex(SystemExit, "JOI_PYTHON311"):
                setup_runtime.base_python(self.root / "python")
        with (
            patch.dict(os.environ),
            patch.object(setup_runtime.shutil, "which", return_value="/usr/bin/python3.11"),
            patch.object(setup_runtime, "is_python311", return_value=True),
        ):
            os.environ.pop("JOI_PYTHON311", None)
            self.assertEqual(setup_runtime.base_python(self.root), "/usr/bin/python3.11")

    def test_entry_point(self):
        comfy = self.root / "ComfyUI"
        (comfy / "custom_nodes").mkdir(parents=True)
        for name in ("main.py", "folder_paths.py"):
            (comfy / name).touch()
        env = {**os.environ, "PIP_CONSTRAINT": "host.txt"}
        result = subprocess.run(
            [sys.executable, "install.py", "--dry-run", "--comfy-path", str(comfy)]
            + ["--runtime-path", str(self.root / "joi/repo")],
            cwd=ROOT,
            env=env,
            capture_output=True,
            encoding="utf8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No changes.", result.stdout)
        self.assertFalse((self.root / "joi").exists())

    def test_host_constraints_removed(self):
        self.assertLessEqual({"PIP_CONSTRAINT", "PIP_BUILD_CONSTRAINT"}, set(setup_runtime.HOST_ONLY))
        with (
            patch.dict(os.environ, {"PIP_CONSTRAINT": "host.txt"}),
            patch.object(sys, "argv", ["install.py", "--comfy-path", str(self.root)]),
        ):
            with self.assertRaises(SystemExit):
                setup_runtime.main()
            self.assertNotIn("PIP_CONSTRAINT", os.environ)


if __name__ == "__main__":
    unittest.main()
