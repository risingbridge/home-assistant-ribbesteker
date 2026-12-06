// One phase of a recipe as a collapsible form. Changes go up as a whole new phase.

import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { customElement, property } from "lit/decorators.js";

import type { CheckpointJson, Issue, PhaseJson } from "./api";
import {
  MAX_OVEN_TEMP,
  describeEnd,
  describeOven,
  endKind,
  isBeforeStart,
  issuesAt,
  issuesUnder,
  numberOrUndefined,
  ovenKind,
  setEndKind,
  setOvenKind,
  setPath,
  type EndKind,
  type OvenKind,
} from "./model";
import {
  checkField,
  fire,
  icon,
  icons,
  numberField,
  selectField,
  shared,
  textField,
} from "./ui";

@customElement("rs-phase-form")
export class PhaseForm extends LitElement {
  @property({ attribute: false }) phase!: PhaseJson;
  @property({ type: Number }) index = 0;
  @property({ type: Number }) count = 1;
  @property({ attribute: false }) issues: Issue[] = [];
  /** Ids of the other phases, for "sets the length of". */
  @property({ attribute: false }) phaseIds: string[] = [];
  @property({ type: Boolean }) disabled = false;
  @property({ type: Boolean, reflect: true }) expanded = false;

  // Issue paths that a field shows; the rest are listed at the top of the card.
  private shown = new Set<string>();

  static styles = [
    shared,
    css`
      :host {
        display: block;
      }
      .card {
        padding: 0;
        margin-bottom: 8px;
      }
      .head {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 8px 8px 12px;
        cursor: pointer;
        user-select: none;
      }
      .head .chevron {
        transition: transform 0.15s;
        color: var(--secondary-text-color);
        display: flex;
      }
      :host([expanded]) .head .chevron {
        transform: rotate(90deg);
      }
      .head .number {
        color: var(--secondary-text-color);
        min-width: 1.5em;
      }
      .head .title {
        flex: 1;
        min-width: 0;
      }
      .head .name {
        font-weight: 500;
      }
      .head .summary {
        font-size: 12px;
        color: var(--secondary-text-color);
      }
      .body {
        padding: 4px 16px 16px;
        border-top: 1px solid var(--divider-color, #e0e0e0);
      }
      fieldset {
        border: none;
        margin: 0;
        padding: 0;
      }
      .section {
        margin-top: 8px;
      }
      .table-row {
        display: flex;
        gap: 8px;
        align-items: end;
        margin-bottom: 6px;
      }
      .table-row label {
        flex: 1;
      }
      .top-issues {
        margin: 8px 0 0;
      }
    `,
  ];

  private change(phase: PhaseJson): void {
    fire(this, "phase-change", { index: this.index, phase });
  }

  private set(path: string, value: unknown): void {
    this.change(setPath(this.phase, path, value));
  }

  private setNumber(path: string): (text: string) => void {
    return (text) => this.set(path, numberOrUndefined(text));
  }

  /** Issues for a field, remembered as shown. */
  private at(rel: string): Issue[] {
    const path = `phases[${this.index}]${rel ? "." + rel : ""}`;
    this.shown.add(path);
    return issuesAt(this.issues, path);
  }

  render() {
    const p = this.phase;
    const mine = issuesUnder(this.issues, `phases[${this.index}]`);
    const summary = isBeforeStart(p)
      ? `Before the start · ${describeEnd(p)} · oven ${describeOven(p.oven)}`
      : `${describeEnd(p)} · oven ${describeOven(p.oven)}`;
    this.shown = new Set();
    const body = this.expanded ? this.renderBody() : nothing;
    const leftover = mine.filter((i) => !this.shown.has(i.path));
    return html`<div class="card">
      <div class="head" @click=${() => {
        this.expanded = !this.expanded;
        fire(this, "phase-toggle", { index: this.index, expanded: this.expanded });
      }}>
        <span class="chevron">${icon(icons.expand)}</span>
        <span class="number">${this.index + 1}.</span>
        <span class="title">
          <div class="name">
            ${p.name || p.id}
            ${p.starts_cook ? html`<span class="badge accent">Food goes in</span>` : nothing}
            ${p.action?.urgent ? html`<span class="badge">Urgent</span>` : nothing}
            ${mine.length ? html`<span class="badge error">${mine.length} to fix</span>` : nothing}
          </div>
          <div class="summary">${summary}</div>
        </span>
        ${this.disabled
          ? nothing
          : html`<span class="row" @click=${(e: Event) => e.stopPropagation()}>
              <button class="icon" title="Move up" ?disabled=${this.index === 0}
                @click=${() => fire(this, "phase-move", { index: this.index, by: -1 })}>${icon(icons.up)}</button>
              <button class="icon" title="Move down" ?disabled=${this.index === this.count - 1}
                @click=${() => fire(this, "phase-move", { index: this.index, by: 1 })}>${icon(icons.down)}</button>
              <button class="icon" title="Remove"
                @click=${() => fire(this, "phase-remove", { index: this.index })}>${icon(icons.close)}</button>
            </span>`}
      </div>
      ${this.expanded
        ? html`<div class="body">
            ${leftover.length
              ? html`<div class="top-issues">${leftover.map(
                  (i) => html`<div class="error">${i.path.replace(`phases[${this.index}]`, "") || "This phase"}: ${i.message}</div>`,
                )}</div>`
              : nothing}
            <fieldset ?disabled=${this.disabled}>${body}</fieldset>
          </div>`
        : nothing}
    </div>`;
  }

  private renderBody(): TemplateResult {
    const p = this.phase;
    const d = this.disabled;
    const before = isBeforeStart(p);
    return html`
      <div class="grid section">
        ${textField("Id", p.id, (v) => this.set("id", v), { issues: this.at("id"), disabled: d,
          help: "Lower case letters, digits and _" })}
        ${textField("Name", p.name, (v) => this.set("name", v), { issues: this.at("name"), disabled: d })}
      </div>

      <h3>When</h3>
      <div class="grid">
        ${checkField("Before the start (preparation)", before, (on) => {
          let next = setPath(p, "before_start", on ? { lead_minutes: 15 } : undefined);
          if (!on) next = setPath(next, "starts_cook", undefined);
          else next = setPath(next, "duration_minutes", undefined);
          this.change(next);
        }, { issues: this.at("before_start"), disabled: d,
          help: "Planned back from the start time, e.g. take the meat out of the fridge." })}
        ${before
          ? html`
              ${numberField("Starts before the start time", p.before_start?.lead_minutes,
                this.setNumber("before_start.lead_minutes"),
                { issues: this.at("before_start.lead_minutes"), disabled: d, unit: "min", min: 0 })}
              ${checkField("Confirming it means the food is in", p.starts_cook, (on) => {
                let next = setPath(p, "starts_cook", on ? true : undefined);
                if (on && endKind(next) !== "confirm") next = setEndKind(next, "confirm");
                this.change(next);
              }, { issues: this.at("starts_cook"), disabled: d,
                help: "Exactly one: the last phase before the start. The cook clock starts when it is confirmed." })}
            `
          : nothing}
      </div>

      <h3>Oven</h3>
      <div class="grid">
        ${selectField("Oven", ovenKind(p), [["keep", "Keep as it is"], ["off", "Off"], ["heat", "Heat"]],
          (v) => this.change(setOvenKind(p, v as OvenKind)), { issues: this.at("oven"), disabled: d })}
        ${typeof p.oven === "object"
          ? html`
              ${numberField("Temperature", p.oven.temp, this.setNumber("oven.temp"),
                { issues: this.at("oven.temp"), disabled: d, unit: "°C", min: 30, max: MAX_OVEN_TEMP, step: 5,
                  help: `At most ${MAX_OVEN_TEMP} °C. Never grill: the user turns the grill on.` })}
              ${selectField("Heat", p.oven.mode, [["conventional", "Top and bottom heat"], ["fan", "Fan"]],
                (v) => this.set("oven.mode", v), { issues: this.at("oven.mode"), disabled: d })}
            `
          : nothing}
      </div>

      ${before && !p.starts_cook ? nothing : this.renderEnd()}

      <h3>Action for the user</h3>
      <div class="grid">
        ${checkField("Ask the user to do something", p.action !== undefined,
          (on) => this.set("action", on ? { text: "", needs_confirm: false } : undefined),
          { issues: this.at("action"), disabled: d })}
        ${p.action
          ? html`
              ${textField("What to do", p.action.text, (v) => this.set("action.text", v),
                { issues: this.at("action.text"), disabled: d, multiline: true, wide: true })}
              ${checkField("Needs Done", p.action.needs_confirm, (on) => this.set("action.needs_confirm", on),
                { issues: this.at("action.needs_confirm"), disabled: d, help: "Reminds until the user presses Done." })}
              ${numberField("Remind every", p.action.reminder_minutes, this.setNumber("action.reminder_minutes"),
                { issues: this.at("action.reminder_minutes"), disabled: d, unit: "min", min: 1,
                  help: "Empty: the installation's default (5 min)." })}
              ${checkField("Urgent", p.action.urgent, (on) => this.set("action.urgent", on ? true : undefined),
                { issues: this.at("action.urgent"), disabled: d, help: "Time-critical, e.g. the grill." })}
            `
          : nothing}
      </div>

      ${before ? nothing : this.renderCoreRules()}
    `;
  }

  private renderEnd(): TemplateResult {
    const p = this.phase;
    const d = this.disabled;
    const kind = endKind(p);
    const end = typeof p.end === "object" ? p.end : undefined;
    const options: [string, string][] = p.starts_cook
      ? [["confirm", "When the user confirms"]]
      : [["time", "After a set time"], ["confirm", "When the user confirms"], ["core", "When the core reaches a temperature"]];
    return html`
      <h3>Ends</h3>
      <div class="grid">
        ${selectField("Ends", kind, options, (v) => this.change(setEndKind(p, v as EndKind)),
          { issues: this.at("end"), disabled: d })}
        ${kind === "time"
          ? numberField("Length", p.duration_minutes, this.setNumber("duration_minutes"),
              { issues: this.at("duration_minutes"), disabled: d, unit: "min", min: 1 })
          : numberField("Planned length", p.nominal_minutes, this.setNumber("nominal_minutes"),
              { issues: this.at("nominal_minutes"), disabled: d, unit: "min", min: 1,
                help: "Used for the plan and the predicted finish." })}
        ${kind === "confirm"
          ? html`
              ${numberField("Deadline", p.deadline_minutes, this.setNumber("deadline_minutes"),
                { issues: this.at("deadline_minutes"), disabled: d, unit: "min", min: 1,
                  help: "Needed while the oven is on: what if nobody confirms?" })}
              ${selectField("At the deadline", p.on_deadline,
                [["", "—"], ["oven_off", "Turn the oven off and keep waiting"], ["next", "Go on to the next phase"]],
                (v) => this.set("on_deadline", v || undefined),
                { issues: this.at("on_deadline"), disabled: d,
                  help: "\"Next\" needs a next phase that turns the oven off." })}
            `
          : nothing}
        ${kind === "core" && end
          ? html`
              ${numberField("Core at least", end.core_at_least, this.setNumber("end.core_at_least"),
                { issues: this.at("end.core_at_least"), disabled: d, unit: "°C", step: 0.5 })}
              ${numberField("Not before", end.min_minutes, this.setNumber("end.min_minutes"),
                { issues: this.at("end.min_minutes"), disabled: d, unit: "min", min: 0 })}
              ${numberField("At most", end.max_minutes, this.setNumber("end.max_minutes"),
                { issues: this.at("end.max_minutes"), disabled: d, unit: "min", min: 1,
                  help: "Moves on with a warning if the core has not got there." })}
            `
          : nothing}
      </div>
    `;
  }

  private renderCoreRules(): TemplateResult {
    const p = this.phase;
    const d = this.disabled;
    const cp = p.checkpoint;
    const others = this.phaseIds.filter((id) => id !== p.id);
    return html`
      <h3>Core temperature</h3>
      <div class="grid">
        ${numberField("Expected core at the end", p.expected_core_at_end, this.setNumber("expected_core_at_end"),
          { issues: this.at("expected_core_at_end"), disabled: d, unit: "°C", step: 0.5,
            help: "Draws the expected curve on the dashboard." })}
        ${checkField("Checkpoint: the core sets a later phase's length", cp !== undefined, (on) =>
          this.set("checkpoint", on
            ? ({ sets_duration_of: others[0] ?? "", table: [[50, 300], [70, 240]], round_minutes: 5,
                 min_minutes: 120, max_minutes: 360 } satisfies CheckpointJson)
            : undefined),
          { issues: this.at("checkpoint"), disabled: d, wide: true })}
        ${cp ? this.renderCheckpoint(cp, others) : nothing}
        ${checkField("Exit guard: extend while the core is low", p.exit_guard !== undefined, (on) =>
          this.set("exit_guard", on ? { min_core: 80, extend_minutes: 15, max_extension_minutes: 60 } : undefined),
          { issues: this.at("exit_guard"), disabled: d, wide: true })}
        ${p.exit_guard
          ? html`
              ${numberField("Core at least", p.exit_guard.min_core, this.setNumber("exit_guard.min_core"),
                { issues: this.at("exit_guard.min_core"), disabled: d, unit: "°C", step: 0.5 })}
              ${numberField("Extend by", p.exit_guard.extend_minutes, this.setNumber("exit_guard.extend_minutes"),
                { issues: this.at("exit_guard.extend_minutes"), disabled: d, unit: "min", min: 1 })}
              ${numberField("At most", p.exit_guard.max_extension_minutes,
                this.setNumber("exit_guard.max_extension_minutes"),
                { issues: this.at("exit_guard.max_extension_minutes"), disabled: d, unit: "min", min: 1 })}
            `
          : nothing}
        ${checkField("Warn at the end if the core is low", p.exit_warning !== undefined, (on) =>
          this.set("exit_warning", on ? { core_below: 90 } : undefined),
          { issues: this.at("exit_warning"), disabled: d, wide: true })}
        ${p.exit_warning
          ? numberField("Warn below", p.exit_warning.core_below, this.setNumber("exit_warning.core_below"),
              { issues: this.at("exit_warning.core_below"), disabled: d, unit: "°C", step: 0.5 })
          : nothing}
      </div>
    `;
  }

  private renderCheckpoint(cp: CheckpointJson, others: string[]): TemplateResult {
    const d = this.disabled;
    const table = cp.table ?? [];
    const setRow = (row: number, col: 0 | 1) => (text: string) =>
      this.set(`checkpoint.table[${row}][${col}]`, numberOrUndefined(text) ?? 0);
    return html`
      ${selectField("Sets the length of", cp.sets_duration_of,
        [["", "—"], ...others.map((id): [string, string] => [id, id])],
        (v) => this.set("checkpoint.sets_duration_of", v),
        { issues: this.at("checkpoint.sets_duration_of"), disabled: d })}
      ${numberField("Round to", cp.round_minutes, this.setNumber("checkpoint.round_minutes"),
        { issues: this.at("checkpoint.round_minutes"), disabled: d, unit: "min", min: 0 })}
      ${numberField("Shortest", cp.min_minutes, this.setNumber("checkpoint.min_minutes"),
        { issues: this.at("checkpoint.min_minutes"), disabled: d, unit: "min", min: 1 })}
      ${numberField("Longest", cp.max_minutes, this.setNumber("checkpoint.max_minutes"),
        { issues: this.at("checkpoint.max_minutes"), disabled: d, unit: "min", min: 1 })}
      <div class="wide">
        <div class="help">Core at the end of this phase → length of the other phase. Straight lines between
          the points; sorted by core.</div>
        ${this.at("checkpoint.table").map((i) => html`<div class="error">${i.message}</div>`)}
        ${table.map((pair, row) => html`<div class="table-row">
          ${numberField("Core", pair[0], setRow(row, 0),
            { issues: this.at(`checkpoint.table[${row}]`), disabled: d, unit: "°C", step: 0.5 })}
          ${numberField("Length", pair[1], setRow(row, 1), { disabled: d, unit: "min", min: 1 })}
          <button class="icon" title="Remove point" ?disabled=${d || table.length <= 2}
            @click=${() => this.set("checkpoint.table", table.filter((_, i) => i !== row))}>${icon(icons.close)}</button>
        </div>`)}
        <button ?disabled=${d} @click=${() => {
          const last = table[table.length - 1] ?? [60, 240];
          this.set("checkpoint.table", [...table, [last[0] + 10, Math.max(1, last[1] - 30)]]);
        }}>Add point</button>
      </div>
    `;
  }
}
