"""A simple oven and food model, and a runner that drives the engine against it.

Used by the tests, by ``scripts/simulate.py``, and later by the recipe preview and
the dry-run mode.

Food model: first order, dT/dt = k·(T_oven − T). For the NRK ribbe, k is
calibrated per thickness so that a rib tempered to 10 °C reaches the recipe's
checkpoint temperature after 60 min in a preheated 170 °C oven (80, 70 and 50 °C).
Real meat stalls from evaporation, so this model runs a bit hot in the later
stages. It is good enough to exercise the engine, not to predict a real cook.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from .builtin import nrk_ribbe
from .engine import Engine, Event, EventKind, Output, SetOven
from .recipe import OvenMode, Recipe


def k_for_checkpoint(core_after_hour: float, start_core: float = 10.0, oven: float = 170.0) -> float:
    """k (per minute) that brings the core to ``core_after_hour`` in 60 min."""
    return -math.log((oven - core_after_hour) / (oven - start_core)) / 60.0


RIB_K: Dict[str, float] = {
    "thin": k_for_checkpoint(80.0),
    "normal": k_for_checkpoint(70.0),
    "thick": k_for_checkpoint(50.0),
}

ROOM_TEMP = 20.0
GRILL_TEMP = 260.0


@dataclass
class OvenModel:
    temp: float = ROOM_TEMP
    target: Optional[float] = None
    mode: OvenMode = OvenMode.OFF
    grill: bool = False
    heat_rate: float = 8.0  # °C per minute
    cool_rate: float = 2.0  # °C per minute

    def apply(self, command: SetOven) -> None:
        self.mode = command.mode
        self.target = command.temp
        if command.mode == OvenMode.OFF:
            self.grill = False

    def step(self, minutes: float) -> None:
        goal = ROOM_TEMP
        if self.grill:
            goal = GRILL_TEMP
        elif self.mode != OvenMode.OFF and self.target is not None:
            goal = self.target
        if self.temp < goal:
            self.temp = min(goal, self.temp + self.heat_rate * minutes)
        else:
            self.temp = max(goal, self.temp - self.cool_rate * minutes)


@dataclass
class FoodModel:
    k: float
    core: float = 10.0

    def step(self, oven_temp: float, minutes: float) -> None:
        self.core += self.k * (oven_temp - self.core) * minutes
        self.core = min(self.core, 99.0)


@dataclass
class SimUser:
    """How the simulated person behaves.

    They confirm every action that needs it after ``confirm_delay``. In the
    ``grill_phase`` they turn the grill on and confirm ``grill_time`` later. In
    the ``probe_moved_phase`` the probe reads low for a while after the confirm,
    as when the rib is flipped and the probe put back in.
    """

    confirm_delay: timedelta = timedelta(minutes=2)
    grill_phase: Optional[str] = "grill"
    grill_time: timedelta = timedelta(minutes=5)
    confirms_grill: bool = True
    probe_moved_phase: Optional[str] = "slow"
    probe_dip: float = 15.0
    probe_dip_recovery: timedelta = timedelta(minutes=3)
    # How long the probe is out in the air, cooling gradually to probe_dip below the
    # core. 0 means the reading drops at once, then recovers.
    probe_out_time: timedelta = timedelta(0)


@dataclass
class TracePoint:
    at: datetime
    phase: str
    oven_target: Optional[float]
    oven_mode: OvenMode
    oven_temp: float
    core: float
    probe: Optional[float]


@dataclass
class SimResult:
    engine: Engine
    trace: List[TracePoint] = field(default_factory=list)
    outputs: List[Tuple[datetime, Output]] = field(default_factory=list)
    finished_at: Optional[datetime] = None

    @property
    def events(self) -> List[Event]:
        return [o for _, o in self.outputs if isinstance(o, Event)]

    @property
    def oven_commands(self) -> List[Tuple[datetime, SetOven]]:
        return [(t, o) for t, o in self.outputs if isinstance(o, SetOven)]


def probe_offset(user: SimUser, out_at: Optional[datetime], t: datetime) -> float:
    """How far below the core the probe reads after it was pulled out at ``out_at``."""
    if out_at is None or t < out_at:
        return 0.0
    since = t - out_at
    if since < user.probe_out_time:
        return user.probe_dip * (since / user.probe_out_time)
    since -= user.probe_out_time
    if since < user.probe_dip_recovery:
        return user.probe_dip * (1 - since / user.probe_dip_recovery)
    return 0.0


def simulate(
    begin: datetime,
    *,
    recipe: Optional[Recipe] = None,
    rib: str = "normal",
    food_k: Optional[float] = None,
    start_core: float = 10.0,
    start_time: Optional[datetime] = None,
    estimate: Optional[str] = None,
    engine: Optional[Engine] = None,
    user: Optional[SimUser] = None,
    step: timedelta = timedelta(seconds=30),
    probe_interval: timedelta = timedelta(seconds=60),
    probe_noise: float = 0.2,
    probe_dropouts: Tuple[Tuple[datetime, datetime], ...] = (),
    max_duration: timedelta = timedelta(hours=26),
    seed: int = 1,
) -> SimResult:
    """Run a full cook from ``begin``.

    Without ``start_time`` the food goes in at ``begin`` and the oven is already
    at the first cook phase's temperature. With ``start_time`` the oven starts
    cold and the user puts the food in when the engine asks, at the start time.
    """
    recipe = recipe or nrk_ribbe()
    engine = engine or Engine()
    user = user or SimUser()
    rng = random.Random(seed)
    food = FoodModel(k=food_k if food_k is not None else RIB_K[rib], core=start_core)
    oven = OvenModel()
    if start_time is None:
        first = recipe.first_cook_phase.oven
        if first is not None and first.heats:
            oven.apply(SetOven(first.temp, first.mode))
            oven.temp = first.temp or ROOM_TEMP
    result = SimResult(engine)

    def handle(t: datetime, outputs: List[Output]) -> None:
        for o in outputs:
            result.outputs.append((t, o))
            if isinstance(o, SetOven):
                oven.apply(o)
            elif isinstance(o, Event) and o.kind == EventKind.FINISHED:
                result.finished_at = t

    food_in = start_time is None
    probe_out_at: Optional[datetime] = None
    grill_on_at: Optional[datetime] = None
    next_probe = begin
    t = begin

    # The probe is read once before the start, as the HA layer would do.
    handle(t, engine.update_probe(t, food.core))
    handle(t, engine.start(t, recipe, start_time=start_time, estimate=estimate))

    end = begin + max_duration
    minutes = step.total_seconds() / 60.0
    while t < end and engine.is_active:
        t += step
        oven.step(minutes)
        if food_in:
            food.step(oven.temp, minutes)

        if t >= next_probe:
            next_probe = t + probe_interval
            dropped = any(a <= t < b for a, b in probe_dropouts)
            reading: Optional[float] = None
            if not dropped:
                reading = food.core + rng.gauss(0.0, probe_noise)
                reading -= probe_offset(user, probe_out_at, t)
            handle(t, engine.update_probe(t, reading))
        else:
            handle(t, engine.tick(t))

        result.trace.append(
            TracePoint(
                t,
                engine.state.phase,
                oven.target,
                oven.mode,
                oven.temp,
                food.core,
                engine.tracker.latest(t),
            )
        )

        # The user.
        st = engine.state
        spec = recipe.phase(st.phase) if recipe.has_phase(st.phase) else None
        if not st.action_pending or st.action_since is None or spec is None or spec.action is None:
            continue
        if not spec.action.needs_confirm:
            continue
        waited = t - st.action_since
        if spec.starts_cook:
            ready_at = st.action_since + user.confirm_delay
            if start_time is not None:
                ready_at = max(start_time, ready_at)
            if t >= ready_at:
                food_in = True
                handle(t, engine.confirm(t))
        elif spec.id == user.grill_phase:
            if grill_on_at is None and waited >= user.confirm_delay:
                oven.grill = True
                grill_on_at = t
            if user.confirms_grill and grill_on_at is not None and t - grill_on_at >= user.grill_time:
                handle(t, engine.confirm(t))
        elif waited >= user.confirm_delay:
            if spec.id == user.probe_moved_phase:
                probe_out_at = t
            handle(t, engine.confirm(t))

    return result

