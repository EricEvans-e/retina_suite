from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from retina_suite.core.config import load_app_config, load_profile
from retina_suite.core.manifest import CaseManifest
from retina_suite.core.models import CaseReport
from retina_suite.core.scheduler import RetinaScheduler
from retina_suite.reporting.csv_report import write_batch_csv_report


def create_scheduler(
    config_path: str,
    profile_name: str,
    adapters: Optional[Dict[str, object]] = None,
) -> RetinaScheduler:
    config = load_app_config(config_path)
    profile = load_profile(config, profile_name)
    return RetinaScheduler(config=config, profile_name=profile_name, profile=profile, adapters=adapters)


def enable_run_file_logging(scheduler: RetinaScheduler) -> Path:
    run_root = scheduler.output_manager.ensure_run_root(scheduler.run_id)
    log_path = run_root / "run.log"
    logger = logging.getLogger("retina_suite")
    level = getattr(logging, str(scheduler.config.logging.get("level", "INFO")).upper(), logging.INFO)
    logger.setLevel(level)
    for handler in logger.handlers:
        if isinstance(handler, logging.FileHandler) and Path(handler.baseFilename) == log_path:
            return log_path
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.info("Run log file: %s", log_path)
    return log_path


def close_run_file_logging(log_path: str | Path) -> None:
    target = Path(log_path).resolve()
    logger = logging.getLogger("retina_suite")
    matching = []
    for handler in logger.handlers:
        if isinstance(handler, logging.FileHandler) and Path(handler.baseFilename).resolve() == target:
            matching.append(handler)
    for handler in matching:
        logger.removeHandler(handler)
        handler.close()


def run_case(
    config_path: str,
    profile_name: str,
    manifest: CaseManifest,
    adapters: Optional[Dict[str, object]] = None,
) -> Tuple[RetinaScheduler, Path, CaseReport]:
    scheduler = create_scheduler(config_path, profile_name, adapters=adapters)
    log_path = enable_run_file_logging(scheduler)
    try:
        report = scheduler.run_case(manifest)
    finally:
        close_run_file_logging(log_path)
    return scheduler, log_path, report


def run_batch(
    config_path: str,
    profile_name: str,
    manifests: Iterable[CaseManifest],
    adapters: Optional[Dict[str, object]] = None,
) -> Tuple[RetinaScheduler, Path, List[CaseReport], Path]:
    scheduler = create_scheduler(config_path, profile_name, adapters=adapters)
    log_path = enable_run_file_logging(scheduler)
    try:
        report_objects: List[CaseReport] = []
        for manifest in manifests:
            report_objects.append(scheduler.run_case(manifest))
        batch_csv = scheduler.output_manager.output_root / scheduler.run_id / "batch_summary.csv"
        batch_csv.parent.mkdir(parents=True, exist_ok=True)
        write_batch_csv_report(report_objects, str(batch_csv))
    finally:
        close_run_file_logging(log_path)
    return scheduler, log_path, report_objects, batch_csv


def load_manifests_from_dir(manifest_dir: str) -> List[CaseManifest]:
    path = Path(manifest_dir).resolve()
    return [CaseManifest.load(str(item)) for item in sorted(path.glob("*.yaml"))]


def report_to_json(report: CaseReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)


def reports_to_json(reports: Iterable[CaseReport]) -> str:
    payload = [item.to_dict() for item in reports]
    return json.dumps(payload, ensure_ascii=False, indent=2)
