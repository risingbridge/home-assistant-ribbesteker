"""The sidebar panel registration. The panel itself is tested with vitest in frontend/."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.core import HomeAssistant

from custom_components.ribbesteker import panel


async def test_no_frontend_no_panel(hass: HomeAssistant) -> None:
    with patch.object(panel.panel_custom, "async_register_panel", AsyncMock()) as register:
        await panel.async_register_panel(hass)
    register.assert_not_called()


async def test_registers_the_built_panel(hass: HomeAssistant) -> None:
    hass.config.components.add("frontend")
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    with patch.object(panel.panel_custom, "async_register_panel", AsyncMock()) as register:
        await panel.async_register_panel(hass)

    (paths,), _ = hass.http.async_register_static_paths.call_args
    assert paths[0].url_path == panel.STATIC_URL
    assert (panel.DIST / panel.PANEL_JS).is_file()  # the build is committed

    kwargs = register.call_args.kwargs
    assert kwargs["frontend_url_path"] == "ribbesteker"
    assert kwargs["webcomponent_name"] == "ribbesteker-panel"
    assert kwargs["require_admin"] is True
    # A new build gets a new URL, so browsers do not keep the old one.
    assert kwargs["module_url"] == f"{panel.STATIC_URL}/{panel.PANEL_JS}?v={panel._version()}"


async def test_missing_build_is_a_warning(hass: HomeAssistant, tmp_path, caplog) -> None:
    hass.config.components.add("frontend")
    with (
        patch.object(panel, "DIST", tmp_path),
        patch.object(panel.panel_custom, "async_register_panel", AsyncMock()) as register,
    ):
        await panel.async_register_panel(hass)
    register.assert_not_called()
    assert "not built" in caplog.text
