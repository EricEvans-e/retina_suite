from __future__ import annotations

import os
import time
from typing import Dict

import numpy as np
try:
    import cv2
except ImportError:  # pragma: no cover - handled at runtime
    cv2 = None

from retina_suite.adapters.base import BaseAdapter, register_adapter
from retina_suite.core.manifest import CaseManifest
from retina_suite.core.models import ModuleResult


def preprocess_deepsee_image(image_path: str, target_size=(224, 224)) -> np.ndarray:
    if cv2 is None:
        raise ImportError("opencv-python is required for DeepSeeAdapter")
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"unable to read image: {image_path}")
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w = img.shape[:2]
    short_side = min(h, w)
    x0 = (w - short_side) // 2
    y0 = (h - short_side) // 2
    img = img[y0:y0 + short_side, x0:x0 + short_side]
    img = cv2.resize(img, target_size)
    return np.expand_dims(img, axis=0)


class DeepSeeNetRunner:
    DRUSEN_LABELS = ["small_or_none", "medium", "large"]
    PIGMENT_LABELS = ["absent", "present"]
    AMD_LABELS = ["absent", "present"]

    def __init__(self, model_dir: str, use_multi_core: bool = False) -> None:
        from rknnlite.api import RKNNLite

        self.models = {}
        model_configs = {
            "drusen": {"file": "drusen_model.rknn", "labels": self.DRUSEN_LABELS},
            "pigment": {"file": "pigment_model.rknn", "labels": self.PIGMENT_LABELS},
            "advanced_amd": {"file": "advanced_amd_model.rknn", "labels": self.AMD_LABELS},
        }
        core_masks = {
            "drusen": RKNNLite.NPU_CORE_0,
            "pigment": RKNNLite.NPU_CORE_1,
            "advanced_amd": RKNNLite.NPU_CORE_2,
        }
        for name, info in model_configs.items():
            path = os.path.join(model_dir, str(info["file"]))
            if not os.path.exists(path):
                raise FileNotFoundError(f"DeepSee model missing: {path}")
            rknn = RKNNLite()
            ret = rknn.load_rknn(path)
            if ret != 0:
                raise RuntimeError(f"failed to load rknn: {path} ret={ret}")
            core = core_masks[name] if use_multi_core else RKNNLite.NPU_CORE_AUTO
            ret = rknn.init_runtime(core_mask=core)
            if ret != 0:
                raise RuntimeError(f"failed to init runtime: {path} ret={ret}")
            self.models[name] = {"rknn": rknn, "labels": info["labels"]}

    @staticmethod
    def softmax(x: np.ndarray) -> np.ndarray:
        exp_x = np.exp(x - np.max(x))
        return exp_x / exp_x.sum()

    def predict_single(self, image_path: str, model_name: str) -> Dict[str, object]:
        model_info = self.models[model_name]
        input_data = preprocess_deepsee_image(image_path)
        outputs = model_info["rknn"].inference(inputs=[input_data])
        logits = outputs[0][0]
        probs = self.softmax(logits)
        pred = int(np.argmax(probs))
        labels = model_info["labels"]
        return {
            "prediction": pred,
            "label": list(labels)[pred],
            "probabilities": probs.tolist(),
            "raw_output": logits.tolist(),
        }

    def predict_score(self, left_eye_path: str, right_eye_path: str) -> Dict[str, object]:
        start = time.perf_counter()
        scores = {}
        details = {}
        for model_name in ["drusen", "pigment", "advanced_amd"]:
            left_result = self.predict_single(left_eye_path, model_name)
            right_result = self.predict_single(right_eye_path, model_name)
            scores[model_name] = (left_result["prediction"], right_result["prediction"])
            details[model_name] = {"left": left_result, "right": right_result}
        score = 0
        if scores["advanced_amd"][0] == 1:
            score += 5
        if scores["advanced_amd"][1] == 1:
            score += 5
        if scores["pigment"][0] == 1:
            score += 1
        if scores["pigment"][1] == 1:
            score += 1
        if scores["drusen"][0] == 2:
            score += 1
        if scores["drusen"][1] == 2:
            score += 1
        if scores["drusen"][0] == 1 and scores["drusen"][1] == 1:
            score += 1
        return {
            "simplified_score": 5 if score >= 5 else score,
            "risk_factors": scores,
            "details": details,
            "inference_time_ms": (time.perf_counter() - start) * 1000.0,
        }

    def release(self) -> None:
        for model_info in self.models.values():
            model_info["rknn"].release()


@register_adapter("deepsee")
class DeepSeeAdapter(BaseAdapter):
    module_name = "deepsee"

    def run(self, manifest: CaseManifest, module_config: Dict[str, object], artifact_dir: str) -> ModuleResult:
        left = manifest.eyes.left.fundus
        right = manifest.eyes.right.fundus
        if not left or not right:
            return self.skipped("DeepSee requires both left and right fundus images.")
        try:
            self.ensure_file(left, "left fundus")
            self.ensure_file(right, "right fundus")
            runner = DeepSeeNetRunner(
                model_dir=str(module_config["model_dir"]),
                use_multi_core=bool(module_config.get("multi_core", False)),
            )
            try:
                result = runner.predict_score(left, right)
            finally:
                runner.release()
            score = int(result["simplified_score"])
            return ModuleResult(
                module_name=self.module_name,
                status="success",
                summary=f"AMD simplified score {score}.",
                metrics={
                    "simplified_score": score,
                    "risk_factors": result["risk_factors"],
                    "details": result["details"],
                },
                timing_ms=float(result["inference_time_ms"]),
            )
        except Exception as exc:
            return self.failed("DeepSee inference failed.", exc)
