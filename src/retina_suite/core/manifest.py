from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


@dataclass
class EyeInput:
    fundus: Optional[str] = None
    cropped: Optional[str] = None
    fov_mask: Optional[str] = None

    def resolve(self, base_dir: Path) -> "EyeInput":
        return EyeInput(
            fundus=_resolve_optional_path(base_dir, self.fundus),
            cropped=_resolve_optional_path(base_dir, self.cropped),
            fov_mask=_resolve_optional_path(base_dir, self.fov_mask),
        )


@dataclass
class EyesInput:
    left: EyeInput = field(default_factory=EyeInput)
    right: EyeInput = field(default_factory=EyeInput)

    def resolve(self, base_dir: Path) -> "EyesInput":
        return EyesInput(
            left=self.left.resolve(base_dir),
            right=self.right.resolve(base_dir),
        )


@dataclass
class CaseManifest:
    case_id: str
    patient_id: str
    eyes: EyesInput = field(default_factory=EyesInput)
    metadata: Dict[str, Any] = field(default_factory=dict)
    manifest_path: Optional[str] = None

    @classmethod
    def load(cls, manifest_path: str) -> "CaseManifest":
        path = Path(manifest_path).resolve()
        with path.open("r", encoding="utf-8") as handle:
            raw = yaml.safe_load(handle) or {}
        if "case_id" not in raw:
            raise ValueError("manifest 缺少 case_id")
        if "patient_id" not in raw:
            raise ValueError("manifest 缺少 patient_id")
        eyes_raw = raw.get("eyes") or {}
        left_raw = eyes_raw.get("left") or {}
        right_raw = eyes_raw.get("right") or {}
        manifest = cls(
            case_id=str(raw["case_id"]),
            patient_id=str(raw["patient_id"]),
            eyes=EyesInput(
                left=EyeInput(**left_raw),
                right=EyeInput(**right_raw),
            ).resolve(path.parent),
            metadata=raw.get("metadata") or {},
            manifest_path=str(path),
        )
        return manifest

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_id": self.case_id,
            "patient_id": self.patient_id,
            "eyes": {
                "left": self.eyes.left.__dict__,
                "right": self.eyes.right.__dict__,
            },
            "metadata": self.metadata,
            "manifest_path": self.manifest_path,
        }


def _resolve_optional_path(base_dir: Path, value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return str((base_dir / value).resolve()) if not Path(value).is_absolute() else value
