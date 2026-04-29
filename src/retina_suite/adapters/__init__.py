"""Model adapters for the integrated suite."""

from retina_suite.adapters.deepsee import DeepSeeAdapter
from retina_suite.adapters.flair import FlairAdapter
from retina_suite.adapters.gardnet import GardNetAdapter
from retina_suite.adapters.lwnet import LWNetAdapter
from retina_suite.adapters.base import build_adapter_registry
from retina_suite.adapters.vessel import VesselAdapter

__all__ = [
    "build_adapter_registry",
    "DeepSeeAdapter",
    "FlairAdapter",
    "GardNetAdapter",
    "LWNetAdapter",
    "VesselAdapter",
]
