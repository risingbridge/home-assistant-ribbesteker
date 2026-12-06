"""Recipe JSON: parsing, validation, migration and serialisation.

The same validator runs at import, at save, in the editor and when a cook starts.
Every problem is reported with a JSON path (``phases[3].oven.temp``), so the
editor can point at the field. See PLAN.md §9.2–9.3 for the format and the rules.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .recipe import (
    MAX_OVEN_TEMP,
    OVEN_OFF,
    RESERVED_PHASE_IDS,
    ActionSpec,
    CheckpointSpec,
    CoreEnd,
    EndRule,
    Estimate,
    ExitGuard,
    OnDeadline,
    OvenMode,
    OvenSetting,
    PhaseSpec,
    Recipe,
)

FORMAT = "ribbesteker-recipe"
SCHEMA_VERSION = 1
MAX_TOTAL = timedelta(hours=24)

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,63}$")

# Migrations from schema version n to n + 1, applied in order on import.
MIGRATIONS: Dict[int, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}

_RECIPE_KEYS = {
    "format",
    "schema_version",
    "id",
    "name",
    "description",
    "source_url",
    "language",
    "default_estimate",
    "estimates",
    "phases",
}
_PHASE_KEYS = {
    "id",
    "name",
    "oven",
    "end",
    "duration_minutes",
    "nominal_minutes",
    "before_start",
    "starts_cook",
    "deadline_minutes",
    "on_deadline",
    "action",
    "expected_core_at_end",
    "checkpoint",
    "exit_guard",
    "exit_warning",
}


@dataclass(frozen=True)
class Issue:
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}" if self.path else self.message


class RecipeError(ValueError):
    """The recipe is not valid. ``issues`` lists every problem found."""

    def __init__(self, issues: List[Issue]) -> None:
        self.issues = issues
        super().__init__("; ".join(str(i) for i in issues))


# ======================================================================
# Public API
# ======================================================================


def parse_recipe(data: Any, max_oven_temp: float = MAX_OVEN_TEMP) -> Recipe:
    """Migrate, validate and parse recipe JSON. Raises ``RecipeError``."""
    parser = _Parser(min(max_oven_temp, MAX_OVEN_TEMP))
    recipe = parser.parse(data)
    if parser.issues or recipe is None:
        raise RecipeError(parser.issues or [Issue("", "invalid recipe")])
    return recipe


def validate_recipe(data: Any, max_oven_temp: float = MAX_OVEN_TEMP) -> List[Issue]:
    """Every problem with the recipe, or an empty list if it is valid."""
    try:
        parse_recipe(data, max_oven_temp)
    except RecipeError as err:
        return err.issues
    return []


def load_recipe_file(path: Path, max_oven_temp: float = MAX_OVEN_TEMP) -> Recipe:
    with open(path, encoding="utf-8") as handle:
        try:
            data = json.load(handle)
        except json.JSONDecodeError as err:
            raise RecipeError([Issue("", f"not valid JSON: {err}")]) from err
    return parse_recipe(data, max_oven_temp)


def recipe_to_dict(recipe: Recipe) -> Dict[str, Any]:
    """The recipe as JSON data, for export and for the stored cook state."""
    data: Dict[str, Any] = {
        "format": FORMAT,
        "schema_version": SCHEMA_VERSION,
        "id": recipe.id,
        "name": recipe.name,
    }
    if recipe.description:
        data["description"] = recipe.description
    if recipe.source_url:
        data["source_url"] = recipe.source_url
    if recipe.language:
        data["language"] = recipe.language
    if recipe.default_estimate:
        data["default_estimate"] = recipe.default_estimate
    if recipe.estimates:
        data["estimates"] = [
            {"id": e.id, "label": e.label, "assumed_checkpoint_core": e.assumed_checkpoint_core}
            for e in recipe.estimates
        ]
    data["phases"] = [_phase_to_dict(p) for p in recipe.phases]
    return data


def migrate(data: Dict[str, Any]) -> Dict[str, Any]:
    """Bring older recipe JSON up to ``SCHEMA_VERSION``."""
    version = data.get("schema_version")
    while isinstance(version, int) and version < SCHEMA_VERSION:
        data = MIGRATIONS[version](dict(data))
        version += 1
        data["schema_version"] = version
    return data


# ======================================================================
# Serialisation helpers
# ======================================================================


def _minutes(value: Optional[timedelta]) -> Optional[float]:
    if value is None:
        return None
    minutes = value.total_seconds() / 60
    return int(minutes) if minutes == int(minutes) else minutes


def _phase_to_dict(p: PhaseSpec) -> Dict[str, Any]:
    d: Dict[str, Any] = {"id": p.id, "name": p.name}
    if p.oven is None:
        d["oven"] = "keep"
    elif not p.oven.heats:
        d["oven"] = "off"
    else:
        d["oven"] = {"temp": p.oven.temp, "mode": p.oven.mode.value}
    if p.lead is not None:
        d["before_start"] = {"lead_minutes": _minutes(p.lead)}
    if p.starts_cook:
        d["starts_cook"] = True
    if p.end == EndRule.CONFIRM:
        d["end"] = "confirm"
    elif p.end == EndRule.CORE and p.core_end is not None:
        d["end"] = {
            "core_at_least": p.core_end.target,
            "min_minutes": _minutes(p.core_end.min_duration),
            "max_minutes": _minutes(p.core_end.max_duration),
        }
    if p.duration is not None:
        d["duration_minutes"] = _minutes(p.duration)
    if p.nominal is not None:
        d["nominal_minutes"] = _minutes(p.nominal)
    if p.deadline is not None:
        d["deadline_minutes"] = _minutes(p.deadline)
    if p.on_deadline is not None:
        d["on_deadline"] = p.on_deadline.value
    if p.action is not None:
        action: Dict[str, Any] = {"text": p.action.text, "needs_confirm": p.action.needs_confirm}
        if p.action.reminder is not None:
            action["reminder_minutes"] = _minutes(p.action.reminder)
        if p.action.urgent:
            action["urgent"] = True
        d["action"] = action
    if p.expected_core_at_end is not None:
        d["expected_core_at_end"] = p.expected_core_at_end
    if p.checkpoint is not None:
        c = p.checkpoint
        d["checkpoint"] = {
            "sets_duration_of": c.sets_duration_of,
            "table": [[core, _minutes(dur)] for core, dur in c.table],
            "round_minutes": c.round_minutes,
            "min_minutes": _minutes(c.min_duration),
            "max_minutes": _minutes(c.max_duration),
        }
    if p.exit_guard is not None:
        g = p.exit_guard
        d["exit_guard"] = {
            "min_core": g.min_core,
            "extend_minutes": _minutes(g.extend),
            "max_extension_minutes": _minutes(g.max_extension),
        }
    if p.exit_warning_core_below is not None:
        d["exit_warning"] = {"core_below": p.exit_warning_core_below}
    return d


# ======================================================================
# Parser and validator
# ======================================================================


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class _Parser:
    def __init__(self, max_oven_temp: float) -> None:
        self.max_oven_temp = max_oven_temp
        self.issues: List[Issue] = []

    def err(self, path: str, message: str) -> None:
        self.issues.append(Issue(path, message))

    # ----- field helpers ---------------------------------------------------

    def unknown_keys(self, obj: Dict[str, Any], allowed: set, path: str) -> None:
        for key in sorted(set(obj) - allowed):
            self.err(f"{path}.{key}" if path else key, "unknown field")

    def string(self, obj: Dict[str, Any], key: str, path: str, required: bool = True) -> Optional[str]:
        value = obj.get(key)
        if value is None:
            if required:
                self.err(path, "is required")
            return None
        if not isinstance(value, str) or not value.strip():
            self.err(path, "must be a non-empty text")
            return None
        return value.strip()

    def number(
        self,
        obj: Dict[str, Any],
        key: str,
        path: str,
        required: bool = True,
        positive: bool = False,
    ) -> Optional[float]:
        value = obj.get(key)
        if value is None:
            if required:
                self.err(path, "is required")
            return None
        if not _is_number(value):
            self.err(path, "must be a number")
            return None
        if positive and value <= 0:
            self.err(path, "must be greater than 0")
            return None
        return float(value)

    def minutes(self, obj: Dict[str, Any], key: str, path: str, required: bool = True) -> Optional[timedelta]:
        value = self.number(obj, key, path, required=required, positive=True)
        return timedelta(minutes=value) if value is not None else None

    def boolean(self, obj: Dict[str, Any], key: str, path: str) -> bool:
        value = obj.get(key, False)
        if not isinstance(value, bool):
            self.err(path, "must be true or false")
            return False
        return value

    def obj(self, value: Any, path: str) -> Optional[Dict[str, Any]]:
        if not isinstance(value, dict):
            self.err(path, "must be an object")
            return None
        return value

    def ident(self, obj: Dict[str, Any], key: str, path: str) -> Optional[str]:
        value = obj.get(key)
        if value is None:
            self.err(path, "is required")
            return None
        if not isinstance(value, str) or not _ID_RE.match(value):
            self.err(path, "must be lowercase letters, digits and _ (max 64)")
            return None
        return value

    # ----- recipe -----------------------------------------------------------

    def parse(self, data: Any) -> Optional[Recipe]:
        if not isinstance(data, dict):
            self.err("", "a recipe must be a JSON object")
            return None
        if data.get("format") != FORMAT:
            self.err("format", f'must be "{FORMAT}"')
            return None
        version = data.get("schema_version")
        if not isinstance(version, int) or isinstance(version, bool) or version < 1:
            self.err("schema_version", "must be a whole number")
            return None
        if version > SCHEMA_VERSION:
            self.err(
                "schema_version",
                f"is {version}, but this integration only knows up to {SCHEMA_VERSION}. Update the integration.",
            )
            return None
        data = migrate(dict(data))

        self.unknown_keys(data, _RECIPE_KEYS, "")
        recipe_id = self.ident(data, "id", "id")
        name = self.string(data, "name", "name")
        description = self.string(data, "description", "description", required=False) or ""
        source_url = self.string(data, "source_url", "source_url", required=False)
        language = self.string(data, "language", "language", required=False)

        estimates = self.parse_estimates(data.get("estimates"))
        default_estimate = data.get("default_estimate")
        if default_estimate is not None and default_estimate not in {e.id for e in estimates}:
            self.err("default_estimate", "must be the id of one of the estimates")

        raw_phases = data.get("phases")
        if not isinstance(raw_phases, list) or not raw_phases:
            self.err("phases", "must be a non-empty list")
            return None
        phases = [self.parse_phase(raw, f"phases[{i}]") for i, raw in enumerate(raw_phases)]
        if self.issues:
            return None
        parsed = tuple(p for p in phases if p is not None)
        self.check_phases(parsed)
        if self.issues or recipe_id is None or name is None:
            return None
        return Recipe(
            id=recipe_id,
            name=name,
            phases=parsed,
            estimates=tuple(estimates),
            default_estimate=default_estimate,
            description=description,
            source_url=source_url,
            language=language,
        )

    def parse_estimates(self, raw: Any) -> List[Estimate]:
        if raw is None:
            return []
        if not isinstance(raw, list):
            self.err("estimates", "must be a list")
            return []
        estimates: List[Estimate] = []
        seen = set()
        for i, item in enumerate(raw):
            path = f"estimates[{i}]"
            obj = self.obj(item, path)
            if obj is None:
                continue
            self.unknown_keys(obj, {"id", "label", "assumed_checkpoint_core"}, path)
            eid = self.ident(obj, "id", f"{path}.id")
            label = self.string(obj, "label", f"{path}.label")
            core = self.number(obj, "assumed_checkpoint_core", f"{path}.assumed_checkpoint_core")
            if eid in seen:
                self.err(f"{path}.id", "is used twice")
            seen.add(eid)
            if eid is not None and label is not None and core is not None:
                estimates.append(Estimate(eid, label, core))
        return estimates

    # ----- one phase --------------------------------------------------------

    def parse_phase(self, raw: Any, path: str) -> Optional[PhaseSpec]:
        obj = self.obj(raw, path)
        if obj is None:
            return None
        self.unknown_keys(obj, _PHASE_KEYS, path)
        before = len(self.issues)

        pid = self.ident(obj, "id", f"{path}.id")
        if pid in RESERVED_PHASE_IDS:
            self.err(f"{path}.id", f'"{pid}" is reserved')
        name = self.string(obj, "name", f"{path}.name")
        oven = self.parse_oven(obj.get("oven", "keep"), f"{path}.oven")

        lead = None
        if "before_start" in obj:
            bs = self.obj(obj["before_start"], f"{path}.before_start")
            if bs is not None:
                self.unknown_keys(bs, {"lead_minutes"}, f"{path}.before_start")
                lead = self.minutes(bs, "lead_minutes", f"{path}.before_start.lead_minutes")
        starts_cook = self.boolean(obj, "starts_cook", f"{path}.starts_cook")

        end, core_end = self.parse_end(obj.get("end", "time"), f"{path}.end")
        duration = self.minutes(obj, "duration_minutes", f"{path}.duration_minutes", required=False)
        nominal = self.minutes(obj, "nominal_minutes", f"{path}.nominal_minutes", required=False)
        deadline = self.minutes(obj, "deadline_minutes", f"{path}.deadline_minutes", required=False)
        on_deadline = None
        if "on_deadline" in obj:
            try:
                on_deadline = OnDeadline(obj["on_deadline"])
            except ValueError:
                self.err(f"{path}.on_deadline", 'must be "next" or "oven_off"')

        action = self.parse_action(obj.get("action"), f"{path}.action") if "action" in obj else None
        expected = self.number(obj, "expected_core_at_end", f"{path}.expected_core_at_end", required=False)
        checkpoint = (
            self.parse_checkpoint(obj["checkpoint"], f"{path}.checkpoint") if "checkpoint" in obj else None
        )
        guard = self.parse_guard(obj["exit_guard"], f"{path}.exit_guard") if "exit_guard" in obj else None
        warning = None
        if "exit_warning" in obj:
            ew = self.obj(obj["exit_warning"], f"{path}.exit_warning")
            if ew is not None:
                self.unknown_keys(ew, {"core_below"}, f"{path}.exit_warning")
                warning = self.number(ew, "core_below", f"{path}.exit_warning.core_below")

        if len(self.issues) > before or pid is None or name is None or end is None:
            return None
        return PhaseSpec(
            id=pid,
            name=name,
            end=end,
            oven=oven,
            duration=duration,
            nominal=nominal,
            lead=lead,
            starts_cook=starts_cook,
            deadline=deadline,
            on_deadline=on_deadline,
            core_end=core_end,
            action=action,
            expected_core_at_end=expected,
            checkpoint=checkpoint,
            exit_guard=guard,
            exit_warning_core_below=warning,
        )

    def parse_oven(self, raw: Any, path: str) -> Optional[OvenSetting]:
        if raw == "keep":
            return None
        if raw == "off":
            return OVEN_OFF
        obj = self.obj(raw, path) if not isinstance(raw, str) else None
        if obj is None:
            if isinstance(raw, str):
                self.err(path, 'must be "keep", "off" or {"temp", "mode"}')
            return None
        self.unknown_keys(obj, {"temp", "mode"}, path)
        temp = self.number(obj, "temp", f"{path}.temp", positive=True)
        if temp is not None and temp > self.max_oven_temp:
            self.err(f"{path}.temp", f"is above the oven limit of {self.max_oven_temp:g} °C")
        mode = obj.get("mode")
        if mode not in (OvenMode.CONVENTIONAL.value, OvenMode.FAN.value):
            # Grill is deliberately not allowed: the user turns the grill on.
            self.err(f"{path}.mode", 'must be "conventional" or "fan"')
            return None
        if temp is None:
            return None
        return OvenSetting(temp, OvenMode(mode))

    def parse_end(self, raw: Any, path: str) -> Tuple[Optional[EndRule], Optional[CoreEnd]]:
        if raw == "time":
            return EndRule.TIME, None
        if raw == "confirm":
            return EndRule.CONFIRM, None
        if isinstance(raw, dict):
            self.unknown_keys(raw, {"core_at_least", "min_minutes", "max_minutes"}, path)
            target = self.number(raw, "core_at_least", f"{path}.core_at_least")
            min_d = self.minutes(raw, "min_minutes", f"{path}.min_minutes", required=False)
            max_d = self.minutes(raw, "max_minutes", f"{path}.max_minutes")
            if target is None or max_d is None:
                return None, None
            min_d = min_d or timedelta(0)
            if min_d > max_d:
                self.err(f"{path}.min_minutes", "must not be more than max_minutes")
            return EndRule.CORE, CoreEnd(target, min_d, max_d)
        self.err(path, 'must be "time", "confirm" or {"core_at_least", "max_minutes"}')
        return None, None

    def parse_action(self, raw: Any, path: str) -> Optional[ActionSpec]:
        obj = self.obj(raw, path)
        if obj is None:
            return None
        self.unknown_keys(obj, {"text", "needs_confirm", "reminder_minutes", "urgent"}, path)
        text = self.string(obj, "text", f"{path}.text")
        needs_confirm = self.boolean(obj, "needs_confirm", f"{path}.needs_confirm")
        reminder = self.minutes(obj, "reminder_minutes", f"{path}.reminder_minutes", required=False)
        urgent = self.boolean(obj, "urgent", f"{path}.urgent")
        if text is None:
            return None
        return ActionSpec(text, needs_confirm, reminder, urgent)

    def parse_checkpoint(self, raw: Any, path: str) -> Optional[CheckpointSpec]:
        obj = self.obj(raw, path)
        if obj is None:
            return None
        self.unknown_keys(
            obj, {"sets_duration_of", "table", "round_minutes", "min_minutes", "max_minutes"}, path
        )
        target = self.ident(obj, "sets_duration_of", f"{path}.sets_duration_of")
        min_d = self.minutes(obj, "min_minutes", f"{path}.min_minutes")
        max_d = self.minutes(obj, "max_minutes", f"{path}.max_minutes")
        round_minutes = obj.get("round_minutes", 0)
        if not isinstance(round_minutes, int) or isinstance(round_minutes, bool) or round_minutes < 0:
            self.err(f"{path}.round_minutes", "must be a whole number, 0 or more")
            round_minutes = 0
        table_raw = obj.get("table")
        table: List[Tuple[float, timedelta]] = []
        if not isinstance(table_raw, list) or len(table_raw) < 2:
            self.err(f"{path}.table", "needs at least two [core, minutes] points")
        else:
            for i, point in enumerate(table_raw):
                ppath = f"{path}.table[{i}]"
                if (
                    not isinstance(point, list)
                    or len(point) != 2
                    or not all(_is_number(v) for v in point)
                    or point[1] <= 0
                ):
                    self.err(ppath, "must be [core °C, minutes > 0]")
                    continue
                table.append((float(point[0]), timedelta(minutes=point[1])))
            cores = [c for c, _ in table]
            if len(cores) == len(table_raw) and any(b <= a for a, b in zip(cores, cores[1:])):
                self.err(f"{path}.table", "must be sorted by core temperature, without repeats")
        if min_d is not None and max_d is not None and min_d > max_d:
            self.err(f"{path}.min_minutes", "must not be more than max_minutes")
        if target is None or min_d is None or max_d is None or len(table) < 2:
            return None
        return CheckpointSpec(target, tuple(table), round_minutes, min_d, max_d)

    def parse_guard(self, raw: Any, path: str) -> Optional[ExitGuard]:
        obj = self.obj(raw, path)
        if obj is None:
            return None
        self.unknown_keys(obj, {"min_core", "extend_minutes", "max_extension_minutes"}, path)
        min_core = self.number(obj, "min_core", f"{path}.min_core")
        extend = self.minutes(obj, "extend_minutes", f"{path}.extend_minutes")
        max_ext = self.minutes(obj, "max_extension_minutes", f"{path}.max_extension_minutes")
        if extend is not None and max_ext is not None and max_ext < extend:
            self.err(f"{path}.max_extension_minutes", "must be at least extend_minutes")
        if min_core is None or extend is None or max_ext is None:
            return None
        return ExitGuard(min_core, extend, max_ext)

    # ----- rules across phases ---------------------------------------------

    def check_phases(self, phases: Tuple[PhaseSpec, ...]) -> None:
        ids = [p.id for p in phases]
        index = {}
        for i, pid in enumerate(ids):
            if pid in index:
                self.err(f"phases[{i}].id", f'"{pid}" is used twice')
            index.setdefault(pid, i)

        # Before-start phases: a prefix, with falling lead times, ending in the
        # phase that starts the cook.
        before = [i for i, p in enumerate(phases) if p.before_start]
        if before != list(range(len(before))):
            for i in before:
                if i >= len(before):
                    self.err(f"phases[{i}].before_start", "before-start phases must come first")
        starters = [i for i, p in enumerate(phases) if p.starts_cook]
        if len(starters) != 1:
            self.err("phases", "exactly one phase must have starts_cook (when the food goes in)")
        elif not before or starters[0] != before[-1]:
            self.err(f"phases[{starters[0]}].starts_cook", "must be on the last before-start phase")
        for a, b in zip(before, before[1:]):
            if phases[b].lead >= phases[a].lead:
                self.err(f"phases[{b}].before_start.lead_minutes", "must be less than the phase before")
        if len(before) == len(phases):
            self.err("phases", "needs at least one phase after the food is in")

        total = timedelta(0)
        for i, p in enumerate(phases):
            path = f"phases[{i}]"
            nxt = phases[i + 1] if i + 1 < len(phases) else None

            if p.before_start:
                if p.starts_cook:
                    if p.end != EndRule.CONFIRM:
                        self.err(f"{path}.end", 'must be "confirm" on the phase that starts the cook')
                elif p.end != EndRule.TIME:
                    self.err(f"{path}.end", 'must be "time" on a before-start phase')
                if p.duration is not None:
                    self.err(f"{path}.duration_minutes", "is not used on a before-start phase (the lead times set it)")
                for field, value in (("checkpoint", p.checkpoint), ("exit_guard", p.exit_guard),
                                     ("exit_warning", p.exit_warning_core_below)):
                    if value is not None:
                        self.err(f"{path}.{field}", "is not allowed on a before-start phase")

            if p.end == EndRule.TIME and not p.before_start:
                if p.duration is None:
                    self.err(f"{path}.duration_minutes", "is required for a timed phase")
                else:
                    total += p.duration
            if p.end in (EndRule.CONFIRM, EndRule.CORE) and p.nominal is None:
                self.err(f"{path}.nominal_minutes", "is required (used for planning)")
            if p.end != EndRule.TIME and p.duration is not None:
                self.err(f"{path}.duration_minutes", "is only for timed phases; use nominal_minutes")

            # Deadlines: a phase that waits for the user with the oven on must have one.
            oven_maybe_on = p.oven is None or p.oven.heats
            if p.end == EndRule.CONFIRM:
                if oven_maybe_on and (p.deadline is None or p.on_deadline is None):
                    self.err(
                        f"{path}.deadline_minutes",
                        "a phase that waits for a confirm with the oven on needs deadline_minutes and on_deadline",
                    )
                if p.on_deadline == OnDeadline.NEXT and oven_maybe_on and (
                    nxt is None or nxt.oven is None or nxt.oven.heats
                ):
                    self.err(f"{path}.on_deadline", '"next" needs a next phase that turns the oven off')
                if p.on_deadline == OnDeadline.NEXT and p.starts_cook:
                    self.err(f"{path}.on_deadline", '"next" would start the cook without the user; use "oven_off"')
                if p.deadline is not None:
                    total += p.deadline if not p.before_start else timedelta(0)
                elif p.nominal is not None and not p.before_start:
                    total += p.nominal
            elif p.deadline is not None or p.on_deadline is not None:
                self.err(f"{path}.deadline_minutes", "is only for phases that end on a confirm")

            if p.end == EndRule.CORE and p.core_end is not None:
                if p.before_start:
                    self.err(f"{path}.end", "a before-start phase cannot end on the core")
                if p.oven is not None and p.oven.heats and p.core_end.target >= p.oven.temp:
                    self.err(f"{path}.end.core_at_least", "must be below the phase's oven temperature")
                total += p.core_end.max_duration

            if p.checkpoint is not None:
                target = p.checkpoint.sets_duration_of
                if p.end != EndRule.TIME:
                    self.err(f"{path}.checkpoint", "only works on a timed phase")
                if target not in index:
                    self.err(f"{path}.checkpoint.sets_duration_of", f'no phase "{target}"')
                elif index[target] <= i:
                    self.err(f"{path}.checkpoint.sets_duration_of", "must be a later phase")
                elif phases[index[target]].end != EndRule.TIME:
                    self.err(f"{path}.checkpoint.sets_duration_of", "must be a timed phase")
                else:
                    tp = phases[index[target]]
                    if tp.duration is not None:
                        total += max(timedelta(0), p.checkpoint.max_duration - tp.duration)
            if p.exit_guard is not None:
                if p.end != EndRule.TIME:
                    self.err(f"{path}.exit_guard", "only works on a timed phase")
                total += p.exit_guard.max_extension
            if p.exit_warning_core_below is not None and p.end != EndRule.TIME:
                self.err(f"{path}.exit_warning", "only works on a timed phase")

        last = phases[-1]
        if last.oven is None or last.oven.heats:
            self.err(f"phases[{len(phases) - 1}].oven", 'the last phase must turn the oven "off"')
        if total > MAX_TOTAL:
            self.err("phases", "the phases can add up to more than 24 hours")
        if before and phases[before[0]].lead > MAX_TOTAL:
            self.err(f"phases[{before[0]}].before_start.lead_minutes", "must be at most 24 hours")
