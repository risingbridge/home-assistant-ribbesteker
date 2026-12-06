# Ribbesteker

A Home Assistant integration (work in progress) that guides NRK's
[langtidsstekt ribbe](https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509): it follows
the recipe's timeline with a meat thermometer, tells you when to act, and sets the oven
if it is connected to Home Assistant.

See [PLAN.md](PLAN.md) for the design and milestones.

## Status

Milestones 1–3 are built: the cooking logic in `custom_components/ribbesteker/core/`,
which does not depend on Home Assistant, runs any recipe written as JSON (the NRK ribbe is
the built-in one), and the Home Assistant integration follows a cook with a probe and
tells you what to set the oven to. Automatic oven control comes in milestone 4.

## Trying it in Home Assistant

1. Copy or symlink `custom_components/ribbesteker` into your config's `custom_components/`
   and restart Home Assistant.
2. No probe at hand? Add `dashboards/fake_kitchen.yaml` as a package for a slider-driven
   `sensor.fake_probe`.
3. Settings → Devices & services → Add integration → Ribbesteker. Pick the probe and your
   phone's notify service.
4. Add `dashboards/ribbe.yaml` as a dashboard (the file says how).

Automations can trigger on `sensor.ribbe_status` (idle, scheduled, preparing, cooking,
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
