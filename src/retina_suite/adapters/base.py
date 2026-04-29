from __future__ import annotations

import os
from abc import ABC, abstractmethod
from typing import Callable, Dict, Optional, Type, TypeVar, Union

from retina_suite.core.manifest import CaseManifest
from retina_suite.core.models import ModuleResult

AdapterClass = TypeVar("AdapterClass", bound="BaseAdapter")
AdapterFactory = Callable[[], "BaseAdapter"]
_ADAPTER_REGISTRY: Dict[str, AdapterFactory] = {}


class BaseAdapter(ABC):
    module_name: str

    @abstractmethod
    def run(self, manifest: CaseManifest, module_config: Dict[str, object], artifact_dir: str) -> ModuleResult:
        raise NotImplementedError

    def skipped(self, summary: str) -> ModuleResult:
        return ModuleResult(module_name=self.module_name, status="skipped", summary=summary)

    def failed(self, summary: str, error: Union[Exception, str]) -> ModuleResult:
        return ModuleResult(
            module_name=self.module_name,
            status="failed",
            summary=summary,
            error=str(error),
        )

    @staticmethod
    def ensure_file(path: Optional[str], label: str) -> None:
        if not path:
            raise FileNotFoundError(f"{label} path is empty")
        if not os.path.exists(path):
            raise FileNotFoundError(f"{label} not found: {path}")


def register_adapter(*module_names: str) -> Callable[[Type[AdapterClass]], Type[AdapterClass]]:
    def decorator(cls: Type[AdapterClass]) -> Type[AdapterClass]:
        for module_name in module_names:
            _ADAPTER_REGISTRY[module_name] = cls
        return cls

    return decorator


def build_adapter_registry() -> Dict[str, BaseAdapter]:
    return {module_name: factory() for module_name, factory in _ADAPTER_REGISTRY.items()}
