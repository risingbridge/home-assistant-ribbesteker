# Ribbesteker

A Home Assistant integration (work in progress) that guides NRK's
[langtidsstekt ribbe](https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509): it follows
the recipe's timeline with a meat thermometer, tells you when to act, and sets the oven
if it is connected to Home Assistant.

See [PLAN.md](PLAN.md) for the design and milestones.

## Status

Milestones 1 and 2 are done: the cooking logic in `custom_components/ribbesteker/core/`,
which does not depend on Home Assistant, runs any recipe written as JSON. The NRK ribbe is
the built-in recipe, in `custom_components/ribbesteker/recipes/`. The Home Assistant
integration itself comes in milestone 3.

## Development

Needs [uv](https://docs.astral.sh/uv/) and Python 3.13 or newer.

```bash
uv venv --python 3.14 .venv
uv pip install --python .venv/bin/python -e ".[test]"
.venv/bin/pytest
```

Simulate a cook:

```bash
.venv/bin/python scripts/simulate.py --rib thick --estimate normal
.venv/bin/python scripts/simulate.py --now 08:30 --start 10:00 --events
```
