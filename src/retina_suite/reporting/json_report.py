from __future__ import annotations

import json

from retina_suite.core.models import CaseReport


def write_json_report(report: CaseReport, output_path: str) -> str:
    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(report.to_dict(), handle, ensure_ascii=False, indent=2)
    return output_path
