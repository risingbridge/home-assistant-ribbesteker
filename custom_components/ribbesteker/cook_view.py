"""The cook as the panel's Cook tab sees it (PLAN.md §9.6, M6).

One JSON-ready dict with everything the tab shows, so the panel needs no entity ids.
Times are ISO strings; chart points are [epoch seconds, °C].
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from .core.engine import SetOven
from .core.recipe import Recipe
from .notifications import oven_text

if TYPE_CHECKING:
    from .coordinator import RibbeCoordinator


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _oven(command: SetOven | None) -> dict[str, Any] | None:
    if command is None:
        return None
    return {"temp": command.temp, "mode": command.mode.value, "text": oven_text(command)}


def _phase_oven(recipe: Recipe | None, phase: str) -> dict[str, Any] | None:
    if recipe is None or not recipe.has_phase(phase):
        return None
    oven = recipe.phase(phase).oven
    if oven is None:
        return None
    return {"temp": oven.temp, "mode": oven.mode.value}


def cook_state(c: RibbeCoordinator) -> dict[str, Any]:
    """Everything but the history, which is sent in parts (see ``websocket_api``)."""
    s = c.snapshot
    engine = c.engine
    recipe = engine.recipe
    action = s.pending_action
    next_name = None
    if s.next_phase and recipe is not None and recipe.has_phase(s.next_phase):
        next_name = recipe.phase(s.next_phase).name
    selected = c.selected_recipe
    return {
        "configured": True,
        "name": c.entry.title,
        "now": c.now().isoformat(),
        "speed": c.dry_run.speed if c.dry_run is not None else 1,
        "dry_run": c.dry_run.info() if c.dry_run is not None else None,
        "active": engine.is_active,
        "status": c.status.value,
        "urgent": c.urgent,
        "since": _iso(c.status_since),
        "recipe": {"id": s.recipe_id, "name": s.recipe_name} if s.recipe_id else None,
        "phase": s.phase,
        "phase_name": s.phase_name,
        "phase_started_at": _iso(s.phase_started_at),
        "awaiting_confirm": s.awaiting_confirm,
        "action": (
            {"text": action.text, "urgent": action.urgent, "needs_confirm": action.needs_confirm}
            if action is not None
            else None
        ),
        "next_phase": s.next_phase,
        "next_phase_name": next_name,
        "next_phase_at": _iso(s.next_phase_at),
        "predicted_finish": _iso(s.predicted_finish),
        "start_time": _iso(s.start_time),
        "estimate": s.estimate,
        "checkpoint_core": s.checkpoint_core,
        "core": round(s.core, 1) if s.core is not None else None,
        "core_rate": round(s.core_rate, 1) if s.core_rate is not None else None,
        "expected_core": round(s.expected_core, 1) if s.expected_core is not None else None,
        "core_eta": _iso(s.core_eta),
        "alerts": c.alerts,
        "probe": {
            "entity": c.probe_entity,
            "manual": c.settings.probe_manual,
            "settable": c.probe_settable,
            "reading_needed": s.reading_needed,
            "probes": c.probe_list(),
        },
        "oven": {
            "target": _oven(s.oven),
            "pending": _oven(c.oven_pending),
            "failed": c.oven_failed,
            "controllable": c.oven is not None,
            "control": c.oven_control_enabled,
            "verified": c.oven_verified,
            "temperature": c.oven_temperature,
        },
        "timeline": [
            {
                "phase": e.phase,
                "name": e.name,
                "start": _iso(e.start),
                "end": _iso(e.end),
                "status": e.status,
                # What the phase asks of the oven: null keeps the last setting.
                "oven": _phase_oven(recipe, e.phase),
            }
            for e in s.timeline
        ],
        "expected_curve": [
            [t.timestamp(), round(core, 1)] for t, core in engine.expected_curve(c.now())
        ],
        "selection": {
            "recipe": c.selected_recipe_id,
            "estimate": c.selected_estimate or selected.default_estimate,
            "start_time": _iso(c.selected_start_time),
            "recipes": [
                {
                    "id": r.id,
                    "name": r.name,
                    "default_estimate": r.default_estimate,
                    "estimates": [{"id": e.id, "label": e.label} for e in r.estimates],
                }
                for r in sorted(c.recipes.recipes.values(), key=lambda r: r.name.lower())
            ],
        },
    }
