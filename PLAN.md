# Ribbesteker: plan for a Home Assistant integration

A Home Assistant custom integration that walks you through NRK's *langtidsstekt ribbe*
(Øyvind Hjelle, "Ribba – grad for grad"). It reads a meat thermometer, follows the
recipe's timeline and core-temperature targets, tells you when to act, and, if the
oven is connected to HA, sets the oven temperature itself.

Source: https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509

---

## 1. The recipe as a state machine

This section describes the NRK ribbe, which becomes the built-in recipe. §9 turns
recipes into data that can be loaded, edited, imported and exported.

Reference rib: ~3 kg, 5–7 cm thick, with bone. Serve time in the recipe: 17:00.

| # | Phase | Clock (ref.) | Oven | Duration | Core target at end | You do |
|---|-------|-------------|------|----------|-------------------|--------|
| P0 | Salting | 1–2 days before | – | 24–48 h | – | Rinse, salt (30 g), pepper, optional fennel; skin side down, fridge |
| P1 | Tempering | 09:00 | off (or preheat 170) | 45 min | – | Take the rib out of the fridge |
| P2 | Scald and set up | 09:45 | preheat 170 °C, no fan | 15 min | – | Pour 1.2 l boiling salted water over the skin, rib skin side down in the water, garlic and rosemary on the meat side, insert the probe |
| P3 | Stage 1: render | 10:00 | **170 °C, no fan** | **60 min (fixed)** | ~70 °C | – |
| P4 | Stage 2: slow | 11:00 | **90 °C, fan** | **~4 h (adjusted)** | ~85 °C | Skin side up, raise it on a "bridge" (bowl or ball of foil), put the probe back in |
| P5 | Stage 3 | 15:00 | **110 °C** | 60 min | ~90–92 °C | Add carrot, parsley root or celeriac, and onion |
| P6 | Stage 4 | 16:00 | **150 °C** | 30 min | ~96 °C | – |
| P7 | Stage 5 | 16:30 | **210 °C** | 15 min | – | Watch it, so it does not burn |
| P8 | Grill ("poff") | 16:45 | **grill** | ~5 min, by eye | – | Watch the crackling (svor) closely |
| P9 | Resting | 16:50 | off | 10 min | – | Take it out |
| P10 | Serve | 17:00 | – | – | – | 🎄 |

### Adapting to thickness: the hour-one checkpoint
The recipe's main lever is **the core temperature after 60 min at 170 °C**. It sets how
long Stage 2 runs:

| Core at 60 min | Rib | Stage 2 at 90 °C | Total |
|---|---|---|---|
| ~80 °C | thin (2–4 cm) | ~3 h | ~6 h |
| ~70 °C | normal (5–7 cm) | ~4 h | ~7 h |
| ~50 °C | thick (8–9 cm) | ~5–6 h | ~8 h |

Implementation: piecewise-linear interpolation between these points, clamped to
2.5–6.5 h. The breakpoints are part of the recipe (§9), so a copy of the recipe can be
tuned after the first Christmas.

### Timing is counted forward from a start time
The timeline is counted **forward from the start time**, which is when the rib goes into
the oven at 170 °C (the start of P3). The user starts the cook in one of two ways:
- **Start now:** a button or service at the moment the rib goes in.
- **Scheduled start:** set `datetime.ribbe_start_time`. The integration then sends
  reminders before it (take the rib out at −60 min, preheat and scald at −15 min). It
  starts the clock at the start time, once the user has confirmed that the rib is in.

From there:
- P3 is a fixed 60 min.
- The length of P4 is set by the checkpoint after hour one. Before that, the
  `select.ribbe_thickness` guess is used.
- P5–P10 follow, about 2 h in all.

`sensor.ribbe_predicted_finish` shows the result, and it moves when the checkpoint
changes the length of P4.

### Transition rules (time first, core temperature as a guard)
The recipe is time-driven, with the core temperatures as checkpoints. So:
- **Time** starts each transition.
- **Core temperature** is a guard and drives predictions:
  - End of Stage 2: move on at the planned time, but only if core ≥ ~83 °C. If core is
    lower, extend (up to a max) and warn. If core reaches 85 °C much earlier than planned,
    keep holding at 90 °C until the planned time. That is safe, and the predicted finish
    does not move.
  - Before Stage 5 (210 °C): expect core ≥ ~90 °C, otherwise warn.
- **Manual steps** (flip and bridge, vegetables, grill) raise an "action required" flag
  and fire a notification. The oven change happens on schedule anyway (configurable:
  `wait_for_confirm`), because a few minutes' delay with the door open does not matter.
- **The integration never turns on the grill (a fixed rule, not an option).** At P8 the
  oven stays at 210 °C and the engine sends a loud notification: "Turn on the grill and
  watch the crackling". The user switches to grill at the oven and presses "Crackling
  done" (`confirm_step`), which starts P9. P9 then switches the oven off, which also turns
  off the grill. Without a confirm, the engine reminds every 2 min. After a max time
  (default 15 min) it switches the oven **off**. Switching off is the safe direction.

---

## 2. Architecture

```
custom_components/ribbesteker/
  manifest.json          # domain, version, iot_class: calculated, config_flow: true
  __init__.py            # setup/unload of config entry, create the coordinator
  const.py
  config_flow.py         # + options flow
  core/                  # PURE, no HA imports (done in M1)
    recipe.py            # the recipe model (phases and their rules) and installation Settings
    engine.py            # state machine, timing, checkpoint adjustment, alerts, timeline, persistence
    predictor.py         # probe tracking: staleness, probe moved, rate (°C/h), ETA
    probes.py            # several probes combined into one core temperature
    simulator.py         # oven + rib thermal model and a runner (tests, CLI, later the dry run)
    recipe_schema.py     # parse, validate, migrate and serialise recipe JSON (done in M2)
    builtin.py           # loads the built-in recipes
  recipes/               # built-in recipes, read-only: nrk_langtidsstekt_ribbe.json (done in M2)
  recipe_store.py        # (§9) the user's recipes in HA storage
  websocket_api.py       # (§9) recipes: list/get/save/…/simulate; cook: subscribe/select/oven_control
  cook_view.py           # (M6) the cook as the panel's Cook tab sees it
  dry_run.py             # (M6) the dry run's fast clock and simulated food and oven
  panel.py               # (§9) registers the sidebar panel and serves its JS
  frontend/dist/ribbesteker-panel.js   # (§9) built panel, committed so install needs no build
  coordinator.py         # HA glue: listen to the probe, timers, persistence, events
  oven.py                # OvenController: drives the oven through the entities the user picked
  sensor.py  binary_sensor.py  button.py  select.py  switch.py  datetime.py
  services.yaml
  strings.json
  translations/en.json, nb.json
frontend/                # (§9) panel source: Lit + TypeScript, built with Vite, vitest tests
blueprints/automation/ribbesteker/status_light.yaml   # (M6) status light blueprint
dashboards/ribbe.yaml    # the cook dashboard; fake_kitchen.yaml: a fake probe and oven
scripts/simulate.py      # CLI: simulate a cook and print the timeline
tests/
  test_recipe.py  test_recipe_schema.py  test_predictor.py  test_engine.py
  test_simulation.py  test_golden.py  golden/m1_simulations.json   # M1–M2, no HA
  ha/                    # M3–M6, pytest-homeassistant-custom-component: config flow, cook,
                         #   oven, websocket, panel registration, dry run, phone
                         #   buttons, the blueprint
```

**Main design rule:** nothing in `core/` imports Home Assistant, and the engine never
reads the clock. Every call (`start`, `confirm`, `skip`, `extend`, `abort`,
`update_probe`, `tick`) takes `now` and returns outputs: at most one `SetOven` command
and a list of `Event`s. `next_wakeup(now)` says when to call `tick` next, and `snapshot(now)`
gives everything the entities show. That makes the whole 7-hour cook testable in
milliseconds and lets us run a "simulate at 60× speed" mode.

### Oven control: entity-based, no brand-specific code
The integration does not know about any brand. In the config flow **the user picks the
entities that make up the oven**. That means an Electrolux oven through a HACS
integration, an ESPHome oven you built yourself, or anything else that exposes entities
all work the same way. Every role except the setpoint is optional:

| Role | Allowed domains | Use |
|---|---|---|
| **Setpoint** (required for auto control) | `number`, `input_number`, `climate`, `water_heater` | Sets the target temperature. For `climate`/`water_heater` the code calls `set_temperature` |
| **Mode** | `select`, `input_select` | Picks the heating program |
| **Power / start** | `switch`, `input_boolean`, `climate`, `water_heater`, or start and stop `button`/`input_button` | Turns the oven on or off. A start button is only pressed when the oven was off |
| **Oven temperature** | `sensor` | The actual temperature, shown next to the target (not used for checks yet) |
| **Remote ready** | `binary_sensor` | Optional. Commands are only sent while it is on (Electrolux and others have "remote control enabled") |

**Mode mapping:** the engine only uses 3 modes: `conventional` (top and bottom heat, no
fan), `fan` (fan oven) and `off`. In the options flow the user maps each mode to an
option of the chosen select entity. The step lists the select entity's own `options`, so
it is a dropdown, not free text. Grill is never mapped (see §1).

**Order of commands:** program → temperature → start. The order and delays (e.g. 2 s)
are configurable, because some ovens reset the temperature when the program changes.

**Escape hatch: a script.** Instead of entity roles, the user can pick a `script.*`
that is called with `temperature` and `mode` as variables. That covers ovens that need
odd service calls without adding code to the integration.

**"Manual" is a real mode:** with no oven set up, the engine sends only notifications
("Set the oven to 90 °C with fan"), and everything else works the same.

**Read-back:** after every command, wait (configurable, default 60 s, since cloud-based
integrations can be slow) and check the setpoint, program and, if available, the oven
temperature trend. On mismatch: retry once, then raise "action required" and treat that
step as manual.

---

## 3. Entities and services

**Config (config flow), step by step:**
1. Name and core temperature sensor (`sensor.*` with device_class temperature).
2. Oven control: manual, entities, or script.
3. Oven entities (the role table in §2), then the program mapping (top and bottom heat,
   fan, off), or the script. Reconfigure runs the same steps.

**Options:** only settings about *this installation*: `wait_for_confirm`, turn the oven
off on abort, the probe's stale limit and plausibility limits, the max oven temperature
(can only be lowered from 210 °C), and with an oven: command order, delay between
commands and read-back delay. Everything
about *the food* (checkpoint table, guard temperatures, grill max time, reminder
intervals) moves into the recipe (§9).

| Entity | Type | Purpose |
|---|---|---|
| `select.ribbe_recipe` | select | Which recipe to cook. Locked while a cook runs (§9) |
| `datetime.ribbe_start_time` | datetime | Optional scheduled start (the rib goes in). Sets the reminders |
| `select.ribbe_estimate` | select | The recipe's size guess before the checkpoint, e.g. thin/normal/thick for the ribbe (gives the first predicted finish). Options come from the recipe |
| `switch.ribbe_oven_control` | switch | (M4) Auto control of the oven on/off (manual override at any time) |
| `sensor.ribbe_status` | enum | **The one to build automations on**: idle, scheduled, preparing, cooking, attention, problem, resting, done, aborted. See "The status sensor" below |
| `sensor.ribbe_phase` | enum | Current phase (P0–P10), with attributes for the full timeline |
| `sensor.ribbe_target_oven_temperature` | temp | What the oven should be set to now (attribute `mode`) |
| `sensor.ribbe_core_temperature` | temp | The core. With several probes, the coldest trusted one; the `probes` attribute lists them |
| `sensor.ribbe_expected_core_temperature` | temp | Where the core "should" be now, by the recipe curve |
| `sensor.ribbe_core_rate` | °C/h | Measured rise rate (smoothed) |
| `sensor.ribbe_next_step` | text | "Skin side up and bridge at 11:00" |
| `sensor.ribbe_next_step_at` | timestamp | When the next step happens |
| `sensor.ribbe_predicted_finish` | timestamp | Predicted time it is ready to serve |
| `binary_sensor.ribbe_action_required` | problem | Something needs doing at the oven |
| `binary_sensor.ribbe_off_track` | problem | Core temp, probe or oven out of line |
| `button.ribbe_start` / `done` / `oven_set` / `skip_step` / `abort` / `reset` | button | Control. Entity ids follow the names; `done` calls `confirm_step` |

**Services:** `ribbesteker.start` (optional recipe, start_time, estimate), `confirm_step`,
`oven_set` (manual oven, M3), `skip_phase`, `extend_phase` (minutes), `abort`, `reset` (from
`done` or `aborted` back to `idle`; it also ends a dry run), `dry_run` (M6: speed, start_in,
auto_confirm, use_oven) and `stop_dry_run`.

**Events:** `ribbesteker_step` (phase_entered, action_required, checkpoint_result,
warning, finished) so users can build their own automations (TTS on a speaker,
lights that blink when it's time to flip). During a dry run every event has
`dry_run: true`, and the status sensor has the attribute `dry_run`.

### The status sensor
`sensor.ribbe_status` sums up the whole cook in one state, so an automation needs only
one trigger. The state values are fixed English ids, which is what automations match on.
The UI shows them translated (an enum sensor with `translation_key`).

| State | When | Example light |
|---|---|---|
| `idle` | No cook | off |
| `scheduled` | A start time is set, nothing to do yet | off |
| `preparing` | Before the food is in (tempering, preheating), no action waiting | dim white |
| `cooking` | Food in the oven, nothing to do | steady orange |
| `attention` | The user has something to do: an action is waiting (flip, vegetables, grill…) | blinking yellow |
| `problem` | An active alert: probe stale or implausible, core behind, oven not following | blinking red |
| `resting` | The rest phase, after the food is out | steady green |
| `done` | Finished. Stays until the next start or `ribbesteker.reset` (optionally back to `idle` after a set time) | green, then off |
| `aborted` | Aborted | off |

**When several apply, the most important wins:** `problem` > `attention` > the phase's own
state. So a probe dropout while an action is waiting shows `problem`.

The status is computed in `core/` as part of `Snapshot`, not in the HA layer, so the
priority rules are covered by the core tests.

**Attributes**, for richer automations and notification texts:
- `urgent` (true or false): the action is time-critical. It comes from the recipe action's
  `urgent` flag, e.g. the grill step, where the crackling can burn in minutes. Use it to
  blink faster or play a sound.
- `action`: the action text, e.g. "Turn on the grill and watch the crackling".
- `alerts`: the list of active alert ids.
- `phase`, `phase_name`, `recipe`
- `since`: when the state last changed.
- `next_step_at`, `predicted_finish`

Informational actions such as "Take the rib out of the fridge" also give `attention`. The
Done button (`confirm_step`) clears them, so the light goes back to normal.

Example automation:

```yaml
triggers:
  - trigger: state
    entity_id: sensor.ribbe_status
actions:
  - choose:
      - conditions: "{{ trigger.to_state.state == 'problem' }}"
        sequence:
          - action: light.turn_on
            target: {entity_id: light.kitchen}
            data: {color_name: red, flash: long}
      - conditions: "{{ trigger.to_state.state == 'attention' }}"
        sequence:
          - action: light.turn_on
            target: {entity_id: light.kitchen}
            data:
              color_name: yellow
              flash: "{{ 'long' if trigger.to_state.attributes.urgent else 'short' }}"
      - conditions: "{{ trigger.to_state.state in ['resting', 'done'] }}"
        sequence:
          - action: light.turn_on
            target: {entity_id: light.kitchen}
            data: {color_name: green}
```

`binary_sensor.ribbe_action_required` and `binary_sensor.ribbe_off_track` stay, for
simple on/off cases. They are the same information as `attention` and `problem`.

### UI: settings in the Configure dialog, recipes in a sidebar panel, cooking in a dashboard
- **Installation settings** (oven entities, probe, notify, limits) live only in the
  integration's own setup and Configure dialogs. Home Assistant gives entity pickers,
  dropdowns, checking and saving of the values, and a reload when they change, without any
  frontend code.
- **Recipes** are edited in a custom sidebar panel (§9). The Configure dialog cannot
  handle a variable-length list of phases, or file upload and download, so this is where a
  panel earns its cost.
- **The cook view** is an ordinary dashboard with its own sidebar entry (icon
  `mdi:pig-variant`). The file is `dashboards/ribbe.yaml` in the repo, and you add it once
  as a dashboard with "Show in sidebar". It contains:
  - phase, next step and time to the next step (big, readable from the kitchen)
  - core temperature against the expected curve, and oven temperature (history graph)
  - buttons: Start, Done (`confirm_step`), Crackling done, Abort
  - the scheduled start time, the thickness guess, and the automatic oven control switch
  - conditional cards: "Action required" in a red card, and probe or oven warnings
  - a link to the integration's Configure dialog
- It works the same in the companion app on your phone.
- **The dashboard stays the cook view at first.** The panel gets a Cook tab later (§9),
  and the dashboard remains as the fallback that needs no custom frontend.

**Notifications:** built in through the chosen `notify` target, with actionable
notifications in the companion app (M6): "Done" on a step and "Oven set" on an oven
change, for `notify.mobile_app_*` targets only. Done carries the step
(`RIBBESTEKER_DONE:slow`), so a late press, or the second of two phones, never confirms a
later step. A confirmed step's notification is cleared on the phones.

---

## 4. Safety and robustness
A cook that runs for 7 hours with an oven at 210 °C and a grill needs to handle problems well:

- **Restart of HA:** all state (phase, phase start, checkpoint result, plan) is
  persisted with `helpers.storage.Store`. On startup the engine catches up from
  `now` and does not repeat oven commands that have already been sent.
- **The oven's own probe (Electrolux and others):** many ovens with a built-in probe
  **turn themselves off, or beep, when the probe reaches the target temperature set on
  the oven**. Set the oven's own probe target high (e.g. 99 °C), or turn the function off.
  The integration warns at start if it can read the oven's probe target and it is below
  97 °C. Some ovens also lock programs or temperatures while the probe is plugged in. This
  needs testing on your oven (see M3).
- **Update rate: from 1 s to 30 s or more.** An ESPHome probe can report every second; the
  oven's own probe through a cloud integration may report every 30 s or less often. The
  engine handles both (tested in simulation at 1, 30 and 60 s):
  - Readings are stored in 10 s buckets (`probe_history_resolution`). A bucket keeps its
    newest value and the lowest and highest seen, so a short dip still counts. At 1 s the
    stored cook state is about 20 KiB instead of 260 KiB.
  - "Probe moved" is a drop of more than 8 °C below the highest reading in the last 60 s
    (`probe_moved_window`), not between two readings. A pulled probe cools gradually,
    which a 1 s probe would otherwise miss.
  - The stale limit (default 5 min) and the rate window (20 min) fit both. A core-ended
    phase needs its target held for 1 min: about 60 readings at 1 s, or 3 at 30 s.
  - **For the HA layer (M3):** feed the engine on `state_changed` *and* `state_reported`.
    Many integrations re-report an unchanged value without changing the state, and only
    listening to changes would make a probe on a plateau look stale. Throttle the
    integration's own entity updates (at most every 10–30 s, and at once on a phase or
    status change), so a 1 s probe does not write every second to the recorder.
  - A sensor that only publishes on change (e.g. MQTT with a delta filter) can still look
    stale on a long plateau. The stale limit is an option for that case.
- **Probe drops out (unavailable / stale > limit, default 5 min):** hold the current oven
  setpoint and warn. Time-based transitions run as normal. A phase that ends on the core
  (§9.1) only ends on fresh, plausible readings, so it waits for the probe or for its
  `max_minutes`.
- **Several probes (`core/probes.py`, `extra_probes` in the entry data):** all in the same
  piece of meat, combined into one core temperature before the engine sees it.
  - The core is the **coldest trusted probe, not an average**. The core is the coldest
    spot and a badly placed probe reads too warm, so an average would end steps early. The
    checkpoint table also assumes a probe in the thickest part.
  - Set aside: no fresh reading; an implausible one; a drop of more than
    `probe_moved_drop` while another probe is trusted (pulled out), until it is back
    within 4 °C; and not rising (under 1 °C in 30 min, while the coldest other probe is
    10 °C warmer and rose over 5 °C): a probe left on the counter. The last two are only
    judged while the food is in the oven.
  - When the coldest probe drops out, the core does not jump to the next one, which could
    end a step. Its distance below the others is kept, scaled by how far they are from
    100 °C, until it is back.
  - One lost probe is a notification and a `ribbesteker_step` event (`probe_set_aside`,
    `probe_back`), not a problem. With none left, the engine warns as with one probe.
  - **Set aside by the user (0.9.0):** Ignore / Use in the Cook tab, or the
    `set_probe_trusted` service, for what the rules miss: an oven that keeps sending the
    last value of an unplugged probe looks fresh. No gap is kept, because its reading was
    wrong. It holds until the user takes the probe back, also over restarts and into the
    next cook. The last probe in use cannot be ignored.
  - Not with a manual probe. With one probe nothing changes.
- **Manual probe (a thermometer that is not connected):** the probe may be a number
  helper (`input_number` or `number`) that the user sets by hand, with "I enter the
  readings by hand" ticked in the setup (`probe_manual` in the entry data,
  `Settings.probe_manual` in the engine). Then:
  - Gaps between readings are normal: no stale alert, and a reading counts as the current
    core for 30 min (`manual_fresh_for`) instead of the stale limit.
  - Ten minutes before the end of a phase that reads the core (a checkpoint, an exit
    guard or an exit warning), the engine asks for a reading (`READING_NEEDED`), unless
    one was entered in the last ten minutes. The status is `attention` until a reading
    comes in or the phase ends. A new end (an extension) asks again. Without a reading
    the phase end behaves as with a stale probe (the checkpoint uses the estimate).
  - A reading entered within 2 min of the previous one replaces it (a typo fixed), and
    there is no "probe moved" check. One reading at the target ends a core-ended phase.
  - Readings come in through the helper, from the `record_core_temperature` service, the
    Cook tab's reading box, or a text reply on the phone notification.
- **Probe moved:** a sudden fall of > 8 °C (expected at P4 when you flip the rib) means
  "probe moved". Reset the rate filter, and do not treat it as a real temperature fall.
- **Plausibility:** core > oven temp + margin, or core > 105 °C → warn (the probe is
  probably touching bone or in the air).
- **Hard ceilings:** the integration never sets more than 210 °C, and never sets grill
  mode.
- **Abort / finished:** turn the oven off (configurable). Never turn the oven *on* without
  an active cook.
- **Remote start:** the integration never turns on an oven that is off on its own before
  P2. The user starts the cook actively.

---

## 5. Thermal model (for prediction and simulation)
A simple first-order model per phase: `dT/dt = k · (T_oven_eff − T_core)`,
where `k` is estimated online from the probe data (EWMA). It gives:
- ETA to the guard temperatures (e.g. "core reaches 85 °C ~14:40").
- A better thickness estimate than the single checkpoint (k says a lot about thickness).
- A test simulator: run the engine against the model at 60× speed, both in pytest and as
  a "dry run" from the UI before Christmas Eve.

Phase 1 uses only the recipe's checkpoint table. The model is used for *predictions and
warnings* first, and can take over the control later, once it has been checked against
real cooks.

---

## 6. Milestones

Installed through HACS as a custom repository
(https://github.com/risingbridge/home-assistant-ribbesteker), or by copying
`custom_components/ribbesteker` into the HA config folder. Decided before a real cook, at
the user's request: HACS is a convenient way to install and update it, not a claim that
it has been tried on a real oven.

1. **M1 – Engine (no HA): ✅ done.** `core/recipe.py`, `core/engine.py`,
   `core/predictor.py`, `core/simulator.py`, `scripts/simulate.py`, 61 tests. The
   simulated thin, normal and thick ribs get 3, 4 and 5.5 h at 90 °C from the checkpoint,
   and finish at about 16:00, 17:00 and 18:30 with the rib in at 10:00. Tests also cover
   the scheduled start, extending the 90 °C stage, grill timeout, probe dropout, probe
   moved, abort, and restore and catch-up after a restart.
   Decisions made while building:
   - The 90 °C stage length is rounded to 5 min.
   - Stages 3–5 (110, 150 and 210 °C) keep the fan on. The recipe turns the fan on at
     11:00 and never says to turn it off.
   - "Ready" (predicted finish) is the end of the 10 min rest, i.e. 17:00 for the reference rib.
   - When the engine catches up several phases at once (after a restart), it sends only
     the last oven command and drops actions for phases that are already over.
   - Dev environment: uv with Python 3.14, and `pytest-homeassistant-custom-component`
     installed (currently Home Assistant 2026.10.4). pytest runs in asyncio "auto" mode, as
     Home Assistant's own tests do.
2. **M2 – Recipes as data (no HA): ✅ done.** `core/recipe.py` (the recipe model and
   installation `Settings`), `core/recipe_schema.py` (parse, validate, migrate, serialise),
   `core/builtin.py`, `recipes/nrk_langtidsstekt_ribbe.json`, and the engine rewritten to
   run any recipe. The golden test (`tests/test_golden.py`) replays 8 simulated cooks
   recorded from the M1 engine; the built-in JSON recipe reproduces every phase time, oven
   command and event. 131 tests in all, including the validator rules, core-ended phases
   (a roast that ends at 56 °C), the status sensor's states, reset and the preheat deadline.
   Decisions made while building:
   - Every recipe has exactly one `starts_cook` phase, the last before-start phase.
     Confirming it means "the food is in". This is what a scheduled start waits for.
   - `on_deadline` has two values. `"next"` goes to the next phase, which must turn the
     oven off (the grill step). `"oven_off"` turns the oven off and keeps waiting for the
     confirm; a late confirm heats the oven again (the preheat step, whose deadline is 75
     min after it starts, i.e. 60 min after the start time). `"next"` is not allowed on the
     `starts_cook` phase, since that would start the cook without the user.
   - Alerts got generic names: `grill_timeout` → `deadline_passed`,
     `core_low_before_high_heat` → `core_low_at_exit`. New: `core_target_not_reached`.
   - Unknown fields in recipe JSON are errors, so typos are caught.
   - `wait_for_confirm` never holds back a phase that turns the oven off.
   - The installation's `max_oven_temp` can lower the 210 °C ceiling, never raise it, both
     in the validator and in the engine.
   - A core-ended phase ends when readings have stayed at or above the target for 1 min
     (`Settings.core_hold`). An implausible reading or a gap longer than the stale limit
     breaks the run. `extend` works on its max time.
   - The status is computed in the engine (`Engine.status()`, `Snapshot.status`), and
     `Engine.reset()` goes from done or aborted back to idle.
   - The stored cook state (version 2) carries the recipe copy. Version 1 states are
     rejected; there were no real cooks stored yet.
   - The built-in recipe's texts are in NRK's original Norwegian (`"language": "nb"`),
     at the user's request. The integration's own texts (oven instructions, notification
     frames, the panel) are still English, so a cook mixes the two (§8).
   - Reading the built-in recipe files blocks, so the HA layer must do it in an executor.
3. **M3 – HA integration, manual oven: ✅ built, still to try in a real Home Assistant.**
   `__init__.py`, `config_flow.py` (with options and reconfigure), `coordinator.py`,
   `notifications.py`, `recipe_store.py`, `websocket_api.py`, `services.py`, the entity
   platforms, `strings.json`, `dashboards/ribbe.yaml` and `dashboards/fake_kitchen.yaml`
   (a fake probe as an `input_number` package). 23 HA tests in `tests/ha/` (168 in all):
   config and options flow, a cook with a manual oven, probe staleness and re-reported
   values, an unavailable probe, restart with catch-up, scheduled start, services, the
   throttling of a 1 s probe, and every websocket command including admin-only and "a
   running cook uses a copy".
   **When the oven is available:** a test cook without control, to check the probe update
   rate, whether the oven stops on its own probe target, and whether temperatures can be
   changed with the probe in. *Done when:* a cook can be
   followed with only a probe, the dashboard and a phone, and recipes can be saved,
   imported and exported through the websocket API.
   Decisions made while building:
   - **Manual oven:** an oven command becomes an instruction ("Set the oven to 90 °C,
     fan.") and a pending oven change, which makes the status `attention` until the user
     presses **Oven set**. **Done** clears a pending oven change first and only then
     confirms the step's action, so "the oven is set" is never taken as "the rib is in".
   - Entity ids follow the translated names: `button.ribbe_done`, `button.ribbe_skip_step`,
     `sensor.ribbe_target_oven_temperature`, `sensor.ribbe_expected_core_temperature`.
   - The probe is read on `state_changed` and `state_reported`. °F and K are converted;
     `unavailable`, `unknown` and non-numbers count as no reading.
   - Entities update at most every 10 s (a `Debouncer`), at once on any engine output or
     status change, and every 60 s while a cook runs. The cook state is stored in
     `.storage/ribbesteker_cook` (engine, pending oven change, the selections for the next
     cook): at once after commands and outputs, else at most every 30 s.
   - Selects and the start time are locked while a cook runs. The start time is cleared
     when a cook starts; during a cook the entity shows the cook's start time.
   - Import's `on_conflict` defaults to `keep_both`. A built-in recipe can be imported as a
     copy (new id) but never replaced.
   - `simulate` takes the food's heat-up rate from the estimate's assumed checkpoint core,
     and returns curves at 5 min resolution as minutes from the start.
   - The `set_phase` service is dropped for now: the engine has no jump, and `skip_phase`
     covers recovery.
   - Notifications are English for now (§8): a persistent notification (optional) and the
     chosen notify services, with a `tag` per kind so a new message replaces the old one.
   - Dev environment: the project is no longer installed in editable mode. Home Assistant's
     loader trips over the editable install's path hook in `custom_components`. Install
     the dependencies only: `uv pip install --python .venv/bin/python -r pyproject.toml --extra test`.
4. **M4 – Oven control: ✅ built and tested against a fake oven; still to test on the
   Electrolux.** `oven.py` (the step planner and `OvenController`), the oven steps in the
   config flow, `switch.ribbe_oven_control`, and a fake oven in
   `dashboards/fake_kitchen.yaml`. 18 more tests (186 in all): the planner (orders,
   start and stop buttons, ways to turn off, script, refusals), a cook against an
   `input_*` fake oven, an oven that does not follow, remote control off, the control
   switch, restart while checking, a script oven, and the config flow paths.
   *Done when:* the oven follows P2–P7 on its own. A full test run with a cheap piece of
   pork belly (or just water and the probe) well before Christmas Eve.
   Decisions made while building:
   - Three kinds of oven: manual, entities, script. The control switch only exists when an
     oven is set up; switched off, every oven command becomes a manual instruction again.
     Switched on mid-cook, the current setting is sent at once.
   - A heating command is sent as program → temperature → start by default; the order,
     the delay between calls (2 s) and the read-back delay (60 s) are options.
   - Read-back checks the setpoint (±1 in the entity's unit), the program and the power
     state. On a mismatch or a failed call, the command is sent once more after the
     read-back delay. If it still does not match: status `problem`, alert
     `oven_not_following`, a notification, the `oven_failed` event, and the step is
     manual (Oven set clears it). "Remote control enabled" off fails at once.
   - A command this oven cannot do at all (e.g. turning off an oven with only a start
     button) becomes a plain manual instruction, not a problem. The config flow refuses an
     oven with no way to turn off (no power, stop button, "off" program or climate
     entity), so this only happens if the "off" program is left out of the mapping.
   - Programs named "grill" or "broil" are refused for top and bottom heat and fan in the
     config flow. `plan_steps` refuses anything above 210 °C, as a second guard.
   - A mode entity of domain `climate` (hvac or preset mode) is not supported: it would
     need a value mapping per oven. A climate entity works as setpoint and power.
   - After a restart, a command that was sent but not yet confirmed is sent again; a
     confirmed one is not. "Oven set" after a failure counts as confirmed.
   - Setpoints in °F are converted (the entity's unit, or HA's unit for climate).
   - The script gets `temperature` (°C, or none when off) and `mode`; it is not read back.
5. **M5 – Recipe panel: ✅ built and tested in a browser against a throwaway Home
   Assistant.** The sidebar panel with the Recipes tab: list, duplicate,
   delete, import and export JSON files, the phase editor with live validation, and the
   preview (simulated timeline and core curve per estimate). *Done when:* a copy of the
   NRK ribbe can be edited, exported, imported again and cooked in simulation, all from
   the panel.
   `panel.py`, `frontend/` (Lit 3, TypeScript 5, Vite 7, vitest), the built
   `custom_components/ribbesteker/frontend/dist/ribbesteker-panel.js` (83 kB, 22 kB
   gzipped), 17 vitest tests for the form ↔ JSON helpers (`frontend/src/model.ts`) and 3
   more pytest tests (189 in all) for the panel registration.
   Decisions made while building:
   - The sidebar entry is "Ribbesteker" with `mdi:chef-hat`, so it is not confused with
     the "Ribbe" cook dashboard. It is registered with `panel_custom.async_register_panel`
     (a module URL with a hash of the build, so browsers load a new build at once).
   - The panel is only registered when `frontend` is loaded (not in the tests); a missing
     build is a warning, not an error. `manifest.json` lists `frontend` and `panel_custom`
     in `after_dependencies`.
   - The editor has three tabs: the form, the JSON (kept in sync both ways; a JSON
     syntax error blocks saving) and the preview. Validation runs in the integration
     (250 ms after the last edit), so the panel and the validator never disagree. Errors
     show next to their field; the rest are listed with a readable path ("Phase 4
     (Stage 2) › oven › temp").
   - A new recipe's id follows its name until the id is edited, and cannot change once
     saved (duplicate to get a new id). Built-in recipes open read-only, with Duplicate.
   - Changing how a phase ends moves its length between `duration_minutes` and
     `nominal_minutes`; "on confirm" with the oven on adds a deadline (4× the length) that
     turns the oven off.
   - Import with an id that exists asks: replace, or keep both (the import gets a new
     id). A built-in id can only be kept as a copy.
   - The preview simulates every estimate in turn, 600 ms after the last edit. The
     simulated user does not move the probe here (the default simulated user does so in
     the NRK recipe's "slow" phase to test the `probe_moved` alert, which would show as a
     warning on every preview). The oven curve goes above 210 °C in the grill phase:
     that is the grill the user turns on, and the legend says so.
   - Testing against a real Home Assistant: a throwaway config with the repository's
     `custom_components/ribbesteker` symlinked in, `fake_kitchen.yaml` as a package,
     `frontend:` and `http` on 127.0.0.1, run with `.venv/bin/python -m homeassistant
     --config <dir> --skip-pip`. The frontend needs `home-assistant-frontend` and the
     requirements of the default integrations (hassil, home-assistant-intents, …) in the
     venv; they are not in `pyproject.toml`.
6. **M6 – Comfort: ✅ built and tested in a browser against a throwaway Home Assistant
   with the fake oven.** The Cook tab in the panel (live timeline, core against the expected
   curve, the step buttons), polish of the fallback dashboard, actionable notifications in
   the companion app, a dry run at 60× speed against the fake oven. A blueprint, "Status
   light for Ribbesteker": pick a light and colours per state, without writing YAML.
   `cook_view.py`, `dry_run.py`, the cook websocket commands, `frontend/src/cook-view.ts`
   and `cook.ts`, `blueprints/automation/ribbesteker/status_light.yaml`. 7 more pytest
   tests (196 in all): the dry run (a whole cook that leaves no trace, waiting for the
   user, a start time and the fake oven, refusals), the phone buttons, the cook
   subscription, and the blueprint run by HA's automation integration. 7 more vitest
   tests (24) for the Cook tab helpers.
   Decisions made while building:
   - **Cook tab:** the panel opens on it. Idle: recipe, estimate and start time (the same
     selection as the entities), with "ready about …" from a simulation, Start, and the
     dry run. During a cook: the status, the step and what comes next with a countdown,
     what to do now with Oven set / Done (an urgent step pulses), alerts in words, core,
     rate, oven and ready time, a chart (core so far, the recipe's core curve, the oven
     setting per step, the oven's own temperature if known, now), the timeline, and
     +15 min, Skip step, Abort, and the oven control switch.
   - It acts through the services, so it does exactly what the dashboard buttons do.
     `ribbesteker/cook/subscribe` sends the whole state on every coordinator update
     (a dispatcher signal, so it also follows a reload of the entry), with the chart
     history in parts: everything first, then new points only.
   - **History:** the coordinator keeps a core (and oven) reading a minute for the chart,
     36 h at most, saved with the cook and started over at each start. The recorder is
     not needed.
   - **Dry run:** the real coordinator with a faster clock (`speed`, 1–600, default 60)
     and a simulated probe (the core simulator's food model, heated by an oven model that
     follows the engine's oven commands; the food heats as the estimate says). Everything
     else is real: entities, notifications ("Dry run: " in the title), events, phone
     buttons, automations. The engine ticks once a real second instead of at its wakeup
     times. The real probe is ignored.
   - The oven is only driven when asked (`use_oven`, off by default: "only with a fake
     oven, or one you are watching"). Otherwise the oven steps are instructions, as with a
     manual oven, so the user rehearses them. Stopping a dry run that drove the oven turns
     it off.
   - Nothing of a dry run is saved: the cook state from before it is set aside, comes back
     when it ends (Reset or Stop dry run), and is what a restart finds. A real start is
     refused while a dry run is on. `auto_confirm` confirms every step after 2 cook
     minutes; `start_in` (cook minutes) tries the steps before the start.
   - **Blueprint:** a colour per state (preparing, cooking, your turn, problem, resting
     and done), brightness, flash on "your turn" (long when urgent) and on problems, off
     when idle or aborted and a set time after done. It restarts on every change, which
     cancels that delay.
   - **Dashboard:** a header with the step, the status, a countdown and the ready time
     (and a dry-run note); the action card holds the Oven set and Done buttons, so they
     only show when needed; alerts in words; a dry-run button.
   - **Manual probe (after M6): ✅** a number helper as the probe, readings asked for
     before the phase ends that use them, entered from the Cook tab, a service or a
     phone reply (§4).
   - **HACS packaging: ✅** `hacs.json`, manifest links and code owner, GitHub workflows:
     HACS and hassfest validation, the Python and panel tests (and that the committed
     panel build is current), and a release on a `v*` tag that must match the manifest
     version. GitHub (`github` remote) is the public copy; `origin` stays the main one.
   - **Several probes (0.8.0): ✅** the coldest trusted probe is the core (§4).
   - **Ignore a probe by hand (0.9.0): ✅** (§4).
7. **Later (if it works well):** English translation in addition to Norwegian, P0 salting reminders, more built-in
   recipes, import and export services for automations and backups.

---

## 7. Decisions
| Question | Decision |
|---|---|
| Oven | Optional: without a connected oven the integration runs in manual mode and tells you what to set. Generic: the user picks the entities (or a script). The user's Electrolux (via HACS) can set the temperature and report the oven temperature and the probe temperature; that is assumed until it can be tested. Development uses a fake oven |
| Meat thermometer | **Required**: there is no mode without a probe. Any `sensor` with a temperature, from the oven's own probe or another one. Probes from real-time (1 s) to every 30 s or slower are supported (§4). Several probes in the same meat are combined, the coldest trusted one counting (§4). A thermometer that is not connected works as a manual probe: a number helper set by hand (§4) |
| Timing | Counted forward from the start time (the rib goes in), with an optional scheduled start |
| Automation at the top end | The integration may take the oven to 210 °C. Grill is always manual |
| Distribution | HACS custom repository on GitHub (risingbridge/home-assistant-ribbesteker). Not in the HACS default list |
| UI | Installation settings in the integration's Configure dialog. Recipes in a custom sidebar panel (§9), admin-only to begin with. The cook view is a dashboard first, and a Cook tab in the panel later |
| Recipes | Data, not code: JSON with a versioned schema, built-in ones read-only, the user's own in HA storage, import and export as JSON files (§9). Texts in one language per recipe |
| Automations | `sensor.ribbe_status` with fixed state ids (idle, scheduled, preparing, cooking, attention, problem, resting, done, aborted) and an `urgent` attribute. `problem` beats `attention`, which beats the phase's own state |
| Phase endings | By time (with core guards and checkpoints), by the user's confirm (with a deadline when the oven is on), or by the core reaching a target (with a required max time) |

## 8. Still open (can be settled when the oven is available)
- Assumed for now: the Electrolux can set the temperature and reports the oven
  temperature and the probe temperature. Still to see: the entity types for these, and
  whether it exposes the program, start/stop and "remote control enabled".
- Does the Electrolux switch off when it reaches its own probe target, and can that be
  turned off?
- Language in the UI and notifications: Norwegian only to begin with?

---

## 9. Recipes: load, edit, import and export

Goal: more than one recipe. Choose one before a cook, copy and edit recipes in a sidebar
panel, and import and export them as JSON files. The NRK ribbe becomes the built-in recipe.

### 9.1 What has to change in the engine
Today the ribbe's special rules are code, tied to `PhaseId`. They become **rules a phase
can declare in data**. The engine runs any recipe built from these rules:

| Today (hard-coded) | Phase rule in the recipe |
|---|---|
| PLANNED / TEMPERING / PREHEAT, timed from the start time | `before_start: {lead_minutes}`. The last of these phases has `starts_cook: true`: confirming it means "the food is in", and the clock starts |
| RENDER: the hour-one core sets the 90 °C stage | `checkpoint: {sets_duration_of, table, round_minutes, min_minutes, max_minutes}` |
| SLOW: extend while the core is behind | `exit_guard: {min_core, extend_minutes, max_extension_minutes}` |
| STAGE4: warn before 210 °C with a low core | `exit_warning: {core_below}` |
| GRILL: waits for a confirm, oven off at a deadline | `end: "confirm"` + `deadline_minutes` + `on_deadline: "next"` (the next phase turns the oven off), or `"oven_off"` (turn it off and keep waiting) |
| Leave the oven as it is (GRILL) | `oven: "keep"` |
| Thin/normal/thick guess | Recipe-level `estimates: [{id, label, assumed_checkpoint_core}]` |
| Expected core curve | `expected_core_at_end` per phase |
| Action ids translated in HA | `action: {text, needs_confirm, reminder_minutes, urgent}`, the text in the recipe itself. `urgent` feeds the status sensor (§3) |

One rule is new, for roasts that are done at a core temperature (roast beef at 58 °C,
pulled pork at 95 °C):

| New | Phase rule in the recipe |
|---|---|
| End a phase when the core reaches a target | `end: {"core_at_least": 58, "max_minutes": 180}`, with an optional `min_minutes` |

How a core-ended phase works:
- **It ends when the core has been at or above the target for 1 min** (two readings in
  a row), so a single noisy reading does not end it. Readings while the probe is stale,
  implausible or just moved do not count.
- **`max_minutes` is required**, so the phase cannot run forever. If the core has not
  reached the target by then, the engine raises a "core target not reached" alert and moves
  on to the next phase. Moving on is the predictable choice, and the user can extend the
  phase from the alert.
- **`min_minutes`** (optional) keeps the phase going at least that long, even if the core
  is there earlier.
- **Planning:** before there is data, the timeline uses `nominal_minutes`. Once the core
  is rising, it uses the predictor's ETA (the first-order model from §5), clamped between
  `min_minutes` and `max_minutes`. The predicted finish then moves with the real cook.
- If the probe drops out, the phase cannot end on the core. It runs until it comes back,
  or until `max_minutes`.

`PhaseId` turns into free-text ids from the recipe. The engine keeps every rule that keeps
you safe, whatever the recipe says (see 9.3).

### 9.2 The recipe format
JSON with a `schema_version`, so old exports can be migrated when the format changes. A
shortened example:

```json
{
  "format": "ribbesteker-recipe",
  "schema_version": 1,
  "id": "nrk_langtidsstekt_ribbe",
  "name": "Langtidsstekt ribbe (NRK)",
  "source_url": "https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509",
  "description": "About 3 kg, 5–7 cm thick, with bone.",
  "estimates": [
    {"id": "thin",   "label": "Thin (2–4 cm)",   "assumed_checkpoint_core": 80},
    {"id": "normal", "label": "Normal (5–7 cm)", "assumed_checkpoint_core": 70},
    {"id": "thick",  "label": "Thick (8–9 cm)",  "assumed_checkpoint_core": 50}
  ],
  "phases": [
    {"id": "tempering", "name": "Temper", "before_start": {"lead_minutes": 60},
     "action": {"text": "Take the rib out of the fridge", "needs_confirm": false}},
    {"id": "preheat", "name": "Preheat and scald", "before_start": {"lead_minutes": 15},
     "starts_cook": true, "oven": {"temp": 170, "mode": "conventional"},
     "action": {"text": "Scald the skin, rib in, probe in", "needs_confirm": true}},
    {"id": "render", "name": "Stage 1", "oven": {"temp": 170, "mode": "conventional"},
     "duration_minutes": 60, "expected_core_at_end": 70,
     "checkpoint": {"sets_duration_of": "slow", "round_minutes": 5,
                    "min_minutes": 150, "max_minutes": 390,
                    "table": [[50, 330], [70, 240], [80, 180]]}},
    {"id": "slow", "name": "Stage 2", "oven": {"temp": 90, "mode": "fan"},
     "duration_minutes": 240, "expected_core_at_end": 85,
     "exit_guard": {"min_core": 83, "extend_minutes": 15, "max_extension_minutes": 90},
     "action": {"text": "Skin side up, on a bridge, probe back in",
                "needs_confirm": true, "reminder_minutes": 5}},
    {"id": "grill", "name": "Grill", "oven": "keep", "end": "confirm",
     "nominal_minutes": 5, "deadline_minutes": 15, "on_deadline": "next",
     "action": {"text": "Turn on the grill and watch the crackling",
                "needs_confirm": true, "reminder_minutes": 2, "urgent": true}},
    {"id": "rest", "name": "Rest", "oven": "off", "duration_minutes": 10,
     "action": {"text": "Take the rib out", "needs_confirm": true}}
  ]
}
```

A core-ended phase, for example in a roast beef recipe:

```json
{"id": "roast", "name": "Roast", "oven": {"temp": 120, "mode": "fan"},
 "end": {"core_at_least": 56, "min_minutes": 30, "max_minutes": 180},
 "nominal_minutes": 90, "expected_core_at_end": 56}
```

Recipe texts are **in one language**, as plain strings. An optional `"language": "nb"`
field says which, for information only.

The recipe holds **no entity ids**. It describes the food, not your kitchen, so a file
can be shared and imported in another Home Assistant as it is.

The built-in recipe holds the numbers and short action texts in our own words, plus a link
to NRK. It does not copy the article's text.

### 9.3 Validation and safety (in `core/recipe_schema.py`)
The same validator runs at import, at save, in the editor (live), and when a cook starts.
A recipe is rejected if:
- any oven temperature is above the installation's max (210 °C, or lower if set in the
  options). A recipe can never raise the cap. The engine still clamps as a last line of
  defence.
- any oven mode is something other than `conventional`, `fan`, `off` or `keep`. There is
  no grill mode in the format; a grill step is an action for the user.
- **an `end: "confirm"` phase with the oven on (or "keep") has no `deadline_minutes` and
  `on_deadline`.** With `"next"`, the next phase must turn the oven off; with
  `"oven_off"`, the oven goes off and the phase keeps waiting. This rule also covers the
  preheat step, which waits for a confirm with the oven at 170 °C; the built-in recipe
  turns the oven off 60 min after the start time.
- the last phase does not turn the oven off.
- a core-ended phase has no `max_minutes` or no `nominal_minutes`, has
  `min_minutes > max_minutes`, or has a core target at or above its own oven temperature
  (it could never be reached). A `checkpoint` cannot set the duration of a core-ended phase.
- ids are not unique, a `checkpoint` points at a phase that does not exist or comes
  before it, a table is not sorted or has fewer than two points, or durations are zero,
  negative or add up to more than 24 h.
- the file is not a `ribbesteker-recipe`, or its `schema_version` is newer than the
  integration knows.

Errors carry a JSON path (`phases[3].oven.temp`), so the editor can point at the field.

### 9.4 Storage and recipe life cycle
- **Built-in recipes** are files in `custom_components/ribbesteker/recipes/`. They are
  read-only and are updated with the integration. "Duplicate" makes an editable copy.
- **Your recipes** live in HA storage (`.storage/ribbesteker_recipes`, through `Store`
  with its own version and migration). They are included in HA backups.
- **Import:** upload a JSON file in the panel. It is validated and migrated. If the id
  already exists you choose: replace, or keep both (the new one gets a new id).
- **Export:** download one recipe as `<id>.json`. Built-in recipes can be exported too, as
  a starting point.
- **A running cook uses a copy.** At start, the chosen recipe is copied into the cook
  state. Editing or deleting the recipe during a cook does not change the cook, and a
  restart of HA resumes with the copy. The panel shows "in use" on the recipe.
- Delete: only your own recipes. Deleting a recipe that is in use leaves the running cook alone.

### 9.5 Settings that move
Settings about the food move from the options flow into the recipe: the checkpoint table
and its clamps, guard temperatures, extension steps, grill max time and reminder
intervals. Settings about your kitchen stay in the options flow: the oven and probe
entities, notify targets, probe limits, `wait_for_confirm`, turn off on abort, the max oven
temperature, read-back and command timing.

### 9.6 The sidebar panel
- **Registration:** `panel.py` serves the built JS with `hass.http.async_register_static_paths`
  and adds a "Ribbesteker" sidebar entry (`mdi:chef-hat`) with
  `panel_custom.async_register_panel(..., require_admin=True)`.
  **The panel is admin-only to begin with**, and so is every websocket command. Opening it
  to everyone later (for example the Cook tab for the family) means: drop `require_admin`
  on the panel, open the read and cook commands to all users, and keep every write
  admin-only. The API is built so that change is small.
- **Tech:** Lit + TypeScript, built with Vite into one file
  (`custom_components/ribbesteker/frontend/dist/ribbesteker-panel.js`) that is committed,
  so installing needs no build step. Use our own small components styled with HA's theme
  CSS variables, rather than HA's internal `ha-*` elements. Those are not a stable API and
  break between HA versions, which was the main worry about a custom panel.
- **Recipes tab:** a list of built-in and own recipes, with duplicate, export, import and
  delete.
- **Editor:**
  - name, description, source link, estimates
  - the phases as a list you can add to, remove from and reorder, with a form per phase
    (oven, duration or end rule, action, guards)
  - a JSON view for power users, kept in sync with the form
  - live validation with errors next to the field
  - save, which is refused while the recipe is invalid
- **Preview:** for each estimate, a simulated timeline (phase start times and the finish
  time) and the simulated core curve. It runs the core simulator through the websocket
  API, so it is cheap and catches odd recipes before cooking day.
- **Cook tab (M6):** the live timeline, core against the expected curve, and the
  step buttons (see M6 in §6). The dashboard stays as the fallback.

### 9.7 Websocket API (`websocket_api.py`)
All commands are admin-only for now. The last column says which ones can open up to all
users later.

| Command | Does | Later |
|---|---|---|
| `ribbesteker/recipes/list` | id, name, built-in or own, in use | all users |
| `ribbesteker/recipes/get` | the full recipe | all users |
| `ribbesteker/recipes/validate` | errors with JSON paths, without saving | all users |
| `ribbesteker/recipes/save` | validate and save (create or update) | admin |
| `ribbesteker/recipes/delete` | own recipes only | admin |
| `ribbesteker/recipes/import` | JSON payload, plus `on_conflict: replace / keep_both` | admin |
| `ribbesteker/recipes/export` | the recipe as a JSON file body. The browser does the download | all users |
| `ribbesteker/recipes/simulate` | recipe + estimate → timeline and core curve | all users |
| `ribbesteker/cook/subscribe` | (M6) the cook state now and on every change, for the Cook tab | all users |
| `ribbesteker/cook/select` | (M6) recipe, estimate and start time of the next cook | admin |
| `ribbesteker/cook/oven_control` | (M6) the same as `switch.ribbe_oven_control` | admin |

### 9.8 Testing
- `core/`:
  - validator tests with good and bad recipes, and every rule in 9.3
  - migration tests
  - core-ended phases in the simulator: ends on target, ignores a single noisy spike,
    respects `min_minutes`, hits `max_minutes` with an alert, waits during a probe dropout,
    and the predicted finish follows the ETA
  - the **golden test**: the M1 simulation results for thin, normal and thick, recorded
    before the refactor, must come out the same from the built-in JSON recipe through the
    generic engine
- HA: store and websocket tests with `pytest-homeassistant-custom-component`, including
  admin-only writes, import conflicts, and "a running cook uses a copy".
- Panel: build check in CI later, and a manual run-through in the browser for each
  milestone. Unit tests (vitest) only for the form ↔ JSON mapping, plus pytest for the
  panel registration.

### 9.9 Decided
- **Kinds of recipes:** timed stages with core guards (the ribbe), and phases that end
  when the core reaches a target (roasts). See 9.1.
- **Text language:** one language per recipe.
- **Access:** the panel, including the Cook tab, is admin-only to begin with. It can be
  opened to all users later (9.6).
