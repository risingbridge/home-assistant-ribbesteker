"""Probe tracking: staleness, probe-moved detection, rise rate and ETA."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from .recipe import Settings

# Readings older than this are dropped. Long enough for the rate window and for
# looking up the value at a checkpoint that a late tick handles after the fact.
HISTORY = timedelta(minutes=90)


class ProbeEvent(str, Enum):
    MOVED = "moved"  # sudden drop: the probe was pulled out or moved


@dataclass(frozen=True)
class Reading:
    at: datetime
    temp: float


class ProbeTracker:
    """Keeps recent core temperature readings and derives values from them."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._readings: List[Reading] = []
        # Readings from before this time are not used for the rate (probe moved).
        self._rate_since: Optional[datetime] = None

    # ----- input -------------------------------------------------------------

    def add(self, at: datetime, temp: Optional[float]) -> List[ProbeEvent]:
        """Add a reading. ``None`` means the sensor is unavailable."""
        if temp is None or math.isnan(temp):
            return []
        events: List[ProbeEvent] = []
        previous = self._readings[-1] if self._readings else None
        if previous is not None and at < previous.at:
            return []  # out of order, ignore
        if previous is not None and previous.temp - temp > self._settings.probe_moved_drop:
            events.append(ProbeEvent.MOVED)
            self._rate_since = at
        self._readings.append(Reading(at, float(temp)))
        cutoff = at - HISTORY
        self._readings = [r for r in self._readings if r.at >= cutoff]
        return events

    # ----- queries -----------------------------------------------------------

    @property
    def last_reading(self) -> Optional[Reading]:
        return self._readings[-1] if self._readings else None

    def is_stale(self, now: datetime) -> bool:
        last = self.last_reading
        return last is None or now - last.at > self._settings.probe_stale_after

    def latest(self, now: datetime) -> Optional[float]:
        """The current core temperature, or None if there is no fresh reading."""
        if self.is_stale(now):
            return None
        return self._readings[-1].temp

    def value_at(self, at: datetime) -> Optional[float]:
        """The reading closest to ``at`` (before or after), if it is fresh enough."""
        best: Optional[Reading] = None
        for reading in self._readings:
            if best is None or abs(reading.at - at) < abs(best.at - at):
                best = reading
        if best is None or abs(best.at - at) > self._settings.probe_stale_after:
            return None
        return best.temp

    def held_at_or_above(
        self, target: float, since: datetime, until: datetime, hold: timedelta
    ) -> Optional[datetime]:
        """The first time the core had been at or above ``target`` for ``hold``.

        Counts readings from ``since`` to ``until``. A run of readings breaks on a
        reading below the target, an implausible one, or a gap longer than the
        stale limit. Returns the time of the reading that completes the run.
        """
        run_start: Optional[datetime] = None
        last_at: Optional[datetime] = None
        for reading in self._readings:
            if reading.at < since or reading.at > until:
                continue
            ok = target <= reading.temp <= self._settings.probe_max_plausible
            gap_ok = last_at is not None and reading.at - last_at <= self._settings.probe_stale_after
            if not ok:
                run_start = None
            elif run_start is None or not gap_ok:
                run_start = reading.at
            last_at = reading.at
            if run_start is not None and reading.at - run_start >= hold:
                return reading.at
        return None

    def rate_per_hour(self, now: datetime) -> Optional[float]:
        """Rise rate in °C/h from a least-squares fit over the rate window.

        Needs at least three readings spanning at least five minutes.
        """
        fit = self._fit(now)
        return fit[0] if fit else None

    def _fit(self, now: datetime) -> Optional[Tuple[float, float]]:
        """(rate in °C/h, mean temperature) over the rate window.

        The fitted slope belongs to the middle of the window, where the
        temperature is about the mean, so the two go together.
        """
        if self.is_stale(now):
            return None
        since = now - self._settings.rate_window
        if self._rate_since is not None and self._rate_since > since:
            since = self._rate_since
        points = [r for r in self._readings if r.at >= since]
        if len(points) < 3 or points[-1].at - points[0].at < timedelta(minutes=5):
            return None
        t0 = points[0].at
        xs = [(p.at - t0).total_seconds() / 3600.0 for p in points]
        ys = [p.temp for p in points]
        mean_x = sum(xs) / len(xs)
        mean_y = sum(ys) / len(ys)
        sxx = sum((x - mean_x) ** 2 for x in xs)
        if sxx == 0:
            return None
        sxy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        return sxy / sxx, mean_y

    def eta(
        self, now: datetime, target: float, oven_temp: Optional[float]
    ) -> Optional[datetime]:
        """When the core reaches ``target`` if the oven stays at ``oven_temp``.

        Uses a first-order model, dT/dt = k·(T_oven − T), with k estimated from
        the current rate. Falls back to a straight line without an oven
        temperature. None if it cannot be estimated or will not happen.
        """
        last = self.last_reading
        core = self.latest(now)
        fit = self._fit(now)
        if last is None or core is None or fit is None:
            return None
        if core >= target:
            return last.at
        rate, mean_core = fit
        if rate <= 0:
            return None
        if oven_temp is not None and oven_temp > core and oven_temp > mean_core:
            if target >= oven_temp:
                return None
            k = rate / (oven_temp - mean_core)
            hours = -math.log((oven_temp - target) / (oven_temp - core)) / k
        else:
            hours = (target - core) / rate
        return last.at + timedelta(hours=hours)

    # ----- persistence -------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {
            "readings": [[r.at.isoformat(), r.temp] for r in self._readings],
            "rate_since": self._rate_since.isoformat() if self._rate_since else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any], settings: Settings) -> "ProbeTracker":
        tracker = cls(settings)
        tracker._readings = [
            Reading(datetime.fromisoformat(at), float(temp))
            for at, temp in data.get("readings", [])
        ]
        rate_since = data.get("rate_since")
        tracker._rate_since = datetime.fromisoformat(rate_since) if rate_since else None
        return tracker
