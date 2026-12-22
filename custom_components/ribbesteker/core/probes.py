"""Several probes in the same piece of meat, combined into one core temperature.

The core is the coldest spot, and a badly placed probe (off centre, near the surface
or a bone) reads too warm. So the core is the *coldest trusted* probe, not an average,
which would end steps too early. What makes "coldest" risky is a probe that is not in
the meat at all, so these are set aside:
- no fresh reading, or an implausible one
- a sudden drop while another probe is still trusted: pulled out
- not rising while the others do: never put in (left on the counter)
- the user said not to trust it: some probes keep sending their last value when they
  are unplugged, which looks like a fresh reading

When the coldest probe drops out, the core must not jump up to the next one, which
could end a step. Its last known distance below the others is kept, shrinking as the
others approach 100 °C (in an oven all parts of the meat converge).

Pure, like the engine: every call takes ``now``.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from .recipe import Settings

# Colder than this is a broken sensor (a DS18B20 reports -127 on a fault).
MIN_PLAUSIBLE = -10.0
# A pulled probe is back when it is this close to its old reading, or to the others.
BACK_WITHIN = 4.0
# Not in the meat: over the window it rose less than STILL while the coldest other
# probe, at least APART warmer, rose more than RISING.
RISE_WINDOW = timedelta(minutes=30)
STILL = 1.0
RISING = 5.0
APART = 10.0
# The per-probe history for that: one reading a minute.
HISTORY_STEP = timedelta(minutes=1)
# Where the meat converges: its water keeps it below this.
CONVERGE = 100.0
MIN_GAP = 0.5


class ProbeStatus(str, Enum):
    OK = "ok"
    NO_READING = "no_reading"
    IMPLAUSIBLE = "implausible"
    MOVED = "moved"
    NOT_RISING = "not_rising"
    IGNORED = "ignored"  # set aside by the user


class _Probe:
    def __init__(self) -> None:
        self.at: Optional[datetime] = None
        self.temp: float = 0.0
        self.recent: List[Tuple[datetime, float]] = []  # within probe_moved_window
        self.history: List[Tuple[datetime, float]] = []  # one a minute, RISE_WINDOW long
        self.moved_from: Optional[float] = None  # the reading it dropped from
        self.not_rising = False

    def forget(self) -> None:
        """The probes are not in the food: nothing to judge them by."""
        self.recent = []
        self.history = []
        self.moved_from = None
        self.not_rising = False

    def rise(self, now: datetime) -> Optional[float]:
        """°C over the last RISE_WINDOW, or None without that much history."""
        if not self.history or now - self.history[0][0] < RISE_WINDOW:
            return None
        return self.temp - self.history[0][1]


class ProbeGroup:
    def __init__(self, settings: Settings, ids: Iterable[str]) -> None:
        self._settings = settings
        self._probes: Dict[str, _Probe] = {i: _Probe() for i in ids}
        self._trusted: Set[str] = set()
        self._ignored: Set[str] = set()  # set aside by the user, until they say otherwise
        self._core: Optional[float] = None
        # A lost coldest probe: how far below the others, the coldest other then, who.
        self._hold: Optional[Tuple[float, float, Set[str]]] = None

    # ----- input -------------------------------------------------------------

    def add(self, now: datetime, probe: str, temp: Optional[float], in_food: bool) -> Optional[float]:
        """A reading from one probe. Returns the core temperature it leads to.

        None if it says nothing new about the core: no value, or a probe set aside.
        ``in_food``: the cook is at a point where the probes should be in the meat.
        """
        p = self._probes[probe]
        if not in_food:
            for other in self._probes.values():
                other.forget()
            self._hold = None
        if temp is not None and (p.at is None or now >= p.at):
            p.at, p.temp = now, float(temp)
            if in_food:
                self._watch(now, probe, p)
        self._settle(now)
        if temp is None:
            return None
        trusted = self._trusted_now(now)
        if trusted:
            return self._core if probe in trusted else None
        # Only implausible readings are left: pass one on, so the engine can warn.
        if self.status(now, probe) == ProbeStatus.IMPLAUSIBLE:
            return p.temp
        return None

    def set_ignored(self, now: datetime, probe: str, ignored: bool) -> Optional[float]:
        """The user sets a probe aside, or trusts it again. Returns the core now.

        None if no probe is trusted. At least one probe must be left (``ValueError``).
        """
        if ignored:
            if not set(self._probes) - self._ignored - {probe}:
                raise ValueError("At least one probe must be in use")
            self._ignored.add(probe)
            # Its reading was wrong, so a gap that came from it is too.
            if self._hold is not None and probe in self._hold[2]:
                self._hold = None
        elif probe in self._ignored:
            self._ignored.discard(probe)
            self._probes[probe].forget()  # judged afresh
        self._settle(now)
        return self._core if self._trusted_now(now) else None

    # ----- queries -----------------------------------------------------------

    @property
    def ignored(self) -> Set[str]:
        """The probes the user has set aside."""
        return set(self._ignored)

    def status(self, now: datetime, probe: str) -> ProbeStatus:
        p = self._probes[probe]
        if probe in self._ignored:
            return ProbeStatus.IGNORED
        if p.at is None or now - p.at > self._settings.fresh_for:
            return ProbeStatus.NO_READING
        if not MIN_PLAUSIBLE <= p.temp <= self._settings.probe_max_plausible:
            return ProbeStatus.IMPLAUSIBLE
        if p.moved_from is not None:
            return ProbeStatus.MOVED
        if p.not_rising:
            return ProbeStatus.NOT_RISING
        return ProbeStatus.OK

    def statuses(self, now: datetime) -> Dict[str, ProbeStatus]:
        return {i: self.status(now, i) for i in self._probes}

    def reading(self, probe: str) -> Optional[float]:
        """The probe's last reading, however old."""
        p = self._probes[probe]
        return p.temp if p.at is not None else None

    def coldest(self, now: datetime) -> Optional[str]:
        """The probe the core temperature comes from."""
        trusted = self._trusted_now(now)
        return min(trusted, key=lambda i: self._probes[i].temp) if trusted else None

    # ----- internals ---------------------------------------------------------

    def _trusted_now(self, now: datetime) -> Set[str]:
        return {i for i, s in self.statuses(now).items() if s == ProbeStatus.OK}

    def _watch(self, now: datetime, probe: str, p: _Probe) -> None:
        """Is this probe, or another one, no longer (or again) in the meat?"""
        others = [self._probes[i].temp for i in self._trusted_now(now) if i != probe]
        p.recent = [r for r in p.recent if now - r[0] <= self._settings.probe_moved_window]
        p.recent.append((now, p.temp))
        peak = max(t for _, t in p.recent)
        if p.moved_from is None:
            # The last trusted probe is never set aside: the engine warns about it.
            if others and peak - p.temp > self._settings.probe_moved_drop:
                p.moved_from = peak
        elif p.temp >= p.moved_from - BACK_WITHIN or (
            others and abs(p.temp - min(others)) <= BACK_WITHIN and peak - p.temp <= STILL
        ):
            p.moved_from = None

        if not p.history or now - p.history[-1][0] >= HISTORY_STEP:
            p.history.append((now, p.temp))
        # Keep one reading at or before the window's start.
        while len(p.history) > 1 and now - p.history[1][0] >= RISE_WINDOW:
            p.history.pop(0)
        self._check_rising(now)

    def _check_rising(self, now: datetime) -> None:
        for i, p in self._probes.items():
            rise = p.rise(now)
            others = [self._probes[o] for o in self._trusted_now(now) if o != i]
            if rise is None or not others:
                continue
            low = min(others, key=lambda o: o.temp)
            below = low.temp - p.temp
            if p.not_rising:
                p.not_rising = rise < STILL and below >= APART
            else:
                low_rise = low.rise(now)
                p.not_rising = (
                    rise < STILL and below >= APART and low_rise is not None and low_rise > RISING
                )

    def _gap(self, low: float) -> float:
        """How far below the coldest trusted probe the core is taken to be."""
        if self._hold is None:
            return 0.0
        gap, low_then, _ = self._hold
        if low_then >= CONVERGE:
            return 0.0
        return gap * max(0.0, min(1.0, (CONVERGE - low) / (CONVERGE - low_then)))

    def _settle(self, now: datetime) -> None:
        """Work out the core from the probes trusted now."""
        trusted = self._trusted_now(now)
        if not trusted:
            return  # keep what was known, for when a probe comes back
        low = min(self._probes[i].temp for i in trusted)
        # Probes that were in the meat until now. One that was never in it says
        # nothing about the core, so it leaves no gap behind.
        statuses = self.statuses(now)
        gone = {
            i
            for i in self._trusted - trusted
            if statuses[i] in (ProbeStatus.NO_READING, ProbeStatus.MOVED)
        }
        already = self._hold[2] if self._hold is not None else set()
        if already & trusted:
            self._hold, already = None, set()
        if gone and self._core is not None:
            before = self._core
            # A pulled probe has dragged the core down a little before it was noticed.
            peaks = [self._probes[i].moved_from for i in gone]
            known = [t for t in peaks if t is not None]
            if known:
                before = max(before, min(known) - self._gap(low))
            gap = low - before
            self._hold = (gap, low, gone | already) if gap > MIN_GAP else None
        self._trusted = trusted
        self._core = low - self._gap(low)

    # ----- persistence -------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {
            "probes": {
                i: {
                    "at": p.at.isoformat(),
                    "temp": p.temp,
                    "history": [[at.isoformat(), t] for at, t in p.history],
                    "moved_from": p.moved_from,
                    "not_rising": p.not_rising,
                }
                for i, p in self._probes.items()
                if p.at is not None
            },
            "trusted": sorted(self._trusted),
            "ignored": sorted(self._ignored),
            "core": self._core,
            "hold": [self._hold[0], self._hold[1], sorted(self._hold[2])] if self._hold else None,
        }

    def restore(self, data: Dict[str, Any]) -> None:
        """Take over a stored state. Probes no longer in the group are left out."""
        for i, d in data.get("probes", {}).items():
            p = self._probes.get(i)
            if p is None:
                continue
            p.at = datetime.fromisoformat(d["at"])
            p.temp = float(d["temp"])
            p.history = [(datetime.fromisoformat(at), float(t)) for at, t in d["history"]]
            p.moved_from = d["moved_from"]
            p.not_rising = bool(d["not_rising"])
        self._trusted = set(data.get("trusted", [])) & set(self._probes)
        self._ignored = set(data.get("ignored", [])) & set(self._probes)
        if self._ignored == set(self._probes):
            self._ignored = set()  # the others were removed from the setup
        self._core = data.get("core")
        hold = data.get("hold")
        lost = set(hold[2]) & set(self._probes) if hold else set()
        self._hold = (float(hold[0]), float(hold[1]), lost) if hold and lost else None
