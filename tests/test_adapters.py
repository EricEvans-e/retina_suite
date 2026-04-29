import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retina_suite.adapters.deepsee import DeepSeeAdapter
from retina_suite.adapters.vessel import VesselAdapter
from retina_suite.core.manifest import CaseManifest, EyeInput, EyesInput


class AdapterTests(unittest.TestCase):
    def test_deepsee_skips_when_right_eye_missing(self):
        adapter = DeepSeeAdapter()
        manifest = CaseManifest(
            case_id="case-1",
            patient_id="patient-1",
            eyes=EyesInput(left=EyeInput(fundus="left.jpg"), right=EyeInput()),
        )
        result = adapter.run(manifest, {"model_dir": "unused"}, artifact_dir=".")
        self.assertEqual(result.status, "skipped")

    def test_vessel_fails_when_model_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            image_path = Path(tmpdir) / "image.png"
            image_path.write_bytes(b"placeholder")
            adapter = VesselAdapter()
            manifest = CaseManifest(
                case_id="case-1",
                patient_id="patient-1",
                eyes=EyesInput(left=EyeInput(fundus=str(image_path)), right=EyeInput()),
            )
            result = adapter.run(manifest, {"model": str(Path(tmpdir) / "missing.rknn")}, artifact_dir=tmpdir)
            self.assertEqual(result.status, "failed")
            self.assertIn("not found", result.error)
