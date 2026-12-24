"""Pure tracking helpers with no OpenCV or Qt dependencies."""
from __future__ import annotations

import math


def compute_direction(speed: float, vx: float, vy: float) -> str:
    if speed < 8:
        return "STATIONARY"
    angle = math.degrees(math.atan2(-vy, vx))
    bands = [
        (-22.5, 22.5, "E"),
        (22.5, 67.5, "NE"),
        (67.5, 112.5, "N"),
        (112.5, 157.5, "NW"),
        (157.5, 180.1, "W"),
        (-180.1, -157.5, "W"),
        (-157.5, -112.5, "SW"),
        (-112.5, -67.5, "S"),
        (-67.5, -22.5, "SE"),
    ]
    for lo, hi, label in bands:
        if lo <= angle < hi:
            return label
    return "E"


def valid_box(x1: int, y1: int, x2: int, y2: int, fw: int, fh: int) -> bool:
    if x2 <= x1 or y2 <= y1:
        return False
    if x1 < -50 or y1 < -50 or x2 > fw + 50 or y2 > fh + 50:
        return False
    if (x2 - x1) < 8 or (y2 - y1) < 8:
        return False
    return True
