# Building your own Ribbesteker dashboard

Ribbesteker comes with two cook views: the **Cook tab** in its sidebar panel, and the
ready-made dashboard in [`dashboards/ribbe.yaml`](../dashboards/ribbe.yaml). This guide is
for when you want your own: a big-text view for a kitchen tablet, a card on your home
dashboard, or a compact phone view.

Everything here uses Home Assistant's built-in cards, so no extra frontend modules are
needed. The examples are YAML; paste them in the card editor's code view, or in the raw
configuration editor of a dashboard.

- [Before you start](#before-you-start)
- [What you can show](#what-you-can-show)
- [Building blocks](#building-blocks)
- [A complete kitchen dashboard](#a-complete-kitchen-dashboard)
- [Try it with a dry run](#try-it-with-a-dry-run)
- [Tips and pitfalls](#tips-and-pitfalls)

## Before you start

**Entity ids follow the name you gave the integration.** With the default name "Ribbe"
they start with `ribbe_`, as in `sensor.ribbe_status`; that is what this guide uses. If
you called it "Juleribbe", it is `sensor.juleribbe_status`. To see yours: Settings →
Devices & services → Ribbesteker → the device.

**The core is `sensor.ribbe_core_temperature`,** with one probe or several. Your oven's own
temperature sensor, if it has one, is yours: it is `sensor.oven_temperature` in the
examples.

**Test as you build.** A dry run plays a whole cook in a few minutes, so you can watch
every card change. See [Try it with a dry run](#try-it-with-a-dry-run).

## What you can show

### The status: one entity for the whole cook

`sensor.ribbe_status` sums up the cook in one state. The state is a fixed English id,
which is what conditions and templates compare with; the UI shows it translated.

| State | Meaning |
|---|---|
| `idle` | No cook |
| `scheduled` | A start time is set, nothing to do yet |
| `preparing` | Before the food goes in: tempering, preheating |
| `cooking` | The food is in, nothing to do |
| `attention` | Your turn: an oven change, a step, or (with a manual probe) a core reading is waiting for you |
| `problem` | Something is wrong: probe, core behind, oven not following |
| `resting` | The food is out and resting |
| `done` | Ready to serve. Stays until the next cook or Reset |
| `aborted` | The cook was aborted |

Its attributes:

| Attribute | Example | |
|---|---|---|
| `action` | `Set the oven to 90 °C, fan. Snu ribba med svoren opp, …` | What to do now (oven change and step together), or none |
| `urgent` | `true` | The waiting step is time-critical (the grill) |
| `oven_change` | `true` | An oven change is waiting for "Oven set" |
| `alerts` | `[probe_stale]` | Active problems, see below |
| `phase`, `phase_name` | `slow`, `Trinn 2: 90 °C` | The current step |
| `recipe`, `recipe_name` | `nrk_langtidsstekt_ribbe`, `Langtidsstekt ribbe (NRK)` | |
| `since` | ISO time | When the status last changed |
| `next_step_at` | ISO time | When the next step starts (planned) |
| `predicted_finish` | ISO time | When it is ready to serve |
| `dry_run` | `false` | A dry run is on |
| `reading_needed` | `false` | Manual probe: a core reading is asked for |

### The other entities

| Entity | State | Useful attributes |
|---|---|---|
| `sensor.ribbe_phase` | The step's name, e.g. `Trinn 2: 90 °C` | `timeline` (every step with `name`, `start`, `end`, `status`: done / current / planned), `started_at`, `ends_at`, `awaiting_confirm`, `checkpoint_core` |
| `sensor.ribbe_next_step` | What comes next, e.g. the next action text, or `Ready to serve` | |
| `sensor.ribbe_next_step_at` | Timestamp of the next step | |
| `sensor.ribbe_predicted_finish` | Timestamp: ready to serve | |
| `sensor.ribbe_core_temperature` | The core (°C). With several probes, the coldest one that can be trusted | `probes`: with several, each one's `entity`, `name`, `temperature`, `status` (`ok`, `no_reading`, `implausible`, `moved`, `not_rising`, `ignored`: set aside by you) and `used` (the coldest) |
| `sensor.ribbe_expected_core_temperature` | Where the core should be now, by the recipe (°C) | |
| `sensor.ribbe_core_rate` | How fast the core rises (°C/h) | `core_target_eta`: when the core reaches this step's target |
| `sensor.ribbe_target_oven_temperature` | What the oven should be set to (°C), empty when off | `mode` (`fan`, `conventional`, `off`), `control`, `last_error`, `oven_temperature` |
| `binary_sensor.ribbe_action_required` | On when it is your turn | `action`, `urgent` |
| `binary_sensor.ribbe_off_track` | On when there is a problem | `alerts` |
| `select.ribbe_recipe`, `select.ribbe_estimate`, `datetime.ribbe_start_time` | The next cook: recipe, size guess, when the food goes in | |
| `button.ribbe_start`, `button.ribbe_done`, `button.ribbe_oven_set`, `button.ribbe_skip_step`, `button.ribbe_abort`, `button.ribbe_reset` | Press to act | |
| `switch.ribbe_oven_control` | On: Ribbesteker sets the oven. Off: it tells you what to set. Only with an oven set up | |

Timestamps are in UTC as ISO strings; cards show them in your time zone, and templates
can use `as_datetime()`, `as_timestamp()`, `relative_time()` and `time_until()`.

**Alerts** in `alerts`: `probe_stale` (no reading from the probe), `probe_implausible`
(a reading that cannot be right), `core_behind` (a step was extended because the core is
behind), `oven_not_following`. Short-lived warnings (the probe moved, the core is low at
the end of a step, a deadline passed) come as events and notifications, not as alerts.

### Services and events

The buttons cover the everyday actions. Services give you more, for tap actions:

| Service | Does |
|---|---|
| `ribbesteker.start` | Start, with optional `recipe`, `estimate` and `start_time` |
| `ribbesteker.confirm_step` | Done (the same as the Done button) |
| `ribbesteker.oven_set` | Oven set |
| `ribbesteker.extend_phase` | Make the current step longer: `minutes` (negative shortens) |
| `ribbesteker.skip_phase`, `abort`, `reset` | As the buttons |
| `ribbesteker.dry_run`, `stop_dry_run` | Start or stop a dry run (see below) |
| `ribbesteker.record_core_temperature` | Manual probe: enter a core reading, `temperature` in °C. It sets the probe helper |
| `ribbesteker.set_probe_trusted` | With several probes: `probe` (entity) and `trusted`. `false` ignores the probe, `true` uses it again |

The `ribbesteker_step` event fires for every step, action, checkpoint and problem. It is
for automations rather than dashboards.

## Building blocks

Each block is one card. Mix them as you like.

### A status header

A Markdown card that says where the cook is, with a countdown and the ready time:

```yaml
type: markdown
content: |
  {% set s = 'sensor.ribbe_status' %}
  {% if states(s) in ['idle', 'unknown', 'unavailable'] %}
  ## No cook right now
  {% else %}
  ## {{ state_attr(s, 'phase_name') }}

  **{{ state_translated(s) }}**
  {%- set at = state_attr(s, 'next_step_at') %}
  {%- if at and states(s) not in ['done', 'aborted'] %} · next step in {{ time_until(as_datetime(at)) }}{% endif %}
  {%- set ready = state_attr(s, 'predicted_finish') %}
  {%- if ready %} · ready {{ as_timestamp(ready) | timestamp_custom('%H:%M') }}{% endif %}
  {% endif %}
```

For a plainer look, a tile card does well too:

```yaml
type: tile
entity: sensor.ribbe_status
name: Ribbe
vertical: true
```

### "Your turn": the action and its buttons

Shown only when something is waiting. "Oven set" is for the oven change, "Done" for the
step; Done also clears a waiting oven change first, so pressing Done twice always works.

```yaml
type: vertical-stack
visibility:
  - condition: state
    entity: binary_sensor.ribbe_action_required
    state: "on"
cards:
  - type: markdown
    content: |
      ## {{ '🔥' if state_attr('sensor.ribbe_status', 'urgent') else '👉' }} {{ state_attr('sensor.ribbe_status', 'action') }}
  - type: horizontal-stack
    cards:
      - type: button
        name: Oven set
        icon: mdi:stove
        entity: button.ribbe_oven_set
        tap_action:
          action: perform-action
          perform_action: button.press
          target: {entity_id: button.ribbe_oven_set}
      - type: button
        name: Done
        icon: mdi:check-bold
        entity: button.ribbe_done
        tap_action:
          action: perform-action
          perform_action: button.press
          target: {entity_id: button.ribbe_done}
```

Keeping both buttons is fine: "Oven set" with no oven change waiting only shows a
short error, and changes nothing.

The `visibility` key works on cards in **sections** dashboards and on most cards in
other views. In older views, wrap the card in `type: conditional` instead (see the
[problems card](#problems-in-words)).

### Entering a reading (manual probe)

With a manual probe, the probe is a number helper (here `input_number.core`) and you
enter what the thermometer shows. Ten minutes before a step that uses the core ends,
the status turns to `attention` and `reading_needed` is `true`. An entities card with
the helper is all you need: changing its value is the reading.

```yaml
type: entities
title: Core reading
visibility:
  - condition: state
    entity: sensor.ribbe_status
    state_not: [idle, done, aborted]
entities:
  - entity: input_number.core
    name: The thermometer shows
```

Give the helper `mode: box` so you type the number rather than drag a slider. Entering
the same value again counts as a new reading. A tap action can also call
`ribbesteker.record_core_temperature` with `temperature`.

### Problems, in words

The alert ids are meant for automations. Turn them into sentences:

```yaml
type: conditional
conditions:
  - condition: state
    entity: binary_sensor.ribbe_off_track
    state: "on"
card:
  type: markdown
  content: |
    ## 🚨 Problem

    {% set texts = {
      'probe_stale': 'No reading from the core thermometer. Check the probe.',
      'probe_implausible': 'The core reading looks wrong. Is the probe touching bone, or out in the air?',
      'core_behind': 'The core is behind the recipe, so this step has been extended.',
      'oven_not_following': 'The oven did not follow. Set it by hand, then press Oven set.',
    } %}
    {% for a in state_attr('binary_sensor.ribbe_off_track', 'alerts') or [] %}
    - {{ texts.get(a, a) }}
    {% endfor %}
```

### Numbers at a glance

```yaml
type: glance
show_name: true
entities:
  - entity: sensor.ribbe_core_temperature
    name: Core
  - entity: sensor.ribbe_expected_core_temperature
    name: Recipe
  - entity: sensor.ribbe_core_rate
    name: Rising
  - entity: sensor.ribbe_target_oven_temperature
    name: Oven
  - entity: sensor.ribbe_predicted_finish
    name: Ready
    format: time
```

### Core against the recipe

A history graph of your probe and the recipe's expected core. The expected core only has
a value during a cook, so the line starts when the cook does.

```yaml
type: history-graph
title: Core against the recipe
hours_to_show: 10
entities:
  - entity: sensor.ribbe_core_temperature
    name: Core
  - entity: sensor.ribbe_expected_core_temperature
    name: Recipe
  - entity: sensor.ribbe_target_oven_temperature
    name: Oven setting
  - entity: sensor.oven_temperature
    name: Oven
```

The graph needs Home Assistant's history (part of the default setup; if the card says
history is disabled, add `history:` to `configuration.yaml`). The Cook tab in the panel
draws the same chart with the whole planned curve ahead of
"now"; a history graph only shows what has happened.

### The timeline

`sensor.ribbe_phase` carries the whole plan in its `timeline` attribute:

```yaml
type: markdown
title: Timeline
content: |
  | | Step | From | To |
  |---|---|---|---|
  {% for e in state_attr('sensor.ribbe_phase', 'timeline') or [] -%}
  | {{ '✓' if e.status == 'done' else '▶' if e.status == 'current' else '' }} | {{ e.name }} | {{ as_timestamp(e.start) | timestamp_custom('%H:%M') }} | {{ as_timestamp(e.end) | timestamp_custom('%H:%M') if e.end else '' }} |
  {% endfor %}
```

Times after the current step are a forecast: they move when a checkpoint sets a step's
length or the core is behind.

### Planning the next cook

```yaml
type: entities
title: Next cook
entities:
  - entity: select.ribbe_recipe
  - entity: select.ribbe_estimate
  - entity: datetime.ribbe_start_time
    name: The food goes in at
  - entity: button.ribbe_start
```

Leave the start time empty to start at once. With a time, the steps before it
(tempering, preheating) are planned back from it, and the status is `scheduled` until
then.

### Controls, with a safety question

Abort and Skip cannot be undone, so ask first:

```yaml
type: horizontal-stack
cards:
  - type: button
    name: +15 min
    icon: mdi:timer-plus-outline
    tap_action:
      action: perform-action
      perform_action: ribbesteker.extend_phase
      data: {minutes: 15}
  - type: button
    name: Skip step
    icon: mdi:skip-next
    tap_action:
      action: perform-action
      perform_action: button.press
      target: {entity_id: button.ribbe_skip_step}
      confirmation:
        text: End this step now, without its core temperature checks?
  - type: button
    name: Abort
    icon: mdi:stop-circle-outline
    tap_action:
      action: perform-action
      perform_action: button.press
      target: {entity_id: button.ribbe_abort}
      confirmation:
        text: Abort the cook?
```

With an oven set up, add `switch.ribbe_oven_control` to an entities card so you can take
the oven over by hand at any time.

### Colour by status

In a sections dashboard, a heading or tile can change with the status through
`visibility`. For example, a green "Ready" card that only shows when the food is done:

```yaml
type: markdown
visibility:
  - condition: state
    entity: sensor.ribbe_status
    state: done
content: "# ✅ Ready to serve"
```

For a real light in the kitchen, use the **Status light for Ribbesteker** blueprint
(`blueprints/automation/ribbesteker/status_light.yaml`) rather than a card.

## A complete kitchen dashboard

A sections view for a kitchen tablet: the status and "your turn" on top, numbers and the
chart in the middle, planning and controls at the bottom. Cards that do not apply hide
themselves. Replace `sensor.oven_temperature` with your sensor.

```yaml
title: Kitchen
views:
  - title: Ribbe
    path: ribbe
    icon: mdi:pig-variant
    type: sections
    max_columns: 2
    sections:
      - type: grid
        cards:
          - type: markdown
            content: |
              {% set s = 'sensor.ribbe_status' %}
              {% if states(s) in ['idle', 'unknown', 'unavailable'] %}
              ## No cook right now
              {% else %}
              ## {{ state_attr(s, 'phase_name') }}

              **{{ state_translated(s) }}**
              {%- set at = state_attr(s, 'next_step_at') %}
              {%- if at and states(s) not in ['done', 'aborted'] %} · next step in {{ time_until(as_datetime(at)) }}{% endif %}
              {%- set ready = state_attr(s, 'predicted_finish') %}
              {%- if ready %} · ready {{ as_timestamp(ready) | timestamp_custom('%H:%M') }}{% endif %}
              {% endif %}
          - type: markdown
            visibility:
              - condition: state
                entity: binary_sensor.ribbe_action_required
                state: "on"
            content: |
              ## {{ '🔥' if state_attr('sensor.ribbe_status', 'urgent') else '👉' }} {{ state_attr('sensor.ribbe_status', 'action') }}
          - type: button
            name: Oven set
            icon: mdi:stove
            visibility:
              - condition: state
                entity: binary_sensor.ribbe_action_required
                state: "on"
            grid_options: {columns: 6}
            tap_action:
              action: perform-action
              perform_action: button.press
              target: {entity_id: button.ribbe_oven_set}
          - type: button
            name: Done
            icon: mdi:check-bold
            visibility:
              - condition: state
                entity: binary_sensor.ribbe_action_required
                state: "on"
            grid_options: {columns: 6}
            tap_action:
              action: perform-action
              perform_action: button.press
              target: {entity_id: button.ribbe_done}
          - type: markdown
            visibility:
              - condition: state
                entity: binary_sensor.ribbe_off_track
                state: "on"
            content: |
              ## 🚨 Problem

              {% set texts = {
                'probe_stale': 'No reading from the core thermometer. Check the probe.',
                'probe_implausible': 'The core reading looks wrong. Is the probe touching bone, or out in the air?',
                'core_behind': 'The core is behind the recipe, so this step has been extended.',
                'oven_not_following': 'The oven did not follow. Set it by hand, then press Oven set.',
              } %}
              {% for a in state_attr('binary_sensor.ribbe_off_track', 'alerts') or [] %}
              - {{ texts.get(a, a) }}
              {% endfor %}
          - type: glance
            show_name: true
            entities:
              - entity: sensor.ribbe_core_temperature
                name: Core
              - entity: sensor.ribbe_expected_core_temperature
                name: Recipe
              - entity: sensor.ribbe_target_oven_temperature
                name: Oven
              - entity: sensor.ribbe_predicted_finish
                name: Ready
                format: time
      - type: grid
        cards:
          - type: history-graph
            title: Core against the recipe
            hours_to_show: 10
            entities:
              - entity: sensor.ribbe_core_temperature
                name: Core
              - entity: sensor.ribbe_expected_core_temperature
                name: Recipe
              - entity: sensor.ribbe_target_oven_temperature
                name: Oven setting
          - type: markdown
            title: Timeline
            visibility:
              - condition: state
                entity: sensor.ribbe_status
                state_not: idle
            content: |
              | | Step | From | To |
              |---|---|---|---|
              {% for e in state_attr('sensor.ribbe_phase', 'timeline') or [] -%}
              | {{ '✓' if e.status == 'done' else '▶' if e.status == 'current' else '' }} | {{ e.name }} | {{ as_timestamp(e.start) | timestamp_custom('%H:%M') }} | {{ as_timestamp(e.end) | timestamp_custom('%H:%M') if e.end else '' }} |
              {% endfor %}
          - type: entities
            title: Next cook
            visibility:
              - condition: state
                entity: sensor.ribbe_status
                state: [idle, done, aborted]
            entities:
              - entity: select.ribbe_recipe
              - entity: select.ribbe_estimate
              - entity: datetime.ribbe_start_time
                name: The food goes in at
              - entity: button.ribbe_start
              - entity: button.ribbe_reset
          - type: entities
            title: Control
            visibility:
              - condition: state
                entity: sensor.ribbe_status
                state_not: [idle, done, aborted]
            entities:
              - entity: button.ribbe_skip_step
              - entity: button.ribbe_abort
```

## Try it with a dry run

A dry run cooks the whole recipe at high speed with a simulated probe, so every card
goes through every state in minutes. Everything is real except the clock and the probe,
and nothing is saved: when it ends, the cook state from before comes back.

Start one from the panel's Cook tab, from a button, or in Developer tools → Actions:

```yaml
action: ribbesteker.dry_run
data:
  speed: 60          # 7 hours in 7 minutes
  auto_confirm: true # press Done by itself; leave out to press the buttons yourself
```

`ribbesteker.stop_dry_run` (or Reset) ends it. The oven is not touched unless you add
`use_oven: true`; only do that with a fake oven, or an oven you are watching.

Things to know while testing:

- `sensor.ribbe_status` has `dry_run: true`, so a card can say so:
  `{% if state_attr('sensor.ribbe_status', 'dry_run') %}Dry run{% endif %}`.
- Times (`next_step_at`, `predicted_finish`) follow the dry run's fast clock, so
  countdowns made with `time_until()` look far too long. That is expected.
- The probe in a dry run is simulated inside Ribbesteker: `sensor.ribbe_core_temperature`
  follows it, but your own probe's sensor does not move.

No probe at hand to test a real cook? [`dashboards/fake_kitchen.yaml`](../dashboards/fake_kitchen.yaml)
gives you a slider-driven fake probe and a fake oven.

## Tips and pitfalls

- **Compare with the ids, show the translations.** Conditions and templates use the
  English state ids (`attention`, not "Attention"). To show the state in your language,
  use `state_translated('sensor.ribbe_status')` in templates; entity cards translate on
  their own.
- **One entity per trigger.** For a light, sound or notification, trigger on
  `sensor.ribbe_status` only: it already puts `problem` before `attention` before the
  step's own state.
- **Updates are throttled.** A probe that reports every second updates the entities about
  every 10 seconds; step changes and button presses show at once.
- **Empty values between cooks.** Most sensors are empty (`unknown`) when no cook runs.
  Guard templates with `or []`, `if at`, and the like, as the examples do.
- **Phone.** The notifications already have Done and Oven set buttons in the companion
  app, so a phone dashboard can be small: the status header and the "your turn" card.
- **The panel is admin-only for now.** Family members who are not admins need a
  dashboard; the buttons and services work for every user.
