from __future__ import annotations

import logging
import os
import unicodedata
from pathlib import Path
from typing import Any, Iterable, List
from xml.sax.saxutils import escape

from retina_suite.core.models import ArtifactRef, CaseReport, ModuleResult

LOGGER = logging.getLogger("retina_suite.reporting.pdf")

MODULE_TITLES = {
    "deepsee": "DeepSee AMD Risk Assessment",
    "flair": "FLAIR Retinal Classification",
    "gardnet": "GardNet Screening Classification",
    "lwnet_vessel": "LWNet Vessel Segmentation",
    "lwnet_av": "LWNet Artery-Vein Segmentation",
    "vessel": "Vessel Segmentation",
}

MODULE_ROLES = {
    "deepsee": "Estimates an AMD-oriented simplified score from paired left and right fundus images.",
    "flair": "Ranks retinal disease classes for a single eye image using image-text similarity.",
    "gardnet": "Runs an ensemble classifier for glaucoma-related screening labels.",
    "lwnet_vessel": "Produces a vessel probability map and binary vessel mask.",
    "lwnet_av": "Separates artery and vein regions and generates a color overlay.",
    "vessel": "Produces an additional vessel segmentation mask with an independent model.",
}

STATUS_LABELS = {
    "success": "Success",
    "skipped": "Skipped",
    "failed": "Failed",
}


def write_pdf_report(report: CaseReport, output_path: str, embed_images: bool = True) -> str:
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, StyleSheet1
        from reportlab.lib.units import cm
        from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError:
        LOGGER.warning(
            "reportlab unavailable for case %s, falling back to minimal PDF at %s",
            report.case_info.get("case_id"),
            output_path,
        )
        return _write_fallback_pdf(report, output_path)

    try:
        LOGGER.info(
            "Starting rich PDF render for case %s -> %s (embed_images=%s)",
            report.case_info.get("case_id"),
            output_path,
            embed_images,
        )
        styles = _build_styles(ParagraphStyle, StyleSheet1, colors, TA_CENTER, TA_LEFT)
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            leftMargin=1.4 * cm,
            rightMargin=1.4 * cm,
            topMargin=1.2 * cm,
            bottomMargin=1.2 * cm,
        )

        story = []
        story.extend(_build_cover(report, styles, Spacer, Paragraph, Table, TableStyle, colors, cm))
        story.extend(_build_section_title("Executive Summary", styles, Spacer, Paragraph, cm))
        story.extend(_build_bullets(_build_executive_summary(report), styles, Spacer, Paragraph, cm))

        story.extend(_build_section_title("Case Information", styles, Spacer, Paragraph, cm))
        story.append(
            _build_table(
                _build_case_overview_rows(report),
                ["Field", "Value"],
                styles,
                Paragraph,
                Table,
                TableStyle,
                colors,
                col_widths=[4.2 * cm, 12.0 * cm],
            )
        )
        story.append(Spacer(1, 0.3 * cm))

        story.extend(_build_section_title("Input Availability", styles, Spacer, Paragraph, cm))
        story.append(
            _build_table(
                _build_input_rows(report),
                ["Eye", "Fundus", "Cropped", "FOV Mask"],
                styles,
                Paragraph,
                Table,
                TableStyle,
                colors,
                col_widths=[2.2 * cm, 4.8 * cm, 4.8 * cm, 4.8 * cm],
            )
        )
        story.append(Spacer(1, 0.3 * cm))

        story.extend(_build_section_title("Run Overview", styles, Spacer, Paragraph, cm))
        story.append(
            _build_table(
                _build_status_rows(report),
                ["Metric", "Value"],
                styles,
                Paragraph,
                Table,
                TableStyle,
                colors,
                col_widths=[6.0 * cm, 10.2 * cm],
            )
        )
        story.append(Spacer(1, 0.18 * cm))
        story.append(
            _build_table(
                _build_execution_rows(report),
                ["Module", "Status", "Runtime", "Headline"],
                styles,
                Paragraph,
                Table,
                TableStyle,
                colors,
                col_widths=[4.1 * cm, 2.3 * cm, 2.5 * cm, 7.3 * cm],
            )
        )
        story.append(Spacer(1, 0.35 * cm))

        story.extend(_build_section_title("Overall Assessment", styles, Spacer, Paragraph, cm))
        story.append(Paragraph(_paragraph_text(_build_overall_assessment(report)), styles["Body"]))
        story.append(Spacer(1, 0.18 * cm))

        story.extend(_build_section_title("Integrated Analysis", styles, Spacer, Paragraph, cm))
        story.extend(_build_bullets(_build_integrated_analysis(report), styles, Spacer, Paragraph, cm))

        story.extend(_build_section_title("Detailed Module Review", styles, Spacer, Paragraph, cm))
        for index, result in enumerate(report.module_results, start=1):
            story.extend(
                _build_module_section(
                    result,
                    index,
                    styles,
                    Spacer,
                    Paragraph,
                    Table,
                    TableStyle,
                    Image,
                    colors,
                    embed_images,
                    cm,
                )
            )

        story.extend(_build_section_title("Recommendations", styles, Spacer, Paragraph, cm))
        story.extend(_build_bullets(_build_recommendations(report), styles, Spacer, Paragraph, cm))

        story.extend(_build_section_title("Limitations", styles, Spacer, Paragraph, cm))
        story.append(Paragraph(_paragraph_text(_build_disclaimer(report)), styles["Body"]))

        page_cb = _make_page_decorator(A4)
        doc.build(story, onFirstPage=page_cb, onLaterPages=page_cb)
        LOGGER.info("Rich PDF render succeeded for case %s -> %s", report.case_info.get("case_id"), output_path)
        return output_path
    except Exception:
        LOGGER.exception(
            "Rich PDF render failed for case %s, falling back to minimal PDF at %s",
            report.case_info.get("case_id"),
            output_path,
        )
        return _write_fallback_pdf(report, output_path)


def _build_styles(ParagraphStyle, StyleSheet1, colors, TA_CENTER, TA_LEFT):
    styles = StyleSheet1()
    styles.add(
        ParagraphStyle(
            name="Title",
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=27,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#16324F"),
            spaceAfter=6,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Subtitle",
            fontName="Helvetica",
            fontSize=10,
            leading=14,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#5B6C7F"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="Section",
            fontName="Helvetica-Bold",
            fontSize=14,
            leading=18,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#16324F"),
            spaceBefore=10,
            spaceAfter=5,
        )
    )
    styles.add(
        ParagraphStyle(
            name="ModuleTitle",
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=colors.HexColor("#1D3048"),
            spaceBefore=8,
            spaceAfter=4,
        )
    )
    styles.add(
        ParagraphStyle(
            name="Body",
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#223548"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="Small",
            fontName="Helvetica",
            fontSize=8.3,
            leading=11,
            textColor=colors.HexColor("#596B7C"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="Bullet",
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            leftIndent=12,
            firstLineIndent=-8,
            textColor=colors.HexColor("#223548"),
        )
    )
    styles.add(
        ParagraphStyle(
            name="Caption",
            fontName="Helvetica",
            fontSize=8.3,
            leading=11,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#5B6C7F"),
        )
    )
    return styles


def _build_cover(report, styles, Spacer, Paragraph, Table, TableStyle, colors, cm):
    title = "Retina Suite Inference Report"
    subtitle = "Structured engineering summary for retinal multi-model execution"
    meta_rows = [
        ["Case ID", _cell_text(report.case_info.get("case_id"))],
        ["Patient ID", _cell_text(report.case_info.get("patient_id"))],
        ["Profile", _cell_text(report.case_info.get("profile"))],
        ["Generated At", _cell_text(report.generated_at or "Not available")],
    ]
    panel = Table(meta_rows, colWidths=[3.0 * cm, 13.2 * cm])
    panel.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F4F7FA")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C5D1DC")),
                ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D9E2EA")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#223548")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return [
        Spacer(1, 0.35 * cm),
        Paragraph(title, styles["Title"]),
        Paragraph(subtitle, styles["Subtitle"]),
        Spacer(1, 0.25 * cm),
        panel,
        Spacer(1, 0.35 * cm),
    ]


def _build_section_title(title, styles, Spacer, Paragraph, cm):
    return [Paragraph(_paragraph_text(title), styles["Section"]), Spacer(1, 0.05 * cm)]


def _build_bullets(items, styles, Spacer, Paragraph, cm):
    if not items:
        return [Paragraph("- No additional notes.", styles["Bullet"]), Spacer(1, 0.08 * cm)]
    flowables = []
    for item in items:
        flowables.append(Paragraph(f"- {_paragraph_text(item)}", styles["Bullet"]))
        flowables.append(Spacer(1, 0.05 * cm))
    return flowables


def _build_table(rows, headers, styles, Paragraph, Table, TableStyle, colors, col_widths=None):
    table_data = [[Paragraph(_paragraph_text(header), styles["Body"]) for header in headers]]
    if rows:
        for row in rows:
            table_data.append([Paragraph(_cell_text(cell), styles["Small"]) for cell in row])
    else:
        table_data.append([Paragraph("No data", styles["Small"])] + [Paragraph("-", styles["Small"]) for _ in headers[1:]])
    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#16324F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#C5D1DC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F9FB")]),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _build_case_overview_rows(report: CaseReport):
    return [
        ["Case ID", report.case_info.get("case_id") or "Not available"],
        ["Patient ID", report.case_info.get("patient_id") or "Not available"],
        ["Profile", report.case_info.get("profile") or "Not available"],
        ["Manifest Path", _path_label(report.case_info.get("manifest_path"))],
        ["Generated Files", ", ".join(sorted(report.generated_files)) or "Pending during render"],
    ]


def _build_input_rows(report: CaseReport):
    inputs = report.case_info.get("inputs") or {}
    rows = []
    for eye in ("left", "right"):
        item = inputs.get(eye) or {}
        rows.append(
            [
                eye.title(),
                _input_label(item.get("fundus")),
                _input_label(item.get("cropped")),
                _input_label(item.get("fov_mask")),
            ]
        )
    return rows


def _build_status_rows(report: CaseReport):
    total = len(report.module_results)
    success = sum(1 for item in report.module_results if item.status == "success")
    skipped = sum(1 for item in report.module_results if item.status == "skipped")
    failed = sum(1 for item in report.module_results if item.status == "failed")
    total_time_ms = sum(float(item.timing_ms or 0.0) for item in report.module_results)
    image_artifacts = sum(1 for item in report.module_results for artifact in item.artifacts if artifact.kind == "image")
    return [
        ["Total modules", total],
        ["Succeeded", success],
        ["Skipped", skipped],
        ["Failed", failed],
        ["Total runtime", f"{total_time_ms:.1f} ms"],
        ["Image artifacts", image_artifacts],
    ]


def _build_execution_rows(report: CaseReport):
    rows = []
    for result in report.module_results:
        rows.append(
            [
                _module_title(result.module_name),
                _status_label(result.status),
                _timing_text(result.timing_ms),
                _headline_for_result(result),
            ]
        )
    return rows


def _build_overall_assessment(report: CaseReport) -> str:
    success = sum(1 for item in report.module_results if item.status == "success")
    skipped = sum(1 for item in report.module_results if item.status == "skipped")
    failed = sum(1 for item in report.module_results if item.status == "failed")
    highlights = []
    for result in report.module_results:
        if result.status == "success":
            highlights.append(f"{_module_title(result.module_name)}: {_ascii_text(result.summary)}")
    summary = (
        f"This run executed {len(report.module_results)} modules with "
        f"{success} successful, {skipped} skipped, and {failed} failed results. "
    )
    if highlights:
        summary += "Key successful outputs include " + "; ".join(highlights[:3]) + ". "
    if failed:
        failed_names = ", ".join(_module_title(item.module_name) for item in report.module_results if item.status == "failed")
        summary += f"Failed modules requiring follow-up: {failed_names}. "
    if skipped:
        skipped_names = ", ".join(_module_title(item.module_name) for item in report.module_results if item.status == "skipped")
        summary += f"Skipped modules: {skipped_names}. "
    return summary.strip()


def _build_executive_summary(report: CaseReport):
    bullets = [
        _build_overall_assessment(report),
        f"Case identifier: {_cell_text(report.case_info.get('case_id'))}. Profile: {_cell_text(report.case_info.get('profile'))}.",
    ]
    for result in report.module_results:
        bullets.append(f"{_module_title(result.module_name)}: {_headline_for_result(result)}")
    return bullets


def _build_integrated_analysis(report: CaseReport):
    bullets = []
    success_modules = [item for item in report.module_results if item.status == "success"]
    if success_modules:
        bullets.append(
            f"The report combines {len(success_modules)} successful model outputs to provide a cross-check between classification-style and segmentation-style models."
        )
    if any(item.module_name == "deepsee" and item.status == "success" for item in report.module_results):
        bullets.append(
            "DeepSee uses both eyes together, so its output should be interpreted separately from single-eye models that default to the left image when both are present."
        )
    if any(item.module_name in {"lwnet_vessel", "lwnet_av", "vessel"} and item.status == "success" for item in report.module_results):
        bullets.append(
            "Segmentation-derived ratios depend on thresholding, resizing, and mask handling. They are useful for engineering comparison, not direct clinical grading."
        )
    if any(item.status == "failed" for item in report.module_results):
        bullets.append("At least one module failed. Review run.log and the module-level error text before using the report for downstream comparison.")
    if not bullets:
        bullets.append("No additional integrated analysis was generated.")
    return bullets


def _build_recommendations(report: CaseReport):
    bullets = [
        "Review the original fundus images together with generated segmentation artifacts before drawing conclusions from ratios or class labels.",
        "Use repeated runs on known sample cases to verify runtime stability and artifact consistency after model or preprocessing changes.",
        "When adding a new model, expose concise metrics and image artifacts so the report can compare it consistently with existing modules.",
    ]
    failed = [item for item in report.module_results if item.status == "failed"]
    if failed:
        bullets.insert(
            0,
            "Resolve failed modules first. A complete report is only as reliable as the modules that finished successfully.",
        )
    skipped = [item for item in report.module_results if item.status == "skipped"]
    if skipped:
        bullets.append("If a module was skipped due to missing inputs, update the case manifest so required left/right images or masks are present.")
    return bullets


def _build_disclaimer(report: CaseReport) -> str:
    return (
        "This PDF is a structured engineering report generated from automated model outputs. "
        "It summarizes execution status, key metrics, and saved artifacts for validation and integration work. "
        "It is not a standalone medical diagnosis and should be reviewed together with source images, configuration, and runtime logs."
    )


def _build_module_section(result: ModuleResult, index, styles, Spacer, Paragraph, Table, TableStyle, Image, colors, embed_images, cm):
    flowables = [
        Paragraph(f"{index}. {_paragraph_text(_module_title(result.module_name))}", styles["ModuleTitle"]),
        Paragraph(
            _paragraph_text(
                f"Status: {_status_label(result.status)} | Runtime: {_timing_text(result.timing_ms)} | Module ID: {result.module_name}"
            ),
            styles["Small"],
        ),
        Spacer(1, 0.05 * cm),
        Paragraph(f"<b>Purpose:</b> {_paragraph_text(_module_role(result.module_name))}", styles["Body"]),
        Paragraph(f"<b>Summary:</b> {_paragraph_text(_ascii_text(result.summary))}", styles["Body"]),
        Spacer(1, 0.08 * cm),
    ]

    findings = _module_findings(result)
    if findings:
        flowables.append(Paragraph("Key Findings", styles["Body"]))
        flowables.extend(_build_bullets(findings, styles, Spacer, Paragraph, cm))

    metric_rows = _metric_rows(result)
    if metric_rows:
        flowables.append(Paragraph("Metrics", styles["Body"]))
        flowables.append(
                _build_table(
                    metric_rows,
                    ["Metric", "Value", "Interpretation"],
                    styles,
                    Paragraph,
                    Table,
                    TableStyle,
                    colors,
                    col_widths=[4.1 * cm, 3.8 * cm, 8.3 * cm],
                )
        )
        flowables.append(Spacer(1, 0.08 * cm))

    artifact_rows = _artifact_rows(result.artifacts)
    if artifact_rows:
        flowables.append(Paragraph("Artifacts", styles["Body"]))
        flowables.append(
                _build_table(
                    artifact_rows,
                    ["Artifact", "Type", "File"],
                    styles,
                    Paragraph,
                    Table,
                    TableStyle,
                    colors,
                    col_widths=[5.1 * cm, 2.2 * cm, 8.9 * cm],
                )
        )
        flowables.append(Spacer(1, 0.08 * cm))

    if embed_images:
        flowables.extend(_build_image_blocks(result.artifacts, styles, Spacer, Paragraph, Image, cm))

    cautions = _module_cautions(result)
    if cautions:
        flowables.append(Paragraph("Notes and Cautions", styles["Body"]))
        flowables.extend(_build_bullets(cautions, styles, Spacer, Paragraph, cm))

    flowables.append(Spacer(1, 0.2 * cm))
    return flowables


def _build_image_blocks(artifacts: Iterable[ArtifactRef], styles, Spacer, Paragraph, Image, cm):
    flowables = []
    for artifact in artifacts:
        if artifact.kind != "image" or not artifact.path or not os.path.exists(artifact.path):
            continue
        caption = _artifact_caption(artifact)
        flowables.append(Paragraph(f"<b>Image:</b> {_paragraph_text(caption)}", styles["Body"]))
        try:
            image = Image(artifact.path)
            image._restrictSize(11.8 * cm, 8.4 * cm)
            image.hAlign = "CENTER"
            flowables.append(Spacer(1, 0.05 * cm))
            flowables.append(image)
            flowables.append(Spacer(1, 0.05 * cm))
            flowables.append(Paragraph(_paragraph_text(caption), styles["Caption"]))
        except Exception:
            LOGGER.warning("Failed to embed image artifact %s into PDF", artifact.path, exc_info=True)
            flowables.append(Paragraph("Image preview could not be embedded; check the saved file directly.", styles["Small"]))
        flowables.append(Spacer(1, 0.08 * cm))
    return flowables


def _cell_text(value: Any) -> str:
    return _paragraph_text(_ascii_text(value))


def _paragraph_text(value: Any) -> str:
    return escape(str(value)).replace("\n", "<br/>")


def _ascii_text(value: Any) -> str:
    if value is None:
        return "-"
    text = str(value).replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        return "-"
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    ascii_text = "\n".join(line.strip() for line in ascii_text.splitlines() if line.strip())
    return ascii_text or "[text omitted]"


def _module_title(module_name: str) -> str:
    return MODULE_TITLES.get(module_name, module_name.replace("_", " ").title())


def _module_role(module_name: str) -> str:
    return MODULE_ROLES.get(module_name, "Provides module-specific inference output for engineering review.")


def _status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status.title())


def _timing_text(timing_ms: float) -> str:
    return f"{float(timing_ms or 0.0):.1f} ms"


def _headline_for_result(result: ModuleResult) -> str:
    if result.status == "failed":
        return _ascii_text(result.error or result.summary or "Module execution failed.")
    if result.status == "skipped":
        return _ascii_text(result.summary or "Module execution was skipped.")
    return _ascii_text(result.summary or "Module execution completed.")


def _input_label(path: Any) -> str:
    if not path:
        return "Missing"
    return f"Present: {_path_label(path)}"


def _path_label(path: Any) -> str:
    if not path:
        return "-"
    name = Path(str(path)).name
    text = _ascii_text(name)
    return text if text != "[text omitted]" else "non-ascii filename"


def _module_findings(result: ModuleResult) -> List[str]:
    findings = []
    metrics = result.metrics or {}
    if result.status == "failed":
        findings.append(f"Execution failed with error: {_ascii_text(result.error or 'unspecified error')}.")
        return findings
    if result.status == "skipped":
        findings.append(_ascii_text(result.summary or "Module skipped because required inputs were not available."))
        return findings

    if result.module_name == "deepsee":
        score = metrics.get("simplified_score")
        if score is not None:
            findings.append(f"Simplified AMD score: {score}.")
        details = metrics.get("details") or {}
        for factor in ("drusen", "pigment", "advanced_amd"):
            factor_detail = details.get(factor) or {}
            left = ((factor_detail.get("left") or {}).get("label")) or "unknown"
            right = ((factor_detail.get("right") or {}).get("label")) or "unknown"
            findings.append(f"{factor.replace('_', ' ').title()}: left={_ascii_text(left)}, right={_ascii_text(right)}.")
    elif result.module_name == "flair":
        best_label = metrics.get("best_label")
        best_probability = metrics.get("best_probability")
        if best_label is not None and best_probability is not None:
            findings.append(f"Top prediction: {_ascii_text(best_label)} with probability {float(best_probability):.4f}.")
        top_k = metrics.get("top_k") or []
        for item in top_k[:3]:
            findings.append(
                f"Candidate class {_ascii_text(item.get('label'))} with probability {float(item.get('probability', 0.0)):.4f}."
            )
    elif result.module_name == "gardnet":
        label = metrics.get("label")
        confidence = metrics.get("confidence")
        if label is not None and confidence is not None:
            findings.append(f"Predicted label: {_ascii_text(label)} with confidence {float(confidence):.4f}.")
        timings = metrics.get("per_model_time_ms") or []
        if timings:
            findings.append("Per-model runtime: " + ", ".join(f"{float(item):.1f} ms" for item in timings) + ".")
    elif result.module_name == "lwnet_vessel":
        ratio = metrics.get("vessel_ratio_percent")
        thresh = metrics.get("bin_thresh")
        if ratio is not None:
            findings.append(f"Estimated vessel area ratio: {float(ratio):.2f}%.")
        if thresh is not None:
            findings.append(f"Binary threshold used for mask extraction: {float(thresh):.4f}.")
    elif result.module_name == "lwnet_av":
        artery = metrics.get("artery_ratio_percent")
        vein = metrics.get("vein_ratio_percent")
        if artery is not None or vein is not None:
            findings.append(
                f"Artery ratio: {float(artery or 0.0):.2f}%; vein ratio: {float(vein or 0.0):.2f}%."
            )
    elif result.module_name == "vessel":
        ratio = metrics.get("vessel_ratio_percent")
        thresh = metrics.get("threshold")
        if ratio is not None:
            findings.append(f"Estimated vessel area ratio: {float(ratio):.2f}%.")
        if thresh is not None:
            findings.append(f"Segmentation threshold: {float(thresh):.4f}.")

    if not findings:
        findings.append(_ascii_text(result.summary or "No additional findings were extracted."))
    return findings


def _metric_rows(result: ModuleResult):
    metrics = result.metrics or {}
    rows = []
    if result.status != "success":
        if result.error:
            rows.append(["error", _ascii_text(result.error), "Captured module error text"])
        return rows

    if result.module_name == "deepsee":
        score = metrics.get("simplified_score")
        if score is not None:
            rows.append(["simplified_score", score, "Higher values indicate more AMD-related findings in the model rules"])
        details = metrics.get("details") or {}
        for factor in ("drusen", "pigment", "advanced_amd"):
            factor_detail = details.get(factor) or {}
            left = ((factor_detail.get("left") or {}).get("label")) or "unknown"
            right = ((factor_detail.get("right") or {}).get("label")) or "unknown"
            rows.append(
                [factor, f"L={_ascii_text(left)} / R={_ascii_text(right)}", "Per-eye categorical output used by the simplified score"]
            )
        return rows

    if result.module_name == "flair":
        if "best_label" in metrics:
            rows.append(["best_label", _ascii_text(metrics.get("best_label")), "Highest scoring class"])
        if "best_probability" in metrics:
            rows.append(
                ["best_probability", f"{float(metrics.get('best_probability', 0.0)):.4f}", "Confidence of the highest scoring class"]
            )
        top_k = metrics.get("top_k") or []
        for index, item in enumerate(top_k[:3], start=1):
            rows.append(
                [f"top_{index}", f"{_ascii_text(item.get('label'))} ({float(item.get('probability', 0.0)):.4f})", "Top ranked class candidate"]
            )
        return rows

    if result.module_name == "gardnet":
        if "label" in metrics:
            rows.append(["label", _ascii_text(metrics.get("label")), "Ensemble prediction"])
        if "confidence" in metrics:
            rows.append(["confidence", f"{float(metrics.get('confidence', 0.0)):.4f}", "Confidence assigned to the predicted label"])
        timings = metrics.get("per_model_time_ms") or []
        if timings:
            rows.append(["per_model_time_ms", ", ".join(f"{float(item):.1f}" for item in timings), "Runtime for each ensemble branch"])
        return rows

    for key, value in metrics.items():
        if isinstance(value, (str, int, float, bool)):
            rows.append([key, _ascii_text(value), "Direct module metric"])
        elif isinstance(value, list) and value and all(isinstance(item, (str, int, float, bool)) for item in value[:5]):
            preview = ", ".join(_ascii_text(item) for item in value[:5])
            suffix = " ..." if len(value) > 5 else ""
            rows.append([key, preview + suffix, "List metric preview"])
    return rows


def _artifact_rows(artifacts: Iterable[ArtifactRef]):
    rows = []
    for artifact in artifacts:
        rows.append(
            [
                _ascii_text(artifact.name or "artifact"),
                _ascii_text(artifact.kind or "file"),
                _path_label(artifact.path),
            ]
        )
    return rows


def _artifact_caption(artifact: ArtifactRef) -> str:
    description = _ascii_text(artifact.description or artifact.name or "artifact")
    return f"{description}. Saved as {_path_label(artifact.path)}."


def _module_cautions(result: ModuleResult) -> List[str]:
    cautions = []
    if result.status == "failed":
        cautions.append("Do not treat this module as part of the final comparison until the runtime error is resolved.")
    elif result.status == "skipped":
        cautions.append("Skipped output usually means the required manifest inputs were missing or disabled by configuration.")
    elif result.module_name in {"flair", "gardnet"}:
        cautions.append("Classification labels are model-specific and should be checked against image quality and dataset scope.")
    elif result.module_name in {"lwnet_vessel", "lwnet_av", "vessel"}:
        cautions.append("Pixel ratios can change with thresholds, field-of-view masks, and resize policy.")
    elif result.module_name == "deepsee":
        cautions.append("The simplified score is a rules-based summary of categorical predictions, not a direct clinical diagnosis.")
    if result.error and result.status != "failed":
        cautions.append(f"Module also reported: {_ascii_text(result.error)}.")
    return cautions


def _make_page_decorator(page_size):
    def _decorate(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawString(doc.leftMargin, page_size[1] - 18, "retina_suite inference report")
        canvas.drawRightString(page_size[0] - doc.rightMargin, 18, f"Page {canvas.getPageNumber()}")
        canvas.restoreState()

    return _decorate


def _write_fallback_pdf(report: CaseReport, output_path: str) -> str:
    LOGGER.info("Writing fallback PDF for case %s -> %s", report.case_info.get("case_id"), output_path)
    lines = [
        "Retina Suite Inference Report",
        "Structured engineering summary",
        f"Case: {_ascii_text(report.case_info.get('case_id'))}",
        f"Patient: {_ascii_text(report.case_info.get('patient_id'))}",
        f"Profile: {_ascii_text(report.case_info.get('profile'))}",
        f"Generated at: {_ascii_text(report.generated_at or 'Not available')}",
        "",
        "Executive Summary:",
        *[f"- {_ascii_text(item)}" for item in _build_executive_summary(report)],
        "",
        "Integrated Analysis:",
        *[f"- {_ascii_text(item)}" for item in _build_integrated_analysis(report)],
        "",
        "Recommendations:",
        *[f"- {_ascii_text(item)}" for item in _build_recommendations(report)],
        "",
        "Limitations:",
        _build_disclaimer(report),
    ]
    page_lines = 50
    pages = [lines[index:index + page_lines] for index in range(0, len(lines), page_lines)] or [[]]
    objects = []
    page_object_ids = []
    font_object_id = 3 + len(pages) * 2

    for index, page_lines_chunk in enumerate(pages):
        page_id = 3 + index * 2
        content_id = page_id + 1
        page_object_ids.append(page_id)
        stream_parts = []
        y = 800
        for line in page_lines_chunk:
            safe = _ascii_text(line).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream_parts.append(f"BT /F1 10 Tf 50 {y} Td ({safe}) Tj ET")
            y -= 14
        stream = "\n".join(stream_parts).encode("latin-1", errors="replace")
        objects.append(
            f"{page_id} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents {content_id} 0 R /Resources << /Font << /F1 {font_object_id} 0 R >> >> >> endobj\n".encode(
                "ascii"
            )
        )
        objects.append(
            f"{content_id} 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"\nendstream endobj\n"
        )

    kids = " ".join(f"{page_id} 0 R" for page_id in page_object_ids)
    pdf_objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        f"2 0 obj << /Type /Pages /Kids [{kids}] /Count {len(page_object_ids)} >> endobj\n".encode("ascii"),
        *objects,
        f"{font_object_id} 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n".encode("ascii"),
    ]
    pdf = b"%PDF-1.4\n"
    offsets = [0]
    for obj in pdf_objects:
        offsets.append(len(pdf))
        pdf += obj
    xref_offset = len(pdf)
    pdf += f"xref\n0 {len(pdf_objects) + 1}\n".encode("ascii")
    pdf += b"0000000000 65535 f \n"
    for offset in offsets[1:]:
        pdf += f"{offset:010d} 00000 n \n".encode("ascii")
    pdf += f"trailer << /Size {len(pdf_objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    Path(output_path).write_bytes(pdf)
    LOGGER.info("Fallback PDF write succeeded for case %s -> %s", report.case_info.get("case_id"), output_path)
    return output_path
