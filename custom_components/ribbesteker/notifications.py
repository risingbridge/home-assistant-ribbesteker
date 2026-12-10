"""Turns engine outputs into notifications. English texts for now (PLAN.md §8).

Companion-app targets (``notify.mobile_app_*``) get action buttons: "Done" on a
step and "Oven set" on an oven change. The coordinator handles the presses. When a
step is done, its notification is cleared on the phone too.
"""

from __future__ import annotations

import logging
from typing import Any, Mapping

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .const import ACTION_DONE, ACTION_OVEN_SET, ACTION_READING, CONF_NOTIFY, CONF_PERSISTENT, DOMAIN
from .core.engine import Alert, Event, EventKind, SetOven
from .core.probes import ProbeStatus
from .core.recipe import OvenMode, Recipe, Settings

_LOGGER = logging.getLogger(__name__)

TAG_ACTION = f"{DOMAIN}_action"
TAG_OVEN = f"{DOMAIN}_oven"
TAG_CHECKPOINT = f"{DOMAIN}_checkpoint"
TAG_DONE = f"{DOMAIN}_done"
TAG_READING = f"{DOMAIN}_reading"
ALL_TAGS = (TAG_ACTION, TAG_OVEN, TAG_CHECKPOINT, TAG_DONE, TAG_READING) + tuple(
    f"{DOMAIN}_alert_{alert.value}" for alert in Alert
)
MOBILE_APP = "mobile_app_"

MODE_TEXT = {
    OvenMode.CONVENTIONAL: "top and bottom heat",
    OvenMode.FAN: "fan",
}


def oven_text(command: SetOven) -> str:
    """The instruction for a manual oven, e.g. "Set the oven to 90 °C, fan."."""
    if command.mode == OvenMode.OFF or command.temp is None:
        return "Turn the oven off."
    return f"Set the oven to {command.temp:g} °C, {MODE_TEXT[command.mode]}."


def _minutes_text(minutes: float) -> str:
    minutes = round(minutes)
    hours, rest = divmod(minutes, 60)
    if hours and rest:
        return f"{hours} h {rest} min"
    if hours:
        return f"{hours} h"
    return f"{rest} min"


def reading_text(phase: str, at: Any) -> str:
    """Asks for a hand reading of the core (a manual probe)."""
    when = f" at {dt_util.as_local(at).strftime('%H:%M')}" if at is not None else ""
    return f"Read the core temperature and enter it. The end of {phase}{when} uses it."


def _core(value: Any) -> str:
    return f"{value:.1f} °C" if isinstance(value, (int, float)) else "unknown"


def alert_text(event: Event, recipe: Recipe | None, settings: Settings) -> str:
    phase = _phase_name(recipe, event.phase)
    data = event.data
    match event.alert:
        case Alert.PROBE_STALE:
            minutes = settings.probe_stale_after.total_seconds() / 60
            return f"No reading from the core thermometer for {minutes:g} min. Check the probe."
        case Alert.PROBE_IMPLAUSIBLE:
            return "The core reading looks wrong. Is the probe touching bone, or out in the air?"
        case Alert.CORE_BEHIND:
            return f"The core is behind the recipe, so {phase} has been extended."
        case Alert.PROBE_MOVED:
            return (
                "The core temperature dropped suddenly. "
                "Is the probe back in the thickest part of the meat?"
            )
        case Alert.CHECKPOINT_NO_PROBE:
            return f"No core reading at the end of {phase}; the plan uses your estimate."
        case Alert.CORE_LOW_AT_EXIT:
            return f"The core is only {_core(data.get('core'))} at the end of {phase}."
        case Alert.DEADLINE_PASSED:
            return f"Nobody confirmed {phase} in time, so the oven has been turned off."
        case Alert.CORE_TARGET_NOT_REACHED:
            return (
                f"The core did not reach {_core(data.get('target'))} in time "
                f"({_core(data.get('core'))}); moving on."
            )
    return f"Problem: {event.alert}"


def _phase_name(recipe: Recipe | None, phase: str) -> str:
    if recipe is not None and recipe.has_phase(phase):
        return recipe.phase(phase).name
    return phase


class Notifier:
    """Sends to the chosen notify services and, if wanted, a persistent notification."""

    def __init__(self, hass: HomeAssistant, data: Mapping[str, Any]) -> None:
        self._hass = hass
        self._services: list[str] = [
            s.removeprefix("notify.") for s in data.get(CONF_NOTIFY, []) if s
        ]
        self._persistent: bool = data.get(CONF_PERSISTENT, True)
        self.prefix = ""  # "Dry run: " during a dry run
        self._reading_out = False  # a "Core temperature" request is showing

    def reading_done(self) -> None:
        """Clear the request for a hand reading, if one is showing."""
        if self._reading_out:
            self._reading_out = False
            self.dismiss(TAG_READING)

    def oven(self, command: SetOven, recipe: Recipe | None) -> None:
        self.send(_title(recipe, "Oven"), oven_text(command), TAG_OVEN, OVEN_SET_BUTTON)

    def oven_failed(self, command: SetOven, error: str, recipe: Recipe | None) -> None:
        self.send(
            _title(recipe, "Oven"),
            f"The oven did not follow ({error}). Please do it by hand: {oven_text(command)}",
            TAG_OVEN,
            OVEN_SET_BUTTON,
        )

    def oven_done(self) -> None:
        self.dismiss(TAG_OVEN)

    def probe_trouble(
        self, entity: str, name: str, status: ProbeStatus, recipe: Recipe | None
    ) -> None:
        """One of several probes is set aside; the cook goes on with the others."""
        text = PROBE_TEXT[status]
        end = "" if text.endswith("?") else "."
        self.send(
            _title(recipe, "Probe"),
            f"{name} {text}{end} The cook goes on with the other probes.",
            _probe_tag(entity),
        )

    def probe_back(self, entity: str) -> None:
        self.dismiss(_probe_tag(entity))

    def event(self, event: Event, recipe: Recipe | None, settings: Settings) -> None:
        phase = _phase_name(recipe, event.phase)
        data = event.data
        match event.kind:
            case EventKind.ACTION_REQUIRED:
                self.send(_title(recipe, phase), event.action or phase, TAG_ACTION, _done(event.phase))
            case EventKind.REMINDER:
                self.send(
                    _title(recipe, phase), f"Reminder: {event.action}", TAG_ACTION, _done(event.phase)
                )
            case EventKind.ACTION_CONFIRMED:
                self.dismiss(TAG_ACTION)
            case EventKind.PHASE_ENTERED:
                self.reading_done()  # a request is for one phase end
            case EventKind.READING_NEEDED:
                self._reading_out = True
                self.send(
                    _title(recipe, "Core temperature"),
                    reading_text(phase, data.get("at")),
                    TAG_READING,
                    READING_BUTTON,
                )
            case EventKind.ALERT:
                tag = f"{DOMAIN}_alert_{event.alert.value if event.alert else 'unknown'}"
                self.send(_title(recipe, "Problem"), alert_text(event, recipe, settings), tag)
            case EventKind.ALERT_CLEARED:
                if event.alert is not None:
                    self.dismiss(f"{DOMAIN}_alert_{event.alert.value}")
            case EventKind.CHECKPOINT:
                target = _phase_name(recipe, str(data.get("sets_duration_of", "")))
                minutes = data.get("minutes")
                length = _minutes_text(minutes) if isinstance(minutes, (int, float)) else "?"
                self.send(
                    _title(recipe, "Checkpoint"),
                    f"The core is {_core(data.get('core'))}. {target} will take {length}.",
                    TAG_CHECKPOINT,
                )
            case EventKind.PHASE_EXTENDED if not data.get("manual"):
                self.send(
                    _title(recipe, phase),
                    f"{phase} extended by {_minutes_text(data.get('minutes', 0))}: "
                    f"the core is only {_core(data.get('core'))}.",
                    TAG_CHECKPOINT,
                )
            case EventKind.FINISHED:
                self.dismiss(TAG_ACTION)
                self.send(_title(recipe, "Ready"), "Ready to serve. Enjoy!", TAG_DONE)
            case EventKind.ABORTED:
                self.dismiss(TAG_ACTION)
                self.send(_title(recipe, "Aborted"), "The cook was aborted.", TAG_DONE)

    def send(
        self, title: str, message: str, tag: str, actions: list[dict[str, str]] | None = None
    ) -> None:
        title = self.prefix + title
        if self._persistent:
            persistent_notification.async_create(self._hass, message, title, tag)
        for service in self._services:
            data: dict[str, Any] = {"tag": tag}
            if actions and service.startswith(MOBILE_APP):
                data["actions"] = actions
            self._hass.async_create_task(
                self._call(service, {"title": title, "message": message, "data": data}),
                f"{DOMAIN} notify {service}",
            )

    def dismiss(self, tag: str) -> None:
        if self._persistent:
            persistent_notification.async_dismiss(self._hass, tag)
        for service in self._services:
            if service.startswith(MOBILE_APP):
                self._hass.async_create_task(
                    self._call(service, {"message": "clear_notification", "data": {"tag": tag}}),
                    f"{DOMAIN} clear {service}",
                )

    def dismiss_all(self) -> None:
        for tag in ALL_TAGS:
            self.dismiss(tag)

    async def _call(self, service: str, data: dict[str, Any]) -> None:
        try:
            await self._hass.services.async_call("notify", service, data, blocking=True)
        except Exception:  # a broken notify target must never stop the cook
            _LOGGER.exception("Could not send a notification with notify.%s", service)


PROBE_TEXT = {
    ProbeStatus.NO_READING: "has stopped reporting",
    ProbeStatus.IMPLAUSIBLE: "shows a temperature that cannot be right",
    ProbeStatus.MOVED: "dropped suddenly, as if it was pulled out",
    ProbeStatus.NOT_RISING: "is not warming up like the others. Is it in the meat?",
}


OVEN_SET_BUTTON = [{"action": ACTION_OVEN_SET, "title": "Oven set"}]
READING_BUTTON = [
    {
        "action": ACTION_READING,
        "title": "Enter reading",
        "behavior": "textInput",
        "textInputButtonTitle": "Save",
        "textInputPlaceholder": "°C",
    }
]


def _done(phase: str) -> list[dict[str, str]]:
    return [{"action": f"{ACTION_DONE}:{phase}", "title": "Done"}]


def _probe_tag(entity: str) -> str:
    return f"{DOMAIN}_probe_{entity.replace('.', '_')}"


def _title(recipe: Recipe | None, what: str) -> str:
    name = recipe.name if recipe is not None else "Ribbesteker"
    return f"{name}: {what}"
