"""Tests for tracking logic, direction, and box validation (no hardware)."""
from __future__ import annotations

from fieldview.tracking import compute_direction, valid_box


def test_direction_stationary():
    assert compute_direction(3.0, 1.0, 0.0) == "STATIONARY"


def test_direction_east():
    assert compute_direction(20.0, 20.0, 0.0) == "E"


def test_direction_north():
    assert compute_direction(20.0, 0.0, -20.0) == "N"


def test_direction_west():
    assert compute_direction(20.0, -20.0, 0.0) == "W"


def test_valid_box():
    assert valid_box(10, 10, 50, 80, 1920, 1080) is True
    assert valid_box(50, 50, 40, 80, 1920, 1080) is False  # inverted
    assert valid_box(0, 0, 5, 5, 1920, 1080) is False  # too small
    assert valid_box(-100, 10, 50, 80, 1920, 1080) is False  # off-screen
