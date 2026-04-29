from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

from retina_suite.core.config import AppConfig


@dataclass
class CaseOutputPaths:
    run_id: str
    case_id: str
    root_dir: str
    artifacts_dir: str
    module_artifacts: Dict[str, str]
    result_json: str
    summary_csv: str
    report_md: str
    report_pdf: str


class OutputManager:
    def __init__(self, config: AppConfig):
        output_root = config.resolve_path(config.paths.get("output_root", "outputs"))
        self.output_root = Path(output_root).resolve()
        self.output_root.mkdir(parents=True, exist_ok=True)

    def ensure_run_root(self, run_id: str) -> Path:
        run_root = self.output_root / run_id
        run_root.mkdir(parents=True, exist_ok=True)
        return run_root

    def create_case_paths(self, run_id: str, case_id: str, module_names: list[str]) -> CaseOutputPaths:
        root_dir = self.ensure_run_root(run_id) / case_id
        artifacts_dir = root_dir / "artifacts"
        artifacts_dir.mkdir(parents=True, exist_ok=True)
        module_artifacts: Dict[str, str] = {}
        for module_name in module_names:
            module_dir = artifacts_dir / module_name
            module_dir.mkdir(parents=True, exist_ok=True)
            module_artifacts[module_name] = str(module_dir)
        return CaseOutputPaths(
            run_id=run_id,
            case_id=case_id,
            root_dir=str(root_dir),
            artifacts_dir=str(artifacts_dir),
            module_artifacts=module_artifacts,
            result_json=str(root_dir / "result.json"),
            summary_csv=str(root_dir / "summary.csv"),
            report_md=str(root_dir / "report.md"),
            report_pdf=str(root_dir / "report.pdf"),
        )
