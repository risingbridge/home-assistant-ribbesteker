"""The cooking state machine.

The engine is pure and deterministic: it never reads the clock. Every call takes
``now`` and returns a list of outputs, an oven command (``SetOven``) and/or
events (``Event``). The HA layer carries out the oven command, turns events into
notifications, and calls ``tick`` at ``next_wakeup()``.

Rules the engine follows:
- The clock drives each phase change. The core temperature is a guard: it
  extends the 90 °C stage if the core is too cold, and raises alerts.
- The oven is never set above ``MAX_OVEN_TEMP`` and never set to grill.
- When several phase changes happen in one call (catching up after a restart),
  only the last oven command is returned, and only if it differs from the last
  one sent. Actions for phases that are already over are not returned.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple, Union

from .predictor import ProbeEvent, ProbeTracker
from .recipe import (
    ACTIVE_PHASES,
    PHASE_BY_ID,
    PROBE_PHASES,
    Action,
    EndRule,
    OvenMode,
    PhaseId,
    Settings,
    Thickness,
    clamp_oven_temp,
    next_phase,
    phase_spec,
    slow_duration_for_core,
    slow_duration_for_thickness,
)

STATE_VERSION = 1

# Phases that, with wait_for_confirm, hold the oven change until the user confirms.
CONFIRM_GATED_PHASES = (PhaseId.SLOW, PhaseId.STAGE3)


class CookError(Exception):
    """A command that does not fit the current state, e.g. start while cooking."""


class Alert(str, Enum):
    # Active alerts: raised and cleared as conditions change.
    PROBE_STALE = "probe_stale"
    PROBE_IMPLAUSIBLE = "probe_implausible"
    CORE_BEHIND = "core_behind"  # the 90 °C stage was extended
    # One-off alerts: only sent as an event.
    PROBE_MOVED = "probe_moved"
    CHECKPOINT_NO_PROBE = "checkpoint_no_probe"
    CORE_LOW_BEFORE_HIGH_HEAT = "core_low_before_high_heat"
    GRILL_TIMEOUT = "grill_timeout"


class EventKind(str, Enum):
    PHASE_ENTERED = "phase_entered"
    ACTION_REQUIRED = "action_required"
    REMINDER = "reminder"
    ACTION_CONFIRMED = "action_confirmed"
    CHECKPOINT = "checkpoint"
    PHASE_EXTENDED = "phase_extended"
    ALERT = "alert"
    ALERT_CLEARED = "alert_cleared"
    FINISHED = "finished"
    ABORTED = "aborted"


@dataclass(frozen=True)
class SetOven:
    """Oven command. ``temp`` is None when ``mode`` is OFF."""

    temp: Optional[float]
    mode: OvenMode


@dataclass(frozen=True)
class Event:
    kind: EventKind
    at: datetime
    phase: PhaseId
    action: Optional[Action] = None
    alert: Optional[Alert] = None
    data: Dict[str, Any] = field(default_factory=dict, compare=False, hash=False)


Output = Union[SetOven, Event]


@dataclass(frozen=True)
class TimelineEntry:
    phase: PhaseId
    start: datetime
    end: Optional[datetime]
    status: str  # "done", "current" or "planned"


@dataclass(frozen=True)
class Snapshot:
    """Everything the HA entities show, computed for one moment."""

    phase: PhaseId
    phase_started_at: Optional[datetime]
    phase_ends_at: Optional[datetime]
    awaiting_confirm: bool
    pending_action: Optional[Action]
    oven: Optional[SetOven]
    core: Optional[float]
    core_rate: Optional[float]
    expected_core: Optional[float]
    core_eta: Optional[datetime]
    next_phase: Optional[PhaseId]
    next_phase_at: Optional[datetime]
    predicted_finish: Optional[datetime]
    start_time: Optional[datetime]
    thickness: Thickness
    checkpoint_core: Optional[float]
    slow_duration: timedelta
    slow_extended_by: timedelta
    alerts: FrozenSet[Alert]
    timeline: Tuple[TimelineEntry, ...]


@dataclass
class CookState:
    phase: PhaseId = PhaseId.IDLE
    phase_started_at: Optional[datetime] = None
    phase_ends_at: Optional[datetime] = None
    phase_deadline: Optional[datetime] = None  # GRILL: switch off if not confirmed
    awaiting_confirm: bool = False
    start_time: Optional[datetime] = None  # planned, then actual, time the rib goes in
    thickness: Thickness = Thickness.NORMAL
    slow_duration: timedelta = timedelta(hours=4)
    slow_extended_by: timedelta = timedelta(0)
    checkpoint_core: Optional[float] = None
    render_start_core: Optional[float] = None
    pending_action: Optional[Action] = None
    action_since: Optional[datetime] = None
    next_reminder_at: Optional[datetime] = None
    last_oven: Optional[SetOven] = None
    alerts: Set[Alert] = field(default_factory=set)
    history: List[Tuple[PhaseId, datetime]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase.value,
            "phase_started_at": _dt_out(self.phase_started_at),
            "phase_ends_at": _dt_out(self.phase_ends_at),
            "phase_deadline": _dt_out(self.phase_deadline),
            "awaiting_confirm": self.awaiting_confirm,
            "start_time": _dt_out(self.start_time),
            "thickness": self.thickness.value,
            "slow_duration": self.slow_duration.total_seconds(),
            "slow_extended_by": self.slow_extended_by.total_seconds(),
            "checkpoint_core": self.checkpoint_core,
            "render_start_core": self.render_start_core,
            "pending_action": self.pending_action.value if self.pending_action else None,
            "action_since": _dt_out(self.action_since),
            "next_reminder_at": _dt_out(self.next_reminder_at),
            "last_oven": (
                {"temp": self.last_oven.temp, "mode": self.last_oven.mode.value}
                if self.last_oven
                else None
            ),
            "alerts": sorted(a.value for a in self.alerts),
            "history": [[p.value, at.isoformat()] for p, at in self.history],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CookState":
        last_oven = data.get("last_oven")
        action = data.get("pending_action")
        return cls(
            phase=PhaseId(data["phase"]),
            phase_started_at=_dt_in(data.get("phase_started_at")),
            phase_ends_at=_dt_in(data.get("phase_ends_at")),
            phase_deadline=_dt_in(data.get("phase_deadline")),
            awaiting_confirm=bool(data.get("awaiting_confirm", False)),
            start_time=_dt_in(data.get("start_time")),
            thickness=Thickness(data.get("thickness", Thickness.NORMAL.value)),
            slow_duration=timedelta(seconds=data.get("slow_duration", 4 * 3600)),
            slow_extended_by=timedelta(seconds=data.get("slow_extended_by", 0)),
            checkpoint_core=data.get("checkpoint_core"),
            render_start_core=data.get("render_start_core"),
            pending_action=Action(action) if action else None,
            action_since=_dt_in(data.get("action_since")),
            next_reminder_at=_dt_in(data.get("next_reminder_at")),
            last_oven=(
                SetOven(last_oven["temp"], OvenMode(last_oven["mode"])) if last_oven else None
            ),
            alerts={Alert(a) for a in data.get("alerts", [])},
            history=[(PhaseId(p), datetime.fromisoformat(at)) for p, at in data.get("history", [])],
        )


def _dt_out(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


def _dt_in(value: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(value) if value else None


class Engine:
    def __init__(
        self,
        settings: Optional[Settings] = None,
        state: Optional[CookState] = None,
        tracker: Optional[ProbeTracker] = None,
    ) -> None:
        self._settings = settings or Settings()
        self._state = state or CookState()
        self._tracker = tracker or ProbeTracker(self._settings)

    @property
    def settings(self) -> Settings:
        return self._settings

    @property
    def state(self) -> CookState:
        return self._state

    @property
    def tracker(self) -> ProbeTracker:
        return self._tracker

    @property
    def is_active(self) -> bool:
        return self._state.phase in ACTIVE_PHASES

    # ======================================================================
    # Commands
    # ======================================================================

    def start(
        self,
        now: datetime,
        start_time: Optional[datetime] = None,
        thickness: Thickness = Thickness.NORMAL,
    ) -> List[Output]:
        """Start a cook.

        Without ``start_time`` (or with one that has passed) the rib is in the
        oven now and stage 1 starts. With a future ``start_time`` the engine
        sends the tempering and preheat reminders first, and stage 1 starts when
        the user confirms that the rib is in.
        """
        if self.is_active:
            raise CookError("A cook is already running")
        self._state = CookState(
            thickness=thickness,
            slow_duration=slow_duration_for_thickness(thickness, self._settings),
        )
        # Keep probe readings: they may already describe the rib.

        def begin(out: List[Output]) -> None:
            if start_time is None or start_time <= now:
                self._state.start_time = now
                self._enter(PhaseId.RENDER, now, out)
            else:
                self._state.start_time = start_time
                self._enter(PhaseId.PLANNED, now, out)

        return self._run(now, begin)

    def confirm(self, now: datetime) -> List[Output]:
        """The user confirms the current action (button, notification action)."""

        def apply(out: List[Output]) -> None:
            st = self._state
            if not self.is_active or st.pending_action is None:
                return
            out.append(Event(EventKind.ACTION_CONFIRMED, now, st.phase, action=st.pending_action))
            st.pending_action = None
            st.next_reminder_at = None
            if st.phase == PhaseId.PREHEAT:
                self._enter(PhaseId.RENDER, now, out)
            elif st.phase == PhaseId.GRILL:
                self._enter(PhaseId.REST, now, out)
            elif st.awaiting_confirm:
                self._begin(st.phase, now, out)

        return self._run(now, apply)

    def skip(self, now: datetime) -> List[Output]:
        """Jump to the next phase now, without the core-temperature guards."""

        def apply(out: List[Output]) -> None:
            st = self._state
            if not self.is_active:
                return
            if st.phase == PhaseId.PREHEAT:
                self._enter(PhaseId.RENDER, now, out)
            elif st.phase == PhaseId.GRILL:
                self._enter(PhaseId.REST, now, out)
            else:
                self._end_time_phase(now, out, forced=True)

        return self._run(now, apply)

    def extend(self, now: datetime, minutes: float) -> List[Output]:
        """Make the current timed phase longer (or shorter, with negative minutes)."""

        def apply(out: List[Output]) -> None:
            st = self._state
            if not self.is_active or st.phase_ends_at is None:
                raise CookError("The current phase has no running timer to extend")
            st.phase_ends_at = max(now, st.phase_ends_at + timedelta(minutes=minutes))
            out.append(
                Event(
                    EventKind.PHASE_EXTENDED,
                    now,
                    st.phase,
                    data={"minutes": minutes, "manual": True},
                )
            )

        return self._run(now, apply)

    def abort(self, now: datetime) -> List[Output]:
        if not self.is_active:
            return []
        st = self._state
        out: List[Output] = []
        st.phase = PhaseId.ABORTED
        st.phase_started_at = now
        st.phase_ends_at = None
        st.phase_deadline = None
        st.awaiting_confirm = False
        st.pending_action = None
        st.next_reminder_at = None
        st.history.append((PhaseId.ABORTED, now))
        out.append(Event(EventKind.ABORTED, now, PhaseId.ABORTED))
        if (
            self._settings.turn_off_on_abort
            and st.last_oven is not None
            and st.last_oven.mode != OvenMode.OFF
        ):
            out.append(SetOven(None, OvenMode.OFF))
        self._update_alerts(now, out)
        return self._finalize(out)

    def update_probe(self, now: datetime, temp: Optional[float]) -> List[Output]:
        """A new core temperature reading. ``None`` means the sensor is unavailable."""
        events = self._tracker.add(now, temp)

        def apply(out: List[Output]) -> None:
            if ProbeEvent.MOVED in events and self._state.phase in PROBE_PHASES:
                out.append(
                    Event(EventKind.ALERT, now, self._state.phase, alert=Alert.PROBE_MOVED)
                )

        return self._run(now, apply)

    def tick(self, now: datetime) -> List[Output]:
        return self._run(now)

    # ======================================================================
    # Queries
    # ======================================================================

    def next_wakeup(self) -> Optional[datetime]:
        """The next time ``tick`` must be called, if nothing else happens first."""
        st = self._state
        if not self.is_active:
            return None
        times = [st.phase_ends_at, st.phase_deadline, st.next_reminder_at]
        last = self._tracker.last_reading
        if st.phase in PROBE_PHASES and last is not None:
            times.append(last.at + self._settings.probe_stale_after + timedelta(seconds=1))
        candidates = [t for t in times if t is not None]
        return min(candidates) if candidates else None

    def current_oven_command(self) -> Optional[SetOven]:
        """The oven setting the engine wants now (for re-asserting after a restart)."""
        return self._state.last_oven

    def timeline(self, now: datetime) -> List[TimelineEntry]:
        st = self._state
        if st.phase == PhaseId.IDLE:
            return []
        entries = [
            TimelineEntry(p, a, b, "done") for (p, a), (_, b) in zip(st.history, st.history[1:])
        ]
        if not self.is_active:
            return entries
        end = self._projected_current_end(now)
        entries.append(TimelineEntry(st.phase, st.phase_started_at or now, end, "current"))
        t = end
        phase = next_phase(st.phase)
        while phase != PhaseId.DONE:
            d = self._nominal_duration(phase, t)
            entries.append(TimelineEntry(phase, t, t + d, "planned"))
            t += d
            phase = next_phase(phase)
        return entries

    def expected_core(self, now: datetime, timeline: Optional[List[TimelineEntry]] = None) -> Optional[float]:
        """Where the core should be now, by the recipe's curve."""
        points = self._expected_curve(timeline if timeline is not None else self.timeline(now))
        if not points or now < points[0][0]:
            return None
        for (t0, c0), (t1, c1) in zip(points, points[1:]):
            if t0 <= now <= t1:
                span = (t1 - t0).total_seconds()
                if span <= 0:
                    return c1
                return c0 + (c1 - c0) * (now - t0).total_seconds() / span
        return points[-1][1]

    def expected_curve(self, now: datetime) -> List[Tuple[datetime, float]]:
        """The recipe's core curve as (time, °C) points, for a dashboard graph."""
        return self._expected_curve(self.timeline(now))

    def snapshot(self, now: datetime) -> Snapshot:
        st = self._state
        timeline = self.timeline(now)
        current_end = self._projected_current_end(now) if self.is_active else None
        predicted_finish: Optional[datetime] = None
        if self.is_active and timeline:
            predicted_finish = timeline[-1].end
        elif st.phase == PhaseId.DONE and st.history:
            predicted_finish = st.history[-1][1]
        spec = PHASE_BY_ID.get(st.phase)
        core_eta = None
        if spec is not None and spec.expected_core_at_end is not None:
            oven_temp = st.last_oven.temp if st.last_oven else None
            core_eta = self._tracker.eta(now, spec.expected_core_at_end, oven_temp)
        return Snapshot(
            phase=st.phase,
            phase_started_at=st.phase_started_at,
            phase_ends_at=st.phase_ends_at,
            awaiting_confirm=st.awaiting_confirm,
            pending_action=st.pending_action,
            oven=st.last_oven,
            core=self._tracker.latest(now),
            core_rate=self._tracker.rate_per_hour(now),
            expected_core=self.expected_core(now, timeline),
            core_eta=core_eta,
            next_phase=next_phase(st.phase) if self.is_active else None,
            next_phase_at=current_end,
            predicted_finish=predicted_finish,
            start_time=st.start_time,
            thickness=st.thickness,
            checkpoint_core=st.checkpoint_core,
            slow_duration=st.slow_duration,
            slow_extended_by=st.slow_extended_by,
            alerts=frozenset(st.alerts),
            timeline=tuple(timeline),
        )

    # ======================================================================
    # Persistence
    # ======================================================================

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": STATE_VERSION,
            "state": self._state.to_dict(),
            "probe": self._tracker.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any], settings: Optional[Settings] = None) -> "Engine":
        settings = settings or Settings()
        if data.get("version") != STATE_VERSION:
            raise CookError(f"Unknown state version: {data.get('version')}")
        return cls(
            settings,
            CookState.from_dict(data["state"]),
            ProbeTracker.from_dict(data.get("probe", {}), settings),
        )

    # ======================================================================
    # Internals
    # ======================================================================

    def _run(
        self, now: datetime, apply: Optional[Callable[[List[Output]], None]] = None
    ) -> List[Output]:
        out: List[Output] = []
        self._advance(now, out)
        if apply is not None:
            apply(out)
            self._advance(now, out)
        self._reminders(now, out)
        self._update_alerts(now, out)
        return self._finalize(out)

    def _advance(self, now: datetime, out: List[Output]) -> None:
        """Handle every phase end that is due, in order (catches up after downtime)."""
        st = self._state
        for _ in range(100):
            if not self.is_active:
                return
            if st.phase_deadline is not None and now >= st.phase_deadline:
                at = st.phase_deadline
                out.append(Event(EventKind.ALERT, at, st.phase, alert=Alert.GRILL_TIMEOUT))
                self._enter(next_phase(st.phase), at, out)
                continue
            if st.phase_ends_at is not None and now >= st.phase_ends_at:
                at = st.phase_ends_at
                if st.phase_started_at is not None:
                    at = max(at, st.phase_started_at)
                self._end_time_phase(at, out, forced=False)
                continue
            return
        raise CookError("Phase transitions did not settle")  # pragma: no cover

    def _end_time_phase(self, at: datetime, out: List[Output], forced: bool) -> None:
        st = self._state
        phase = st.phase
        s = self._settings

        if phase == PhaseId.RENDER:
            core = self._tracker.value_at(at)
            if core is None:
                out.append(Event(EventKind.ALERT, at, phase, alert=Alert.CHECKPOINT_NO_PROBE))
                duration = slow_duration_for_thickness(st.thickness, s)
            else:
                duration = slow_duration_for_core(core, s)
            st.checkpoint_core = core
            st.slow_duration = duration
            out.append(
                Event(
                    EventKind.CHECKPOINT,
                    at,
                    phase,
                    data={"core": core, "slow_minutes": duration.total_seconds() / 60},
                )
            )
        elif phase == PhaseId.SLOW and not forced:
            core = self._tracker.value_at(at)
            if (
                core is not None
                and core < s.slow_end_min_core
                and st.slow_extended_by < s.slow_extension_max
            ):
                step = min(s.slow_extension_step, s.slow_extension_max - st.slow_extended_by)
                st.slow_extended_by += step
                st.phase_ends_at = at + step
                out.append(
                    Event(
                        EventKind.PHASE_EXTENDED,
                        at,
                        phase,
                        data={"minutes": step.total_seconds() / 60, "core": core, "manual": False},
                    )
                )
                return
        elif phase == PhaseId.STAGE4:
            core = self._tracker.value_at(at)
            if core is not None and core < s.high_heat_min_core:
                out.append(
                    Event(
                        EventKind.ALERT,
                        at,
                        phase,
                        alert=Alert.CORE_LOW_BEFORE_HIGH_HEAT,
                        data={"core": core},
                    )
                )

        self._enter(next_phase(phase), at, out)

    def _enter(self, phase: PhaseId, at: datetime, out: List[Output]) -> None:
        st = self._state
        st.phase = phase
        st.phase_started_at = at
        st.phase_ends_at = None
        st.phase_deadline = None
        st.awaiting_confirm = False
        st.pending_action = None
        st.action_since = None
        st.next_reminder_at = None
        st.history.append((phase, at))
        out.append(Event(EventKind.PHASE_ENTERED, at, phase))

        if phase == PhaseId.DONE:
            out.append(Event(EventKind.FINISHED, at, phase))
            return

        spec = phase_spec(phase)
        if phase == PhaseId.RENDER:
            st.start_time = at
            st.render_start_core = self._tracker.value_at(at)

        if spec.action is not None:
            st.pending_action = spec.action
            st.action_since = at
            st.next_reminder_at = self._first_reminder(phase, at)
            out.append(Event(EventKind.ACTION_REQUIRED, at, phase, action=spec.action))

        if (
            self._settings.wait_for_confirm
            and phase in CONFIRM_GATED_PHASES
            and spec.action_needs_confirm
        ):
            st.awaiting_confirm = True
            return
        self._begin(phase, at, out)

    def _begin(self, phase: PhaseId, at: datetime, out: List[Output]) -> None:
        """Start the phase's timer and send its oven command."""
        st = self._state
        spec = phase_spec(phase)
        st.awaiting_confirm = False
        if spec.end_rule == EndRule.TIME:
            st.phase_ends_at = at + self._nominal_duration(phase, at)
        if phase == PhaseId.GRILL:
            st.phase_deadline = at + self._settings.grill_max
        if spec.oven_mode is not None:
            out.append(self._oven(spec.oven_temp, spec.oven_mode))

    def _nominal_duration(self, phase: PhaseId, start: datetime) -> timedelta:
        st = self._state
        s = self._settings
        zero = timedelta(0)
        if phase == PhaseId.PLANNED:
            return max(zero, self._start_time() - s.tempering_lead - start)
        if phase == PhaseId.TEMPERING:
            return max(zero, self._start_time() - s.preheat_lead - start)
        if phase == PhaseId.PREHEAT:
            return max(zero, self._start_time() - start)
        if phase == PhaseId.SLOW:
            return st.slow_duration
        duration = phase_spec(phase).duration
        return duration if duration is not None else zero

    def _start_time(self) -> datetime:
        if self._state.start_time is None:  # pragma: no cover - set by start()
            raise CookError("No start time")
        return self._state.start_time

    def _projected_current_end(self, now: datetime) -> datetime:
        st = self._state
        started = st.phase_started_at or now
        if st.awaiting_confirm:
            return max(now, started) + self._nominal_duration(st.phase, now)
        if st.phase_ends_at is not None:
            return st.phase_ends_at
        if st.phase == PhaseId.PREHEAT:
            return max(now, self._start_time())
        if st.phase == PhaseId.GRILL:
            return max(now, started + self._nominal_duration(PhaseId.GRILL, started))
        return now

    def _first_reminder(self, phase: PhaseId, at: datetime) -> Optional[datetime]:
        spec = phase_spec(phase)
        s = self._settings
        if not spec.action_needs_confirm:
            return None
        if phase == PhaseId.PREHEAT:
            start = self._start_time()
            return start if start > at else at + s.action_reminder_interval
        if phase == PhaseId.GRILL:
            return at + s.grill_reminder_interval
        return at + s.action_reminder_interval

    def _reminders(self, now: datetime, out: List[Output]) -> None:
        st = self._state
        if not self.is_active or st.pending_action is None or st.next_reminder_at is None:
            return
        if now < st.next_reminder_at:
            return
        out.append(Event(EventKind.REMINDER, now, st.phase, action=st.pending_action))
        interval = (
            self._settings.grill_reminder_interval
            if st.phase == PhaseId.GRILL
            else self._settings.action_reminder_interval
        )
        st.next_reminder_at = now + interval

    def _update_alerts(self, now: datetime, out: List[Output]) -> None:
        st = self._state
        s = self._settings
        active: Set[Alert] = set()
        if st.phase in PROBE_PHASES:
            core = self._tracker.latest(now)
            if core is None:
                active.add(Alert.PROBE_STALE)
            else:
                oven = (
                    st.last_oven.temp
                    if st.last_oven is not None and st.last_oven.mode != OvenMode.OFF
                    else None
                )
                if core > s.probe_max_plausible or (
                    oven is not None and core > oven + s.probe_above_oven_margin
                ):
                    active.add(Alert.PROBE_IMPLAUSIBLE)
        if st.phase == PhaseId.SLOW and st.slow_extended_by > timedelta(0):
            active.add(Alert.CORE_BEHIND)

        for alert in sorted(active - st.alerts, key=lambda a: a.value):
            out.append(Event(EventKind.ALERT, now, st.phase, alert=alert))
        for alert in sorted(st.alerts - active, key=lambda a: a.value):
            out.append(Event(EventKind.ALERT_CLEARED, now, st.phase, alert=alert))
        st.alerts = active

    def _oven(self, temp: Optional[float], mode: OvenMode) -> SetOven:
        if mode == OvenMode.OFF or temp is None:
            return SetOven(None, OvenMode.OFF)
        return SetOven(clamp_oven_temp(temp), mode)

    def _finalize(self, out: List[Output]) -> List[Output]:
        st = self._state
        result: List[Output] = []
        ovens = [o for o in out if isinstance(o, SetOven)]
        if ovens and ovens[-1] != st.last_oven:
            st.last_oven = ovens[-1]
            result.append(ovens[-1])
        for item in out:
            if not isinstance(item, Event):
                continue
            # Drop actions and reminders for phases that are already over.
            if item.kind in (EventKind.ACTION_REQUIRED, EventKind.REMINDER) and (
                item.phase != st.phase or st.pending_action is None
            ):
                continue
            result.append(item)
        return result

    def _expected_curve(self, timeline: List[TimelineEntry]) -> List[Tuple[datetime, float]]:
        st = self._state
        by_phase = {e.phase: e for e in timeline}
        render = by_phase.get(PhaseId.RENDER)
        if render is None:
            return []
        start_core = (
            st.render_start_core
            if st.render_start_core is not None
            else self._settings.default_start_core
        )
        points: List[Tuple[datetime, float]] = [(render.start, start_core)]
        for phase in (PhaseId.RENDER, PhaseId.SLOW, PhaseId.STAGE3, PhaseId.STAGE4):
            entry = by_phase.get(phase)
            target = phase_spec(phase).expected_core_at_end
            if phase == PhaseId.RENDER and st.checkpoint_core is not None:
                target = st.checkpoint_core
            if entry is None or entry.end is None or target is None:
                break
            points.append((entry.end, target))
        return points
