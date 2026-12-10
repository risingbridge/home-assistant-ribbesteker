"""The cooking state machine. It runs any recipe built from the phase rules.

The engine is pure and deterministic: it never reads the clock. Every call takes
``now`` and returns a list of outputs, an oven command (``SetOven``) and/or
events (``Event``). The HA layer carries out the oven command, turns events into
notifications, and calls ``tick`` at ``next_wakeup(now)``.

Rules the engine follows, whatever the recipe says:
- The oven is never set above the installation's ceiling (at most
  ``MAX_OVEN_TEMP``) and never set to grill. There is no grill mode.
- When several phase changes happen in one call (catching up after a restart),
  only the last oven command is returned, and only if it differs from the last
  one sent. Actions for phases that are already over are not returned.
- A phase that ends on the core only ends on fresh, plausible readings.
- A running cook uses its own copy of the recipe, stored with the cook state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Set, Tuple, Union

from .predictor import ProbeEvent, ProbeTracker
from .recipe import (
    ABORTED,
    DONE,
    IDLE,
    PLANNED,
    ActionSpec,
    EndRule,
    OnDeadline,
    OvenMode,
    OvenSetting,
    PhaseSpec,
    Recipe,
    Settings,
    clamp_oven_temp,
)
from .recipe_schema import parse_recipe, recipe_to_dict

STATE_VERSION = 2


class CookError(Exception):
    """A command that does not fit the current state, e.g. start while cooking.

    ``outputs`` holds what the engine did before it found that out: a command first
    handles every phase end that is due, and those outputs must still be carried
    out (an oven command, the next step's notification).
    """

    def __init__(self, message: str, outputs: Optional[List["Output"]] = None) -> None:
        super().__init__(message)
        self.outputs: List[Output] = outputs or []


class Alert(str, Enum):
    # Active alerts: raised and cleared as conditions change.
    PROBE_STALE = "probe_stale"
    PROBE_IMPLAUSIBLE = "probe_implausible"
    CORE_BEHIND = "core_behind"  # an exit guard extended the phase
    # One-off alerts: only sent as an event.
    PROBE_MOVED = "probe_moved"
    CHECKPOINT_NO_PROBE = "checkpoint_no_probe"
    CORE_LOW_AT_EXIT = "core_low_at_exit"
    DEADLINE_PASSED = "deadline_passed"
    CORE_TARGET_NOT_REACHED = "core_target_not_reached"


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
    # Manual probe: enter a core reading, the phase end uses it (data: "at", the end).
    READING_NEEDED = "reading_needed"


class Status(str, Enum):
    """One state that sums up the cook, for automations (PLAN.md §3)."""

    IDLE = "idle"
    SCHEDULED = "scheduled"
    PREPARING = "preparing"
    COOKING = "cooking"
    ATTENTION = "attention"
    PROBLEM = "problem"
    RESTING = "resting"
    DONE = "done"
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
    phase: str
    action: Optional[str] = None  # the action text
    alert: Optional[Alert] = None
    data: Dict[str, Any] = field(default_factory=dict, compare=False, hash=False)


Output = Union[SetOven, Event]


@dataclass(frozen=True)
class TimelineEntry:
    phase: str
    name: str
    start: datetime
    end: Optional[datetime]
    status: str  # "done", "current" or "planned"


@dataclass(frozen=True)
class Snapshot:
    """Everything the HA entities show, computed for one moment."""

    status: Status
    urgent: bool
    recipe_id: Optional[str]
    recipe_name: Optional[str]
    phase: str
    phase_name: str
    phase_started_at: Optional[datetime]
    phase_ends_at: Optional[datetime]
    awaiting_confirm: bool
    pending_action: Optional[ActionSpec]
    oven: Optional[SetOven]
    core: Optional[float]
    core_rate: Optional[float]
    expected_core: Optional[float]
    core_eta: Optional[datetime]
    next_phase: Optional[str]
    next_phase_at: Optional[datetime]
    predicted_finish: Optional[datetime]
    start_time: Optional[datetime]
    estimate: Optional[str]
    checkpoint_core: Optional[float]
    durations: Dict[str, timedelta]
    extensions: Dict[str, timedelta]
    alerts: FrozenSet[Alert]
    timeline: Tuple[TimelineEntry, ...]
    # Manual probe: a reading has been asked for and not entered yet.
    reading_needed: bool = False


def _td_map_out(values: Dict[str, timedelta]) -> Dict[str, float]:
    return {k: v.total_seconds() for k, v in values.items()}


def _td_map_in(values: Dict[str, float]) -> Dict[str, timedelta]:
    return {k: timedelta(seconds=v) for k, v in values.items()}


def _dt_out(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


def _dt_in(value: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(value) if value else None


@dataclass
class CookState:
    phase: str = IDLE
    phase_started_at: Optional[datetime] = None
    phase_ends_at: Optional[datetime] = None  # TIME phases
    phase_deadline: Optional[datetime] = None  # CONFIRM phases with a deadline
    phase_max_at: Optional[datetime] = None  # CORE phases
    awaiting_confirm: bool = False
    start_time: Optional[datetime] = None  # planned, then actual, time the food goes in
    estimate: Optional[str] = None
    # Phase lengths set by the estimate, then by checkpoints.
    durations: Dict[str, timedelta] = field(default_factory=dict)
    # Time added to phases by exit guards.
    extensions: Dict[str, timedelta] = field(default_factory=dict)
    checkpoint_core: Optional[float] = None
    cook_start_core: Optional[float] = None
    action_pending: bool = False
    action_since: Optional[datetime] = None
    next_reminder_at: Optional[datetime] = None
    last_oven: Optional[SetOven] = None
    alerts: Set[Alert] = field(default_factory=set)
    history: List[Tuple[str, datetime]] = field(default_factory=list)
    # Manual probe: the phase end the reading request was handled for, and when a
    # reading was asked for (None once one is entered).
    reading_checked_for: Optional[datetime] = None
    reading_needed_since: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "phase_started_at": _dt_out(self.phase_started_at),
            "phase_ends_at": _dt_out(self.phase_ends_at),
            "phase_deadline": _dt_out(self.phase_deadline),
            "phase_max_at": _dt_out(self.phase_max_at),
            "awaiting_confirm": self.awaiting_confirm,
            "start_time": _dt_out(self.start_time),
            "estimate": self.estimate,
            "durations": _td_map_out(self.durations),
            "extensions": _td_map_out(self.extensions),
            "checkpoint_core": self.checkpoint_core,
            "cook_start_core": self.cook_start_core,
            "action_pending": self.action_pending,
            "action_since": _dt_out(self.action_since),
            "next_reminder_at": _dt_out(self.next_reminder_at),
            "last_oven": (
                {"temp": self.last_oven.temp, "mode": self.last_oven.mode.value}
                if self.last_oven
                else None
            ),
            "alerts": sorted(a.value for a in self.alerts),
            "history": [[p, at.isoformat()] for p, at in self.history],
            "reading_checked_for": _dt_out(self.reading_checked_for),
            "reading_needed_since": _dt_out(self.reading_needed_since),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CookState":
        last_oven = data.get("last_oven")
        return cls(
            phase=data["phase"],
            phase_started_at=_dt_in(data.get("phase_started_at")),
            phase_ends_at=_dt_in(data.get("phase_ends_at")),
            phase_deadline=_dt_in(data.get("phase_deadline")),
            phase_max_at=_dt_in(data.get("phase_max_at")),
            awaiting_confirm=bool(data.get("awaiting_confirm", False)),
            start_time=_dt_in(data.get("start_time")),
            estimate=data.get("estimate"),
            durations=_td_map_in(data.get("durations", {})),
            extensions=_td_map_in(data.get("extensions", {})),
            checkpoint_core=data.get("checkpoint_core"),
            cook_start_core=data.get("cook_start_core"),
            action_pending=bool(data.get("action_pending", False)),
            action_since=_dt_in(data.get("action_since")),
            next_reminder_at=_dt_in(data.get("next_reminder_at")),
            last_oven=(
                SetOven(last_oven["temp"], OvenMode(last_oven["mode"])) if last_oven else None
            ),
            alerts={Alert(a) for a in data.get("alerts", [])},
            history=[(p, datetime.fromisoformat(at)) for p, at in data.get("history", [])],
            reading_checked_for=_dt_in(data.get("reading_checked_for")),
            reading_needed_since=_dt_in(data.get("reading_needed_since")),
        )


class Engine:
    def __init__(
        self,
        settings: Optional[Settings] = None,
        state: Optional[CookState] = None,
        tracker: Optional[ProbeTracker] = None,
        recipe: Optional[Recipe] = None,
    ) -> None:
        self._settings = settings or Settings()
        self._state = state or CookState()
        self._tracker = tracker or ProbeTracker(self._settings)
        self._recipe = recipe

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
    def recipe(self) -> Optional[Recipe]:
        return self._recipe

    @property
    def is_active(self) -> bool:
        return self._state.phase not in (IDLE, DONE, ABORTED)

    @property
    def probes_in_food(self) -> bool:
        """The cook is at a point where the probes are in the food."""
        return self.is_active and self._is_probe_phase()

    # ======================================================================
    # Commands
    # ======================================================================

    def start(
        self,
        now: datetime,
        recipe: Recipe,
        start_time: Optional[datetime] = None,
        estimate: Optional[str] = None,
    ) -> List[Output]:
        """Start a cook of ``recipe``.

        Without ``start_time`` (or with one that has passed) the food is in the
        oven now and the first cook phase starts. With a future ``start_time`` the
        engine runs the before-start phases first, and the cook starts when the
        user confirms that the food is in.
        """
        if self.is_active:
            raise CookError("A cook is already running")
        try:
            chosen = recipe.estimate(estimate)
        except KeyError as err:
            raise CookError(f"Unknown estimate: {estimate}") from err
        self._recipe = recipe
        self._state = CookState(
            estimate=chosen.id if chosen else None,
            durations=recipe.planned_durations(chosen.id if chosen else None),
        )
        # Keep probe readings: they may already describe the food.

        def begin(out: List[Output]) -> None:
            if start_time is None or start_time <= now:
                self._state.start_time = now
                self._enter(recipe.first_cook_phase.id, now, out)
            else:
                self._state.start_time = start_time
                self._enter(PLANNED, now, out)

        return self._run(now, begin)

    def confirm(self, now: datetime) -> List[Output]:
        """The user confirms the current action (button, notification action)."""

        def apply(out: List[Output]) -> None:
            st = self._state
            if not self.is_active or not st.action_pending:
                return
            spec = self._spec()
            out.append(Event(EventKind.ACTION_CONFIRMED, now, st.phase, action=self._action_text()))
            st.action_pending = False
            st.next_reminder_at = None
            if spec is not None and (spec.starts_cook or spec.end == EndRule.CONFIRM):
                self._enter(self._next(st.phase), now, out)
            elif st.awaiting_confirm:
                self._begin(st.phase, now, out)

        return self._run(now, apply)

    def skip(self, now: datetime) -> List[Output]:
        """Jump to the next phase now, without the core-temperature guards."""

        def apply(out: List[Output]) -> None:
            st = self._state
            if not self.is_active:
                return
            spec = self._spec()
            if spec is not None and (spec.starts_cook or spec.end != EndRule.TIME):
                self._enter(self._next(st.phase), now, out)
            else:
                self._end_time_phase(now, out, forced=True)

        return self._run(now, apply)

    def extend(self, now: datetime, minutes: float) -> List[Output]:
        """Make the current phase longer (or shorter, with negative minutes).

        Works on timed phases and on the max time of core-ended phases.
        """

        def apply(out: List[Output]) -> None:
            st = self._state
            delta = timedelta(minutes=minutes)
            if self.is_active and st.phase_ends_at is not None:
                st.phase_ends_at = max(now, st.phase_ends_at + delta)
            elif self.is_active and st.phase_max_at is not None:
                st.phase_max_at = max(now, st.phase_max_at + delta)
            else:
                raise CookError("The current phase has no running timer to extend")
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
        self._clear_phase()
        st.phase = ABORTED
        st.phase_started_at = now
        st.history.append((ABORTED, now))
        out.append(Event(EventKind.ABORTED, now, ABORTED))
        if (
            self._settings.turn_off_on_abort
            and st.last_oven is not None
            and st.last_oven.mode != OvenMode.OFF
        ):
            out.append(SetOven(None, OvenMode.OFF))
        self._update_alerts(now, out)
        return self._finalize(out)

    def reset(self, now: datetime) -> List[Output]:
        """From DONE or ABORTED back to IDLE. The probe readings are kept."""
        if self.is_active:
            raise CookError("Abort the running cook first")
        self._state = CookState()
        self._recipe = None
        return []

    def update_probe(self, now: datetime, temp: Optional[float]) -> List[Output]:
        """A new core temperature reading. ``None`` means the sensor is unavailable."""
        events = self._tracker.add(now, temp)

        def apply(out: List[Output]) -> None:
            if ProbeEvent.MOVED in events and self._is_probe_phase():
                out.append(
                    Event(EventKind.ALERT, now, self._state.phase, alert=Alert.PROBE_MOVED)
                )

        return self._run(now, apply)

    def tick(self, now: datetime) -> List[Output]:
        return self._run(now)

    # ======================================================================
    # Queries
    # ======================================================================

    def next_wakeup(self, now: datetime) -> Optional[datetime]:
        """The next time ``tick`` must be called, if nothing else happens first.

        Timers (phase end, deadline, max time, reminder) are returned even when
        they are due, so a caller that has not ticked yet still handles them. The
        times that only mean "look again" (the probe going stale, a core-ended
        phase's minimum time) count only while they are ahead of ``now``: once
        passed they stay passed, and returning them would wake the caller at once,
        again and again. After them, probe readings drive the engine.
        """
        st = self._state
        if not self.is_active:
            return None
        times = [st.phase_ends_at, st.phase_deadline, st.phase_max_at, st.next_reminder_at]
        spec = self._spec()
        if spec is not None and spec.core_end is not None and st.phase_started_at is not None:
            min_at = st.phase_started_at + spec.core_end.min_duration
            if min_at > now:
                times.append(min_at)
        due = self._reading_due()
        if due is not None and due > now:
            times.append(due)
        last = self._tracker.last_reading
        if self._is_probe_phase() and last is not None and not self._settings.probe_manual:
            stale_at = last.at + self._settings.probe_stale_after + timedelta(seconds=1)
            if stale_at > now:
                times.append(stale_at)
        candidates = [t for t in times if t is not None]
        return min(candidates) if candidates else None

    def current_oven_command(self) -> Optional[SetOven]:
        """The oven setting the engine wants now (for re-asserting after a restart)."""
        return self._state.last_oven

    def timeline(self, now: datetime) -> List[TimelineEntry]:
        st = self._state
        if st.phase == IDLE:
            return []
        entries = [
            TimelineEntry(p, self._name(p), a, b, "done")
            for (p, a), (_, b) in zip(st.history, st.history[1:])
        ]
        if not self.is_active:
            return entries
        end = self._projected_current_end(now)
        entries.append(
            TimelineEntry(st.phase, self._name(st.phase), st.phase_started_at or now, end, "current")
        )
        t = end
        phase = self._next(st.phase)
        while phase != DONE:
            d = self._nominal_duration(phase, t)
            entries.append(TimelineEntry(phase, self._name(phase), t, t + d, "planned"))
            t += d
            phase = self._next(phase)
        return entries

    def expected_core(
        self, now: datetime, timeline: Optional[List[TimelineEntry]] = None
    ) -> Optional[float]:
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

    def status(self) -> Tuple[Status, bool]:
        """The status for automations, and whether the waiting action is urgent."""
        st = self._state
        if st.phase == IDLE:
            return Status.IDLE, False
        if st.phase == DONE:
            return Status.DONE, False
        if st.phase == ABORTED:
            return Status.ABORTED, False
        if st.alerts:
            return Status.PROBLEM, False
        spec = self._spec()
        if st.action_pending and spec is not None and spec.action is not None:
            return Status.ATTENTION, spec.action.urgent
        if st.reading_needed_since is not None:
            return Status.ATTENTION, False
        if st.phase == PLANNED:
            return Status.SCHEDULED, False
        if spec is not None and spec.before_start:
            return Status.PREPARING, False
        if spec is not None and spec.oven is not None and not spec.oven.heats:
            return Status.RESTING, False
        return Status.COOKING, False

    def snapshot(self, now: datetime) -> Snapshot:
        st = self._state
        timeline = self.timeline(now)
        current_end = self._projected_current_end(now) if self.is_active else None
        predicted_finish: Optional[datetime] = None
        if self.is_active and timeline:
            predicted_finish = timeline[-1].end
        elif st.phase == DONE and st.history:
            predicted_finish = st.history[-1][1]
        spec = self._spec()
        core_eta = None
        target = self._core_target(spec)
        if target is not None:
            oven_temp = st.last_oven.temp if st.last_oven else None
            core_eta = self._tracker.eta(now, target, oven_temp)
        status, urgent = self.status()
        return Snapshot(
            status=status,
            urgent=urgent,
            recipe_id=self._recipe.id if self._recipe else None,
            recipe_name=self._recipe.name if self._recipe else None,
            phase=st.phase,
            phase_name=self._name(st.phase),
            phase_started_at=st.phase_started_at,
            phase_ends_at=st.phase_ends_at,
            awaiting_confirm=st.awaiting_confirm,
            pending_action=spec.action if st.action_pending and spec is not None else None,
            oven=st.last_oven,
            core=self._tracker.latest(now),
            core_rate=self._tracker.rate_per_hour(now),
            expected_core=self.expected_core(now, timeline),
            core_eta=core_eta,
            next_phase=self._next(st.phase) if self.is_active else None,
            next_phase_at=current_end,
            predicted_finish=predicted_finish,
            start_time=st.start_time,
            estimate=st.estimate,
            checkpoint_core=st.checkpoint_core,
            durations=dict(st.durations),
            extensions=dict(st.extensions),
            alerts=frozenset(st.alerts),
            timeline=tuple(timeline),
            reading_needed=st.reading_needed_since is not None,
        )

    # ======================================================================
    # Persistence
    # ======================================================================

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": STATE_VERSION,
            "recipe": recipe_to_dict(self._recipe) if self._recipe else None,
            "state": self._state.to_dict(),
            "probe": self._tracker.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any], settings: Optional[Settings] = None) -> "Engine":
        settings = settings or Settings()
        if data.get("version") != STATE_VERSION:
            raise CookError(f"Unknown state version: {data.get('version')}")
        recipe = parse_recipe(data["recipe"]) if data.get("recipe") else None
        state = CookState.from_dict(data["state"])
        if recipe is None and state.phase not in (IDLE, DONE, ABORTED):
            raise CookError("A running cook was stored without its recipe")
        return cls(
            settings,
            state,
            ProbeTracker.from_dict(data.get("probe", {}), settings),
            recipe,
        )

    # ======================================================================
    # Internals: recipe lookups
    # ======================================================================

    def _require_recipe(self) -> Recipe:
        if self._recipe is None:  # pragma: no cover - set by start() or from_dict()
            raise CookError("No recipe")
        return self._recipe

    def _spec(self, phase: Optional[str] = None) -> Optional[PhaseSpec]:
        phase = phase or self._state.phase
        if self._recipe is None or not self._recipe.has_phase(phase):
            return None
        return self._recipe.phase(phase)

    def _name(self, phase: str) -> str:
        spec = self._spec(phase)
        return spec.name if spec is not None else phase

    def _next(self, phase: str) -> str:
        recipe = self._require_recipe()
        if phase == PLANNED:
            return recipe.phases[0].id
        return recipe.next_phase(phase)

    def _action_text(self) -> Optional[str]:
        spec = self._spec()
        return spec.action.text if spec is not None and spec.action is not None else None

    def _is_probe_phase(self) -> bool:
        """Phases where the probe is in the food and its readings matter."""
        spec = self._spec()
        if spec is None or spec.before_start:
            return False
        return spec.oven is None or spec.oven.heats

    def _core_target(self, spec: Optional[PhaseSpec]) -> Optional[float]:
        if spec is None:
            return None
        if spec.core_end is not None:
            return spec.core_end.target
        return spec.expected_core_at_end

    # ======================================================================
    # Internals: the state machine
    # ======================================================================

    def _run(
        self, now: datetime, apply: Optional[Callable[[List[Output]], None]] = None
    ) -> List[Output]:
        out: List[Output] = []
        self._advance(now, out)
        if apply is not None:
            try:
                apply(out)
            except CookError as err:
                # Keep what the catch-up above did: its outputs go with the error.
                self._reminders(now, out)
                self._reading_request(now, out)
                self._update_alerts(now, out)
                err.outputs = self._finalize(out)
                raise
            self._advance(now, out)
        self._reminders(now, out)
        self._reading_request(now, out)
        self._update_alerts(now, out)
        return self._finalize(out)

    def _advance(self, now: datetime, out: List[Output]) -> None:
        """Handle every phase end that is due, in order (catches up after downtime)."""
        st = self._state
        for _ in range(200):
            if not self.is_active:
                return
            spec = self._spec()

            if st.phase_deadline is not None and now >= st.phase_deadline and spec is not None:
                at = st.phase_deadline
                st.phase_deadline = None
                out.append(Event(EventKind.ALERT, at, st.phase, alert=Alert.DEADLINE_PASSED))
                if spec.on_deadline == OnDeadline.NEXT:
                    self._enter(self._next(st.phase), at, out)
                else:
                    out.append(SetOven(None, OvenMode.OFF))
                continue

            if spec is not None and spec.core_end is not None:
                if st.phase_max_at is not None and now >= st.phase_max_at:
                    at = st.phase_max_at
                    out.append(
                        Event(
                            EventKind.ALERT,
                            at,
                            st.phase,
                            alert=Alert.CORE_TARGET_NOT_REACHED,
                            data={"target": spec.core_end.target, "core": self._tracker.value_at(at)},
                        )
                    )
                    self._enter(self._next(st.phase), at, out)
                    continue
                reached_at = self._core_end_time(spec, now)
                if reached_at is not None:
                    self._enter(self._next(st.phase), reached_at, out)
                    continue

            if st.phase_ends_at is not None and now >= st.phase_ends_at:
                at = st.phase_ends_at
                if st.phase_started_at is not None:
                    at = max(at, st.phase_started_at)
                self._end_time_phase(at, out, forced=False)
                continue
            return
        raise CookError("Phase transitions did not settle")  # pragma: no cover

    def _core_end_time(self, spec: PhaseSpec, now: datetime) -> Optional[datetime]:
        """When a core-ended phase ends, if that has happened by ``now``."""
        st = self._state
        if spec.core_end is None or st.phase_started_at is None or st.awaiting_confirm:
            return None
        started = st.phase_started_at
        held = self._tracker.held_at_or_above(
            spec.core_end.target, started, now, self._settings.hold
        )
        if held is None:
            return None
        end = max(held, started + spec.core_end.min_duration)
        return end if end <= now else None

    def _end_time_phase(self, at: datetime, out: List[Output], forced: bool) -> None:
        st = self._state
        phase = st.phase
        spec = self._spec()
        recipe = self._require_recipe()

        if spec is not None and not spec.before_start:
            if spec.checkpoint is not None:
                cp = spec.checkpoint
                core = self._tracker.value_at(at)
                if core is None:
                    out.append(Event(EventKind.ALERT, at, phase, alert=Alert.CHECKPOINT_NO_PROBE))
                    estimate = recipe.estimate(st.estimate)
                    duration = (
                        cp.duration_for_core(estimate.assumed_checkpoint_core)
                        if estimate is not None
                        else self._nominal_duration(cp.sets_duration_of, at)
                    )
                else:
                    duration = cp.duration_for_core(core)
                st.checkpoint_core = core
                st.durations[cp.sets_duration_of] = duration
                out.append(
                    Event(
                        EventKind.CHECKPOINT,
                        at,
                        phase,
                        data={
                            "core": core,
                            "sets_duration_of": cp.sets_duration_of,
                            "minutes": duration.total_seconds() / 60,
                        },
                    )
                )
            if spec.exit_guard is not None and not forced:
                guard = spec.exit_guard
                core = self._tracker.value_at(at)
                extended = st.extensions.get(phase, timedelta(0))
                if core is not None and core < guard.min_core and extended < guard.max_extension:
                    step = min(guard.extend, guard.max_extension - extended)
                    st.extensions[phase] = extended + step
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
            if spec.exit_warning_core_below is not None:
                core = self._tracker.value_at(at)
                if core is not None and core < spec.exit_warning_core_below:
                    out.append(
                        Event(
                            EventKind.ALERT,
                            at,
                            phase,
                            alert=Alert.CORE_LOW_AT_EXIT,
                            data={"core": core},
                        )
                    )

        self._enter(self._next(phase), at, out)

    def _clear_phase(self) -> None:
        st = self._state
        st.phase_ends_at = None
        st.phase_deadline = None
        st.phase_max_at = None
        st.awaiting_confirm = False
        st.action_pending = False
        st.action_since = None
        st.next_reminder_at = None
        st.reading_checked_for = None
        st.reading_needed_since = None

    def _enter(self, phase: str, at: datetime, out: List[Output]) -> None:
        st = self._state
        self._clear_phase()
        st.phase = phase
        st.phase_started_at = at
        st.history.append((phase, at))
        out.append(Event(EventKind.PHASE_ENTERED, at, phase))

        if phase == DONE:
            out.append(Event(EventKind.FINISHED, at, phase))
            return
        if phase == PLANNED:
            st.phase_ends_at = at + self._nominal_duration(PLANNED, at)
            return

        recipe = self._require_recipe()
        spec = recipe.phase(phase)
        if phase == recipe.first_cook_phase.id:
            st.start_time = at
            st.cook_start_core = self._tracker.value_at(at)

        if spec.action is not None:
            st.action_pending = True
            st.action_since = at
            st.next_reminder_at = self._first_reminder(spec, at)
            out.append(Event(EventKind.ACTION_REQUIRED, at, phase, action=spec.action.text))

        if self._gated(spec):
            st.awaiting_confirm = True
            return
        self._begin(phase, at, out)

    def _gated(self, spec: PhaseSpec) -> bool:
        """With wait_for_confirm, does this phase hold its oven change for the confirm?

        Only timed cook phases whose action needs a confirm and that heat. A phase
        that turns the oven off is never held back.
        """
        return (
            self._settings.wait_for_confirm
            and not spec.before_start
            and spec.end == EndRule.TIME
            and spec.action is not None
            and spec.action.needs_confirm
            and spec.oven is not None
            and spec.oven.heats
        )

    def _begin(self, phase: str, at: datetime, out: List[Output]) -> None:
        """Start the phase's timers and send its oven command."""
        st = self._state
        spec = self._require_recipe().phase(phase)
        st.awaiting_confirm = False
        if spec.end == EndRule.TIME:
            st.phase_ends_at = at + self._nominal_duration(phase, at)
        if spec.end == EndRule.CONFIRM and spec.deadline is not None:
            st.phase_deadline = at + spec.deadline
        if spec.core_end is not None:
            st.phase_max_at = at + spec.core_end.max_duration
        if spec.oven is not None:
            out.append(self._oven(spec.oven))

    def _nominal_duration(self, phase: str, start: datetime) -> timedelta:
        st = self._state
        recipe = self._require_recipe()
        zero = timedelta(0)
        start_time = st.start_time or start
        if phase == PLANNED:
            first = recipe.phases[0]
            lead = first.lead if first.lead is not None else zero
            return max(zero, start_time - lead - start)
        spec = recipe.phase(phase)
        if spec.before_start:
            if spec.starts_cook:
                return max(zero, start_time - start)
            nxt = recipe.phase(recipe.next_phase(phase))
            lead = nxt.lead if nxt.lead is not None else zero
            return max(zero, start_time - lead - start)
        if spec.end == EndRule.TIME:
            return st.durations.get(phase, spec.duration or zero)
        if spec.core_end is not None:
            nominal = spec.nominal or spec.core_end.max_duration
            return max(spec.core_end.min_duration, min(spec.core_end.max_duration, nominal))
        return spec.nominal or zero

    def _projected_current_end(self, now: datetime) -> datetime:
        st = self._state
        started = st.phase_started_at or now
        spec = self._spec()
        if st.awaiting_confirm:
            return max(now, started) + self._nominal_duration(st.phase, now)
        if st.phase_ends_at is not None:
            return st.phase_ends_at
        if spec is None:
            return now
        if spec.starts_cook:
            return max(now, st.start_time or now)
        if spec.core_end is not None:
            low = started + spec.core_end.min_duration
            high = st.phase_max_at or started + spec.core_end.max_duration
            oven_temp = st.last_oven.temp if st.last_oven else None
            eta = self._tracker.eta(now, spec.core_end.target, oven_temp)
            base = eta if eta is not None else started + self._nominal_duration(st.phase, started)
            return min(high, max(low, base, now))
        if spec.end == EndRule.CONFIRM:
            return max(now, started + self._nominal_duration(st.phase, started))
        return now

    def _first_reminder(self, spec: PhaseSpec, at: datetime) -> Optional[datetime]:
        if spec.action is None or not spec.action.needs_confirm:
            return None
        interval = spec.action.reminder or self._settings.default_reminder_interval
        if spec.starts_cook:
            start = self._state.start_time
            if start is not None and start > at:
                return start
        return at + interval

    def _reminders(self, now: datetime, out: List[Output]) -> None:
        st = self._state
        if not self.is_active or not st.action_pending or st.next_reminder_at is None:
            return
        if now < st.next_reminder_at:
            return
        spec = self._spec()
        if spec is None or spec.action is None:
            return
        out.append(Event(EventKind.REMINDER, now, st.phase, action=spec.action.text))
        st.next_reminder_at = now + (spec.action.reminder or self._settings.default_reminder_interval)

    def _reading_due(self) -> Optional[datetime]:
        """Manual probe: when to ask for a reading, if the current phase end uses one.

        Phases with a checkpoint, an exit guard or an exit warning read the core when
        they end. Asked once per phase end: a new end (an extension) asks again.
        """
        st = self._state
        if not self._settings.probe_manual or not self.is_active or not self._is_probe_phase():
            return None
        spec = self._spec()
        end = st.phase_ends_at
        if spec is None or end is None or st.reading_checked_for == end:
            return None
        if spec.checkpoint is None and spec.exit_guard is None and spec.exit_warning_core_below is None:
            return None
        return end - self._settings.manual_reading_lead

    def _reading_request(self, now: datetime, out: List[Output]) -> None:
        st = self._state
        last = self._tracker.last_reading
        if st.reading_needed_since is not None and last is not None and last.at >= st.reading_needed_since:
            st.reading_needed_since = None
        due = self._reading_due()
        if due is None or now < due:
            return
        st.reading_checked_for = st.phase_ends_at
        # A reading entered within the lead time already serves.
        if last is not None and last.at >= now - self._settings.manual_reading_lead:
            return
        st.reading_needed_since = now
        out.append(
            Event(EventKind.READING_NEEDED, now, st.phase, data={"at": st.phase_ends_at})
        )

    def _update_alerts(self, now: datetime, out: List[Output]) -> None:
        st = self._state
        s = self._settings
        active: Set[Alert] = set()
        if self.is_active and self._is_probe_phase():
            core = self._tracker.latest(now)
            if core is None:
                # With a manual probe, gaps between readings are normal.
                if not s.probe_manual:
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
        spec = self._spec()
        if (
            self.is_active
            and spec is not None
            and spec.exit_guard is not None
            and st.extensions.get(st.phase, timedelta(0)) > timedelta(0)
        ):
            active.add(Alert.CORE_BEHIND)

        for alert in sorted(active - st.alerts, key=lambda a: a.value):
            out.append(Event(EventKind.ALERT, now, st.phase, alert=alert))
        for alert in sorted(st.alerts - active, key=lambda a: a.value):
            out.append(Event(EventKind.ALERT_CLEARED, now, st.phase, alert=alert))
        st.alerts = active

    def _oven(self, setting: OvenSetting) -> SetOven:
        if not setting.heats or setting.temp is None:
            return SetOven(None, OvenMode.OFF)
        return SetOven(clamp_oven_temp(setting.temp, self._settings), setting.mode)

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
                item.phase != st.phase or not st.action_pending
            ):
                continue
            result.append(item)
        return result

    def _expected_curve(self, timeline: List[TimelineEntry]) -> List[Tuple[datetime, float]]:
        st = self._state
        if self._recipe is None:
            return []
        by_phase = {e.phase: e for e in timeline}
        cook_phases = self._recipe.cook_phases
        first = by_phase.get(cook_phases[0].id)
        if first is None:
            return []
        start_core = (
            st.cook_start_core
            if st.cook_start_core is not None
            else self._settings.default_start_core
        )
        points: List[Tuple[datetime, float]] = [(first.start, start_core)]
        for spec in cook_phases:
            entry = by_phase.get(spec.id)
            target = self._core_target(spec)
            if spec.checkpoint is not None and st.checkpoint_core is not None:
                target = st.checkpoint_core
            if entry is None or entry.end is None or target is None:
                break
            points.append((entry.end, target))
        return points
