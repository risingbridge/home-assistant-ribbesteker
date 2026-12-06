// The preview: for each estimate, a simulated cook (timeline, finish, core and oven curves).
// The simulation runs in the integration's core simulator through the websocket API. It
// is a simple thermal model: good for catching odd recipes, not a forecast.

import { LitElement, css, html, nothing, svg } from "lit";
import { customElement, property, state } from "lit/decorators.js";

import { api, errorMessage, type Hass, type RecipeJson, type SimResult } from "./api";
import { formatClock, formatMinutes } from "./model";
import { shared } from "./ui";

const RUN_DELAY = 600;

interface Run {
  key: string; // estimate id, or "" without estimates
  label: string;
  result?: SimResult;
  error?: string;
}

@customElement("rs-recipe-preview")
export class RecipePreview extends LitElement {
  @property({ attribute: false }) hass!: Hass;
  @property({ attribute: false }) recipe!: RecipeJson;
  @property({ type: Boolean }) valid = false;

  @state() private runs: Run[] = [];
  @state() private selected = "";
  @state() private running = false;
  private timer?: number;
  private generation = 0;
  private lastRun = "";

  static styles = [
    shared,
    css`
      svg.chart {
        width: 100%;
        height: auto;
        display: block;
      }
      .legend {
        display: flex;
        gap: 16px;
        flex-wrap: wrap;
        font-size: 12px;
        color: var(--secondary-text-color);
        margin-top: 4px;
      }
      .swatch {
        display: inline-block;
        width: 14px;
        height: 3px;
        vertical-align: middle;
        margin-right: 4px;
      }
      tr.selectable {
        cursor: pointer;
      }
      tr.selected td {
        background: rgba(127, 127, 127, 0.1);
        font-weight: 500;
      }
    `,
  ];

  updated(changed: Map<string, unknown>): void {
    if (changed.has("recipe") || changed.has("valid")) this.schedule();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.clearTimeout(this.timer);
  }

  private schedule(): void {
    window.clearTimeout(this.timer);
    if (!this.valid) return;
    const key = JSON.stringify(this.recipe);
    if (key === this.lastRun) return;
    this.timer = window.setTimeout(() => void this.run(key), RUN_DELAY);
  }

  private async run(key: string): Promise<void> {
    const generation = ++this.generation;
    this.lastRun = key;
    const recipe = this.recipe;
    const estimates = recipe.estimates?.length
      ? recipe.estimates.map((e) => ({ key: e.id, label: e.label }))
      : [{ key: "", label: "Simulated cook" }];
    this.running = true;
    const runs: Run[] = [];
    for (const e of estimates) {
      try {
        runs.push({ ...e, result: await api.simulate(this.hass, recipe, e.key || undefined) });
      } catch (err) {
        runs.push({ ...e, error: errorMessage(err) });
      }
      if (generation !== this.generation) return; // the recipe changed meanwhile
    }
    this.runs = runs;
    const preferred = recipe.default_estimate ?? estimates[0].key;
    if (!runs.some((r) => r.key === this.selected)) this.selected = preferred;
    this.running = false;
  }

  render() {
    if (!this.valid) {
      return html`<div class="card muted">Fix the recipe first: the preview runs on a valid recipe.</div>`;
    }
    if (!this.runs.length) return html`<div class="card muted">Simulating…</div>`;
    const selected = this.runs.find((r) => r.key === this.selected) ?? this.runs[0];
    return html`
      <div class="card">
        <div class="row">
          <h3 style="margin: 0">Simulated cooks</h3>
          <span class="spacer"></span>
          ${this.running ? html`<span class="muted">Updating…</span>` : nothing}
        </div>
        <p class="help">
          With the food in at 0:00 and a first-order heat model. Times are from the start; the steps before the
          start are not shown. Tap a row to see its timeline.
        </p>
        <table>
          <tr><th>Estimate</th><th class="num">Ready after</th><th>Lengths set by checkpoints</th><th>Warnings</th></tr>
          ${this.runs.map((r) => html`<tr class="selectable ${r === selected ? "selected" : ""}"
              @click=${() => (this.selected = r.key)}>
            <td>${r.label}</td>
            <td class="num">${r.result ? formatClock(r.result.total_minutes) : "—"}</td>
            <td>${r.result ? this.durations(r.result) : html`<span class="error">${r.error}</span>`}</td>
            <td>${r.result?.alerts.length ? r.result.alerts.join(", ").replaceAll("_", " ") : "—"}</td>
          </tr>`)}
        </table>
      </div>
      ${selected.result
        ? html`<div class="card">${this.chart(selected)}</div>
            <div class="card">
              <h3 style="margin-top: 0">Timeline: ${selected.label}</h3>
              <table>
                <tr><th>Phase</th><th class="num">From</th><th class="num">To</th><th class="num">Length</th></tr>
                ${selected.result.timeline.map((t) => html`<tr>
                  <td>${t.name}</td>
                  <td class="num">${formatClock(t.start_minutes)}</td>
                  <td class="num">${t.end_minutes !== null ? formatClock(t.end_minutes) : "—"}</td>
                  <td class="num">${t.end_minutes !== null ? formatMinutes(t.end_minutes - t.start_minutes) : "—"}</td>
                </tr>`)}
              </table>
            </div>`
        : nothing}
    `;
  }

  private durations(result: SimResult) {
    const entries = Object.entries(result.durations);
    if (!entries.length) return "—";
    const name = (id: string) => this.recipe.phases.find((p) => p.id === id)?.name ?? id;
    return entries.map(([id, minutes]) => `${name(id)}: ${formatMinutes(minutes)}`).join(", ");
  }

  private chart(selected: Run) {
    const W = 800, H = 300, L = 44, R = 12, T = 12, B = 28;
    const results = this.runs.filter((r) => r.result).map((r) => r as Run & { result: SimResult });
    const maxX = Math.max(60, ...results.map((r) => r.result.total_minutes));
    const maxTemp = Math.max(100, ...results.flatMap((r) => r.result.curve.points.map((p) => Math.max(p[1], p[2]))));
    const maxY = Math.ceil(maxTemp / 50) * 50;
    const x = (m: number) => L + (m / maxX) * (W - L - R);
    const y = (t: number) => T + (1 - t / maxY) * (H - T - B);
    const line = (points: [number, number, number][], col: 1 | 2) =>
      points.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[col]).toFixed(1)}`).join(" ");
    const hourStep = maxX > 12 * 60 ? 120 : 60;
    const hours: number[] = [];
    for (let m = 0; m <= maxX; m += hourStep) hours.push(m);
    const temps: number[] = [];
    for (let t = 0; t <= maxY; t += 50) temps.push(t);
    const sel = selected.result!;
    return html`
      <svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Simulated core and oven temperature">
        ${temps.map((t) => svg`
          <line x1=${L} x2=${W - R} y1=${y(t)} y2=${y(t)} stroke="var(--divider-color, #ddd)" stroke-width="1" />
          <text x=${L - 6} y=${y(t) + 4} text-anchor="end" font-size="11" fill="var(--secondary-text-color)">${t}°</text>`)}
        ${hours.map((m) => svg`
          <text x=${x(m)} y=${H - 8} text-anchor="middle" font-size="11" fill="var(--secondary-text-color)">${formatClock(m)}</text>`)}
        ${sel.timeline.map((t) => svg`
          <line x1=${x(t.start_minutes)} x2=${x(t.start_minutes)} y1=${T} y2=${H - B}
            stroke="var(--divider-color, #ccc)" stroke-dasharray="3 4" />`)}
        <path d=${line(sel.curve.points, 2)} fill="none" stroke="var(--warning-color, #ff9800)" stroke-width="1.5" opacity="0.8" />
        ${results.filter((r) => r !== selected).map((r) => svg`
          <path d=${line(r.result.curve.points, 1)} fill="none" stroke="var(--primary-color, #03a9f4)"
            stroke-width="1.5" opacity="0.35" />`)}
        <path d=${line(sel.curve.points, 1)} fill="none" stroke="var(--primary-color, #03a9f4)" stroke-width="2.5" />
      </svg>
      <div class="legend">
        <span><span class="swatch" style="background: var(--primary-color, #03a9f4)"></span>Core: ${selected.label}</span>
        ${results.length > 1
          ? html`<span><span class="swatch" style="background: var(--primary-color, #03a9f4); opacity: 0.35"></span>Other estimates</span>`
          : nothing}
        <span><span class="swatch" style="background: var(--warning-color, #ff9800)"></span>Oven${sel.curve.points.some((p) => p[2] > 210) ? " (above 210 °C: the grill you turn on)" : ""}</span>
        <span>Dashed: phase starts</span>
      </div>
    `;
  }
}
