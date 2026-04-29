import tempfile
import unittest
import base64
import importlib.util
from pathlib import Path
import sys
import logging
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from retina_suite.adapters import build_adapter_registry
from retina_suite.core.config import load_app_config
from retina_suite.core.manifest import CaseManifest, EyeInput, EyesInput
from retina_suite.core.models import ArtifactRef, CaseReport, ModuleResult
from retina_suite.core.scheduler import RetinaScheduler
from retina_suite.cli.main import _enable_run_file_logging
from retina_suite.reporting.pdf_report import write_pdf_report


class FakeAdapter:
    def __init__(self, module_name):
        self.module_name = module_name

    def run(self, manifest, module_config, artifact_dir):
        return ModuleResult(
            module_name=self.module_name,
            status="success",
            summary=f"{self.module_name} ok",
            metrics={"value": self.module_name},
            timing_ms=1.23,
        )


class ReportingSchedulerTests(unittest.TestCase):
    def test_default_adapter_registry_contains_builtin_modules(self):
        registry = build_adapter_registry()
        self.assertTrue({"deepsee", "flair", "gardnet", "lwnet_vessel", "lwnet_av", "vessel"}.issubset(registry.keys()))

    def test_scheduler_writes_reports(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "demo.yaml").write_text("modules:\n  - deepsee\n  - vessel\n", encoding="utf-8")
            template = root / "report.md.j2"
            template.write_text("# Report\n\n{{overall_conclusion}}\n\n{{module_sections}}\n", encoding="utf-8")
            config_path = root / "config.yaml"
            config_path.write_text(
                yaml.safe_dump(
                    {
                        "runtime": {"continue_on_error": True},
                        "paths": {"output_root": "outputs"},
                        "profiles": {"available": {"demo": "profiles/demo.yaml"}},
                        "modules": {"deepsee": {"enabled": True}, "vessel": {"enabled": True}},
                        "reports": {
                            "csv": True,
                            "markdown": True,
                            "pdf": True,
                            "embed_images": False,
                            "template": "report.md.j2",
                        },
                        "logging": {"level": "INFO"},
                    },
                    allow_unicode=True,
                ),
                encoding="utf-8",
            )
            config = load_app_config(str(config_path))
            profile = {"modules": ["deepsee", "vessel"]}
            scheduler = RetinaScheduler(config, "demo", profile)
            scheduler.adapters["deepsee"] = FakeAdapter("deepsee")
            scheduler.adapters["vessel"] = FakeAdapter("vessel")
            manifest = CaseManifest(
                case_id="case-1",
                patient_id="patient-1",
                eyes=EyesInput(left=EyeInput(fundus="left.jpg"), right=EyeInput()),
            )
            report = scheduler.run_case(manifest)
            self.assertIn("json", report.generated_files)
            self.assertIn("csv", report.generated_files)
            self.assertIn("markdown", report.generated_files)
            self.assertIn("pdf", report.generated_files)
            for path in report.generated_files.values():
                self.assertTrue(Path(path).exists(), path)
            markdown_text = Path(report.generated_files["markdown"]).read_text(encoding="utf-8")
            self.assertIn("DeepSee AMD 风险评估", markdown_text)
            self.assertIn("关键发现", markdown_text)
            self.assertIn("模型结果汇总如下", markdown_text)
            self.assertNotIn("妯", markdown_text)

    def test_scheduler_continues_when_pdf_generation_fails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "demo.yaml").write_text("modules:\n  - deepsee\n", encoding="utf-8")
            template = root / "report.md.j2"
            template.write_text("# Report\n\n{{module_sections}}\n", encoding="utf-8")
            config_path = root / "config.yaml"
            config_path.write_text(
                yaml.safe_dump(
                    {
                        "runtime": {"continue_on_error": True},
                        "paths": {"output_root": "outputs"},
                        "profiles": {"available": {"demo": "profiles/demo.yaml"}},
                        "modules": {"deepsee": {"enabled": True}},
                        "reports": {
                            "csv": True,
                            "markdown": True,
                            "pdf": True,
                            "embed_images": False,
                            "template": "report.md.j2",
                        },
                        "logging": {"level": "INFO"},
                    },
                    allow_unicode=True,
                ),
                encoding="utf-8",
            )
            config = load_app_config(str(config_path))
            scheduler = RetinaScheduler(config, "demo", {"modules": ["deepsee"]})
            scheduler.adapters["deepsee"] = FakeAdapter("deepsee")
            manifest = CaseManifest(
                case_id="case-1",
                patient_id="patient-1",
                eyes=EyesInput(left=EyeInput(fundus="left.jpg"), right=EyeInput()),
            )
            with patch("retina_suite.core.scheduler.write_pdf_report", side_effect=RuntimeError("pdf failed")):
                report = scheduler.run_case(manifest)
            self.assertIn("json", report.generated_files)
            self.assertIn("csv", report.generated_files)
            self.assertIn("markdown", report.generated_files)
            self.assertNotIn("pdf", report.generated_files)

    def test_pdf_writer_falls_back_when_primary_render_fails(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.pdf"
            report = CaseReport(
                case_info={"case_id": "case-1", "patient_id": "patient-1", "profile": "demo", "inputs": {}},
                module_results=[ModuleResult(module_name="flair", status="success", summary="ok", metrics={})],
                overall_conclusion="模型结果汇总如下，仅供工程分析和辅助参考。",
                generated_at="2026-03-13T00:00:00",
            )
            with patch("retina_suite.reporting.pdf_report._build_cover", side_effect=RuntimeError("render failed")):
                generated = write_pdf_report(report, str(output_path), embed_images=False)
            self.assertEqual(generated, str(output_path))
            self.assertTrue(output_path.exists())
            self.assertGreater(output_path.stat().st_size, 0)

    def test_pdf_writer_embeds_image_artifacts_when_available(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            image_path = root / "artifact.png"
            image_path.write_bytes(
                base64.b64decode(
                    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9WlH0fQAAAAASUVORK5CYII="
                )
            )
            output_path = root / "report.pdf"
            report = CaseReport(
                case_info={"case_id": "case-1", "patient_id": "patient-1", "profile": "demo", "inputs": {}},
                module_results=[
                    ModuleResult(
                        module_name="vessel",
                        status="success",
                        summary="Vessel segmentation generated.",
                        metrics={"vessel_ratio_percent": 3.21, "threshold": 0.99},
                        artifacts=[
                            ArtifactRef(
                                name="segmentation",
                                path=str(image_path),
                                kind="image",
                                description="Segmentation mask",
                            )
                        ],
                        timing_ms=12.34,
                    )
                ],
                overall_conclusion="overall summary",
                generated_at="2026-03-13T00:00:00",
            )
            generated = write_pdf_report(report, str(output_path), embed_images=True)
            self.assertEqual(generated, str(output_path))
            self.assertTrue(output_path.exists())
            self.assertGreater(output_path.stat().st_size, 0)

    def test_pdf_writer_rich_render_handles_tables_when_reportlab_installed(self):
        if importlib.util.find_spec("reportlab") is None:
            self.skipTest("reportlab not installed")
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.pdf"
            report = CaseReport(
                case_info={
                    "case_id": "case-1",
                    "patient_id": "patient-1",
                    "profile": "demo",
                    "manifest_path": "/tmp/case.yaml",
                    "inputs": {
                        "left": {"fundus": "/tmp/left.jpg", "cropped": None, "fov_mask": None},
                        "right": {"fundus": "/tmp/right.jpg", "cropped": None, "fov_mask": None},
                    },
                },
                module_results=[
                    ModuleResult(
                        module_name="flair",
                        status="success",
                        summary="Top class: diabetic retinopathy (0.9427).",
                        metrics={
                            "best_label": "diabetic retinopathy",
                            "best_probability": 0.9427,
                            "top_k": [
                                {"label": "diabetic retinopathy", "probability": 0.9427},
                                {"label": "normal", "probability": 0.0311},
                            ],
                        },
                        timing_ms=15.5,
                    )
                ],
                overall_conclusion="overall summary",
                generated_at="2026-03-13T00:00:00",
            )
            generated = write_pdf_report(report, str(output_path), embed_images=False)
            self.assertEqual(generated, str(output_path))
            self.assertTrue(output_path.exists())
            self.assertGreater(output_path.stat().st_size, 0)

    def test_enable_run_file_logging_writes_log_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            profiles_dir = root / "profiles"
            profiles_dir.mkdir()
            (profiles_dir / "demo.yaml").write_text("modules:\n  - deepsee\n", encoding="utf-8")
            config_path = root / "config.yaml"
            config_path.write_text(
                yaml.safe_dump(
                    {
                        "runtime": {"continue_on_error": True},
                        "paths": {"output_root": "outputs"},
                        "profiles": {"available": {"demo": "profiles/demo.yaml"}},
                        "modules": {"deepsee": {"enabled": True}},
                        "reports": {"csv": True, "markdown": False, "pdf": False, "template": "unused"},
                        "logging": {"level": "INFO"},
                    },
                    allow_unicode=True,
                ),
                encoding="utf-8",
            )
            config = load_app_config(str(config_path))
            scheduler = RetinaScheduler(config, "demo", {"modules": ["deepsee"]})
            log_path = _enable_run_file_logging(scheduler)
            logger = logging.getLogger("retina_suite")
            logger.info("test log line")
            matching_handlers = []
            for handler in logger.handlers:
                if isinstance(handler, logging.FileHandler) and Path(handler.baseFilename) == log_path:
                    handler.flush()
                    matching_handlers.append(handler)
            self.assertTrue(log_path.exists())
            text = log_path.read_text(encoding="utf-8")
            self.assertIn("Run log file:", text)
            self.assertIn("test log line", text)
            for handler in matching_handlers:
                logger.removeHandler(handler)
                handler.close()
