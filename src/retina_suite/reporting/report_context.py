from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from retina_suite.core.models import ArtifactRef, CaseReport, ModuleResult


@dataclass
class MetricView:
    label: str
    value: str
    interpretation: str = ""


@dataclass
class ArtifactView:
    name: str
    title: str
    description: str
    path: str
    relative_path: str


@dataclass
class ModuleSection:
    module_name: str
    title: str
    status: str
    status_label: str
    role: str
    headline: str
    summary: str
    timing_text: str
    key_findings: List[str] = field(default_factory=list)
    interpretation: List[str] = field(default_factory=list)
    cautions: List[str] = field(default_factory=list)
    metrics: List[MetricView] = field(default_factory=list)
    artifacts: List[ArtifactView] = field(default_factory=list)


@dataclass
class ReportContext:
    report_title: str
    report_subtitle: str
    generated_at: str
    case_overview_rows: List[Tuple[str, str]]
    input_rows: List[Dict[str, str]]
    execution_rows: List[Dict[str, str]]
    status_rows: List[Tuple[str, str]]
    executive_summary: List[str]
    integrated_analysis: List[str]
    recommendations: List[str]
    module_sections: List[ModuleSection]
    overall_conclusion: str
    disclaimer: str
    total_time_ms: float
    artifact_count: int


ModuleAnalyzer = Callable[[ModuleResult, Path], ModuleSection]
_MODULE_ANALYZERS: Dict[str, ModuleAnalyzer] = {}

STATUS_LABELS = {
    "success": "成功",
    "skipped": "跳过",
    "failed": "失败",
}

MODULE_TITLES = {
    "deepsee": "DeepSee AMD 风险评估",
    "flair": "FLAIR 多疾病分类",
    "gardnet": "GardNet 青光眼参考分析",
    "lwnet_vessel": "LWNet 血管概率分割",
    "lwnet_av": "LWNet 动静脉分离",
    "vessel": "Vessel 血管分割",
}


def register_module_analyzer(*module_names: str) -> Callable[[ModuleAnalyzer], ModuleAnalyzer]:
    def decorator(func: ModuleAnalyzer) -> ModuleAnalyzer:
        for module_name in module_names:
            _MODULE_ANALYZERS[module_name] = func
        return func

    return decorator


def build_report_context(report: CaseReport, output_path: str) -> ReportContext:
    output_dir = Path(output_path).resolve().parent
    sections = [_build_module_section(item, output_dir) for item in report.module_results]
    total_time_ms = sum(item.timing_ms for item in report.module_results)
    success_count = sum(1 for item in report.module_results if item.status == "success")
    skipped_count = sum(1 for item in report.module_results if item.status == "skipped")
    failed_count = sum(1 for item in report.module_results if item.status == "failed")
    artifact_count = sum(len(item.artifacts) for item in report.module_results)
    input_rows = _build_input_rows(report.case_info.get("inputs") or {})
    execution_rows = _build_execution_rows(sections)
    executive_summary = _build_executive_summary(
        report, success_count, skipped_count, failed_count, total_time_ms, artifact_count
    )
    integrated_analysis = _build_integrated_analysis(report)
    recommendations = _build_recommendations(report)
    generated_at = report.generated_at or "未记录"

    case_overview_rows = [
        ("报告标题", "retina_suite 眼底智能分析报告"),
        ("病例编号", str(report.case_info.get("case_id", "-"))),
        ("患者编号", str(report.case_info.get("patient_id", "-"))),
        ("筛查流程", str(report.case_info.get("profile", "-"))),
        ("生成时间", generated_at),
        ("病例清单", str(report.case_info.get("manifest_path", "-"))),
    ]
    status_rows = [
        ("模块总数", str(len(report.module_results))),
        ("成功模块", str(success_count)),
        ("跳过模块", str(skipped_count)),
        ("失败模块", str(failed_count)),
        ("总推理时长", _format_ms(total_time_ms)),
        ("生成工件", f"{artifact_count} 个"),
    ]
    disclaimer = (
        "本报告基于模型推理结果自动生成，用于工程验证、算法对比与辅助分析。"
        "报告中的分类、分割、风险评分与图像可视化均不能替代专业医生判读或正式医学诊断。"
        "若模型之间出现不一致，应优先复核原始眼底图像、输入完整性、模型配置与阈值设定。"
    )

    return ReportContext(
        report_title="retina_suite 眼底智能分析报告",
        report_subtitle="自动生成的结构化多模型分析说明",
        generated_at=generated_at,
        case_overview_rows=case_overview_rows,
        input_rows=input_rows,
        execution_rows=execution_rows,
        status_rows=status_rows,
        executive_summary=executive_summary,
        integrated_analysis=integrated_analysis,
        recommendations=recommendations,
        module_sections=sections,
        overall_conclusion=report.overall_conclusion,
        disclaimer=disclaimer,
        total_time_ms=total_time_ms,
        artifact_count=artifact_count,
    )


def _build_module_section(result: ModuleResult, output_dir: Path) -> ModuleSection:
    analyzer = _MODULE_ANALYZERS.get(result.module_name, _analyze_generic)
    return analyzer(result, output_dir)


def _build_execution_rows(sections: Sequence[ModuleSection]) -> List[Dict[str, str]]:
    return [
        {
            "module_name": section.module_name,
            "title": section.title,
            "status": section.status_label,
            "timing": section.timing_text,
            "headline": section.headline,
        }
        for section in sections
    ]


def _build_input_rows(inputs: Dict[str, Any]) -> List[Dict[str, str]]:
    rows = []
    for eye_name in ("left", "right"):
        eye_info = inputs.get(eye_name) or {}
        rows.append(
            {
                "eye": "左眼" if eye_name == "left" else "右眼",
                "fundus": _presence_text(eye_info.get("fundus")),
                "cropped": _presence_text(eye_info.get("cropped")),
                "fov_mask": _presence_text(eye_info.get("fov_mask")),
            }
        )
    return rows


def _presence_text(path: Optional[str]) -> str:
    if not path:
        return "未提供"
    return f"已提供 ({Path(path).name})"


def _build_executive_summary(
    report: CaseReport,
    success_count: int,
    skipped_count: int,
    failed_count: int,
    total_time_ms: float,
    artifact_count: int,
) -> List[str]:
    summary = [
        f"本次共纳入 {len(report.module_results)} 个推理模块，成功 {success_count} 个，跳过 {skipped_count} 个，失败 {failed_count} 个，总推理时长约 {_format_ms(total_time_ms)}。",
        f"系统共生成 {artifact_count} 个图像工件，并同步输出 JSON、CSV、Markdown 与 PDF 报告，方便复核与归档。",
    ]
    if skipped_count:
        skipped_items = [item.module_name for item in report.module_results if item.status == "skipped"]
        summary.append(f"存在跳过模块：{', '.join(skipped_items)}。这通常与输入资料不完整或模块前置条件不满足有关。")
    if failed_count:
        failed_items = [item.module_name for item in report.module_results if item.status == "failed"]
        summary.append(f"存在失败模块：{', '.join(failed_items)}。在正式部署前应优先排查模型文件、运行时环境与配置路径。")
    return summary


def _build_integrated_analysis(report: CaseReport) -> List[str]:
    results = {item.module_name: item for item in report.module_results}
    lines: List[str] = []

    flair = results.get("flair")
    if flair and flair.status == "success":
        label = flair.metrics.get("best_label", "未知")
        prob = float(flair.metrics.get("best_probability", 0.0))
        lines.append(f"FLAIR 将当前输入的首选类别判为 {label}，概率 {prob:.4f}，属于{_confidence_text(prob)}。")

    deepsee = results.get("deepsee")
    if deepsee and deepsee.status == "success":
        score = int(deepsee.metrics.get("simplified_score", 0))
        if score == 0:
            lines.append("DeepSee 的 AMD 简化风险评分为 0，当前双眼未触发 drusen、色素异常或晚期 AMD 的加分项。")
        else:
            lines.append(f"DeepSee 的 AMD 简化风险评分为 {score}，建议结合双眼原图复核 AMD 相关风险因素。")
    elif deepsee and deepsee.status == "skipped":
        lines.append("DeepSee 未参与本次综合判断，因为它依赖双眼眼底图像作为输入。")

    gardnet = results.get("gardnet")
    if gardnet and gardnet.status == "success":
        label = gardnet.metrics.get("label", "未知")
        confidence = float(gardnet.metrics.get("confidence", 0.0))
        lines.append(
            f"GardNet 输出内部标签 {label}，置信度 {confidence:.4f}。该结果更适合作为青光眼相关的算法参考，而非单独结论。"
        )

    lwnet_vessel = results.get("lwnet_vessel")
    vessel = results.get("vessel")
    if lwnet_vessel and lwnet_vessel.status == "success" and vessel and vessel.status == "success":
        ratio_a = float(lwnet_vessel.metrics.get("vessel_ratio_percent", 0.0))
        ratio_b = float(vessel.metrics.get("vessel_ratio_percent", 0.0))
        delta = abs(ratio_a - ratio_b)
        lines.append(
            f"LWNet 与 Vessel 的血管占比分别为 {ratio_a:.2f}% 和 {ratio_b:.2f}%，差值 {delta:.2f}%。"
            "两者使用不同模型与阈值，出现差异是预期现象，应重点看结构形态是否一致。"
        )

    lwnet_av = results.get("lwnet_av")
    if lwnet_av and lwnet_av.status == "success":
        artery = float(lwnet_av.metrics.get("artery_ratio_percent", 0.0))
        vein = float(lwnet_av.metrics.get("vein_ratio_percent", 0.0))
        lines.append(
            f"LWNet 动静脉分离结果显示动脉占比 {artery:.2f}%、静脉占比 {vein:.2f}%，"
            "可用于检查血管分离质量与后续定量分析是否稳定。"
        )

    if flair and flair.status == "success" and deepsee and deepsee.status == "success":
        lines.append("FLAIR 与 DeepSee 的目标疾病不同：前者是多类别分类，后者聚焦 AMD 风险，因此两者不能直接视为冲突。")

    if not lines:
        lines.append("当前没有足够的成功模块结果可用于综合分析，请优先检查输入与配置。")

    return lines


def _build_recommendations(report: CaseReport) -> List[str]:
    results = {item.module_name: item for item in report.module_results}
    items = [
        "先查看原始眼底图，再对照分割图、概率图和颜色图做人工复核，确认算法输出与病灶区域是否对应。",
        "将本报告作为结构化参考，而不是最终诊断依据；若用于展示，建议同时附上原始输入图和采集条件。",
    ]
    if any(item.status == "failed" for item in report.module_results):
        items.append("存在失败模块时，应优先检查模型文件、板端依赖、NPU 运行时与配置路径，避免部分成功结果造成误判。")
    if any(item.status == "skipped" for item in report.module_results):
        items.append("存在跳过模块时，应优先补齐缺失输入。例如 DeepSee 需要左右眼 fundus 才能输出双眼风险评分。")

    flair = results.get("flair")
    if flair and flair.status == "success":
        label = str(flair.metrics.get("best_label", "未知"))
        prob = float(flair.metrics.get("best_probability", 0.0))
        if label != "normal fundus" and prob >= 0.7:
            items.append(f"FLAIR 对 {label} 的置信度较高，建议将该类别作为优先复核方向，并与其余模块结果交叉验证。")

    deepsee = results.get("deepsee")
    if deepsee and deepsee.status == "success" and int(deepsee.metrics.get("simplified_score", 0)) > 0:
        items.append("DeepSee 给出非零 AMD 风险评分时，建议在报告中单独标记双眼细节并保留对应原图以便人工复核。")

    return items


def build_overall_conclusion_from_report(report: CaseReport) -> str:
    lines = build_report_context(
        report,
        report.generated_files.get("markdown") or report.generated_files.get("json") or ".",
    ).integrated_analysis
    return " ".join(lines)


def _status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def _module_title(module_name: str) -> str:
    return MODULE_TITLES.get(module_name, module_name)


def _base_section(result: ModuleResult, output_dir: Path, role: str, headline: str) -> ModuleSection:
    return ModuleSection(
        module_name=result.module_name,
        title=_module_title(result.module_name),
        status=result.status,
        status_label=_status_label(result.status),
        role=role,
        headline=headline,
        summary=result.summary,
        timing_text=_format_ms(result.timing_ms),
        metrics=_generic_metrics(result.metrics),
        artifacts=_artifact_views(result.artifacts, output_dir),
        cautions=[f"模块错误信息：{result.error}"] if result.error else [],
    )


def _generic_metrics(metrics: Dict[str, Any]) -> List[MetricView]:
    return [MetricView(label=key, value=_format_value(value)) for key, value in metrics.items()]


def _artifact_views(artifacts: Iterable[ArtifactRef], output_dir: Path) -> List[ArtifactView]:
    return [
        ArtifactView(
            name=artifact.name,
            title=_artifact_title(artifact),
            description=artifact.description or artifact.name,
            path=artifact.path,
            relative_path=_relative_path(artifact.path, output_dir),
        )
        for artifact in artifacts
    ]


def _artifact_title(artifact: ArtifactRef) -> str:
    if artifact.description:
        return artifact.description
    return artifact.name.replace("_", " ").title()


def _relative_path(path: str, output_dir: Path) -> str:
    try:
        return os.path.relpath(path, start=str(output_dir))
    except ValueError:
        return path


def _format_ms(value: float) -> str:
    return f"{value:.3f} ms"


def _format_percent(value: Any) -> str:
    return f"{float(value):.2f}%"


def _format_value(value: Any) -> str:
    if isinstance(value, float):
        if math.isfinite(value):
            return f"{value:.6f}".rstrip("0").rstrip(".")
        return str(value)
    if isinstance(value, (list, dict, tuple)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _confidence_text(prob: float) -> str:
    if prob >= 0.85:
        return "较高置信度"
    if prob >= 0.60:
        return "中等置信度"
    return "有限置信度"


def _status_headline(result: ModuleResult, success_text: str) -> str:
    if result.status == "success":
        return success_text
    if result.status == "skipped":
        return f"模块未执行：{result.summary}"
    return f"模块执行失败：{result.error or result.summary}"


def _add_common_narrative(section: ModuleSection, result: ModuleResult) -> ModuleSection:
    if result.status == "skipped":
        section.interpretation.append("该模块未执行，因此不会参与综合判断，但会在执行概览中保留其状态，方便排查输入依赖。")
    elif result.status == "failed":
        section.interpretation.append("该模块执行失败，当前报告中的综合判断不应依赖该模块。")
    return section


@register_module_analyzer("deepsee")
def _analyze_deepsee(result: ModuleResult, output_dir: Path) -> ModuleSection:
    score = int(result.metrics.get("simplified_score", 0)) if result.status == "success" else 0
    headline = _status_headline(result, f"AMD 简化风险评分为 {score}。")
    section = _base_section(
        result,
        output_dir,
        role="基于双眼输入评估 AMD 相关风险因素，覆盖 drusen、色素异常和晚期 AMD 指征。",
        headline=headline,
    )
    if result.status == "success":
        details = result.metrics.get("details", {})
        drusen = details.get("drusen", {})
        pigment = details.get("pigment", {})
        advanced = details.get("advanced_amd", {})
        section.metrics = [
            MetricView("AMD 简化评分", str(score), "分值越高，提示越需要关注 AMD 相关风险。"),
            MetricView("左眼 drusen", _extract_eye_label(drusen, "left")),
            MetricView("右眼 drusen", _extract_eye_label(drusen, "right")),
            MetricView("左眼 pigment", _extract_eye_label(pigment, "left")),
            MetricView("右眼 pigment", _extract_eye_label(pigment, "right")),
            MetricView("左眼 advanced AMD", _extract_eye_label(advanced, "left")),
            MetricView("右眼 advanced AMD", _extract_eye_label(advanced, "right")),
        ]
        section.key_findings.extend(
            [
                f"左眼 drusen 结果：{_extract_eye_label(drusen, 'left')}；右眼 drusen 结果：{_extract_eye_label(drusen, 'right')}。",
                f"左眼 pigment 结果：{_extract_eye_label(pigment, 'left')}；右眼 pigment 结果：{_extract_eye_label(pigment, 'right')}。",
                f"左眼 advanced AMD 结果：{_extract_eye_label(advanced, 'left')}；右眼 advanced AMD 结果：{_extract_eye_label(advanced, 'right')}。",
            ]
        )
        if score == 0:
            section.interpretation.append("当前双眼未触发 DeepSee 的风险加分项，说明模型没有在该示例中检测到明显 AMD 风险模式。")
        else:
            section.interpretation.append("DeepSee 给出非零风险评分，说明至少一个子项出现了阳性提示，应保留双眼原图供人工复核。")
        section.cautions.append("DeepSee 依赖双眼 fundus 输入；若只提供单眼图像，本模块会被跳过。")
    return _add_common_narrative(section, result)


def _extract_eye_label(details: Dict[str, Any], eye: str) -> str:
    eye_result = details.get(eye) or {}
    return str(eye_result.get("label", "-"))


@register_module_analyzer("flair")
def _analyze_flair(result: ModuleResult, output_dir: Path) -> ModuleSection:
    label = str(result.metrics.get("best_label", "-")) if result.status == "success" else "-"
    prob = float(result.metrics.get("best_probability", 0.0)) if result.status == "success" else 0.0
    headline = _status_headline(result, f"首选类别为 {label}，概率 {prob:.4f}。")
    section = _base_section(
        result,
        output_dir,
        role="对眼底图像进行多疾病类别分类，输出首选类别与类别概率分布。",
        headline=headline,
    )
    if result.status == "success":
        top_k = result.metrics.get("top_k", [])
        section.metrics = [
            MetricView("首选类别", label, "这是当前分类头输出的 top-1 类别。"),
            MetricView("首选概率", f"{prob:.4f}", f"属于{_confidence_text(prob)}。"),
            MetricView("Top-3 排名", _format_value(top_k), "用于判断是否存在接近的竞争类别。"),
        ]
        section.key_findings.append(f"Top-1 结果为 {label}，其概率明显高于其它类别时，说明模型区分更稳定。")
        section.key_findings.append(f"Top-3 排名：{_format_value(top_k)}。")
        section.interpretation.append("FLAIR 提供的是多疾病分类参考，适合做病例初筛与排序，不适合单独替代人工诊断。")
        section.cautions.append("当前实现优先使用左眼 fundus；若双眼都存在，右眼不会参与该模块推理。")
    return _add_common_narrative(section, result)


@register_module_analyzer("gardnet")
def _analyze_gardnet(result: ModuleResult, output_dir: Path) -> ModuleSection:
    label = str(result.metrics.get("label", "-")) if result.status == "success" else "-"
    confidence = float(result.metrics.get("confidence", 0.0)) if result.status == "success" else 0.0
    headline = _status_headline(result, f"输出标签为 {label}，置信度 {confidence:.4f}。")
    section = _base_section(
        result,
        output_dir,
        role="输出 GardNet 的青光眼相关内部标签，并汇总三个子模型的概率结果。",
        headline=headline,
    )
    if result.status == "success":
        probs = result.metrics.get("probabilities", [])
        sub_probs = result.metrics.get("sub_probabilities", [])
        section.metrics = [
            MetricView("预测标签", label, "NRG / RG 为模型内部标签，应结合项目说明解释。"),
            MetricView("置信度", f"{confidence:.4f}", f"属于{_confidence_text(confidence)}。"),
            MetricView("融合概率", _format_value(probs)),
            MetricView("子模型概率", _format_value(sub_probs), "可用于检查三个视角是否一致。"),
        ]
        section.key_findings.append(f"融合后输出 {label}，置信度 {confidence:.4f}。")
        section.interpretation.append("GardNet 的输出更适合作为算法参考标签，建议与原图和其它筛查模块联合解读。")
        section.cautions.append("当前代码只暴露 NRG / RG 标签，不包含更细粒度的临床解释映射。")
    return _add_common_narrative(section, result)


@register_module_analyzer("lwnet_vessel")
def _analyze_lwnet_vessel(result: ModuleResult, output_dir: Path) -> ModuleSection:
    ratio = float(result.metrics.get("vessel_ratio_percent", 0.0)) if result.status == "success" else 0.0
    threshold = float(result.metrics.get("bin_thresh", 0.0)) if result.status == "success" else 0.0
    headline = _status_headline(result, f"血管占比为 {ratio:.2f}%，二值化阈值 {threshold:.4f}。")
    section = _base_section(
        result,
        output_dir,
        role="生成血管概率图和二值图，用于观察血管结构覆盖范围与阈值分割效果。",
        headline=headline,
    )
    if result.status == "success":
        section.metrics = [
            MetricView("血管占比", _format_percent(ratio), "表示二值血管像素在整图中的比例。"),
            MetricView("二值阈值", f"{threshold:.4f}", "阈值越低，通常会保留更多细小血管。"),
        ]
        section.key_findings.append(f"LWNet 血管二值图的血管占比为 {ratio:.2f}%。")
        section.interpretation.append("建议同时查看 probability map 与 binary map，判断细小血管、边缘噪声和背景抑制是否合理。")
    return _add_common_narrative(section, result)


@register_module_analyzer("lwnet_av")
def _analyze_lwnet_av(result: ModuleResult, output_dir: Path) -> ModuleSection:
    artery = float(result.metrics.get("artery_ratio_percent", 0.0)) if result.status == "success" else 0.0
    vein = float(result.metrics.get("vein_ratio_percent", 0.0)) if result.status == "success" else 0.0
    headline = _status_headline(result, f"动脉占比 {artery:.2f}%，静脉占比 {vein:.2f}%。")
    section = _base_section(
        result,
        output_dir,
        role="执行动静脉分离，生成概率图和彩色标注图，便于分析血管类别覆盖和分离质量。",
        headline=headline,
    )
    if result.status == "success":
        section.metrics = [
            MetricView("动脉占比", _format_percent(artery)),
            MetricView("静脉占比", _format_percent(vein)),
            MetricView("A/V 合计", _format_percent(artery + vein), "可与总血管占比进行粗略对照。"),
        ]
        section.key_findings.append(f"当前动静脉占比分别为 {artery:.2f}% 和 {vein:.2f}%。")
        section.interpretation.append("彩色图适合检查动脉与静脉是否出现大范围串色、断裂或背景误分。")
    return _add_common_narrative(section, result)


@register_module_analyzer("vessel")
def _analyze_vessel(result: ModuleResult, output_dir: Path) -> ModuleSection:
    ratio = float(result.metrics.get("vessel_ratio_percent", 0.0)) if result.status == "success" else 0.0
    threshold = float(result.metrics.get("threshold", 0.0)) if result.status == "success" else 0.0
    headline = _status_headline(result, f"最终血管分割占比为 {ratio:.2f}%，阈值 {threshold:.2f}。")
    section = _base_section(
        result,
        output_dir,
        role="输出另一套血管分割结果，用于与 LWNet 结果交叉对照，观察阈值更严格时的血管保留情况。",
        headline=headline,
    )
    if result.status == "success":
        section.metrics = [
            MetricView("血管占比", _format_percent(ratio)),
            MetricView("阈值", f"{threshold:.2f}", "当前阈值较高，更偏向保留高置信像素。"),
        ]
        section.key_findings.append(f"Vessel 分割图的血管占比为 {ratio:.2f}%。")
        section.interpretation.append("若该模块结果显著稀疏于 LWNet，通常是阈值更严格所致，不必直接视为异常。")
    return _add_common_narrative(section, result)


def _analyze_generic(result: ModuleResult, output_dir: Path) -> ModuleSection:
    section = _base_section(
        result,
        output_dir,
        role="该模块尚未定义专用说明，将以通用方式展示输出指标与工件。",
        headline=_status_headline(result, result.summary),
    )
    if result.status == "success":
        section.interpretation.append("建议根据该模块的 metrics 和 artifacts 手动补充业务解释。")
    return _add_common_narrative(section, result)
