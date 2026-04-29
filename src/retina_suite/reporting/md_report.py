from __future__ import annotations

from pathlib import Path

from retina_suite.core.models import CaseReport
from retina_suite.reporting.report_context import ModuleSection, ReportContext, build_report_context


def write_markdown_report(report: CaseReport, output_path: str, template_path: str) -> str:
    context = build_report_context(report, output_path)
    template = Path(template_path).read_text(encoding="utf-8")
    rendered = _render_template(template, report, context)
    Path(output_path).write_text(rendered, encoding="utf-8")
    return output_path


def _render_template(template: str, report: CaseReport, context: ReportContext) -> str:
    replacements = {
        "{{report_title}}": context.report_title,
        "{{report_subtitle}}": context.report_subtitle,
        "{{generated_at}}": context.generated_at,
        "{{case_id}}": str(report.case_info.get("case_id", "")),
        "{{patient_id}}": str(report.case_info.get("patient_id", "")),
        "{{overall_conclusion}}": context.overall_conclusion,
        "{{executive_summary}}": _render_bullets(context.executive_summary),
        "{{case_overview}}": _render_key_value_table(["字段", "内容"], context.case_overview_rows),
        "{{input_overview}}": _render_table(
            ["眼别", "fundus", "cropped", "fov_mask"],
            [[row["eye"], row["fundus"], row["cropped"], row["fov_mask"]] for row in context.input_rows],
        ),
        "{{status_overview}}": _render_key_value_table(["项目", "数值"], context.status_rows),
        "{{module_execution_table}}": _render_table(
            ["模块", "名称", "状态", "耗时", "核心结论"],
            [
                [row["module_name"], row["title"], row["status"], row["timing"], row["headline"]]
                for row in context.execution_rows
            ],
        ),
        "{{integrated_analysis}}": _render_bullets(context.integrated_analysis),
        "{{recommendations}}": _render_bullets(context.recommendations),
        "{{disclaimer}}": context.disclaimer,
        "{{module_details}}": _render_module_sections(context.module_sections),
        "{{module_sections}}": _render_module_sections(context.module_sections),
    }
    rendered = template
    for key, value in replacements.items():
        rendered = rendered.replace(key, value)
    return rendered


def _render_key_value_table(headers, rows) -> str:
    return _render_table(headers, [[key, value] for key, value in rows])


def _render_table(headers, rows) -> str:
    if not rows:
        return "_无_"
    head = "| " + " | ".join(headers) + " |"
    sep = "| " + " | ".join(["---"] * len(headers)) + " |"
    body = ["| " + " | ".join(_escape_cell(str(cell)) for cell in row) + " |" for row in rows]
    return "\n".join([head, sep, *body])


def _escape_cell(value: str) -> str:
    return value.replace("\n", "<br>").replace("|", "\\|")


def _render_bullets(items) -> str:
    if not items:
        return "- 无"
    return "\n".join(f"- {item}" for item in items)


def _render_module_sections(sections) -> str:
    blocks = []
    for index, section in enumerate(sections, start=1):
        blocks.append(f"## {index}. {section.title}")
        blocks.append("")
        blocks.append(f"- 模块名: `{section.module_name}`")
        blocks.append(f"- 状态: `{section.status}` / {section.status_label}")
        blocks.append(f"- 模块职责: {section.role}")
        blocks.append(f"- 处理耗时: `{section.timing_text}`")
        blocks.append(f"- 结果摘要: {section.summary}")
        blocks.append(f"- 核心结论: {section.headline}")
        blocks.append("")
        blocks.append("### 关键发现")
        blocks.append(_render_bullets(section.key_findings))
        blocks.append("")
        blocks.append("### 结果解读")
        blocks.append(_render_bullets(section.interpretation))
        blocks.append("")
        blocks.append("### 指标明细")
        blocks.append(_render_metrics_table(section))
        blocks.append("")
        blocks.append("### 工件说明")
        blocks.append(_render_artifacts(section))
        blocks.append("")
        blocks.append("### 风险与注意事项")
        blocks.append(_render_bullets(section.cautions))
        blocks.append("")
    return "\n".join(blocks).strip() + "\n"


def _render_metrics_table(section: ModuleSection) -> str:
    if not section.metrics:
        return "_无_"
    return _render_table(
        ["指标", "数值", "说明"],
        [[item.label, item.value, item.interpretation or "-"] for item in section.metrics],
    )


def _render_artifacts(section: ModuleSection) -> str:
    if not section.artifacts:
        return "_无_"
    lines = []
    for artifact in section.artifacts:
        lines.append(f"- `{artifact.name}`: {artifact.title}。文件路径 `{artifact.relative_path}`。{artifact.description}")
    return "\n".join(lines)
