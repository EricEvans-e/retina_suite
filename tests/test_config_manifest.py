import tempfile
import unittest
from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retina_suite.core.config import load_app_config, load_profile
from retina_suite.core.manifest import CaseManifest


class ConfigManifestTests(unittest.TestCase):
    def test_load_manifest_resolves_relative_paths(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            image = root / "image.jpg"
            image.write_bytes(b"x")
            manifest_path = root / "case.yaml"
            manifest_path.write_text(
                yaml.safe_dump(
                    {
                        "case_id": "case-1",
                        "patient_id": "patient-1",
                        "eyes": {"left": {"fundus": "image.jpg"}},
                    },
                    allow_unicode=True,
                ),
                encoding="utf-8",
            )
            manifest = CaseManifest.load(str(manifest_path))
            self.assertEqual(manifest.case_id, "case-1")
            self.assertEqual(manifest.eyes.left.fundus, str(image.resolve()))

    def test_load_config_and_profile(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "demo.yaml").write_text("modules:\n  - demo\n", encoding="utf-8")
            config_path = root / "config.yaml"
            config_path.write_text(
                yaml.safe_dump(
                    {
                        "runtime": {"continue_on_error": True},
                        "paths": {"output_root": "outputs"},
                        "profiles": {"available": {"demo": "profiles/demo.yaml"}},
                        "modules": {"demo": {"enabled": True, "model": "model.rknn"}},
                        "reports": {"template": "report.md.j2"},
                        "logging": {"level": "INFO"},
                    },
                    allow_unicode=True,
                ),
                encoding="utf-8",
            )
            app_config = load_app_config(str(config_path))
            profile = load_profile(app_config, "demo")
            self.assertIn("demo", app_config.profiles["available"])
            self.assertEqual(profile["modules"], ["demo"])

    def test_manifest_missing_required_field(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest_path = Path(tmpdir) / "bad.yaml"
            manifest_path.write_text("case_id: bad\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                CaseManifest.load(str(manifest_path))
