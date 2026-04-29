from __future__ import annotations

import csv

from retina_suite.core.models import CaseReport


def write_csv_report(report: CaseReport, output_path: str) -> str:
    with open(output_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "module_name", "status", "summary", "timing_ms", "error"])
        for item in report.module_results:
            writer.writerow([
                report.case_info.get("case_id"),
                item.module_name,
                item.status,
                item.summary,
                f"{item.timing_ms:.3f}",
                item.error or "",
            ])
    return output_path


def write_batch_csv_report(reports, output_path: str) -> str:
    with open(output_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "patient_id", "module_name", "status", "summary", "timing_ms", "error"])
        for report in reports:
            for item in report.module_results:
                writer.writerow([
                    report.case_info.get("case_id"),
                    report.case_info.get("patient_id"),
                    item.module_name,
                    item.status,
                    item.summary,
                    f"{item.timing_ms:.3f}",
                    item.error or "",
                ])
    return output_path
