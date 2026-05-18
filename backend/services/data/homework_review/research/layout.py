from __future__ import annotations

from typing import Iterable, Tuple


NormalizedBBox = Tuple[float, float, float, float]


def _clamp(value: float, low: float = 0.02, high: float = 0.98) -> float:
    return max(low, min(high, float(value)))


def _normalize_bbox(bbox: Iterable[float]) -> NormalizedBBox:
    x0, y0, x1, y1 = (float(v) for v in bbox)
    x0, x1 = sorted((_clamp(x0), _clamp(x1)))
    y0, y1 = sorted((_clamp(y0), _clamp(y1)))
    return x0, y0, x1, y1


def choose_annotation_anchor(
    evidence_bbox: Iterable[float],
    *,
    width: float = 0.18,
    height: float = 0.1,
    padding: float = 0.02,
) -> list[float]:
    x0, y0, x1, y1 = _normalize_bbox(evidence_bbox)
    center_y = (y0 + y1) / 2

    if x1 + padding + width <= 0.98:
        ay0 = _clamp(center_y - height / 2, 0.02, 0.98 - height)
        return [round(x1 + padding, 4), round(ay0, 4), round(x1 + padding + width, 4), round(ay0 + height, 4)]

    if y1 + padding + height <= 0.98:
        ax0 = _clamp(x0, 0.02, 0.98 - width)
        return [round(ax0, 4), round(y1 + padding, 4), round(ax0 + width, 4), round(y1 + padding + height, 4)]

    if x0 - padding - width >= 0.02:
        ay0 = _clamp(center_y - height / 2, 0.02, 0.98 - height)
        return [round(x0 - padding - width, 4), round(ay0, 4), round(x0 - padding, 4), round(ay0 + height, 4)]

    ay1 = _clamp(y0 - padding, height + 0.02, 0.98)
    ay0 = round(ay1 - height, 4)
    ax0 = _clamp(x0, 0.02, 0.98 - width)
    return [round(ax0, 4), ay0, round(ax0 + width, 4), round(ay1, 4)]
