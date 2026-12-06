# CLAUDE.md

Home Assistant custom integration that guides NRK's *langtidsstekt ribbe*
(https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509): it follows the recipe's
timeline with a meat thermometer and sets the oven through user-chosen entities.

**Read [PLAN.md](PLAN.md) first.** It holds the design, the decisions and the
milestones, including which one is done. Keep it up to date when a decision changes.

## Setup and commands

- The system `python3` on this Mac is 3.9. Do not use it. The venv is built with uv on
  Python 3.14:
  ```bash
  uv venv --python 3.14 .venv
  uv pip install --python .venv/bin/python -r pyproject.toml --extra test
  ```
  Do not install the project itself (`-e .`): Home Assistant's loader breaks on the
  editable install's path hook in `custom_components`.
- Tests: `.venv/bin/pytest`. It runs in asyncio "auto" mode, as the Home Assistant
  test plugin expects. `tests/ha/` holds the Home Assistant tests (config flow, a cook
  through the entities, websocket API); the rest test `core/` without Home Assistant.
- Panel (`frontend/`, Lit + TypeScript + Vite): `cd frontend && npm install`, then
  `npm test` (vitest) and `npm run build`. The build goes to
  `custom_components/ribbesteker/frontend/dist/` and is committed: rebuild after every
  change to `frontend/src/`. Use HA's theme variables, not HA's internal `ha-*` elements.
- Simulate a cook: `.venv/bin/python scripts/simulate.py --rib thick --estimate normal --events`
  (`--recipe file.json` for another recipe)

## Rules that must not break

- **Nothing in `custom_components/ribbesteker/core/` imports Home Assistant.** All HA
  glue goes outside `core/`.
- **The engine never reads the clock.** Every call takes `now` and returns outputs
  (`SetOven` and `Event`). This keeps a whole cook testable in milliseconds.
- **In the HA layer, read the time through `coordinator.now()`**, never `dt_util.utcnow()`
  directly: during a dry run (`dry_run.py`) the cook's clock runs faster than real time.
- **Never set the oven above 210 °C (`MAX_OVEN_TEMP`), and never set grill.** `OvenMode`
  has no grill value on purpose: the user turns the grill on. Tests check both.
- **No brand-specific oven code.** The oven is driven only through entities, or a script,
  that the user picks.
- **Oven commands are never repeated.** When the engine catches up several phases at
  once, it sends only the last oven command, and only if it changed.
- **Recipes are data.** No recipe-specific code in the engine: a new behaviour becomes a
  phase rule in `core/recipe.py`, parsed and validated in `core/recipe_schema.py`. The
  validator's safety rules (PLAN.md §9.3) apply to every recipe, built-in or imported.
- Every behaviour change in `core/` comes with a test. The simulation tests and the
  golden test (`tests/test_golden.py`, M1 results the built-in recipe must reproduce)
  must still pass. Never re-record `tests/golden/` to make a test pass.

## Recipe facts and assumptions

The built-in recipe is `custom_components/ribbesteker/recipes/nrk_langtidsstekt_ribbe.json`.
Where the NRK recipe is silent, these are the assumptions made:
- The fan stays on after 11:00 (the 110, 150 and 210 °C stages).
- "Ready" means the end of the 10-minute rest.

Do not change the recipe's temperatures or times without the user's say-so.

## Way of working

- Personal project. Commit straight to `main`; push to `origin`, the user's own Git
  server. Commit only when the user asks.
- Commit messages: a short summary line, then a bullet list of what changed.
- The user writes in English. Notification texts for the user may later be Norwegian
  (still open in PLAN.md).
