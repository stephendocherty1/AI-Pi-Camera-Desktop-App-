"""Turn a stream of per-frame detections into a small number of meaningful events.

The camera runs inference on every frame (around 30 a second). Logging every
frame would fill the database with near-identical rows, so this module keeps
one event per label per cooldown window. It has no camera dependency, so it can
be unit tested anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Detection:
    label: str
    confidence: float
    box: tuple[int, int, int, int]  # x, y, width, height in image pixels


@dataclass
class EventFilter:
    targets: set[str] = field(default_factory=set)  # empty set = log everything
    cooldown_seconds: float = 30.0
    _last_seen: dict[str, float] = field(default_factory=dict)

    def select(self, detections: list[Detection], now: float) -> list[Detection]:
        """Return the detections that should become new events at time `now`.

        Keeps only target labels, the most confident detection per label, and
        only labels whose cooldown has expired.
        """
        best: dict[str, Detection] = {}
        for d in detections:
            if self.targets and d.label not in self.targets:
                continue
            if d.label not in best or d.confidence > best[d.label].confidence:
                best[d.label] = d

        fresh = []
        for label, d in best.items():
            if now - self._last_seen.get(label, float("-inf")) >= self.cooldown_seconds:
                self._last_seen[label] = now
                fresh.append(d)
        return sorted(fresh, key=lambda d: d.confidence, reverse=True)
