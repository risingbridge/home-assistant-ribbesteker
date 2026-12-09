"""Probe tracking: staleness, probe-moved detection, rise rate and ETA.

Probes update at very different rates: an ESPHome probe can report every second, a
cloud oven every 30 s or more. Readings are therefore stored in buckets of at most
``Settings.probe_history_resolution`` (10 s). A bucket keeps its newest reading, and
the lowest and highest value seen in it, so a short dip still breaks a "held at
target" run even when it falls between two stored readings.
"""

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
    """One stored bucket: its newest reading, and the lowest and highest in it."""

    at: datetime
    temp: float
    low: float
    high: float


class ProbeTracker:
    """Keeps recent core temperature readings and derives values from them."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._readings: List[Reading] = []
        # When the newest bucket started. Not stored: after a restore a new bucket starts.
        self._bucket_start: Optional[datetime] = None
        # Readings from before this time are not used for the rate (probe moved).
        self._rate_since: Optional[datetime] = None

    # ----- input -------------------------------------------------------------

    def add(self, at: datetime, temp: Optional[float]) -> List[ProbeEvent]:
        """Add a reading. ``None`` means the sensor is unavailable."""
        if temp is None or math.isnan(temp):
            return []
        temp = float(temp)
        previous = self._readings[-1] if self._readings else None
        if previous is not None and at < previous.at:
            return []  # out of order, ignore

        events: List[ProbeEvent] = []
        if self._settings.probe_manual:
            # Hand-entered: no probe to move, and a quick second entry corrects the first.
            # Counted from the first entry, so a stream of readings does not roll on.
            window = self._settings.manual_correction_window
            if previous is not None and self._bucket_start is not None and at - self._bucket_start < window:
                self._readings[-1] = Reading(at, temp, temp, temp)
            else:
                self._readings.append(Reading(at, temp, temp, temp))
                self._bucket_start = at
            self._prune(at)
            return events
        # Probe moved: a drop of more than probe_moved_drop below the highest value in
        # the last probe_moved_window. A pulled probe cools gradually, so comparing
        # only with the previous reading misses it on a fast probe.
        since = at - self._settings.probe_moved_window
        if self._rate_since is not None and self._rate_since > since:
            since = self._rate_since
        recent = [r.high for r in self._readings if r.at >= since]
        if recent and max(recent) - temp > self._settings.probe_moved_drop:
            events.append(ProbeEvent.MOVED)
            self._rate_since = at

        resolution = self._settings.probe_history_resolution
        same_bucket = (
            previous is not None
            and self._bucket_start is not None
            and at - self._bucket_start < resolution
            and not events  # a move starts a new bucket
        )
        if same_bucket and previous is not None:
            self._readings[-1] = Reading(at, temp, min(previous.low, temp), max(previous.high, temp))
        else:
            self._readings.append(Reading(at, temp, temp, temp))
            self._bucket_start = at
        self._prune(at)
        return events

    def _prune(self, at: datetime) -> None:
        cutoff = at - HISTORY
        if self._readings[0].at < cutoff:
            self._readings = [r for r in self._readings if r.at >= cutoff]

    # ----- queries -----------------------------------------------------------

    @property
    def last_reading(self) -> Optional[Reading]:
        return self._readings[-1] if self._readings else None

    def is_stale(self, now: datetime) -> bool:
        last = self.last_reading
        return last is None or now - last.at > self._settings.fresh_for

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
        if best is None or abs(best.at - at) > self._settings.fresh_for:
            return None
        return best.temp

    def held_at_or_above(
        self, target: float, since: datetime, until: datetime, hold: timedelta
    ) -> Optional[datetime]:
        """The first time the core had been at or above ``target`` for ``hold``.

        Counts readings from ``since`` to ``until``. A run of readings breaks on a
        reading below the target, an implausible one, or a gap longer than the
        freshness limit. Returns the time of the reading that completes the run.
        Uses each bucket's lowest and highest value, so a dip inside a bucket counts.
        """
        run_start: Optional[datetime] = None
        last_at: Optional[datetime] = None
        for reading in self._readings:
            if reading.at < since or reading.at > until:
                continue
            ok = target <= reading.low and reading.high <= self._settings.probe_max_plausible
            gap_ok = last_at is not None and reading.at - last_at <= self._settings.fresh_for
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
        since = now - self._settings.rate_span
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
        """Compact: times as seconds after ``base``, temperatures to 0.01 °C, and
        low/high only when they differ from the newest value."""
        base = self._readings[0].at if self._readings else None
        readings: List[List[float]] = []
        for r in self._readings:
            item = [round((r.at - base).total_seconds(), 3), round(r.temp, 2)]
            if r.low != r.temp or r.high != r.temp:
                item += [round(r.low, 2), round(r.high, 2)]
            readings.append(item)
        return {
            "base": base.isoformat() if base else None,
            "readings": readings,
            "rate_since": self._rate_since.isoformat() if self._rate_since else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any], settings: Settings) -> "ProbeTracker":
        tracker = cls(settings)
        base = datetime.fromisoformat(data["base"]) if data.get("base") else None
        readings = []
        for item in data.get("readings", []):
            if base is not None:
                at = base + timedelta(seconds=item[0])
            else:  # the first format: ISO times
                at = datetime.fromisoformat(item[0])
            temp = float(item[1])
            low = float(item[2]) if len(item) > 2 else temp
            high = float(item[3]) if len(item) > 3 else temp
            readings.append(Reading(at, temp, low, high))
        tracker._readings = readings
        rate_since = data.get("rate_since")
        tracker._rate_since = datetime.fromisoformat(rate_since) if rate_since else None
        return tracker
