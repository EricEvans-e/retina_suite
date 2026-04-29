from __future__ import annotations

import os
import time
from typing import Dict, List, Optional

import numpy as np
try:
    import cv2
except ImportError:  # pragma: no cover - handled at runtime
    cv2 = None

from retina_suite.adapters.base import BaseAdapter, register_adapter
from retina_suite.core.manifest import CaseManifest
from retina_suite.core.models import ModuleResult


def clahe_preprocess(image_rgb: np.ndarray) -> np.ndarray:
    if cv2 is None:
        raise ImportError("opencv-python is required for GardNetAdapter")
    image_float = image_rgb.astype(np.float64) / 255.0
    result = np.zeros_like(image_float)
    clahe = cv2.createCLAHE(clipLimit=0.01, tileGridSize=(8, 8))
    for idx in range(3):
        channel = (image_float[:, :, idx] * 255).astype(np.uint8)
        result[:, :, idx] = clahe.apply(channel) / 255.0
    return (result * 255).astype(np.uint8)


def polar_transform(image_rgb: np.ndarray) -> np.ndarray:
    if cv2 is None:
        raise ImportError("opencv-python is required for GardNetAdapter")
    h, w = image_rgb.shape[:2]
    radius = max(h, w) // 2
    center = (w // 2, h // 2)
    polar = cv2.linearPolar(image_rgb.astype(np.float32), center, radius, cv2.WARP_FILL_OUTLIERS)
    return polar.astype(np.uint8)


class GardNetRunner:
    LABELS = {0: "NRG", 1: "RG"}

    def __init__(self, model_paths: List[str], weights: List[float], input_size: int, parallel_npu: bool) -> None:
        from rknnlite.api import RKNNLite

        self.weights = weights
        self.input_size = input_size
        self.models = []
        core_masks = [
            RKNNLite.NPU_CORE_0,
            RKNNLite.NPU_CORE_1,
            RKNNLite.NPU_CORE_2,
        ] if parallel_npu else [RKNNLite.NPU_CORE_AUTO] * 3
        for path, core in zip(model_paths, core_masks):
            if not os.path.exists(path):
                raise FileNotFoundError(f"GardNet model missing: {path}")
            rknn = RKNNLite()
            ret = rknn.load_rknn(path)
            if ret != 0:
                raise RuntimeError(f"failed to load rknn: {path} ret={ret}")
            ret = rknn.init_runtime(core_mask=core)
            if ret != 0:
                raise RuntimeError(f"failed to init runtime: {path} ret={ret}")
            self.models.append(rknn)

    @staticmethod
    def softmax(x: np.ndarray) -> np.ndarray:
        exp_x = np.exp(x - np.max(x))
        return exp_x / exp_x.sum()

    def preprocess(self, image_bgr: np.ndarray, view_type: str) -> np.ndarray:
        image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
        image_clahe = clahe_preprocess(image_rgb)
        if view_type == "polar":
            image_clahe = polar_transform(image_clahe)
        image_resized = cv2.resize(image_clahe, (self.input_size, self.input_size), interpolation=cv2.INTER_LINEAR)
        return np.expand_dims(image_resized, axis=0)

    def predict(self, image_path: str, cropped_image_path: Optional[str] = None) -> Dict[str, object]:
        image_bgr = cv2.imread(image_path)
        if image_bgr is None:
            raise FileNotFoundError(f"unable to read image: {image_path}")
        cropped_bgr = image_bgr
        if cropped_image_path and os.path.exists(cropped_image_path):
            maybe = cv2.imread(cropped_image_path)
            if maybe is not None:
                cropped_bgr = maybe
        inputs = [
            self.preprocess(image_bgr, "original"),
            self.preprocess(image_bgr, "polar"),
            self.preprocess(cropped_bgr, "original"),
        ]
        probs = []
        timings = []
        for model, item in zip(self.models, inputs):
            start = time.perf_counter()
            output = model.inference(inputs=[item])
            timings.append((time.perf_counter() - start) * 1000.0)
            probs.append(self.softmax(output[0][0]))
        avg_probs = sum(weight * prob for weight, prob in zip(self.weights, probs)) / sum(self.weights)
        prediction = int(np.argmax(avg_probs))
        return {
            "prediction": prediction,
            "label": self.LABELS[prediction],
            "confidence": float(avg_probs[prediction]),
            "probabilities": avg_probs.tolist(),
            "sub_probabilities": [item.tolist() for item in probs],
            "inference_time_ms": sum(timings),
            "per_model_time_ms": timings,
        }

    def release(self) -> None:
        for model in self.models:
            model.release()


@register_adapter("gardnet")
class GardNetAdapter(BaseAdapter):
    module_name = "gardnet"

    def run(self, manifest: CaseManifest, module_config: Dict[str, object], artifact_dir: str) -> ModuleResult:
        image_path = manifest.eyes.left.fundus or manifest.eyes.right.fundus
        if not image_path:
            return self.skipped("GardNet requires at least one fundus image.")
        try:
            self.ensure_file(image_path, "fundus")
            model_paths = [
                str(module_config["model_original"]),
                str(module_config["model_polar"]),
                str(module_config["model_cropped"]),
            ]
            for idx, model_path in enumerate(model_paths, start=1):
                self.ensure_file(model_path, f"gardnet model {idx}")
            runner = GardNetRunner(
                model_paths=model_paths,
                weights=[float(item) for item in module_config.get("weights", [2.0, 0.5, 0.5])],
                input_size=int(module_config.get("input_size", 256)),
                parallel_npu=not bool(module_config.get("single_npu", False)),
            )
            try:
                result = runner.predict(image_path, manifest.eyes.left.cropped or manifest.eyes.right.cropped)
            finally:
                runner.release()
            return ModuleResult(
                module_name=self.module_name,
                status="success",
                summary=f"GardNet predicts {result['label']} ({result['confidence']:.4f}).",
                metrics=result,
                timing_ms=float(result["inference_time_ms"]),
            )
        except Exception as exc:
            return self.failed("GardNet inference failed.", exc)
