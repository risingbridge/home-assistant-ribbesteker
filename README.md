# Ribbesteker

A Home Assistant integration (work in progress) that guides NRK's
[langtidsstekt ribbe](https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509): it follows
the recipe's timeline with a meat thermometer, tells you when to act, and sets the oven
if it is connected to Home Assistant.

See [PLAN.md](PLAN.md) for the design and milestones.

## Status

Milestones 1–6 are built: the cooking logic in `custom_components/ribbesteker/core/`,
which does not depend on Home Assistant, runs any recipe written as JSON (the NRK ribbe is
the built-in one), and the Home Assistant integration follows a cook with a probe. It
sets the oven through the entities of your oven integration (or a script), checks that
the oven followed, and falls back to telling you what to set. It has been tested against
a fake oven, not yet a real one. A sidebar panel, Ribbesteker (for admins), lists the
recipes and lets you duplicate, edit, import, export and preview them in a simulated
cook. Its Cook tab follows the cook live, with a chart and the step buttons. A dry run
(`ribbesteker.dry_run`, or the Cook tab) runs a whole cook at 60× speed with a simulated
probe, to try the steps, notifications and automations before the day.

## Installing

### With HACS

[![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=risingbridge&repository=home-assistant-ribbesteker&category=integration)

1. In HACS, open ⋮ → **Custom repositories**, add
   `https://github.com/risingbridge/home-assistant-ribbesteker` with the type
   **Integration** (or use the button above).
2. Find **Ribbesteker** in HACS, download it, and restart Home Assistant.
3. Settings → Devices & services → Add integration → Ribbesteker.

Updates show up in HACS like those of any other integration. Restart Home Assistant after
an update; the sidebar panel is only reloaded on a restart.

Needs Home Assistant 2026.10 or later.

### By hand

Copy `custom_components/ribbesteker` into your config's `custom_components/` and restart
Home Assistant.

## Trying it in Home Assistant

1. Install it (above).
2. No probe or oven at hand? Add `dashboards/fake_kitchen.yaml` as a package for a
   slider-driven `sensor.fake_probe` and a fake oven of helpers (the file says how to
   set them up).
3. Settings → Devices & services → Add integration → Ribbesteker. Pick the probe, your
   phone's notify service, and the oven: manual, its entities, or a script.
   With more probes in the same piece of meat, add them too: the coldest one counts as
   the core, and one that is pulled out or stops reporting is set aside. If one shows a
   wrong temperature anyway (some keep sending their last value when unplugged), press
   Ignore next to it in the Cook tab.
   A thermometer that is not connected works too: make a number helper
   (`input_number`), pick it as the probe and tick "I enter the readings by hand". You
   are asked for a reading ten minutes before a step that uses one, and enter it in the
   Cook tab or as a reply to the phone notification.
4. Add `dashboards/ribbe.yaml` as a dashboard (the file says how).
   To build your own, see [docs/dashboards.md](docs/dashboards.md): every entity,
   attribute and service, ready-made cards, and a complete kitchen dashboard.

Phone notifications (`notify.mobile_app_*`) get Done and Oven set buttons. For a light
that shows the cook, import the blueprint
`blueprints/automation/ribbesteker/status_light.yaml` (Settings → Automations →
Blueprints → Import, or copy it into your config's `blueprints/automation/`).

Automations can also trigger on `sensor.ribbe_status` (idle, scheduled, preparing, cooking,
attention, problem, resting, done, aborted) or on the `ribbesteker_step` event.

## Development

Needs [uv](https://docs.astral.sh/uv/) and Python 3.13 or newer.

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -r pyproject.toml --extra test
.venv/bin/pytest
```

Simulate a cook:

```bash
.venv/bin/python scripts/simulate.py --rib thick --estimate normal
.venv/bin/python scripts/simulate.py --now 08:30 --start 10:00 --events
```

The recipe panel's source is in `frontend/` (Lit and TypeScript). The built file,
`custom_components/ribbesteker/frontend/dist/ribbesteker-panel.js`, is committed, so
rebuild it after changing the source:

```bash
cd frontend && npm install
npm test
npm run build
```

## License

MIT, see [LICENSE](LICENSE).
