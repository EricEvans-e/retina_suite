from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from retina_suite.core.config import AppConfig, load_app_config
from retina_suite.core.manifest import CaseManifest, EyeInput, EyesInput
from retina_suite.core.models import CaseReport
from retina_suite.core.runtime import create_scheduler
from retina_suite.reporting.csv_report import write_batch_csv_report

StatusCallback = Optional[Callable[[Dict[str, Any]], None]]


@dataclass
class ImageArtifactRecord:
    module_name: str
    name: str
    path: str
    description: str


@dataclass
class CaseHistoryEntry:
    case_id: str
    patient_id: str
    generated_at: str
    success_count: int
    skipped_count: int
    failed_count: int
    overall_conclusion: str
    result_path: str


@dataclass
class RunHistoryEntry:
    run_id: str
    path: str
    case_count: int
    has_batch_summary: bool
    has_run_log: bool


@dataclass
class GuiRunResult:
    run_id: str
    run_root: str
    log_path: str
    report: CaseReport


@dataclass
class GuiBatchResult:
    run_id: str
    run_root: str
    log_path: str
    batch_csv_path: str
    reports: List[CaseReport] = field(default_factory=list)


class ValidationError(ValueError):
    pass


class GuiService:
    def __init__(self, project_root: Optional[str] = None) -> None:
        self.project_root = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[3]

    def default_config_path(self) -> str:
        return str((self.project_root / "configs" / "rk3588s.default.yaml").resolve())

    def outputs_root(self, config_path: Optional[str] = None) -> Path:
        if config_path:
            config = load_app_config(config_path)
            return Path(config.resolve_path(config.paths.get("output_root", "outputs"))).resolve()
        return (self.project_root / "outputs").resolve()

    def load_config(self, config_path: str) -> AppConfig:
        return load_app_config(config_path)

    def profile_names(self, config_path: str) -> List[str]:
        config = self.load_config(config_path)
        available = config.profiles.get("available") or {}
        return sorted(str(key) for key in available)

    def example_single_form(self) -> Dict[str, Any]:
        image = self.project_root / "assets" / "examples" / "images" / "example_cls01.jpg"
        return {
            "case_id": "single-eye-demo",
            "patient_id": "demo-single",
            "metadata": {"note": "single eye example"},
            "left_fundus": str(image.resolve()),
            "left_cropped": str(image.resolve()),
            "left_fov_mask": "",
            "right_fundus": "",
            "right_cropped": "",
            "right_fov_mask": "",
        }

    def example_dual_form(self) -> Dict[str, Any]:
        left = self.project_root / "assets" / "examples" / "images" / "example_cls01.jpg"
        right = self.project_root / "assets" / "examples" / "images" / "example_cls02.jpg"
        return {
            "case_id": "dual-eye-demo",
            "patient_id": "demo-dual",
            "metadata": {"note": "dual eye example"},
            "left_fundus": str(left.resolve()),
            "left_cropped": str(left.resolve()),
            "left_fov_mask": "",
            "right_fundus": str(right.resolve()),
            "right_cropped": str(right.resolve()),
            "right_fov_mask": "",
        }

    def validate_case_form(self, form_data: Dict[str, Any]) -> Dict[str, Any]:
        errors = []
        case_id = str(form_data.get("case_id", "")).strip()
        patient_id = str(form_data.get("patient_id", "")).strip()
        if not case_id:
            errors.append("缺少 case_id。")
        if not patient_id:
            errors.append("缺少 patient_id。")
        metadata = self._parse_metadata(form_data.get("metadata", ""))
        left_fundus = self._normalize_optional_path(form_data.get("left_fundus"))
        right_fundus = self._normalize_optional_path(form_data.get("right_fundus"))
        if not left_fundus and not right_fundus:
            errors.append("左右眼至少需要提供一张 fundus 图像。")
        normalized = {
            "case_id": case_id,
            "patient_id": patient_id,
            "metadata": metadata,
            "left_fundus": left_fundus,
            "left_cropped": self._normalize_optional_path(form_data.get("left_cropped")),
            "left_fov_mask": self._normalize_optional_path(form_data.get("left_fov_mask")),
            "right_fundus": right_fundus,
            "right_cropped": self._normalize_optional_path(form_data.get("right_cropped")),
            "right_fov_mask": self._normalize_optional_path(form_data.get("right_fov_mask")),
        }
        for key in (
            "left_fundus",
            "left_cropped",
            "left_fov_mask",
            "right_fundus",
            "right_cropped",
            "right_fov_mask",
        ):
            self._validate_optional_file(normalized[key], key, errors)
        if errors:
            raise ValidationError("\n".join(errors))
        return normalized

    def build_case_manifest(self, form_data: Dict[str, Any]) -> CaseManifest:
        normalized = self.validate_case_form(form_data)
        return CaseManifest(
            case_id=normalized["case_id"],
            patient_id=normalized["patient_id"],
            eyes=EyesInput(
                left=EyeInput(
                    fundus=normalized["left_fundus"],
                    cropped=normalized["left_cropped"],
                    fov_mask=normalized["left_fov_mask"],
                ),
                right=EyeInput(
                    fundus=normalized["right_fundus"],
                    cropped=normalized["right_cropped"],
                    fov_mask=normalized["right_fov_mask"],
                ),
            ),
            metadata=normalized["metadata"],
            manifest_path=None,
        )

    def scan_manifest_dir(self, manifest_dir: str) -> List[str]:
        path = Path(manifest_dir).resolve()
        if not path.exists():
            raise ValidationError(f"目录不存在: {path}")
        if not path.is_dir():
            raise ValidationError(f"不是目录: {path}")
        return [str(item.resolve()) for item in sorted(path.glob("*.yaml"))]

    def run_single_case(
        self,
        config_path: str,
        profile_name: str,
        form_data: Dict[str, Any],
        status_callback: StatusCallback = None,
        adapters: Optional[Dict[str, object]] = None,
    ) -> GuiRunResult:
        manifest = self.build_case_manifest(form_data)
        scheduler = create_scheduler(config_path, profile_name, adapters=adapters)
        log_path = self._enable_logging(scheduler)
        self._emit(status_callback, {"event": "job_prepared", "run_id": scheduler.run_id, "log_path": str(log_path)})
        try:
            report = scheduler.run_case(manifest)
        finally:
            self._close_logging(log_path)
        self._emit(
            status_callback,
            {
                "event": "job_finished",
                "run_id": scheduler.run_id,
                "log_path": str(log_path),
                "case_id": report.case_info.get("case_id"),
            },
        )
        return GuiRunResult(
            run_id=scheduler.run_id,
            run_root=str(scheduler.output_manager.ensure_run_root(scheduler.run_id)),
            log_path=str(log_path),
            report=report,
        )

    def run_batch_cases(
        self,
        config_path: str,
        profile_name: str,
        manifest_dir: str,
        status_callback: StatusCallback = None,
        adapters: Optional[Dict[str, object]] = None,
    ) -> GuiBatchResult:
        manifest_paths = self.scan_manifest_dir(manifest_dir)
        manifests = [CaseManifest.load(item) for item in manifest_paths]
        scheduler = create_scheduler(config_path, profile_name, adapters=adapters)
        log_path = self._enable_logging(scheduler)
        self._emit(
            status_callback,
            {
                "event": "job_prepared",
                "run_id": scheduler.run_id,
                "log_path": str(log_path),
                "manifest_count": len(manifests),
            },
        )
        try:
            reports: List[CaseReport] = []
            for manifest in manifests:
                self._emit(status_callback, {"event": "case_started", "case_id": manifest.case_id, "run_id": scheduler.run_id})
                reports.append(scheduler.run_case(manifest))
            batch_csv = scheduler.output_manager.output_root / scheduler.run_id / "batch_summary.csv"
            batch_csv.parent.mkdir(parents=True, exist_ok=True)
            write_batch_csv_report(reports, str(batch_csv))
        finally:
            self._close_logging(log_path)
        self._emit(
            status_callback,
            {
                "event": "job_finished",
                "run_id": scheduler.run_id,
                "log_path": str(log_path),
                "manifest_count": len(manifests),
            },
        )
        return GuiBatchResult(
            run_id=scheduler.run_id,
            run_root=str(scheduler.output_manager.ensure_run_root(scheduler.run_id)),
            log_path=str(log_path),
            batch_csv_path=str(batch_csv),
            reports=reports,
        )

    def list_runs(self, outputs_root: Optional[str] = None) -> List[RunHistoryEntry]:
        root = Path(outputs_root).resolve() if outputs_root else self.outputs_root()
        if not root.exists():
            return []
        runs = []
        for item in sorted((path for path in root.iterdir() if path.is_dir()), key=lambda path: path.name, reverse=True):
            case_count = len([child for child in item.iterdir() if child.is_dir() and (child / "result.json").exists()])
            runs.append(
                RunHistoryEntry(
                    run_id=item.name,
                    path=str(item),
                    case_count=case_count,
                    has_batch_summary=(item / "batch_summary.csv").exists(),
                    has_run_log=(item / "run.log").exists(),
                )
            )
        return runs

    def list_cases(self, run_id: str, outputs_root: Optional[str] = None) -> List[CaseHistoryEntry]:
        run_root = self._run_root(run_id, outputs_root)
        entries = []
        for case_dir in sorted(path for path in run_root.iterdir() if path.is_dir()):
            result_path = case_dir / "result.json"
            if not result_path.exists():
                continue
            payload = self._read_json(result_path)
            module_results = payload.get("module_results") or []
            entries.append(
                CaseHistoryEntry(
                    case_id=str(payload.get("case_info", {}).get("case_id", case_dir.name)),
                    patient_id=str(payload.get("case_info", {}).get("patient_id", "")),
                    generated_at=str(payload.get("generated_at", "")),
                    success_count=sum(1 for item in module_results if item.get("status") == "success"),
                    skipped_count=sum(1 for item in module_results if item.get("status") == "skipped"),
                    failed_count=sum(1 for item in module_results if item.get("status") == "failed"),
                    overall_conclusion=str(payload.get("overall_conclusion", "")),
                    result_path=str(result_path),
                )
            )
        return entries

    def load_case_result(self, run_id: str, case_id: str, outputs_root: Optional[str] = None) -> Dict[str, Any]:
        result_path = self._run_root(run_id, outputs_root) / case_id / "result.json"
        return self._read_json(result_path)

    def list_case_files(self, run_id: str, case_id: str, outputs_root: Optional[str] = None) -> Dict[str, str]:
        case_root = self._run_root(run_id, outputs_root) / case_id
        files = {}
        for name in ("result.json", "summary.csv", "report.md", "report.pdf"):
            path = case_root / name
            if path.exists():
                files[name] = str(path)
        return files

    def list_image_artifacts(self, run_id: str, case_id: str, outputs_root: Optional[str] = None) -> List[ImageArtifactRecord]:
        payload = self.load_case_result(run_id, case_id, outputs_root)
        case_root = self._run_root(run_id, outputs_root) / case_id
        artifacts: List[ImageArtifactRecord] = []
        for module_result in payload.get("module_results") or []:
            module_name = str(module_result.get("module_name", "unknown"))
            for artifact in module_result.get("artifacts") or []:
                if artifact.get("kind") != "image":
                    continue
                artifact_path = self._resolve_artifact_path(case_root, module_name, artifact)
                if artifact_path and artifact_path.exists():
                    artifacts.append(
                        ImageArtifactRecord(
                            module_name=module_name,
                            name=str(artifact.get("name", "")),
                            path=str(artifact_path),
                            description=str(artifact.get("description", "")),
                        )
                    )
        return artifacts

    def read_run_log(self, run_id: str, outputs_root: Optional[str] = None, tail: Optional[int] = None) -> str:
        log_path = self._run_root(run_id, outputs_root) / "run.log"
        if not log_path.exists():
            return ""
        text = log_path.read_text(encoding="utf-8", errors="replace")
        if tail is None:
            return text
        lines = text.splitlines()
        return "\n".join(lines[-tail:])

    def open_path(self, path: str) -> None:
        if sys.platform.startswith("win"):
            os.startfile(path)  # type: ignore[attr-defined]
            return
        if sys.platform == "darwin":
            subprocess.Popen(["open", path])
            return
        subprocess.Popen(["xdg-open", path])

    def _enable_logging(self, scheduler) -> Path:
        from retina_suite.core.runtime import enable_run_file_logging

        return enable_run_file_logging(scheduler)

    def _close_logging(self, log_path: str | Path) -> None:
        from retina_suite.core.runtime import close_run_file_logging

        close_run_file_logging(log_path)

    def _emit(self, callback: StatusCallback, payload: Dict[str, Any]) -> None:
        if callback:
            callback(payload)

    def _run_root(self, run_id: str, outputs_root: Optional[str]) -> Path:
        root = Path(outputs_root).resolve() if outputs_root else self.outputs_root()
        run_root = root / run_id
        if not run_root.exists():
            raise ValidationError(f"未找到 run_id 对应目录: {run_root}")
        return run_root

    def _read_json(self, path: Path) -> Dict[str, Any]:
        return json.loads(path.read_text(encoding="utf-8"))

    def _parse_metadata(self, metadata: Any) -> Dict[str, Any]:
        if isinstance(metadata, dict):
            return metadata
        text = str(metadata or "").strip()
        if not text:
            return {}
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValidationError(f"metadata 不是合法 JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValidationError("metadata 必须是 JSON 对象。")
        return payload

    def _normalize_optional_path(self, value: Any) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        return str(Path(text).expanduser().resolve())

    def _validate_optional_file(self, path_value: str, label: str, errors: List[str]) -> None:
        if not path_value:
            return
        if not Path(path_value).exists():
            errors.append(f"{label} 文件不存在: {path_value}")

    def _resolve_artifact_path(self, case_root: Path, module_name: str, artifact: Dict[str, Any]) -> Optional[Path]:
        raw_path = str(artifact.get("path", "")).strip()
        if raw_path:
            path = Path(raw_path)
            if path.exists():
                return path
            fallback = case_root / "artifacts" / module_name / path.name
            if fallback.exists():
                return fallback
        name = str(artifact.get("name", "")).strip()
        if not name:
            return None
        candidate_dir = case_root / "artifacts" / module_name
        if not candidate_dir.exists():
            return None
        for item in candidate_dir.iterdir():
            if item.is_file() and item.stem.startswith(name):
                return item
        return None
