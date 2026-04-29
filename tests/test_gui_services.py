import base64
import tempfile
import unittest
from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retina_suite.core.manifest import CaseManifest
from retina_suite.core.models import ArtifactRef, ModuleResult
from retina_suite.gui.services import GuiService, ValidationError


class FakeAdapter:
    def __init__(self, module_name: str):
        self.module_name = module_name

    def run(self, manifest, module_config, artifact_dir):
        image_path = Path(artifact_dir) / "preview.png"
        image_path.write_bytes(
            base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9WlH0fQAAAAASUVORK5CYII=")
        )
        return ModuleResult(
            module_name=self.module_name,
            status="success",
            summary=f"{self.module_name} ok",
            metrics={"value": self.module_name},
            artifacts=[ArtifactRef(name="preview", path=str(image_path), kind="image", description="Preview image")],
            timing_ms=2.5,
        )


class GuiServicesTests(unittest.TestCase):
    def _write_config(self, root: Path) -> Path:
        profiles_dir = root / "profiles"
        profiles_dir.mkdir()
        (profiles_dir / "demo.yaml").write_text("modules:\n  - vessel\n", encoding="utf-8")
        config_path = root / "config.yaml"
        config_path.write_text(
            yaml.safe_dump(
                {
                    "runtime": {"continue_on_error": True},
                    "paths": {"output_root": "outputs"},
                    "profiles": {"default": "demo", "available": {"demo": "profiles/demo.yaml"}},
                    "modules": {"vessel": {"enabled": True}},
                    "reports": {"csv": True, "markdown": False, "pdf": False, "embed_images": True, "template": "unused"},
                    "logging": {"level": "INFO"},
                },
                allow_unicode=True,
            ),
            encoding="utf-8",
        )
        return config_path

    def _write_manifest_dir(self, root: Path, image_path: Path) -> Path:
        manifest_dir = root / "manifests"
        manifest_dir.mkdir()
        for index in range(2):
            (manifest_dir / f"case_{index}.yaml").write_text(
                yaml.safe_dump(
                    {
                        "case_id": f"case-{index}",
                        "patient_id": f"patient-{index}",
                        "eyes": {"left": {"fundus": str(image_path)}},
                    },
                    allow_unicode=True,
                ),
                encoding="utf-8",
            )
        return manifest_dir

    def _write_image(self, root: Path) -> Path:
        image_path = root / "sample.png"
        image_path.write_bytes(
            base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9WlH0fQAAAAASUVORK5CYII=")
        )
        return image_path

    def test_profile_names_and_examples(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            config_path = self._write_config(root)
            service = GuiService(project_root=str(root))
            self.assertEqual(service.profile_names(str(config_path)), ["demo"])
            self.assertTrue(service.example_single_form()["left_fundus"].endswith("example_cls01.jpg"))

    def test_build_case_manifest_and_validation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            image_path = self._write_image(root)
            service = GuiService(project_root=str(root))
            manifest = service.build_case_manifest(
                {
                    "case_id": "case-1",
                    "patient_id": "patient-1",
                    "left_fundus": str(image_path),
                    "left_cropped": "",
                    "left_fov_mask": "",
                    "right_fundus": "",
                    "right_cropped": "",
                    "right_fov_mask": "",
                    "metadata": '{"age": 63}',
                }
            )
            self.assertIsInstance(manifest, CaseManifest)
            self.assertEqual(manifest.metadata["age"], 63)
            with self.assertRaises(ValidationError):
                service.build_case_manifest({"case_id": "", "patient_id": "", "metadata": ""})

    def test_scan_manifest_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            image_path = self._write_image(root)
            manifest_dir = self._write_manifest_dir(root, image_path)
            service = GuiService(project_root=str(root))
            scanned = service.scan_manifest_dir(str(manifest_dir))
            self.assertEqual(len(scanned), 2)
            self.assertTrue(scanned[0].endswith(".yaml"))

    def test_run_single_case_and_history_loading(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            config_path = self._write_config(root)
            image_path = self._write_image(root)
            service = GuiService(project_root=str(root))
            result = service.run_single_case(
                config_path=str(config_path),
                profile_name="demo",
                form_data={
                    "case_id": "case-1",
                    "patient_id": "patient-1",
                    "left_fundus": str(image_path),
                    "left_cropped": "",
                    "left_fov_mask": "",
                    "right_fundus": "",
                    "right_cropped": "",
                    "right_fov_mask": "",
                    "metadata": "",
                },
                adapters={"vessel": FakeAdapter("vessel")},
            )
            self.assertTrue(Path(result.log_path).exists())
            runs = service.list_runs(outputs_root=str(root / "outputs"))
            self.assertEqual(len(runs), 1)
            cases = service.list_cases(result.run_id, outputs_root=str(root / "outputs"))
            self.assertEqual(len(cases), 1)
            payload = service.load_case_result(result.run_id, "case-1", outputs_root=str(root / "outputs"))
            self.assertEqual(payload["case_info"]["case_id"], "case-1")
            artifacts = service.list_image_artifacts(result.run_id, "case-1", outputs_root=str(root / "outputs"))
            self.assertEqual(len(artifacts), 1)

    def test_run_batch_cases_generates_batch_summary(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            config_path = self._write_config(root)
            image_path = self._write_image(root)
            manifest_dir = self._write_manifest_dir(root, image_path)
            service = GuiService(project_root=str(root))
            result = service.run_batch_cases(
                config_path=str(config_path),
                profile_name="demo",
                manifest_dir=str(manifest_dir),
                adapters={"vessel": FakeAdapter("vessel")},
            )
            self.assertEqual(len(result.reports), 2)
            self.assertTrue(Path(result.batch_csv_path).exists())
            self.assertIn("case-0", service.read_run_log(result.run_id, outputs_root=str(root / "outputs")))


if __name__ == "__main__":
    unittest.main()
