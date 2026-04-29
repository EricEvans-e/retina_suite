from __future__ import annotations

from typing import List

from retina_suite.core.models import ModuleResult


def build_overall_conclusion(module_results: List[ModuleResult]) -> str:
    if not module_results:
        return "本次未执行任何推理模块，无法生成综合结论。"

    parts = ["模型结果汇总如下，仅供工程分析和辅助参考，不能替代正式医学诊断。"]
    success_count = sum(1 for result in module_results if result.status == "success")
    skipped_count = sum(1 for result in module_results if result.status == "skipped")
    failed_count = sum(1 for result in module_results if result.status == "failed")
    parts.append(f"共执行 {len(module_results)} 个模块，其中成功 {success_count} 个，跳过 {skipped_count} 个，失败 {failed_count} 个。")

    for result in module_results:
        if result.status == "failed":
            parts.append(f"{result.module_name} 执行失败，错误为：{result.error or result.summary}。")
            continue
        if result.status == "skipped":
            parts.append(f"{result.module_name} 未执行，原因：{result.summary}")
            continue
        if result.module_name == "deepsee":
            score = int(result.metrics.get("simplified_score", 0))
            parts.append(f"DeepSee 的 AMD 简化风险评分为 {score}。")
        elif result.module_name == "flair":
            label = result.metrics.get("best_label", "未知")
            probability = float(result.metrics.get("best_probability", 0.0))
            parts.append(f"FLAIR 首选类别为 {label}，概率 {probability:.4f}。")
        elif result.module_name == "gardnet":
            label = result.metrics.get("label", "未知")
            confidence = float(result.metrics.get("confidence", 0.0))
            parts.append(f"GardNet 输出标签为 {label}，置信度 {confidence:.4f}。")
        elif result.module_name == "lwnet_vessel":
            vessel_ratio = float(result.metrics.get("vessel_ratio_percent", 0.0))
            parts.append(f"LWNet 血管占比为 {vessel_ratio:.2f}%。")
        elif result.module_name == "lwnet_av":
            artery = float(result.metrics.get("artery_ratio_percent", 0.0))
            vein = float(result.metrics.get("vein_ratio_percent", 0.0))
            parts.append(f"LWNet 动静脉占比分别为动脉 {artery:.2f}%、静脉 {vein:.2f}%。")
        elif result.module_name == "vessel":
            vessel_ratio = float(result.metrics.get("vessel_ratio_percent", 0.0))
            parts.append(f"Vessel 分割得到的血管占比为 {vessel_ratio:.2f}%。")
        else:
            parts.append(f"{result.module_name} 的摘要为：{result.summary}")

    return " ".join(parts)
