// Shared styles and small form helpers. Our own elements, styled with Home Assistant's
// theme variables, instead of HA's internal ha-* elements (not a stable API).

import { css, html, nothing, type TemplateResult } from "lit";

import type { Issue } from "./api";

export const shared = css`
  :host {
    color: var(--primary-text-color);
    font-family: var(--paper-font-body1_-_font-family, Roboto, "Noto Sans", sans-serif);
    font-size: 14px;
  }
  * {
    box-sizing: border-box;
  }
  h2 {
    font-size: 20px;
    font-weight: 400;
    margin: 0;
  }
  h3 {
    font-size: 16px;
    font-weight: 500;
    margin: 16px 0 8px;
  }
  .card {
    background: var(--card-background-color, #fff);
    border-radius: var(--ha-card-border-radius, 12px);
    border: 1px solid var(--divider-color, #e0e0e0);
    padding: 16px;
    margin-bottom: 16px;
  }
  button {
    font: inherit;
    cursor: pointer;
    border-radius: 18px;
    padding: 6px 14px;
    border: 1px solid var(--divider-color, #ccc);
    background: transparent;
    color: var(--primary-color);
    font-weight: 500;
    white-space: nowrap;
  }
  button.primary {
    background: var(--primary-color);
    border-color: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }
  button.danger {
    color: var(--error-color, #db4437);
  }
  button.icon {
    border: none;
    padding: 4px 8px;
    color: var(--secondary-text-color);
  }
  button:disabled {
    opacity: 0.45;
    cursor: default;
  }
  button:not(:disabled):hover {
    background: rgba(127, 127, 127, 0.12);
  }
  button.primary:not(:disabled):hover {
    filter: brightness(1.08);
    background: var(--primary-color);
  }
  .row {
    display: flex;
    gap: 8px;
    align-items: center;
    flex-wrap: wrap;
  }
  .spacer {
    flex: 1;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
    gap: 12px 16px;
  }
  .wide {
    grid-column: 1 / -1;
  }
  label.field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 12px;
    color: var(--secondary-text-color);
  }
  label.field.check {
    flex-direction: row;
    align-items: flex-start;
    gap: 8px;
    font-size: 14px;
    color: var(--primary-text-color);
    padding-top: 6px;
  }
  label.field.check input {
    margin: 2px 0 0;
  }
  label.field.check .text {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  input,
  select,
  textarea {
    font: inherit;
    font-size: 14px;
    color: var(--primary-text-color);
    background: var(--secondary-background-color, #f5f5f5);
    border: 1px solid var(--divider-color, #ccc);
    border-radius: 6px;
    padding: 7px 9px;
    width: 100%;
  }
  input[type="checkbox"] {
    width: auto;
  }
  textarea {
    resize: vertical;
    min-height: 60px;
  }
  input:disabled,
  select:disabled,
  textarea:disabled {
    opacity: 0.7;
  }
  .invalid input,
  .invalid select,
  .invalid textarea {
    border-color: var(--error-color, #db4437);
  }
  .error {
    color: var(--error-color, #db4437);
    font-size: 12px;
  }
  .help {
    color: var(--secondary-text-color);
    font-size: 12px;
  }
  .muted {
    color: var(--secondary-text-color);
  }
  .badge {
    display: inline-block;
    font-size: 11px;
    border-radius: 10px;
    padding: 1px 8px;
    background: rgba(127, 127, 127, 0.15);
    color: var(--secondary-text-color);
    vertical-align: middle;
  }
  .badge.accent {
    background: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }
  .badge.error {
    background: var(--error-color, #db4437);
    color: #fff;
  }
  table {
    border-collapse: collapse;
    width: 100%;
  }
  th,
  td {
    text-align: left;
    padding: 6px 8px;
    border-bottom: 1px solid var(--divider-color, #e0e0e0);
    vertical-align: top;
  }
  th {
    font-weight: 500;
    color: var(--secondary-text-color);
    font-size: 12px;
  }
  td.num,
  th.num {
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
`;

interface FieldOptions {
  issues?: Issue[];
  disabled?: boolean;
  help?: string;
  wide?: boolean;
}

function wrap(label: string, control: TemplateResult, opts: FieldOptions): TemplateResult {
  const issues = opts.issues ?? [];
  return html`<label class="field ${issues.length ? "invalid" : ""} ${opts.wide ? "wide" : ""}">
    ${label} ${control}
    ${opts.help ? html`<span class="help">${opts.help}</span>` : nothing}
    ${issues.map((i) => html`<span class="error">${i.message}</span>`)}
  </label>`;
}

export function textField(
  label: string,
  value: string | undefined,
  onChange: (value: string) => void,
  opts: FieldOptions & { multiline?: boolean } = {},
): TemplateResult {
  const control = opts.multiline
    ? html`<textarea
        .value=${value ?? ""}
        ?disabled=${opts.disabled}
        @input=${(e: Event) => onChange((e.target as HTMLTextAreaElement).value)}
      ></textarea>`
    : html`<input
        type="text"
        .value=${value ?? ""}
        ?disabled=${opts.disabled}
        @input=${(e: Event) => onChange((e.target as HTMLInputElement).value)}
      />`;
  return wrap(label, control, opts);
}

export function numberField(
  label: string,
  value: number | undefined,
  onChange: (text: string) => void,
  opts: FieldOptions & { min?: number; max?: number; step?: number; unit?: string } = {},
): TemplateResult {
  const control = html`<input
    type="number"
    inputmode="decimal"
    .value=${value === undefined || value === null ? "" : String(value)}
    min=${opts.min ?? nothing}
    max=${opts.max ?? nothing}
    step=${opts.step ?? "any"}
    ?disabled=${opts.disabled}
    @change=${(e: Event) => onChange((e.target as HTMLInputElement).value)}
  />`;
  return wrap(opts.unit ? `${label} (${opts.unit})` : label, control, opts);
}

export function selectField(
  label: string,
  value: string | undefined,
  options: [string, string][],
  onChange: (value: string) => void,
  opts: FieldOptions = {},
): TemplateResult {
  const control = html`<select
    ?disabled=${opts.disabled}
    @change=${(e: Event) => onChange((e.target as HTMLSelectElement).value)}
  >
    ${options.map(([v, text]) => html`<option value=${v} ?selected=${v === (value ?? "")}>${text}</option>`)}
  </select>`;
  return wrap(label, control, opts);
}

export function checkField(
  label: string,
  value: boolean | undefined,
  onChange: (value: boolean) => void,
  opts: FieldOptions = {},
): TemplateResult {
  const issues = opts.issues ?? [];
  return html`<label class="field check ${issues.length ? "invalid" : ""} ${opts.wide ? "wide" : ""}">
    <input
      type="checkbox"
      .checked=${value ?? false}
      ?disabled=${opts.disabled}
      @change=${(e: Event) => onChange((e.target as HTMLInputElement).checked)}
    />
    <span class="text">
      ${label}
      ${opts.help ? html`<span class="help">${opts.help}</span>` : nothing}
      ${issues.map((i) => html`<span class="error">${i.message}</span>`)}
    </span>
  </label>`;
}

/** Fire an event that crosses shadow roots. */
export function fire<T>(node: HTMLElement, type: string, detail?: T): void {
  node.dispatchEvent(new CustomEvent(type, { detail, bubbles: true, composed: true }));
}

/** Tell the panel to show a short message. */
export function notice(node: HTMLElement, text: string, error = false): void {
  fire(node, "rs-notice", { text, error });
}

/** Save JSON as a file in the browser. */
export function download(filename: string, data: unknown): void {
  const blob = new Blob([JSON.stringify(data, null, 2) + "\n"], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Choose a file and read it as text. Resolves null if cancelled. */
export function pickFile(accept = ".json,application/json"): Promise<{ name: string; text: string } | null> {
  return new Promise((resolve) => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = accept;
    input.addEventListener("change", async () => {
      const file = input.files?.[0];
      resolve(file ? { name: file.name, text: await file.text() } : null);
    });
    input.addEventListener("cancel", () => resolve(null));
    input.click();
  });
}

export interface Choice<T> {
  label: string;
  value: T;
  kind?: "primary" | "danger";
}

export interface AskOptions<T> {
  title: string;
  text: string;
  choices: Choice<T>[];
}

/** Shows a dialog and resolves with the chosen value, or null if dismissed. */
export type Ask = <T>(options: AskOptions<T>) => Promise<T | null>;

export const icons = {
  menu: "M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z",
  back: "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  up: "M7.41,15.41L12,10.83L16.59,15.41L18,14L12,8L6,14L7.41,15.41Z",
  down: "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  expand: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
};

export function icon(path: string, size = 20): TemplateResult {
  return html`<svg viewBox="0 0 24 24" width=${size} height=${size} aria-hidden="true">
    <path fill="currentColor" d=${path}></path>
  </svg>`;
}
