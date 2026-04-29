from __future__ import annotations

import os
import time
from typing import Dict, List, Optional, Tuple

import numpy as np
try:
    import cv2
except ImportError:  # pragma: no cover - handled at runtime
    cv2 = None

from retina_suite.adapters.base import BaseAdapter, register_adapter
from retina_suite.core.manifest import CaseManifest
from retina_suite.core.models import ArtifactRef, ModuleResult


def lwnet_softmax(x: np.ndarray, axis: int = 0) -> np.ndarray:
    exp_x = np.exp(x - np.max(x, axis=axis, keepdims=True))
    return exp_x / exp_x.sum(axis=axis, keepdims=True)


def lwnet_sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


def crop_to_fov(img: np.ndarray, mask: np.ndarray) -> Tuple[np.ndarray, List[int]]:
    coords = np.where(mask > 0)
    if len(coords[0]) == 0:
        return img, [0, 0, img.shape[0], img.shape[1]]
    minr, maxr = int(coords[0].min()), int(coords[0].max()) + 1
    minc, maxc = int(coords[1].min()), int(coords[1].max()) + 1
    return img[minr:maxr, minc:maxc], [minr, minc, maxr, maxc]


@register_adapter("lwnet_vessel", "lwnet_av")
class LWNetAdapter(BaseAdapter):
    module_name = "lwnet"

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
        task = str(module_config.get("task", "vessel"))
        self.module_name = "lwnet_vessel" if task == "vessel" else "lwnet_av"
        image_path = manifest.eyes.left.fundus or manifest.eyes.right.fundus
        if not image_path:
            return self.skipped(f"{self.module_name} requires at least one fundus image.")
        try:
            self.ensure_file(str(module_config["model"]), f"{self.module_name} model")
            self.ensure_file(image_path, "fundus")
            return self._infer(
                model_path=str(module_config["model"]),
                image_path=image_path,
                mask_path=manifest.eyes.left.fov_mask or manifest.eyes.right.fov_mask,
                task=task,
                im_size=str(module_config.get("im_size", "512")),
                bin_thresh=float(module_config.get("bin_thresh", 0.4196)),
                core=int(module_config.get("core", -1)),
                artifact_dir=artifact_dir,
            )
        except Exception as exc:
            return self.failed(f"{self.module_name} inference failed.", exc)

    def _infer(
        self,
        model_path: str,
        image_path: str,
        mask_path: Optional[str],
        task: str,
        im_size: str,
        bin_thresh: float,
        core: int,
        artifact_dir: str,
    ) -> ModuleResult:
        if cv2 is None:
            raise ImportError("opencv-python is required for LWNetAdapter")
        rknn = self._load_model(model_path, core)
        try:
            im_size_tuple = tuple(int(item) for item in im_size.split(","))
            tg_size = (im_size_tuple[0], im_size_tuple[0]) if len(im_size_tuple) == 1 else (im_size_tuple[0], im_size_tuple[1])
            img = cv2.imread(image_path)
            if img is None:
                raise FileNotFoundError(f"unable to read image: {image_path}")
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            original_shape = img.shape[:2]
            coords_crop = None
            mask = None
            if mask_path and os.path.exists(mask_path):
                mask = cv2.imread(mask_path, cv2.IMREAD_GRAYSCALE)
                mask = (mask > 0).astype(np.uint8)
                img, coords_crop = crop_to_fov(img, mask)
            cropped_shape = img.shape[:2]
            img_resized = cv2.resize(img, (tg_size[1], tg_size[0]))
            img_input = np.expand_dims(img_resized, axis=0)
            start = time.perf_counter()
            outputs = rknn.inference(inputs=[img_input])
            infer_time_ms = (time.perf_counter() - start) * 1000.0
            output = outputs[0][0]
            if task == "vessel":
                return self._handle_vessel_output(
                    output=output,
                    original_shape=original_shape,
                    cropped_shape=cropped_shape,
                    mask=mask,
                    coords_crop=coords_crop,
                    bin_thresh=bin_thresh,
                    artifact_dir=artifact_dir,
                    timing_ms=infer_time_ms,
                )
            return self._handle_av_output(
                output=output,
                original_shape=original_shape,
                cropped_shape=cropped_shape,
                mask=mask,
                coords_crop=coords_crop,
                tg_size=tg_size,
                artifact_dir=artifact_dir,
                timing_ms=infer_time_ms,
            )
        finally:
            rknn.release()

    def _handle_vessel_output(
        self,
        output: np.ndarray,
        original_shape: Tuple[int, int],
        cropped_shape: Tuple[int, int],
        mask: Optional[np.ndarray],
        coords_crop: Optional[List[int]],
        bin_thresh: float,
        artifact_dir: str,
        timing_ms: float,
    ) -> ModuleResult:
        pred = output[-1] if output.ndim == 3 else output
        pred = lwnet_sigmoid(pred)
        pred = cv2.resize(pred.astype(np.float32), (cropped_shape[1], cropped_shape[0]), interpolation=cv2.INTER_CUBIC)
        if mask is not None and coords_crop is not None:
            full_pred = np.zeros(original_shape, dtype=np.float32)
            full_pred[coords_crop[0]:coords_crop[2], coords_crop[1]:coords_crop[3]] = pred
            full_pred[mask == 0] = 0
        else:
            full_pred = pred
        full_pred_bin = (full_pred > bin_thresh).astype(np.uint8) * 255
        prob_path = os.path.join(artifact_dir, "lwnet_vessel_prob.png")
        bin_path = os.path.join(artifact_dir, "lwnet_vessel_bin.png")
        cv2.imwrite(prob_path, (np.clip(full_pred, 0, 1) * 255).astype(np.uint8))
        cv2.imwrite(bin_path, full_pred_bin)
        vessel_ratio = float(np.sum(full_pred_bin > 0) / full_pred_bin.size * 100.0)
        return ModuleResult(
            module_name=self.module_name,
            status="success",
            summary=f"Vessel map generated, vessel ratio {vessel_ratio:.2f}%.",
            metrics={"vessel_ratio_percent": vessel_ratio, "bin_thresh": bin_thresh},
            artifacts=[
                ArtifactRef(name="probability_map", path=prob_path, kind="image", description="LWNet vessel probability"),
                ArtifactRef(name="binary_map", path=bin_path, kind="image", description="LWNet vessel binary"),
            ],
            timing_ms=timing_ms,
        )

    def _handle_av_output(
        self,
        output: np.ndarray,
        original_shape: Tuple[int, int],
        cropped_shape: Tuple[int, int],
        mask: Optional[np.ndarray],
        coords_crop: Optional[List[int]],
        tg_size: Tuple[int, int],
        artifact_dir: str,
        timing_ms: float,
    ) -> ModuleResult:
        if output.ndim == 3 and output.shape[0] == 4:
            prob = lwnet_softmax(output, axis=0)
        else:
            prob = lwnet_softmax(output.reshape(4, tg_size[0], tg_size[1]), axis=0)
        prob_resized = np.zeros((4, cropped_shape[0], cropped_shape[1]), dtype=np.float32)
        for idx in range(4):
            prob_resized[idx] = cv2.resize(prob[idx], (cropped_shape[1], cropped_shape[0]), interpolation=cv2.INTER_CUBIC)
        if mask is not None and coords_crop is not None:
            full_prob = np.zeros((4, original_shape[0], original_shape[1]), dtype=np.float32)
            for idx in range(4):
                full_prob[idx, coords_crop[0]:coords_crop[2], coords_crop[1]:coords_crop[3]] = prob_resized[idx]
                full_prob[idx][mask == 0] = 0
        else:
            full_prob = prob_resized
        full_prob[2] += 0.5 * full_prob[1]
        full_prob[3] += 0.5 * full_prob[1]
        av_prob = np.stack([full_prob[0], full_prob[2], full_prob[3]], axis=2)
        pred = np.argmax(av_prob, axis=2)
        color_map = np.zeros((original_shape[0], original_shape[1], 3), dtype=np.uint8)
        color_map[pred == 1] = [255, 0, 0]
        color_map[pred == 2] = [0, 0, 255]
        prob_path = os.path.join(artifact_dir, "lwnet_av_prob.png")
        color_path = os.path.join(artifact_dir, "lwnet_av_color.png")
        cv2.imwrite(prob_path, (np.clip(av_prob, 0, 1) * 255).astype(np.uint8))
        cv2.imwrite(color_path, cv2.cvtColor(color_map, cv2.COLOR_RGB2BGR))
        artery_ratio = float(np.sum(pred == 1) / pred.size * 100.0)
        vein_ratio = float(np.sum(pred == 2) / pred.size * 100.0)
        return ModuleResult(
            module_name=self.module_name,
            status="success",
            summary=f"AV map generated, artery {artery_ratio:.2f}%, vein {vein_ratio:.2f}%.",
            metrics={"artery_ratio_percent": artery_ratio, "vein_ratio_percent": vein_ratio},
            artifacts=[
                ArtifactRef(name="probability_map", path=prob_path, kind="image", description="LWNet AV probability"),
                ArtifactRef(name="color_map", path=color_path, kind="image", description="LWNet AV color map"),
            ],
            timing_ms=timing_ms,
        )
