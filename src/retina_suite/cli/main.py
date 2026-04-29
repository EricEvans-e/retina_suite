from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from retina_suite.core.config import load_app_config
from retina_suite.core.manifest import CaseManifest
from retina_suite.core.scheduler import RetinaScheduler
from retina_suite.core.runtime import (
    enable_run_file_logging,
    load_manifests_from_dir,
    report_to_json,
    reports_to_json,
    run_batch,
    run_case,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="retina_suite 统一调度入口")
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="运行单个病例")
    run_parser.add_argument("--config", required=True, help="应用配置路径")
    run_parser.add_argument("--manifest", required=True, help="病例清单路径")
    run_parser.add_argument("--profile", required=True, help="profile 名称")

    batch_parser = subparsers.add_parser("batch", help="批量运行病例")
    batch_parser.add_argument("--config", required=True, help="应用配置路径")
    batch_parser.add_argument("--manifest-dir", required=True, help="病例清单目录")
    batch_parser.add_argument("--profile", required=True, help="profile 名称")

    validate_parser = subparsers.add_parser("validate", help="校验配置和病例清单")
    validate_parser.add_argument("--config", required=True, help="应用配置路径")
    validate_parser.add_argument("--manifest", required=True, help="病例清单路径")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        return

    if args.command == "validate":
        config = load_app_config(args.config)
        manifest = CaseManifest.load(args.manifest)
        payload = {
            "config": config.config_path,
            "manifest": manifest.to_dict(),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    config = load_app_config(args.config)
    logging.basicConfig(level=getattr(logging, str(config.logging.get("level", "INFO")).upper(), logging.INFO))

    if args.command == "run":
        manifest = CaseManifest.load(args.manifest)
        _, _, report = run_case(args.config, args.profile, manifest)
        print(report_to_json(report))
        return

    manifests = load_manifests_from_dir(args.manifest_dir)
    _, _, reports, _ = run_batch(args.config, args.profile, manifests)
    print(reports_to_json(reports))


def _enable_run_file_logging(scheduler: RetinaScheduler) -> Path:
    return enable_run_file_logging(scheduler)


if __name__ == "__main__":
    main()
