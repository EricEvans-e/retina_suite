from __future__ import annotations

import logging
from datetime import datetime
from typing import Dict, List, Optional

from retina_suite.adapters import build_adapter_registry
from retina_suite.core.config import AppConfig
from retina_suite.core.manifest import CaseManifest
from retina_suite.core.models import CaseReport, ModuleResult
from retina_suite.core.paths import OutputManager
from retina_suite.reporting.csv_report import write_csv_report
from retina_suite.reporting.json_report import write_json_report
from retina_suite.reporting.md_report import write_markdown_report
from retina_suite.reporting.pdf_report import write_pdf_report
from retina_suite.reporting.summary_rules import build_overall_conclusion


class RetinaScheduler:
    def __init__(
        self,
        config: AppConfig,
        profile_name: str,
        profile: Dict[str, object],
        adapters: Optional[Dict[str, object]] = None,
    ) -> None:
        self.config = config
        self.profile_name = profile_name
        self.profile = profile
        self.output_manager = OutputManager(config)
        self.run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.logger = logging.getLogger("retina_suite")
        self.adapters = dict(adapters or build_adapter_registry())

    def run_case(self, manifest: CaseManifest) -> CaseReport:
        module_names = list(self.profile.get("modules", []))
        outputs = self.output_manager.create_case_paths(self.run_id, manifest.case_id, module_names)
        results = []
        for module_name in module_names:
            result = self._run_module(module_name, manifest, outputs.module_artifacts[module_name])
            results.append(result)
            if result.status == "failed" and not bool(self.config.runtime.get("continue_on_error", True)):
                break
        report = CaseReport(
            case_info={
                "case_id": manifest.case_id,
                "patient_id": manifest.patient_id,
                "profile": self.profile_name,
                "manifest_path": manifest.manifest_path,
                "metadata": manifest.metadata,
                "inputs": manifest.to_dict().get("eyes", {}),
            },
            module_results=results,
            overall_conclusion=build_overall_conclusion(results),
            generated_at=datetime.now().isoformat(timespec="seconds"),
        )
        generated = {"json": write_json_report(report, outputs.result_json)}
        if bool(self.config.reports.get("csv", True)):
            path = self._safe_write_report("csv", write_csv_report, report, outputs.summary_csv)
            if path:
                generated["csv"] = path
        if bool(self.config.reports.get("markdown", True)):
            path = self._safe_write_report(
                "markdown",
                write_markdown_report,
                report,
                outputs.report_md,
                str(self.config.report_path("template")),
            )
            if path:
                generated["markdown"] = path
        if bool(self.config.reports.get("pdf", True)):
            path = self._safe_write_report(
                "pdf",
                write_pdf_report,
                report,
                outputs.report_pdf,
                bool(self.config.reports.get("embed_images", True)),
            )
            if path:
                generated["pdf"] = path
        report.generated_files = generated
        write_json_report(report, outputs.result_json)
        return report

    def _run_module(self, module_name: str, manifest: CaseManifest, artifact_dir: str) -> ModuleResult:
        module_config = self.config.module_config(module_name)
        if not bool(module_config.get("enabled", True)):
            return ModuleResult(module_name=module_name, status="skipped", summary=f"{module_name} disabled by config.")
        adapter = self.adapters[module_name]
        self.logger.info("Running module %s for case %s", module_name, manifest.case_id)
        return adapter.run(manifest=manifest, module_config=module_config, artifact_dir=artifact_dir)

    def _safe_write_report(self, label: str, writer, *args):
        try:
            return writer(*args)
        except Exception:
            self.logger.exception("Failed to write %s report for case %s", label, args[0].case_info.get("case_id"))
            return None
