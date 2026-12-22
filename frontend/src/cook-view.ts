// The Cook tab (PLAN.md §9.6, M6): the live cook, its chart and its buttons, the start
// of a cook and the dry run. It follows ribbesteker/cook/subscribe and acts through the
// integration's services, so it does exactly what the dashboard buttons do.

import { LitElement, css, html, nothing, svg, type TemplateResult } from "lit";
import { customElement, property, state } from "lit/decorators.js";

import { cookApi, errorMessage, type CookMessage, type CookState, type Hass, type HistoryPoint } from "./api";
import {
  STATUS_TEXT,
  alertText,
  chartSpan,
  cookNow,
  countdown,
  formatTime,
  mergeHistory,
  ovenSteps,
  stepNumber,
  parseReading,
  coreEstimated,
  probeText,
  canIgnore,
} from "./cook";
import { formatMinutes } from "./model";
import { notice, shared, type Ask } from "./ui";

const SPEEDS = [30, 60, 120, 300];

@customElement("rs-cook-view")
export class CookView extends LitElement {
  @property({ attribute: false }) hass!: Hass;
  @property({ attribute: false }) ask!: Ask;
  @property({ type: Boolean }) narrow = false;

  @state() private cook?: CookMessage;
  @state() private history: HistoryPoint[] = [];
  @state() private busy = false;
  @state() private showDryRun = false;
  @state() private dry = { speed: 60, startIn: 0, autoConfirm: false, useOven: false };
  @state() private plan?: { key: string; minutes: number | null };
  @state() private tick = 0;
  @state() private reading = "";
  private receivedAt = 0;
  private unsubscribe?: Promise<() => Promise<void>>;
  private timer?: number;

  static styles = [
    shared,
    css`
      .banner {
        display: flex;
        align-items: center;
        gap: 12px;
        flex-wrap: wrap;
        background: var(--info-color, #039be5);
        color: #fff;
        border-radius: 12px;
        padding: 10px 16px;
        margin-bottom: 16px;
      }
      .banner button {
        color: #fff;
        border-color: rgba(255, 255, 255, 0.7);
      }
      .hero h1 {
        font-size: 30px;
        font-weight: 400;
        margin: 8px 0 4px;
      }
      .chip {
        display: inline-block;
        border-radius: 14px;
        padding: 2px 12px;
        font-weight: 500;
        font-size: 13px;
        color: #fff;
        background: var(--secondary-text-color);
      }
      .chip.cooking,
      .chip.preparing {
        background: var(--warning-color, #ff9800);
      }
      .chip.attention {
        background: var(--warning-color, #ffa600);
        color: #000;
      }
      .chip.problem {
        background: var(--error-color, #db4437);
      }
      .chip.resting,
      .chip.done {
        background: var(--success-color, #43a047);
      }
      .chip.scheduled {
        background: var(--info-color, #039be5);
      }
      .todo {
        margin-top: 16px;
        padding: 14px 16px;
        border-radius: 12px;
        border: 2px solid var(--warning-color, #ffa600);
        background: rgba(255, 166, 0, 0.08);
      }
      .todo.urgent {
        border-color: var(--error-color, #db4437);
        background: rgba(219, 68, 55, 0.08);
        animation: pulse 1.2s ease-in-out infinite;
      }
      @keyframes pulse {
        50% {
          background: rgba(219, 68, 55, 0.2);
        }
      }
      @media (prefers-reduced-motion: reduce) {
        .todo.urgent {
          animation: none;
        }
      }
      .todo p {
        font-size: 18px;
        margin: 0 0 12px;
        line-height: 1.35;
      }
      .todo button {
        font-size: 16px;
        padding: 10px 22px;
      }
      .alerts {
        margin: 12px 0 0;
        padding: 0;
        list-style: none;
      }
      .alerts li {
        color: var(--error-color, #db4437);
        padding: 4px 0;
      }
      .stats {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
        gap: 12px;
        margin-bottom: 16px;
      }
      .stat {
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 12px;
        padding: 12px 16px;
      }
      .stat .label {
        font-size: 12px;
        color: var(--secondary-text-color);
      }
      .stat .value {
        font-size: 26px;
        margin: 2px 0;
        font-variant-numeric: tabular-nums;
      }
      .stat .sub {
        font-size: 12px;
        color: var(--secondary-text-color);
      }
      .stat .probe-out {
        color: var(--error-color, #db4437);
      }
      .stat .probe {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        margin-top: 4px;
      }
      .stat .probe button {
        font-size: 12px;
        padding: 4px 10px;
      }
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
      .swatch.dashed {
        background: repeating-linear-gradient(90deg, currentColor 0 4px, transparent 4px 7px);
      }
      tr.current td {
        font-weight: 500;
        background: rgba(127, 127, 127, 0.1);
      }
      tr.done td {
        color: var(--secondary-text-color);
      }
      .controls {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        align-items: center;
      }
      .big {
        font-size: 16px;
        padding: 10px 22px;
      }
      .dry {
        margin-top: 16px;
        padding-top: 8px;
        border-top: 1px solid var(--divider-color, #e0e0e0);
      }
    `,
  ];

  connectedCallback(): void {
    super.connectedCallback();
    this.timer = window.setInterval(() => (this.tick += 1), 1000);
    if (this.hass) this.subscribe();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.clearInterval(this.timer);
    void this.unsubscribe?.then((unsub) => unsub()).catch(() => undefined);
    this.unsubscribe = undefined;
  }

  updated(changed: Map<string, unknown>): void {
    if (changed.has("hass") && this.hass && !this.unsubscribe) this.subscribe();
    const cook = this.cook;
    if (cook?.configured && !cook.active && !["done", "aborted"].includes(cook.status)) this.planFinish(cook);
  }

  private subscribe(): void {
    this.unsubscribe = cookApi.subscribe(this.hass, (msg) => {
      this.receivedAt = Date.now();
      if (msg.configured) this.history = mergeHistory(this.history, msg.history);
      this.cook = msg;
    });
    this.unsubscribe.catch((err) => {
      this.unsubscribe = undefined;
      notice(this, errorMessage(err), true);
    });
  }

  /** How long the chosen recipe takes, simulated, for "ready about …". */
  private async planFinish(cook: CookState): Promise<void> {
    const key = `${cook.selection.recipe}/${cook.selection.estimate ?? ""}`;
    if (this.plan?.key === key) return;
    this.plan = { key, minutes: null };
    try {
      const result = await this.hass.callWS<{ total_minutes: number }>({
        type: "ribbesteker/recipes/simulate",
        recipe_id: cook.selection.recipe,
        ...(cook.selection.estimate ? { estimate: cook.selection.estimate } : {}),
      });
      if (this.plan?.key === key) this.plan = { key, minutes: result.total_minutes };
    } catch {
      // No estimate then; the start still works.
    }
  }

  private now(): number {
    void this.tick; // re-render every second
    return this.cook?.configured ? cookNow(this.cook, this.receivedAt, Date.now()) : Date.now();
  }

  private get locale(): string | undefined {
    return this.hass.locale?.language ?? this.hass.language;
  }

  private time(at: string | number | null): string {
    return formatTime(at, this.now(), this.locale);
  }

  private async run(action: () => Promise<unknown>, done?: string): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    try {
      await action();
      if (done) notice(this, done);
    } catch (err) {
      notice(this, errorMessage(err), true);
    } finally {
      this.busy = false;
    }
  }

  private service(name: string, data?: Record<string, unknown>, done?: string): Promise<void> {
    return this.run(() => cookApi.service(this.hass, name, data), done);
  }

  private async confirmThen(title: string, text: string, label: string, then: () => Promise<void>): Promise<void> {
    const ok = await this.ask({ title, text, choices: [{ label, value: true, kind: "danger" }] });
    if (ok) await then();
  }

  // ----- render ------------------------------------------------------------------------

  render() {
    const cook = this.cook;
    if (!cook) return html`<div class="card muted">Connecting…</div>`;
    if (!cook.configured) {
      return html`<div class="card">
        <h2>Not set up</h2>
        <p>Add the Ribbesteker integration under Settings → Devices &amp; services, with your core thermometer.</p>
      </div>`;
    }
    const finished = ["done", "aborted"].includes(cook.status);
    return html`
      ${this.renderDryRunBanner(cook)}
      ${cook.active || finished ? this.renderCook(cook, finished) : this.renderStart(cook)}
    `;
  }

  private renderDryRunBanner(cook: CookState) {
    if (!cook.dry_run) return nothing;
    return html`<div class="banner" role="status">
      <strong>Dry run at ${cook.dry_run.speed}×</strong>
      <span>Simulated probe${cook.dry_run.oven ? ", real oven" : ""}${cook.dry_run.auto_confirm ? ", confirms by itself" : ""}.
        Nothing is saved.</span>
      <span class="spacer"></span>
      <button ?disabled=${this.busy} @click=${() => this.service("stop_dry_run", {}, "Dry run stopped")}>
        Stop dry run
      </button>
    </div>`;
  }

  private renderStart(cook: CookState) {
    const sel = cook.selection;
    const recipe = sel.recipes.find((r) => r.id === sel.recipe);
    const plan = this.plan?.key === `${sel.recipe}/${sel.estimate ?? ""}` ? this.plan.minutes : null;
    const startAt = sel.start_time ? Date.parse(sel.start_time) : this.now();
    return html`<div class="card">
      <h2>Next cook</h2>
      <div class="grid" style="margin-top: 12px">
        <label class="field">
          Recipe
          <select ?disabled=${this.busy}
            @change=${(e: Event) => this.run(() => cookApi.select(this.hass, { recipe: (e.target as HTMLSelectElement).value }))}>
            ${sel.recipes.map((r) => html`<option value=${r.id} ?selected=${r.id === sel.recipe}>${r.name}</option>`)}
          </select>
        </label>
        ${recipe?.estimates.length
          ? html`<label class="field">
              Estimate
              <select ?disabled=${this.busy}
                @change=${(e: Event) => this.run(() => cookApi.select(this.hass, { estimate: (e.target as HTMLSelectElement).value }))}>
                ${recipe.estimates.map((e) => html`<option value=${e.id} ?selected=${e.id === sel.estimate}>${e.label}</option>`)}
              </select>
            </label>`
          : nothing}
        <label class="field">
          The food goes in at
          <input type="datetime-local" .value=${toLocalInput(sel.start_time)} ?disabled=${this.busy}
            @change=${(e: Event) => {
              const value = (e.target as HTMLInputElement).value;
              void this.run(() => cookApi.select(this.hass, { start_time: value ? new Date(value).toISOString() : null }));
            }} />
          <span class="help">Empty: it goes in when you press Start. With a time, the steps before (tempering,
            preheating) are planned back from it.</span>
        </label>
      </div>
      <p>
        ${plan !== null
          ? html`About ${formatMinutes(plan)} from the food going in: ready about
              <strong>${this.time(startAt + plan * 60000)}</strong>.`
          : html`<span class="muted">Working out how long it takes…</span>`}
      </p>
      ${cook.probe.probes.length
        ? html`<div class="stat" style="margin-bottom: 16px"><div class="label">Probes</div>${this.renderProbes(cook)}</div>`
        : nothing}
      <div class="row">
        <button class="primary big" ?disabled=${this.busy} @click=${() => this.service("start", {}, "Started")}>
          ${sel.start_time ? "Schedule" : "Start now"}
        </button>
        <button ?disabled=${this.busy} @click=${() => (this.showDryRun = !this.showDryRun)}>
          ${this.showDryRun ? "Hide dry run" : "Dry run…"}
        </button>
      </div>
      ${this.showDryRun ? this.renderDryRunForm(cook) : nothing}
    </div>`;
  }

  /** With several probes: each one, with a button to ignore it or use it again. */
  private renderProbes(cook: CookState) {
    const probes = cook.probe.probes;
    return probes.map((p) => {
      const ignored = p.status === "ignored";
      const button =
        ignored || canIgnore(p, probes)
          ? html`<button ?disabled=${this.busy}
              aria-label=${`${ignored ? "Use" : "Ignore"} ${p.name}`}
              @click=${() => this.service("set_probe_trusted", { probe: p.entity, trusted: ignored })}>
              ${ignored ? "Use" : "Ignore"}
            </button>`
          : nothing;
      return html`<div class="probe">
        <span class=${p.status === "ok" || ignored ? "" : "probe-out"}>${probeText(p)}</span>${button}
      </div>`;
    });
  }

  private renderDryRunForm(cook: CookState) {
    const d = this.dry;
    const set = (patch: Partial<typeof d>) => (this.dry = { ...this.dry, ...patch });
    return html`<div class="dry">
      <h3>Dry run</h3>
      <p class="help">
        The whole cook at high speed with a simulated probe: the steps, notifications, phone buttons and your
        automations run as on the day. The real cook state comes back when it ends.
      </p>
      <div class="grid">
        <label class="field">
          Speed
          <select @change=${(e: Event) => set({ speed: Number((e.target as HTMLSelectElement).value) })}>
            ${SPEEDS.map((s) => html`<option value=${s} ?selected=${s === d.speed}>${s}× (7 h in ${formatMinutes(420 / s)})</option>`)}
          </select>
        </label>
        <label class="field">
          Food goes in after (cook minutes)
          <input type="number" min="0" max="600" step="5" .value=${String(d.startIn)}
            @change=${(e: Event) => set({ startIn: Math.max(0, Number((e.target as HTMLInputElement).value) || 0) })} />
          <span class="help">0 puts it in at once. More tries the steps before the start.</span>
        </label>
        <label class="field check">
          <input type="checkbox" .checked=${d.autoConfirm}
            @change=${(e: Event) => set({ autoConfirm: (e.target as HTMLInputElement).checked })} />
          <span class="text">Confirm by itself<span class="help">Every step after 2 cook minutes, instead of
            waiting for you.</span></span>
        </label>
        ${cook.oven.controllable
          ? html`<label class="field check">
              <input type="checkbox" .checked=${d.useOven}
                @change=${(e: Event) => set({ useOven: (e.target as HTMLInputElement).checked })} />
              <span class="text">Drive the oven<span class="help">Sends the oven commands to your oven. Only with a
                fake oven, or an oven you are watching.</span></span>
            </label>`
          : nothing}
      </div>
      <div class="row" style="margin-top: 12px">
        <button class="primary" ?disabled=${this.busy}
          @click=${() => this.service("dry_run", {
            speed: d.speed,
            start_in: d.startIn,
            auto_confirm: d.autoConfirm,
            use_oven: d.useOven && cook.oven.controllable,
          }, "Dry run started")}>
          Start dry run
        </button>
      </div>
    </div>`;
  }

  private renderCook(cook: CookState, finished: boolean) {
    const now = this.now();
    const step = stepNumber(cook);
    return html`
      <div class="card hero">
        <div class="row">
          <span class="chip ${cook.status}">${STATUS_TEXT[cook.status]}</span>
          <span class="muted">${cook.recipe?.name ?? ""}${step ? ` · step ${step[0]} of ${step[1]}` : ""}</span>
        </div>
        <h1>${finished ? STATUS_TEXT[cook.status] : cook.phase_name}</h1>
        ${!finished && cook.next_phase_at
          ? html`<div class="muted">
              ${cook.next_phase_name ? html`Next: <strong>${cook.next_phase_name}</strong>` : "The last step ends"}
              ${cook.awaiting_confirm
                ? html`when you confirm`
                : html`in ${countdown(Date.parse(cook.next_phase_at) - now)} (${this.time(cook.next_phase_at)})`}
            </div>`
          : nothing}
        ${this.renderTodo(cook)}
        ${!finished && !cook.probe.reading_needed ? this.renderReading(cook, false) : nothing}
        ${cook.alerts.length
          ? html`<ul class="alerts">${cook.alerts.map((a) => html`<li>⚠ ${alertText(a)}</li>`)}</ul>`
          : nothing}
        ${finished
          ? html`<div class="row" style="margin-top: 16px">
              <button class="primary big" ?disabled=${this.busy}
                @click=${() => this.service("reset", {}, cook.dry_run ? "Dry run ended" : undefined)}>
                ${cook.dry_run ? "End dry run" : "New cook"}
              </button>
            </div>`
          : nothing}
      </div>
      ${this.renderStats(cook, now, finished)}
      <div class="card">${this.renderChart(cook, now)}</div>
      ${this.renderTimeline(cook)}
      ${finished ? nothing : this.renderControls(cook)}
    `;
  }

  private renderTodo(cook: CookState) {
    const oven = cook.oven.pending;
    const action = cook.action;
    const reading = cook.probe.reading_needed;
    if (!oven && !action && !reading) return nothing;
    return html`<div class="todo ${action?.urgent ? "urgent" : ""}" role="alert">
      ${oven ? html`<p>${oven.text}${cook.oven.failed ? html` <span class="muted">(${cook.oven.failed})</span>` : nothing}</p>` : nothing}
      ${action ? html`<p>${action.text}</p>` : nothing}
      ${reading
        ? html`<p>Read the core temperature and enter it.
            ${cook.next_phase_at ? html`The end of this step (${this.time(cook.next_phase_at)}) uses it.` : nothing}</p>
            ${this.renderReading(cook, true)}`
        : nothing}
      <div class="row">
        ${oven
          ? html`<button class="primary" ?disabled=${this.busy} @click=${() => this.service("oven_set")}>Oven set</button>`
          : nothing}
        ${action && !oven
          ? html`<button class="primary" ?disabled=${this.busy} @click=${() => this.service("confirm_step")}>Done</button>`
          : nothing}
      </div>
    </div>`;
  }

  /** A manual probe: enter the core reading here. It sets the probe helper. */
  private renderReading(cook: CookState, asked: boolean) {
    if (!cook.probe.manual || !cook.probe.settable || cook.dry_run || !cook.active) return nothing;
    const value = parseReading(this.reading);
    const save = async () => {
      if (value === null) return;
      await this.service("record_core_temperature", { temperature: value }, `Core ${value} °C saved`);
      this.reading = "";
    };
    return html`<form class="row reading" style="margin-top: ${asked ? "0" : "12px"}"
        @submit=${(e: Event) => { e.preventDefault(); void save(); }}>
      <label>Core reading
        <input type="text" inputmode="decimal" placeholder="°C" size="6" .value=${this.reading}
          ?disabled=${this.busy} @input=${(e: Event) => (this.reading = (e.target as HTMLInputElement).value)} />
      </label>
      <button class=${asked ? "primary" : ""} type="submit" ?disabled=${this.busy || value === null}>Save reading</button>
    </form>`;
  }

  private renderStats(cook: CookState, now: number, finished: boolean) {
    const stat = (label: string, value: TemplateResult | string, sub: TemplateResult | string = "") =>
      html`<div class="stat"><div class="label">${label}</div><div class="value">${value}</div><div class="sub">${sub}</div></div>`;
    const deg = (v: number | null) => (v === null ? "—" : `${v.toFixed(1)} °C`);
    const target = cook.oven.target;
    const ovenTemp = cook.dry_run ? cook.dry_run.oven_temperature : cook.oven.temperature;
    let ovenSub = ovenTemp !== null ? `The oven is at ${ovenTemp.toFixed(0)} °C` : "";
    const how = cook.dry_run && !cook.dry_run.oven
      ? "simulated"
      : cook.oven.controllable && cook.oven.control
        ? "set automatically"
        : "set by hand";
    ovenSub += `${ovenSub ? " · " : ""}${how}`;
    return html`<div class="stats">
      ${stat(
        "Core",
        deg(cook.core),
        html`${cook.expected_core !== null ? `Recipe: ${deg(cook.expected_core)}` : ""}
          ${this.renderProbes(cook)}
          ${coreEstimated(cook) ? html`<div>Estimated: the coldest probe dropped out</div>` : nothing}`,
      )}
      ${stat(
        "Rising",
        cook.core_rate === null ? "—" : `${cook.core_rate.toFixed(1)} °C/h`,
        cook.core_eta && !finished ? `Core target at ${this.time(cook.core_eta)}` : "",
      )}
      ${stat("Oven", target ? (target.mode === "off" ? "Off" : `${target.temp} °C`) : "—", target && target.mode !== "off" ? html`${target.mode === "fan" ? "Fan" : "Top and bottom"}${ovenSub ? html`<br />${ovenSub}` : ""}` : ovenSub)}
      ${stat(
        finished ? "Finished" : "Ready",
        this.time(cook.predicted_finish),
        cook.predicted_finish && !finished ? `in ${countdown(Date.parse(cook.predicted_finish) - now)}` : "",
      )}
    </div>`;
  }

  private renderChart(cook: CookState, nowMs: number) {
    const W = 800, H = 280, L = 40, R = 12, T = 12, B = 26;
    const nowS = nowMs / 1000;
    // A finished cook keeps its own span, however long ago it ended.
    const [from, to] = chartSpan(cook, this.history, cook.active ? nowS : 0);
    const steps = ovenSteps(cook.timeline);
    const temps = [
      100,
      ...steps.map((s) => s[2] ?? 0),
      ...this.history.flatMap((p) => [p[1] ?? 0, p[2] ?? 0]),
      ...cook.expected_curve.map((p) => p[1]),
    ];
    const maxY = Math.ceil(Math.max(...temps) / 50) * 50;
    const x = (s: number) => L + ((s - from) / (to - from)) * (W - L - R);
    const y = (t: number) => T + (1 - t / maxY) * (H - T - B);
    const path = (points: [number, number | null][]) => {
      let d = "";
      let pen = false;
      for (const [s, t] of points) {
        if (t === null) {
          pen = false;
          continue;
        }
        d += `${pen ? "L" : "M"}${x(s).toFixed(1)},${y(t).toFixed(1)}`;
        pen = true;
      }
      return d;
    };
    const ovenTarget = steps
      .map(([a, b, t]) => (t === null ? "" : `M${x(a).toFixed(1)},${y(t).toFixed(1)}H${x(b).toFixed(1)}`))
      .join("");
    const hourStep = to - from > 12 * 3600 ? 7200 : 3600;
    const ticks: number[] = [];
    for (let s = Math.ceil(from / 3600) * 3600; s <= to; s += hourStep) ticks.push(s);
    const gridTemps: number[] = [];
    for (let t = 0; t <= maxY; t += 50) gridTemps.push(t);
    const hasOvenHistory = this.history.some((p) => p[2] !== null);
    const nowX = x(Math.min(Math.max(nowS, from), to));
    return html`
      <svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Core temperature against the recipe">
        ${gridTemps.map((t) => svg`
          <line x1=${L} x2=${W - R} y1=${y(t)} y2=${y(t)} stroke="var(--divider-color, #ddd)" />
          <text x=${L - 6} y=${y(t) + 4} text-anchor="end" font-size="11" fill="var(--secondary-text-color)">${t}°</text>`)}
        ${ticks.map((s) => svg`
          <text x=${x(s)} y=${H - 8} text-anchor="middle" font-size="11" fill="var(--secondary-text-color)">${this.time(s * 1000)}</text>`)}
        ${cook.timeline.map((t) => svg`
          <line x1=${x(Date.parse(t.start) / 1000)} x2=${x(Date.parse(t.start) / 1000)} y1=${T} y2=${H - B}
            stroke="var(--divider-color, #ccc)" stroke-dasharray="3 4" />`)}
        <path d=${ovenTarget} fill="none" stroke="var(--warning-color, #ff9800)" stroke-width="1.5" stroke-dasharray="6 4" opacity="0.8" />
        ${hasOvenHistory
          ? svg`<path d=${path(this.history.map((p) => [p[0], p[2]]))} fill="none" stroke="var(--warning-color, #ff9800)" stroke-width="1.5" />`
          : nothing}
        <path d=${path(cook.expected_curve)} fill="none" stroke="var(--primary-color, #03a9f4)" stroke-width="2"
          stroke-dasharray="6 4" opacity="0.6" />
        <path d=${path(this.history.map((p) => [p[0], p[1]]))} fill="none" stroke="var(--primary-color, #03a9f4)" stroke-width="2.5" />
        ${cook.active
          ? svg`<line x1=${nowX} x2=${nowX} y1=${T} y2=${H - B} stroke="var(--error-color, #db4437)" stroke-width="1.5" />`
          : nothing}
      </svg>
      <div class="legend">
        <span><span class="swatch" style="background: var(--primary-color, #03a9f4)"></span>Core</span>
        <span style="color: var(--primary-color, #03a9f4)"><span class="swatch dashed"></span><span style="color: var(--secondary-text-color)">Recipe core</span></span>
        <span style="color: var(--warning-color, #ff9800)"><span class="swatch dashed"></span><span style="color: var(--secondary-text-color)">Oven setting</span></span>
        ${hasOvenHistory ? html`<span><span class="swatch" style="background: var(--warning-color, #ff9800)"></span>Oven</span>` : nothing}
        ${cook.active ? html`<span><span class="swatch" style="background: var(--error-color, #db4437)"></span>Now</span>` : nothing}
      </div>
    `;
  }

  private renderTimeline(cook: CookState) {
    if (!cook.timeline.length) return nothing;
    return html`<div class="card">
      <h3 style="margin-top: 0">Timeline</h3>
      <table>
        <tr><th>Step</th><th class="num">From</th><th class="num">To</th><th class="num">Length</th></tr>
        ${cook.timeline.map((t) => html`<tr class=${t.status}>
          <td>${t.status === "done" ? "✓ " : t.status === "current" ? "▶ " : ""}${t.name}</td>
          <td class="num">${this.time(t.start)}</td>
          <td class="num">${this.time(t.end)}</td>
          <td class="num">${t.end ? formatMinutes((Date.parse(t.end) - Date.parse(t.start)) / 60000) : "—"}</td>
        </tr>`)}
      </table>
    </div>`;
  }

  private renderControls(cook: CookState) {
    return html`<div class="card">
      <div class="controls">
        <button ?disabled=${this.busy} @click=${() => this.service("extend_phase", { minutes: 15 }, "15 minutes added")}>
          +15 min
        </button>
        <button ?disabled=${this.busy}
          @click=${() => this.confirmThen("Skip this step?", `"${cook.phase_name}" ends now, without its core temperature checks.`, "Skip step",
            () => this.service("skip_phase"))}>
          Skip step
        </button>
        <span class="spacer"></span>
        <button class="danger" ?disabled=${this.busy}
          @click=${() => this.confirmThen("Abort the cook?", "The cook stops here and the oven is turned off (if that is set up).", "Abort",
            () => this.service("abort"))}>
          Abort
        </button>
      </div>
      ${cook.oven.controllable
        ? html`<label class="field check" style="margin-top: 12px">
            <input type="checkbox" .checked=${cook.oven.control} ?disabled=${this.busy}
              @change=${(e: Event) => this.run(() => cookApi.ovenControl(this.hass, (e.target as HTMLInputElement).checked))} />
            <span class="text">Set the oven automatically<span class="help">Off: you set the oven, and the steps tell you
              what to set.</span></span>
          </label>`
        : nothing}
    </div>`;
  }
}

/** An ISO time as the value of a datetime-local input, in local time. */
function toLocalInput(value: string | null): string {
  if (!value) return "";
  const d = new Date(value);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

declare global {
  interface HTMLElementTagNameMap {
    "rs-cook-view": CookView;
  }
}
