"""The sidebar panel for recipes (PLAN.md §9.6). Admin-only for now.

The panel is a single JS module, built from ``frontend/`` at the repository root into
``frontend/dist/ribbesteker-panel.js`` here, and committed, so installing needs no build.
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from homeassistant.components import panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

PANEL_URL_PATH = "ribbesteker"
STATIC_URL = "/ribbesteker_static"
DIST = Path(__file__).parent / "frontend" / "dist"
PANEL_JS = "ribbesteker-panel.js"
WEB_COMPONENT = "ribbesteker-panel"


def _version() -> str | None:
    """A short hash of the built file, so browsers load a new build at once."""
    path = DIST / PANEL_JS
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


async def async_register_panel(hass: HomeAssistant) -> None:
    if "frontend" not in hass.config.components:
        # No frontend (as in the tests): nothing to show the panel in.
        return
    version = await hass.async_add_executor_job(_version)
    if version is None:
        _LOGGER.warning("The recipe panel is not built (%s is missing)", DIST / PANEL_JS)
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(DIST), cache_headers=True)]
    )
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=WEB_COMPONENT,
        sidebar_title="Ribbesteker",
        sidebar_icon="mdi:chef-hat",
        module_url=f"{STATIC_URL}/{PANEL_JS}?v={version}",
        require_admin=True,
    )
