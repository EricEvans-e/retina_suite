from __future__ import annotations

import json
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


def flair_preprocess_image(image_path: str, image_size: int = 512) -> np.ndarray:
    if cv2 is None:
        raise ImportError("opencv-python is required for FlairAdapter")
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"unable to read image: {image_path}")
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w = img.shape[:2]
    max_size = max(h, w)
    scale = max_size / image_size
    new_h = int(h / scale)
    new_w = int(w / scale)
    img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    canvas = np.zeros((image_size, image_size, 3), dtype=np.uint8)
    canvas[:new_h, :new_w, :] = img
    return np.expand_dims(canvas, axis=0)


def flair_softmax(x: np.ndarray) -> np.ndarray:
    exp_x = np.exp(x - np.max(x, axis=-1, keepdims=True))
    return exp_x / np.sum(exp_x, axis=-1, keepdims=True)


@register_adapter("flair")
class FlairAdapter(BaseAdapter):
    module_name = "flair"

    def _load_model(self, model_path: str, core: str):
        from rknnlite.api import RKNNLite

        rknn = RKNNLite()
        ret = rknn.load_rknn(model_path)
        if ret != 0:
            raise RuntimeError(f"failed to load rknn: {model_path} ret={ret}")
        core_map = {
            "auto": RKNNLite.NPU_CORE_AUTO,
            "0": RKNNLite.NPU_CORE_0,
            "1": RKNNLite.NPU_CORE_1,
            "2": RKNNLite.NPU_CORE_2,
        }
        ret = rknn.init_runtime(core_mask=core_map.get(str(core), RKNNLite.NPU_CORE_AUTO))
        if ret != 0:
            raise RuntimeError(f"failed to init runtime: {model_path} ret={ret}")
        return rknn

    def run(self, manifest: CaseManifest, module_config: Dict[str, object], artifact_dir: str) -> ModuleResult:
        image_path = manifest.eyes.left.fundus or manifest.eyes.right.fundus
        if not image_path:
            return self.skipped("FLAIR requires at least one fundus image.")
        try:
            self.ensure_file(image_path, "fundus")
            self.ensure_file(str(module_config["model"]), "flair model")
            self.ensure_file(str(module_config["text_embeddings"]), "text embeddings")
            self.ensure_file(str(module_config["config"]), "flair config")
            with open(str(module_config["config"]), "r", encoding="utf-8") as handle:
                config = json.load(handle)
            text_embeddings = np.load(str(module_config["text_embeddings"]))
            rknn = self._load_model(str(module_config["model"]), str(module_config.get("core", "auto")))
            try:
                image = flair_preprocess_image(image_path, int(module_config.get("image_size", 512)))
                start = time.perf_counter()
                outputs = rknn.inference(inputs=[image])
                timing_ms = (time.perf_counter() - start) * 1000.0
            finally:
                rknn.release()
            img_embed = outputs[0][0]
            logits = np.dot(text_embeddings, img_embed) * float(config.get("logit_scale", 100.0))
            probs = flair_softmax(logits)
            categories = config["categories"]
            top_k = int(module_config.get("top_k", 3))
            ranking = np.argsort(probs)[::-1]
            top_items = []
            for idx in ranking[:top_k]:
                idx = int(idx)
                top_items.append({"label": categories[idx], "probability": float(probs[idx])})
            best = top_items[0]
            return ModuleResult(
                module_name=self.module_name,
                status="success",
                summary=f"Top class: {best['label']} ({best['probability']:.4f}).",
                metrics={
                    "best_label": best["label"],
                    "best_probability": best["probability"],
                    "top_k": top_items,
                    "categories": categories,
                    "probabilities": [float(item) for item in probs.tolist()],
                },
                timing_ms=timing_ms,
            )
        except Exception as exc:
            return self.failed("FLAIR inference failed.", exc)
