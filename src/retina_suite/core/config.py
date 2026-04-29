from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


@dataclass
class AppConfig:
    runtime: Dict[str, Any]
    paths: Dict[str, Any]
    profiles: Dict[str, Any]
    modules: Dict[str, Any]
    reports: Dict[str, Any]
    logging: Dict[str, Any]
    config_path: str

    @property
    def base_dir(self) -> Path:
        return Path(self.config_path).resolve().parent

    def resolve_path(self, value: Optional[str]) -> Optional[str]:
        if not value:
            return value
        path = Path(value)
        if path.is_absolute():
            return str(path)
        return str((self.base_dir / path).resolve())

    def module_config(self, module_name: str) -> Dict[str, Any]:
        if module_name not in self.modules:
            raise KeyError(f"未找到模块配置: {module_name}")
        resolved = dict(self.modules[module_name])
        for key in ("model", "model_dir", "text_embeddings", "config", "model_original", "model_polar", "model_cropped"):
            if key in resolved:
                resolved[key] = self.resolve_path(resolved.get(key))
        return resolved

    def report_path(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return self.resolve_path(self.reports.get(key, default))

    def profile_path(self, profile_name: str) -> str:
        available = self.profiles.get("available") or {}
        if profile_name not in available:
            raise KeyError(f"未知 profile: {profile_name}")
        return self.resolve_path(available[profile_name])  # type: ignore[arg-type]


def load_app_config(config_path: str) -> AppConfig:
    path = Path(config_path).resolve()
    with path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}
    for key in ("runtime", "paths", "profiles", "modules", "reports", "logging"):
        if key not in raw:
            raise ValueError(f"配置缺少字段: {key}")
    return AppConfig(
        runtime=raw["runtime"],
        paths=raw["paths"],
        profiles=raw["profiles"],
        modules=raw["modules"],
        reports=raw["reports"],
        logging=raw["logging"],
        config_path=str(path),
    )


def load_profile(config: AppConfig, profile_name: str) -> Dict[str, Any]:
    path = Path(config.profile_path(profile_name))
    with path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}
    if "modules" not in raw:
        raise ValueError(f"profile 缺少 modules: {profile_name}")
    return raw
