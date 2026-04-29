from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ArtifactRef:
    name: str
    path: str
    kind: str
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ModuleResult:
    module_name: str
    status: str
    summary: str
    metrics: Dict[str, Any] = field(default_factory=dict)
    artifacts: List[ArtifactRef] = field(default_factory=list)
    timing_ms: float = 0.0
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["artifacts"] = [artifact.to_dict() for artifact in self.artifacts]
        return data


@dataclass
class CaseReport:
    case_info: Dict[str, Any]
    module_results: List[ModuleResult]
    overall_conclusion: str
    generated_at: Optional[str] = None
    generated_files: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "case_info": self.case_info,
            "module_results": [item.to_dict() for item in self.module_results],
            "overall_conclusion": self.overall_conclusion,
            "generated_at": self.generated_at,
            "generated_files": self.generated_files,
        }
