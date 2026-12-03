"""The recipe as data: phases, oven settings, core targets and tunable settings.

Source: NRK, "Langtidsstekt ribbe" (Øyvind Hjelle, "Ribba – grad for grad"),
https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509

Reference rib: about 3 kg, 5–7 cm thick, with bone. With the rib in the oven at
10:00 it is served at 17:00.

Assumption: the recipe turns the fan on at 11:00 (90 °C) and never says to turn
it off again, so the stages after that (110, 150 and 210 °C) keep the fan on.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import Enum
from typing import Optional, Tuple

# Hard ceiling. The integration never sets the oven above this, and never sets grill.
MAX_OVEN_TEMP = 210.0


class OvenMode(str, Enum):
    """The only oven modes the engine ever asks for. Grill is deliberately missing."""

    CONVENTIONAL = "conventional"  # top and bottom heat, no fan
    FAN = "fan"  # fan oven
    OFF = "off"


class PhaseId(str, Enum):
    IDLE = "idle"
    PLANNED = "planned"  # scheduled start, nothing to do yet
    TEMPERING = "tempering"  # rib out of the fridge
    PREHEAT = "preheat"  # oven to 170 °C, scald the skin, rib in
    RENDER = "render"  # stage 1: 170 °C, no fan, 60 min
    SLOW = "slow"  # stage 2: 90 °C, fan, ~4 h (set by the checkpoint)
    STAGE3 = "stage3"  # 110 °C, 60 min, vegetables in
    STAGE4 = "stage4"  # 150 °C, 30 min
    STAGE5 = "stage5"  # 210 °C, 15 min
    GRILL = "grill"  # the user turns on the grill and watches the crackling
    REST = "rest"  # oven off, rib out, 10 min
    DONE = "done"
    ABORTED = "aborted"


ACTIVE_PHASES = (
    PhaseId.PLANNED,
    PhaseId.TEMPERING,
    PhaseId.PREHEAT,
    PhaseId.RENDER,
    PhaseId.SLOW,
    PhaseId.STAGE3,
    PhaseId.STAGE4,
    PhaseId.STAGE5,
    PhaseId.GRILL,
    PhaseId.REST,
)

# Phases where the probe is in the rib and its readings matter.
PROBE_PHASES = (
    PhaseId.RENDER,
    PhaseId.SLOW,
    PhaseId.STAGE3,
    PhaseId.STAGE4,
    PhaseId.STAGE5,
    PhaseId.GRILL,
)


class Action(str, Enum):
    """Things the user has to do. The HA layer turns these into notification texts."""

    TAKE_OUT_OF_FRIDGE = "take_out_of_fridge"
    SCALD_AND_PUT_IN = "scald_and_put_in"  # confirming means: the rib is in the oven
    FLIP_AND_BRIDGE = "flip_and_bridge"  # skin up, raise it on a bridge, probe back in
    ADD_VEGETABLES = "add_vegetables"
    WATCH_CRACKLING = "watch_crackling"
    TURN_ON_GRILL = "turn_on_grill"  # confirming means: the crackling is done
    TAKE_OUT_AND_REST = "take_out_and_rest"


class EndRule(str, Enum):
    TIME = "time"  # the phase ends when its time is up
    CONFIRM = "confirm"  # the phase ends when the user confirms its action


class Thickness(str, Enum):
    """The user's guess before the checkpoint. Expressed as the expected checkpoint core."""

    THIN = "thin"  # 2–4 cm
    NORMAL = "normal"  # 5–7 cm
    THICK = "thick"  # 8–9 cm


THICKNESS_GUESS_CORE = {
    Thickness.THIN: 80.0,
    Thickness.NORMAL: 70.0,
    Thickness.THICK: 50.0,
}


@dataclass(frozen=True)
class PhaseSpec:
    id: PhaseId
    end_rule: EndRule
    # None means: send no oven command, leave the oven as it is.
    oven_temp: Optional[float] = None
    oven_mode: Optional[OvenMode] = None
    # Fixed duration for TIME phases. For CONFIRM phases it is the nominal
    # duration used for predictions. None means it is computed (PLANNED,
    # TEMPERING, PREHEAT, SLOW).
    duration: Optional[timedelta] = None
    action: Optional[Action] = None
    # True if the action should be confirmed, which gives reminders until it is.
    action_needs_confirm: bool = False
    expected_core_at_end: Optional[float] = None


MIN = timedelta(minutes=1)

PHASES: Tuple[PhaseSpec, ...] = (
    PhaseSpec(PhaseId.PLANNED, EndRule.TIME),
    PhaseSpec(
        PhaseId.TEMPERING,
        EndRule.TIME,
        action=Action.TAKE_OUT_OF_FRIDGE,
    ),
    PhaseSpec(
        PhaseId.PREHEAT,
        EndRule.CONFIRM,
        oven_temp=170.0,
        oven_mode=OvenMode.CONVENTIONAL,
        action=Action.SCALD_AND_PUT_IN,
        action_needs_confirm=True,
    ),
    PhaseSpec(
        PhaseId.RENDER,
        EndRule.TIME,
        oven_temp=170.0,
        oven_mode=OvenMode.CONVENTIONAL,
        duration=60 * MIN,
        expected_core_at_end=70.0,
    ),
    PhaseSpec(
        PhaseId.SLOW,
        EndRule.TIME,
        oven_temp=90.0,
        oven_mode=OvenMode.FAN,
        action=Action.FLIP_AND_BRIDGE,
        action_needs_confirm=True,
        expected_core_at_end=85.0,
    ),
    PhaseSpec(
        PhaseId.STAGE3,
        EndRule.TIME,
        oven_temp=110.0,
        oven_mode=OvenMode.FAN,
        duration=60 * MIN,
        action=Action.ADD_VEGETABLES,
        action_needs_confirm=True,
        expected_core_at_end=91.0,
    ),
    PhaseSpec(
        PhaseId.STAGE4,
        EndRule.TIME,
        oven_temp=150.0,
        oven_mode=OvenMode.FAN,
        duration=30 * MIN,
        expected_core_at_end=96.0,
    ),
    PhaseSpec(
        PhaseId.STAGE5,
        EndRule.TIME,
        oven_temp=210.0,
        oven_mode=OvenMode.FAN,
        duration=15 * MIN,
        action=Action.WATCH_CRACKLING,
    ),
    PhaseSpec(
        PhaseId.GRILL,
        EndRule.CONFIRM,
        duration=5 * MIN,  # nominal, for predictions only
        action=Action.TURN_ON_GRILL,
        action_needs_confirm=True,
    ),
    PhaseSpec(
        PhaseId.REST,
        EndRule.TIME,
        oven_mode=OvenMode.OFF,
        duration=10 * MIN,
        action=Action.TAKE_OUT_AND_REST,
        action_needs_confirm=True,
    ),
)

PHASE_BY_ID = {spec.id: spec for spec in PHASES}
PHASE_ORDER = tuple(spec.id for spec in PHASES)


def phase_spec(phase: PhaseId) -> PhaseSpec:
    return PHASE_BY_ID[phase]


def next_phase(phase: PhaseId) -> PhaseId:
    """The phase after ``phase``. After REST comes DONE."""
    index = PHASE_ORDER.index(phase)
    if index + 1 < len(PHASE_ORDER):
        return PHASE_ORDER[index + 1]
    return PhaseId.DONE


@dataclass(frozen=True)
class Settings:
    """Tunable values. In HA these come from the options flow."""

    # Checkpoint table: (core °C after 60 min at 170 °C, hours at 90 °C).
    # From the recipe: ~80 °C thin (−1 h), ~70 °C normal (4 h), ~50 °C thick (+1–2 h).
    checkpoint_table: Tuple[Tuple[float, float], ...] = (
        (50.0, 5.5),
        (70.0, 4.0),
        (80.0, 3.0),
    )
    slow_min: timedelta = timedelta(hours=2, minutes=30)
    slow_max: timedelta = timedelta(hours=6, minutes=30)
    # Round the stage length to whole steps of this many minutes, for readable times.
    slow_round_minutes: int = 5

    # End of SLOW: do not move on before the core has reached this.
    slow_end_min_core: float = 83.0
    slow_extension_step: timedelta = 15 * MIN
    slow_extension_max: timedelta = 90 * MIN

    # Warn when going to 210 °C with a core below this.
    high_heat_min_core: float = 90.0

    # Scheduled start: reminders relative to the start time.
    tempering_lead: timedelta = 60 * MIN
    preheat_lead: timedelta = 15 * MIN

    # If True, phases with an action (flip, vegetables) wait for the confirm
    # before changing the oven and starting their timer.
    wait_for_confirm: bool = False

    action_reminder_interval: timedelta = 5 * MIN
    grill_reminder_interval: timedelta = 2 * MIN
    # No confirm of the crackling within this time: switch the oven off.
    grill_max: timedelta = 15 * MIN

    turn_off_on_abort: bool = True

    # Probe handling.
    probe_stale_after: timedelta = 5 * MIN
    probe_moved_drop: float = 8.0
    probe_max_plausible: float = 105.0
    probe_above_oven_margin: float = 15.0
    rate_window: timedelta = 20 * MIN

    # Core temperature assumed at the start if the probe has no reading.
    default_start_core: float = 10.0


def slow_duration_for_core(core: float, settings: Settings) -> timedelta:
    """Length of the 90 °C stage from the core temperature at the checkpoint.

    Piecewise-linear through ``settings.checkpoint_table``, extrapolated with the
    end segments and clamped to ``slow_min``–``slow_max``.
    """
    table = sorted(settings.checkpoint_table)
    if len(table) < 2:
        raise ValueError("checkpoint_table needs at least two points")

    if core <= table[0][0]:
        (x0, y0), (x1, y1) = table[0], table[1]
    elif core >= table[-1][0]:
        (x0, y0), (x1, y1) = table[-2], table[-1]
    else:
        for (x0, y0), (x1, y1) in zip(table, table[1:]):
            if x0 <= core <= x1:
                break
    hours = y0 + (y1 - y0) * (core - x0) / (x1 - x0)
    step = settings.slow_round_minutes
    minutes = round(hours * 60 / step) * step if step > 0 else hours * 60
    duration = timedelta(minutes=minutes)
    return max(settings.slow_min, min(settings.slow_max, duration))


def slow_duration_for_thickness(thickness: Thickness, settings: Settings) -> timedelta:
    return slow_duration_for_core(THICKNESS_GUESS_CORE[thickness], settings)


def clamp_oven_temp(temp: float) -> float:
    return min(temp, MAX_OVEN_TEMP)
