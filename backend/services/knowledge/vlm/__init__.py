from __future__ import annotations

from importlib import import_module


__all__ = [
    "get_vlm_registry_status",
    "grade_homework_image_local",
    "preload_vlm_runtime",
    "router",
    "sidecar_app",
]


def __getattr__(name: str):
    if name == "sidecar_app":
        return import_module("services.knowledge.vlm.sidecar_app")
    if name in {"get_vlm_registry_status", "grade_homework_image_local", "preload_vlm_runtime", "router"}:
        module = import_module("services.knowledge.vlm.main")
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
