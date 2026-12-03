# Ribbesteker: plan for a Home Assistant integration

A Home Assistant custom integration that walks you through NRK's *langtidsstekt ribbe*
(Øyvind Hjelle, "Ribba – grad for grad"). It reads a meat thermometer, follows the
recipe's timeline and core-temperature targets, tells you when to act, and, if the
oven is connected to HA, sets the oven temperature itself.

Source: https://www.nrk.no/mat/langtidsstekt-ribbe-1.13282509

---

## 1. The recipe as a state machine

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
2.5–6.5 h, with the breakpoints as config options so they can be tuned after the
first Christmas.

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
    recipe.py            # the recipe as data: phases, setpoints, guards, Settings, checkpoint table
    engine.py            # state machine, timing, checkpoint adjustment, alerts, timeline, persistence
    predictor.py         # probe tracking: staleness, probe moved, rate (°C/h), ETA
    simulator.py         # oven + rib thermal model and a runner (tests, CLI, later the dry run)
  coordinator.py         # HA glue: listen to the probe, timers, persistence, events
  oven.py                # OvenController: drives the oven through the entities the user picked
  sensor.py  binary_sensor.py  button.py  select.py  switch.py  datetime.py
  services.yaml
  strings.json
  translations/en.json, nb.json
scripts/simulate.py      # CLI: simulate a cook and print the timeline
tests/
  test_recipe.py  test_predictor.py  test_engine.py  test_simulation.py   # M1, no HA
  test_config_flow.py    # M2, pytest-homeassistant-custom-component
```

**Main design rule:** nothing in `core/` imports Home Assistant, and the engine never
reads the clock. Every call (`start`, `confirm`, `skip`, `extend`, `abort`,
`update_probe`, `tick`) takes `now` and returns outputs: at most one `SetOven` command
and a list of `Event`s. `next_wakeup()` says when to call `tick` next, and `snapshot(now)`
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
| **Mode** | `select`, `input_select`, `climate` (hvac/preset mode) | Picks the heating program |
| **Power / start** | `switch`, `button`, `input_boolean` | Turns the oven on or off. With `button`, there are separate start and stop buttons |
| **Oven temperature** | `sensor` | The actual temperature, for read-back and the preheat check |
| **Remote ready** | `binary_sensor`, `sensor` | Optional. Shows whether the oven accepts remote commands (Electrolux and others have "remote control enabled") |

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
2. Oven control: none (manual), entities, or script.
3. Oven entities (the role table in §2) and mode mapping.
4. Notify target(s).

**Options:** thickness breakpoints, guard temperatures, `wait_for_confirm`, max time for
the grill stage, turn the oven off on abort, the probe's stale limit, read-back delay,
command order and delay.

| Entity | Type | Purpose |
|---|---|---|
| `datetime.ribbe_start_time` | datetime | Optional scheduled start (the rib goes in). Sets the reminders |
| `select.ribbe_thickness` | select | Thin/normal/thick, a guess before the checkpoint (gives the first predicted finish) |
| `switch.ribbe_oven_control` | switch | Auto control of the oven on/off (manual override at any time) |
| `sensor.ribbe_phase` | enum | Current phase (P0–P10), with attributes for the full timeline |
| `sensor.ribbe_target_oven_temp` | temp | What the oven should be set to now |
| `sensor.ribbe_expected_core_temp` | temp | Where the core "should" be now, by the recipe curve |
| `sensor.ribbe_core_rate` | °C/h | Measured rise rate (smoothed) |
| `sensor.ribbe_next_step` | text | "Skin side up and bridge at 11:00" |
| `sensor.ribbe_next_step_at` | timestamp | When the next step happens |
| `sensor.ribbe_predicted_finish` | timestamp | Predicted time it is ready to serve |
| `binary_sensor.ribbe_action_required` | problem | Something needs doing at the oven |
| `binary_sensor.ribbe_off_track` | problem | Core temp, probe or oven out of line |
| `button.ribbe_start` / `confirm_step` / `skip_phase` / `abort` | button | Control |

**Services:** `ribbesteker.start` (optional start_time, thickness), `confirm_step`,
`set_phase` (jump, for recovery), `extend_phase` (minutes), `abort`.

**Events:** `ribbesteker_step` (phase_entered, action_required, checkpoint_result,
warning, finished) so users can build their own automations (TTS on a speaker,
lights that blink when it's time to flip).

### UI: settings in the Configure dialog, cooking in a "Ribbe" dashboard in the sidebar
- **Settings** live only in the integration's own setup and Configure dialogs. Home
  Assistant gives entity pickers, dropdowns, checking and saving of the values, and a
  reload when they change, without any frontend code.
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
- **No custom panel for now.** A web component with a build pipeline and its own
  websocket API would cost more than the cooking logic, and it would break with changes
  to HA's frontend. A custom panel only comes in if the dashboard is too limited, and then
  as a cook view (timeline, wizard on the day) on top of the same entities, never for
  settings.

**Notifications:** built in through the chosen `notify` target, with actionable
notifications in the companion app ("Done ✔" → `confirm_step`).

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
  needs testing on your oven (see M2).
- **Update rate:** cloud-based oven integrations can update the probe value only every
  30 s to several minutes. ESPHome is close to real time. The stale limit and the rate
  filter are configurable, and the engine never needs faster data than ~1 reading/min.
- **Probe drops out (unavailable / stale > limit, default 5 min):** hold the current oven setpoint, never
  move up a stage on core-temp alone, warn. Time-based transitions run as normal.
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

For personal use first: installed by copying `custom_components/ribbesteker` (or a
symlink or git clone) into the HA config folder. No HACS packaging until it has worked
for a real Christmas.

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
2. **M2 – HA integration, manual oven:** config flow, entities, notifications,
   persistence, restart test. **Also a test cook on the Electrolux without control:** check
   the probe update rate, whether the oven stops on its own probe target, and whether
   programs or temperatures can be changed with the probe in. A first version of
   `dashboards/ribbe.yaml` as a sidebar dashboard. *Done when:* a cook can be followed
   with only a probe, the dashboard and a phone.
3. **M3 – Oven control:** `oven.py` with the entity roles, mode mapping, command order,
   script escape hatch, read-back and fallback. Tested against the Electrolux and against
   an ESPHome or `input_*` "fake oven". *Done when:* the oven follows P2–P7 on its own.
   A full test run with a cheap piece of pork belly (or just water and the probe) well
   before Christmas Eve.
4. **M4 – Comfort:** polish the Ribbe dashboard (expected curve as its own sensor so
   it can be drawn next to the real one, conditional cards per phase), actionable
   notifications in the companion app, simulation mode from the UI (dry run at 60× speed
   against the fake oven).
5. **Later (if it works well):** HACS packaging (`hacs.json`, release workflow, CI),
   English translation in addition to Norwegian, P0 salting reminders, more recipes
   (e.g. pinnekjøtt) since `recipe.py` is data. A custom sidebar panel (a cook view with
   a timeline), only if the dashboard is too limited.

---

## 7. Decisions
| Question | Decision |
|---|---|
| Oven | Generic: the user picks the entities (or a script). First test target: Electrolux via HACS, then an ESPHome oven or fake oven |
| Meat thermometer | Any `sensor` with a temperature. Tested with the oven's built-in probe and ESPHome |
| Timing | Counted forward from the start time (the rib goes in), with an optional scheduled start |
| Automation at the top end | The integration may take the oven to 210 °C. Grill is always manual |
| Distribution | Personal use first. HACS later if it works well |
| UI | Settings in the integration's Configure dialog. The cook view is a "Ribbe" dashboard in the sidebar. No custom panel for now |

## 8. Still open (can be settled during M2)
- What does the Electrolux HACS integration actually expose? Entity types for the
  setpoint, program, start/stop, probe, and "remote control enabled".
- Does the Electrolux switch off when it reaches its own probe target, and can that be
  turned off?
- Language in the UI and notifications: Norwegian only to begin with?
