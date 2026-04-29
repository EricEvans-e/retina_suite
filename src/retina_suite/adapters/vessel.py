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
from retina_suite.core.models import ArtifactRef, ModuleResult


@register_adapter("vessel")
class VesselAdapter(BaseAdapter):
    module_name = "vessel"

    def _load_model(self, model_path: str, core: int):
        from rknnlite.api import RKNNLite

        rknn = RKNNLite()
        ret = rknn.load_rknn(model_path)
        if ret != 0:
            raise RuntimeError(f"failed to load rknn: {model_path} ret={ret}")
        core_map = {
            -1: RKNNLite.NPU_CORE_AUTO,
            0: RKNNLite.NPU_CORE_0,
            1: RKNNLite.NPU_CORE_1,
            2: RKNNLite.NPU_CORE_2,
        }
        ret = rknn.init_runtime(core_mask=core_map.get(core, RKNNLite.NPU_CORE_AUTO))
        if ret != 0:
            raise RuntimeError(f"failed to init runtime: {model_path} ret={ret}")
        return rknn

    def run(self, manifest: CaseManifest, module_config: Dict[str, object], artifact_dir: str) -> ModuleResult:
        image_path = manifest.eyes.left.fundus or manifest.eyes.right.fundus
        if not image_path:
            return self.skipped("Vessel requires at least one fundus image.")
        try:
            self.ensure_file(image_path, "fundus")
            self.ensure_file(str(module_config["model"]), "vessel model")
            if cv2 is None:
                raise ImportError("opencv-python is required for VesselAdapter")
            rknn = self._load_model(str(module_config["model"]), int(module_config.get("core", -1)))
            try:
                img = cv2.imread(image_path)
                if img is None:
                    raise FileNotFoundError(f"unable to read image: {image_path}")
                original_shape = img.shape[:2]
                img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                input_size = int(module_config.get("input_size", 512))
                img_resized = cv2.resize(img_rgb, (input_size, input_size))
                img_input = np.expand_dims(img_resized, axis=0)
                start = time.perf_counter()
                outputs = rknn.inference(inputs=[img_input])
                timing_ms = (time.perf_counter() - start) * 1000.0
            finally:
                rknn.release()
            out = outputs[0].squeeze()
            sigmoid_out = 1.0 / (1.0 + np.exp(-out))
            threshold = float(module_config.get("threshold", 0.99))
            binary_out = (sigmoid_out > threshold).astype(np.uint8)
            result = cv2.resize(binary_out, (original_shape[1], original_shape[0]), interpolation=cv2.INTER_NEAREST)
            result = (result * 255).astype(np.uint8)
            output_path = os.path.join(artifact_dir, "vessel_segmentation.png")
            cv2.imwrite(output_path, result)
            vessel_ratio = float(np.sum(result > 0) / result.size * 100.0)
            return ModuleResult(
                module_name=self.module_name,
                status="success",
                summary=f"Vessel segmentation generated, vessel ratio {vessel_ratio:.2f}%.",
                metrics={"vessel_ratio_percent": vessel_ratio, "threshold": threshold},
                artifacts=[
                    ArtifactRef(name="segmentation", path=output_path, kind="image", description="Vessel segmentation"),
                ],
                timing_ms=timing_ms,
            )
        except Exception as exc:
            return self.failed("Vessel inference failed.", exc)
