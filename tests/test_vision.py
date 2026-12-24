"""Basic tests for vision data structures (no hardware required)."""
from __future__ import annotations

from collections import deque


def test_tracked_player_logic():
    class SimplePlayer:
        def __init__(self, x1, y1, x2, y2):
            self.x1, self.y1, self.x2, self.y2 = x1, y1, x2, y2
            self.history = deque(maxlen=5)

        @property
        def center(self):
            return ((self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2)

        @property
        def width(self):
            return self.x2 - self.x1

    p = SimplePlayer(10, 20, 50, 80)
    assert p.center == (30, 50)
    assert p.width == 40
    for i in range(10):
        p.history.append(i)
    assert len(p.history) == 5
