# Ribbesteker

A Home Assistant integration (work in progress) that guides NRK's
[langtidsstekt ribbe](https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509): it follows
the recipe's timeline with a meat thermometer, tells you when to act, and sets the oven
if it is connected to Home Assistant.

See [PLAN.md](PLAN.md) for the design and milestones.

## Status

Milestone 1 is done: the cooking logic in `custom_components/ribbesteker/core/`, which
does not depend on Home Assistant. The Home Assistant integration itself comes in
milestone 2.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install pytest
.venv/bin/pytest
```

Simulate a cook:

```bash
.venv/bin/python scripts/simulate.py --rib thick --guess normal
.venv/bin/python scripts/simulate.py --now 08:30 --start 10:00 --events
```
