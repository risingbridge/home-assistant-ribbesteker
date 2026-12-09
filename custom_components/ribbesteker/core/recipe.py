"""Recipes as data, and the installation settings.

A ``Recipe`` is a list of ``PhaseSpec``s. Each phase declares how it ends and which
rules apply to it (checkpoint, exit guard, deadline …). The engine runs any recipe
built from these rules. Recipes are parsed and validated from JSON by
``recipe_schema``; the built-in ones live in ``custom_components/ribbesteker/recipes/``.

``Settings`` holds what belongs to the installation rather than to the food:
probe limits, the oven ceiling, wait-for-confirm and so on.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import Enum
from typing import Dict, Optional, Tuple

# Hard ceiling. The integration never sets the oven above this, and never sets grill.
MAX_OVEN_TEMP = 210.0

# Engine states that are not recipe phases. Recipe phase ids may not use these.
IDLE = "idle"
PLANNED = "planned"  # scheduled start, nothing to do yet
DONE = "done"
ABORTED = "aborted"
RESERVED_PHASE_IDS = frozenset({IDLE, PLANNED, DONE, ABORTED})


class OvenMode(str, Enum):
    """The only oven modes the engine ever asks for. Grill is deliberately missing."""

    CONVENTIONAL = "conventional"  # top and bottom heat, no fan
    FAN = "fan"  # fan oven
    OFF = "off"


@dataclass(frozen=True)
class OvenSetting:
    """What a phase asks of the oven. ``temp`` is None when ``mode`` is OFF."""

    temp: Optional[float]
    mode: OvenMode

    @property
    def heats(self) -> bool:
        return self.mode != OvenMode.OFF


OVEN_OFF = OvenSetting(None, OvenMode.OFF)


class EndRule(str, Enum):
    TIME = "time"  # ends when its time is up
    CONFIRM = "confirm"  # ends when the user confirms its action
    CORE = "core"  # ends when the core has reached a target


class OnDeadline(str, Enum):
    NEXT = "next"  # go to the next phase (which must turn the oven off)
    OVEN_OFF = "oven_off"  # turn the oven off and keep waiting for the confirm


@dataclass(frozen=True)
class ActionSpec:
    text: str
    needs_confirm: bool = False
    # None: the installation's default reminder interval.
    reminder: Optional[timedelta] = None
    urgent: bool = False


@dataclass(frozen=True)
class CheckpointSpec:
    """At the end of its phase, the core temperature sets another phase's length."""

    sets_duration_of: str
    # (core °C, duration) points, sorted by core.
    table: Tuple[Tuple[float, timedelta], ...]
    round_minutes: int
    min_duration: timedelta
    max_duration: timedelta

    def duration_for_core(self, core: float) -> timedelta:
        """Piecewise-linear through ``table``, extrapolated with the end segments,
        rounded to ``round_minutes`` and clamped to ``min_duration``–``max_duration``."""
        table = self.table
        if core <= table[0][0]:
            (x0, y0), (x1, y1) = table[0], table[1]
        elif core >= table[-1][0]:
            (x0, y0), (x1, y1) = table[-2], table[-1]
        else:
            for (x0, y0), (x1, y1) in zip(table, table[1:]):
                if x0 <= core <= x1:
                    break
        m0 = y0.total_seconds() / 60
        m1 = y1.total_seconds() / 60
        minutes = m0 + (m1 - m0) * (core - x0) / (x1 - x0)
        if self.round_minutes > 0:
            minutes = round(minutes / self.round_minutes) * self.round_minutes
        duration = timedelta(minutes=minutes)
        return max(self.min_duration, min(self.max_duration, duration))


@dataclass(frozen=True)
class ExitGuard:
    """At the planned end, extend the phase while the core is below ``min_core``."""

    min_core: float
    extend: timedelta
    max_extension: timedelta


@dataclass(frozen=True)
class CoreEnd:
    """End the phase when the core has reached ``target`` (held for a short while)."""

    target: float
    min_duration: timedelta
    max_duration: timedelta


@dataclass(frozen=True)
class PhaseSpec:
    id: str
    name: str
    end: EndRule
    # None means "keep": send no oven command, leave the oven as it is.
    oven: Optional[OvenSetting] = None
    # TIME phases: the length (a checkpoint may override it).
    duration: Optional[timedelta] = None
    # CONFIRM and CORE phases: the length used for planning.
    nominal: Optional[timedelta] = None
    # Before-start phases begin this long before the start time.
    lead: Optional[timedelta] = None
    # Confirming this phase means "the food is in": the cook starts.
    starts_cook: bool = False
    # CONFIRM phases with the oven on: what happens if nobody confirms.
    deadline: Optional[timedelta] = None
    on_deadline: Optional[OnDeadline] = None
    core_end: Optional[CoreEnd] = None
    action: Optional[ActionSpec] = None
    expected_core_at_end: Optional[float] = None
    checkpoint: Optional[CheckpointSpec] = None
    exit_guard: Optional[ExitGuard] = None
    # Warn at the end of the phase if the core is below this.
    exit_warning_core_below: Optional[float] = None

    @property
    def before_start(self) -> bool:
        return self.lead is not None


@dataclass(frozen=True)
class Estimate:
    """The user's guess before the checkpoint, e.g. how thick the rib is."""

    id: str
    label: str
    assumed_checkpoint_core: float


@dataclass(frozen=True)
class Recipe:
    id: str
    name: str
    phases: Tuple[PhaseSpec, ...]
    estimates: Tuple[Estimate, ...] = ()
    default_estimate: Optional[str] = None
    description: str = ""
    source_url: Optional[str] = None
    language: Optional[str] = None

    def phase(self, phase_id: str) -> PhaseSpec:
        for spec in self.phases:
            if spec.id == phase_id:
                return spec
        raise KeyError(phase_id)

    def has_phase(self, phase_id: str) -> bool:
        return any(spec.id == phase_id for spec in self.phases)

    def next_phase(self, phase_id: str) -> str:
        """The phase after ``phase_id``. After the last one comes DONE."""
        ids = [spec.id for spec in self.phases]
        index = ids.index(phase_id)
        return ids[index + 1] if index + 1 < len(ids) else DONE

    @property
    def before_start_phases(self) -> Tuple[PhaseSpec, ...]:
        return tuple(spec for spec in self.phases if spec.before_start)

    @property
    def cook_phases(self) -> Tuple[PhaseSpec, ...]:
        return tuple(spec for spec in self.phases if not spec.before_start)

    @property
    def first_cook_phase(self) -> PhaseSpec:
        return self.cook_phases[0]

    def estimate(self, estimate_id: Optional[str]) -> Optional[Estimate]:
        """The estimate with this id, the default one, or None if there are none."""
        if not self.estimates:
            return None
        wanted = estimate_id or self.default_estimate
        for estimate in self.estimates:
            if estimate.id == wanted:
                return estimate
        if estimate_id is not None:
            raise KeyError(estimate_id)
        return self.estimates[0]

    def planned_durations(self, estimate_id: Optional[str]) -> Dict[str, timedelta]:
        """Durations that checkpoints set, from the estimate's assumed core."""
        estimate = self.estimate(estimate_id)
        durations: Dict[str, timedelta] = {}
        if estimate is None:
            return durations
        for spec in self.phases:
            if spec.checkpoint is not None:
                durations[spec.checkpoint.sets_duration_of] = spec.checkpoint.duration_for_core(
                    estimate.assumed_checkpoint_core
                )
        return durations


@dataclass(frozen=True)
class Settings:
    """Installation settings. In HA these come from the options flow."""

    # Lower than MAX_OVEN_TEMP if the user wants. Never higher.
    max_oven_temp: float = MAX_OVEN_TEMP

    # If True, phases whose action needs a confirm wait for it before changing the
    # oven and starting their timer. Never applies to a phase that turns the oven off.
    wait_for_confirm: bool = False

    default_reminder_interval: timedelta = timedelta(minutes=5)
    turn_off_on_abort: bool = True

    # Probe handling.
    probe_stale_after: timedelta = timedelta(minutes=5)
    # Probe moved: a drop of more than this below the highest reading in the window.
    probe_moved_drop: float = 8.0
    probe_moved_window: timedelta = timedelta(seconds=60)
    # Store at most one reading per this, so a probe that reports every second
    # does not fill the stored state.
    probe_history_resolution: timedelta = timedelta(seconds=10)
    probe_max_plausible: float = 105.0
    probe_above_oven_margin: float = 15.0
    rate_window: timedelta = timedelta(minutes=20)
    # A core-ended phase ends once the core has held its target this long.
    core_hold: timedelta = timedelta(minutes=1)

    # Core temperature assumed at the start if the probe has no reading.
    default_start_core: float = 10.0

    # Manual probe: the user reads a thermometer and enters the readings by hand
    # (PLAN.md §4). Gaps between readings are normal then, not a problem.
    probe_manual: bool = False
    # How long a hand-entered reading counts as the current core temperature.
    manual_fresh_for: timedelta = timedelta(minutes=30)
    # Ask for a reading this long before a phase end that uses the core.
    manual_reading_lead: timedelta = timedelta(minutes=10)
    # A reading entered this soon after the previous one replaces it (a correction).
    manual_correction_window: timedelta = timedelta(minutes=2)
    manual_rate_window: timedelta = timedelta(minutes=60)

    @property
    def fresh_for(self) -> timedelta:
        """How old a reading may be and still count."""
        return self.manual_fresh_for if self.probe_manual else self.probe_stale_after

    @property
    def hold(self) -> timedelta:
        """How long a core-ended phase's target must hold. One hand reading is enough."""
        return timedelta(0) if self.probe_manual else self.core_hold

    @property
    def rate_span(self) -> timedelta:
        return self.manual_rate_window if self.probe_manual else self.rate_window

    @property
    def oven_ceiling(self) -> float:
        return min(self.max_oven_temp, MAX_OVEN_TEMP)


def clamp_oven_temp(temp: float, settings: Settings) -> float:
    return min(temp, settings.oven_ceiling)
