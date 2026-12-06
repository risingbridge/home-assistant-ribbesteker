"""The dry run: a whole cook at 60× speed with a simulated probe (PLAN.md §5, M6).

It runs the real coordinator, so the entities, notifications, events, the panel and
(if asked) the oven all behave as on the day. Only the clock and the probe are fake:
the clock runs ``speed`` times faster from the moment the dry run starts, and the
probe reads the core simulator's food model, heated by an oven model that follows
the engine's oven commands.

The real cook state is put aside when a dry run starts and comes back when it ends,
and nothing of the dry run is saved: after a restart the dry run is gone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from .core.engine import SetOven
from .core.recipe import Recipe
from .core.simulator import RIB_K, FoodModel, OvenModel, k_for_checkpoint

DEFAULT_SPEED = 60.0
MAX_SPEED = 600.0
# How long the simulated user waits before an automatic confirm, in cook time.
AUTO_CONFIRM_AFTER = timedelta(minutes=2)
# The probe is read once a second of real time.
TICK_SECONDS = 1.0
START_CORE = 10.0


def food_k(recipe: Recipe, estimate_id: str | None, start_core: float = START_CORE) -> float:
    """How fast the simulated food heats: the estimate's checkpoint, else a normal rib."""
    estimate = recipe.estimate(estimate_id)
    if estimate is not None and estimate.assumed_checkpoint_core > start_core:
        return k_for_checkpoint(estimate.assumed_checkpoint_core, start_core=start_core)
    return RIB_K["normal"]


@dataclass
class DryRun:
    real_start: datetime
    sim_start: datetime
    speed: float
    auto_confirm: bool
    use_oven: bool
    food: FoodModel
    # The cook state from before the dry run (the coordinator's stored data).
    saved: dict[str, Any]
    oven: OvenModel = field(default_factory=OvenModel)
    last_step: datetime | None = None

    def now(self, real_now: datetime) -> datetime:
        """The dry run's clock."""
        return self.sim_start + (real_now - self.real_start) * self.speed

    def preheat(self, command: SetOven | None) -> None:
        """Without a start time the food goes in at once, into a hot oven."""
        if command is not None and command.temp is not None:
            self.oven.apply(command)
            self.oven.temp = command.temp

    def step(self, sim_now: datetime, food_in: bool) -> float:
        """Advance the oven and the food to ``sim_now``; return the core."""
        if self.last_step is not None and sim_now > self.last_step:
            minutes = (sim_now - self.last_step).total_seconds() / 60
            # Small steps, so a long gap (a slow event loop) stays stable.
            while minutes > 0:
                chunk = min(minutes, 0.5)
                self.oven.step(chunk)
                if food_in:
                    self.food.step(self.oven.temp, chunk)
                minutes -= chunk
        self.last_step = sim_now
        return round(self.food.core, 1)

    def info(self) -> dict[str, Any]:
        return {
            "speed": self.speed,
            "auto_confirm": self.auto_confirm,
            "oven": self.use_oven,
            "oven_temperature": round(self.oven.temp, 1),
        }
