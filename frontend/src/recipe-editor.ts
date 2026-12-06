// The recipe editor: a form and a JSON view kept in step, live validation, and a preview.

import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";

import { api, errorMessage, type EstimateJson, type Hass, type Issue, type PhaseJson, type RecipeJson } from "./api";
import {
  clone,
  describePath,
  duplicate,
  freeId,
  issuesAt,
  issuesUnder,
  movePhase,
  newPhase,
  newRecipe,
  numberOrUndefined,
  parseJsonText,
  setPath,
  slugify,
  toJsonText,
} from "./model";
import "./phase-form";
import "./recipe-preview";
import { download, fire, icon, icons, notice, numberField, shared, textField, type Ask } from "./ui";

type Tab = "form" | "json" | "preview";
const VALIDATE_DELAY = 250;

@customElement("rs-recipe-editor")
export class RecipeEditor extends LitElement {
  @property({ attribute: false }) hass!: Hass;
  @property({ attribute: false }) ask!: Ask;
  /** The recipe to open, or null for a new one. */
  @property({ attribute: false }) recipeId: string | null = null;
  @property({ type: Boolean }) narrow = false;

  @state() private draft?: RecipeJson;
  @state() private saved = "";
  @state() private isNew = false;
  @state() private builtin = false;
  @state() private inUse = false;
  @state() private issues: Issue[] = [];
  @state() private validated = false;
  @state() private tab: Tab = "form";
  @state() private jsonText = "";
  @state() private jsonError?: string;
  @state() private busy = false;
  @state() private loadError?: string;
  @state() private expanded = new Set<number>();
  // A new recipe's id follows its name until the id is edited by hand.
  private idFollowsName = false;
  private taken: string[] = [];
  private validateTimer?: number;
  private validateRun = 0;

  static styles = [
    shared,
    css`
      .top {
        margin-bottom: 8px;
        flex-wrap: nowrap;
      }
      .actions {
        justify-content: flex-end;
        margin-bottom: 12px;
      }
      .top h2 {
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .tabs {
        display: flex;
        gap: 4px;
        border-bottom: 1px solid var(--divider-color, #e0e0e0);
        margin-bottom: 16px;
      }
      .tabs button {
        border: none;
        border-radius: 0;
        border-bottom: 2px solid transparent;
        color: var(--secondary-text-color);
        padding: 8px 16px;
      }
      .tabs button.active {
        color: var(--primary-color);
        border-bottom-color: var(--primary-color);
      }
      .status {
        font-size: 13px;
        margin: -4px 0 12px;
      }
      .status.ok {
        color: var(--success-color, #43a047);
      }
      .issues {
        border-color: var(--error-color, #db4437);
      }
      .issues ul {
        margin: 4px 0 0;
        padding-left: 18px;
      }
      .issues code {
        font-size: 12px;
      }
      textarea.json {
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        font-size: 13px;
        min-height: 60vh;
        white-space: pre;
        tab-size: 2;
      }
      .note {
        background: rgba(127, 127, 127, 0.1);
        border-radius: 8px;
        padding: 10px 14px;
        margin-bottom: 16px;
      }
      .estimate {
        display: grid;
        grid-template-columns: 1fr 2fr 1fr auto auto;
        gap: 8px;
        align-items: end;
        margin-bottom: 8px;
      }
      .estimate .default {
        padding-bottom: 8px;
        font-size: 13px;
        display: flex;
        gap: 4px;
        align-items: center;
      }
      @media (max-width: 600px) {
        .estimate {
          grid-template-columns: 1fr 1fr;
        }
      }
    `,
  ];

  connectedCallback(): void {
    super.connectedCallback();
    void this.load();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    window.clearTimeout(this.validateTimer);
  }

  private async load(): Promise<void> {
    try {
      this.taken = (await api.list(this.hass)).recipes.map((r) => r.id);
      if (this.recipeId) {
        const { recipe, builtin, in_use } = await api.get(this.hass, this.recipeId);
        this.builtin = builtin;
        this.inUse = in_use;
        this.isNew = false;
        this.open(recipe, toJsonText(recipe));
      } else {
        const recipe = newRecipe(freeId("my_recipe", this.taken));
        this.isNew = true;
        this.idFollowsName = true;
        this.open(recipe, "");
      }
    } catch (err) {
      this.loadError = errorMessage(err);
    }
  }

  private open(recipe: RecipeJson, saved: string): void {
    this.draft = recipe;
    this.saved = saved;
    this.jsonText = toJsonText(recipe);
    this.jsonError = undefined;
    this.expanded = new Set();
    this.scheduleValidate();
  }

  private get dirty(): boolean {
    return this.draft !== undefined && toJsonText(this.draft) !== this.saved;
  }

  private get readOnly(): boolean {
    return this.builtin;
  }

  // ----- changes -----------------------------------------------------------------

  private edit(draft: RecipeJson, fromJson = false): void {
    this.draft = draft;
    if (!fromJson) {
      this.jsonText = toJsonText(draft);
      this.jsonError = undefined;
    }
    this.scheduleValidate();
  }

  private set(path: string, value: unknown): void {
    if (this.draft) this.edit(setPath(this.draft, path, value));
  }

  private setPhases(phases: PhaseJson[]): void {
    if (this.draft) this.edit({ ...this.draft, phases });
  }

  private scheduleValidate(): void {
    window.clearTimeout(this.validateTimer);
    this.validateTimer = window.setTimeout(() => void this.validate(), VALIDATE_DELAY);
  }

  private async validate(): Promise<void> {
    if (!this.draft) return;
    const run = ++this.validateRun;
    try {
      const result = await api.validate(this.hass, this.draft);
      if (run !== this.validateRun) return; // a newer edit is being checked
      this.issues = result.issues;
      this.validated = true;
    } catch (err) {
      if (run === this.validateRun) notice(this, errorMessage(err), true);
    }
  }

  private get valid(): boolean {
    return this.validated && this.issues.length === 0 && !this.jsonError;
  }

  // ----- actions -------------------------------------------------------------------

  private async close(): Promise<void> {
    if (this.dirty && !this.readOnly) {
      const ok = await this.ask({
        title: "Discard changes?",
        text: "The recipe has changes that are not saved.",
        choices: [{ label: "Discard", value: true, kind: "danger" }],
      });
      if (!ok) return;
    }
    fire(this, "close-editor");
  }

  private async save(): Promise<void> {
    const draft = this.draft;
    if (!draft || !this.valid || this.readOnly) return;
    if (this.isNew && this.taken.includes(draft.id)) {
      notice(this, `There is already a recipe with the id ${draft.id}. Pick another id.`, true);
      return;
    }
    this.busy = true;
    try {
      await api.save(this.hass, draft);
      this.saved = toJsonText(draft);
      if (this.isNew) this.taken = [...this.taken, draft.id];
      this.isNew = false;
      this.recipeId = draft.id;
      notice(this, `Saved ${draft.name}`);
    } catch (err) {
      notice(this, errorMessage(err), true);
    } finally {
      this.busy = false;
    }
  }

  private async duplicate(): Promise<void> {
    if (!this.draft) return;
    if (this.dirty && !this.readOnly) {
      const ok = await this.ask({
        title: "Duplicate with unsaved changes?",
        text: "The copy includes your unsaved changes. The original stays as it was saved.",
        choices: [{ label: "Duplicate", value: true, kind: "primary" }],
      });
      if (!ok) return;
    }
    const copy = duplicate(this.draft, this.taken);
    this.idFollowsName = false;
    this.builtin = false;
    this.inUse = false;
    this.isNew = true;
    this.recipeId = null;
    this.open(copy, "");
    notice(this, "This is an unsaved copy. Change what you like and save.");
  }

  private exportDraft(): void {
    if (!this.draft) return;
    download(`${this.draft.id}.json`, this.draft);
  }

  private async delete(): Promise<void> {
    const draft = this.draft;
    if (!draft || this.readOnly) return;
    if (this.isNew) {
      fire(this, "close-editor");
      return;
    }
    const ok = await this.ask({
      title: "Delete recipe?",
      text:
        `"${draft.name}" will be deleted. This cannot be undone.` +
        (this.inUse ? "\n\nThe running cook has its own copy and is not affected." : ""),
      choices: [{ label: "Delete", value: true, kind: "danger" }],
    });
    if (!ok) return;
    try {
      await api.delete(this.hass, draft.id);
      notice(this, `Deleted ${draft.name}`);
      fire(this, "close-editor");
    } catch (err) {
      notice(this, errorMessage(err), true);
    }
  }

  private onJsonInput(text: string): void {
    this.jsonText = text;
    const parsed = parseJsonText(text);
    if ("error" in parsed) {
      this.jsonError = parsed.error;
      return;
    }
    this.jsonError = undefined;
    this.edit(parsed.recipe, true);
  }

  // ----- rendering -------------------------------------------------------------------

  render() {
    if (this.loadError) {
      return html`<div class="card error">Could not open the recipe: ${this.loadError}
        <div><button @click=${() => fire(this, "close-editor")}>Back</button></div></div>`;
    }
    const draft = this.draft;
    if (!draft) return html`<div class="muted">Loading…</div>`;
    const ro = this.readOnly;
    return html`
      <div class="row top">
        <button class="icon" title="Back to the recipes" @click=${() => this.close()}>${icon(icons.back, 24)}</button>
        <h2>${draft.name || draft.id}</h2>
        ${this.builtin ? html`<span class="badge">Built in</span>` : nothing}
        ${this.inUse ? html`<span class="badge accent">In use</span>` : nothing}
        ${this.isNew ? html`<span class="badge">New</span>` : this.dirty && !ro ? html`<span class="badge">Unsaved</span>` : nothing}
      </div>
      <div class="row actions">
        <button @click=${() => this.duplicate()}>Duplicate</button>
        <button @click=${() => this.exportDraft()}>Export</button>
        ${ro ? nothing : html`<button class="danger" @click=${() => this.delete()}>${this.isNew ? "Discard" : "Delete"}</button>`}
        ${ro
          ? nothing
          : html`<button class="primary" ?disabled=${!this.valid || !this.dirty || this.busy} @click=${() => this.save()}>
              Save
            </button>`}
      </div>
      ${ro
        ? html`<div class="note">Built-in recipes are read-only. <b>Duplicate</b> to make your own copy to change.</div>`
        : nothing}
      ${this.inUse && !ro
        ? html`<div class="note">The running cook uses its own copy of this recipe. Changes apply to the next cook.</div>`
        : nothing}
      <div class="tabs" role="tablist">
        ${(["form", "json", "preview"] as Tab[]).map(
          (t) => html`<button role="tab" class=${this.tab === t ? "active" : ""} @click=${() => (this.tab = t)}>
            ${t === "form" ? "Recipe" : t === "json" ? "JSON" : "Preview"}
          </button>`,
        )}
      </div>
      ${this.renderStatus()}
      ${this.tab === "form" ? this.renderForm(draft, ro) : nothing}
      ${this.tab === "json" ? this.renderJson(ro) : nothing}
      ${this.tab === "preview"
        ? html`<rs-recipe-preview .hass=${this.hass} .recipe=${draft} .valid=${this.valid}></rs-recipe-preview>`
        : nothing}
    `;
  }

  private renderStatus() {
    if (this.jsonError) return html`<div class="status error">The JSON does not parse: ${this.jsonError}</div>`;
    if (!this.validated) return html`<div class="status muted">Checking…</div>`;
    if (!this.issues.length) return html`<div class="status ok">✓ The recipe is valid.</div>`;
    return html`<div class="card issues">
      <b>${this.issues.length} ${this.issues.length === 1 ? "thing" : "things"} to fix before saving</b>
      <ul>
        ${this.issues.map((i) => html`<li><b>${describePath(i.path, this.draft!)}</b>: ${i.message}</li>`)}
      </ul>
    </div>`;
  }

  private renderJson(ro: boolean) {
    return html`<textarea
      class="json"
      spellcheck="false"
      .value=${this.jsonText}
      ?readonly=${ro}
      @input=${(e: Event) => this.onJsonInput((e.target as HTMLTextAreaElement).value)}
    ></textarea>`;
  }

  private renderForm(draft: RecipeJson, ro: boolean) {
    const at = (path: string) => issuesAt(this.issues, path);
    const estimates = draft.estimates ?? [];
    const phaseIds = draft.phases.map((p) => p.id);
    return html`
      <div class="card">
        <div class="grid">
          ${textField("Name", draft.name, (v) => {
            let next = setPath(draft, "name", v);
            if (this.isNew && this.idFollowsName) {
              next = setPath(next, "id", freeId(slugify(v) || "recipe", this.taken));
            }
            this.edit(next);
          }, { issues: at("name"), disabled: ro })}
          ${textField("Id", draft.id, (v) => {
            this.idFollowsName = false;
            this.set("id", v);
          }, {
            issues: [
              ...at("id"),
              ...(this.isNew && this.taken.includes(draft.id) ? [{ path: "id", message: "Already in use" }] : []),
            ],
            disabled: ro || !this.isNew,
            help: this.isNew ? "Lower case letters, digits and _. Cannot be changed later." : "The id cannot be changed. Duplicate to get a new one.",
          })}
          ${textField("Language", draft.language, (v) => this.set("language", v), {
            issues: at("language"), disabled: ro, help: "Of the texts, e.g. en or nb.",
          })}
          ${textField("Source", draft.source_url, (v) => this.set("source_url", v), {
            issues: at("source_url"), disabled: ro, help: "A link to the original recipe.",
          })}
          ${textField("Description", draft.description, (v) => this.set("description", v), {
            issues: at("description"), disabled: ro, multiline: true, wide: true,
          })}
        </div>
      </div>

      <div class="card">
        <h3 style="margin-top: 0">Estimates</h3>
        <div class="help" style="margin-bottom: 8px">
          The user's guess before a checkpoint, e.g. how thick the rib is. Each assumes a core temperature at the
          checkpoint, which gives the first plan.
        </div>
        ${issuesUnder(this.issues, "estimates").filter((i) => i.path === "estimates").map((i) => html`<div class="error">${i.message}</div>`)}
        ${at("default_estimate").map((i) => html`<div class="error">${i.message}</div>`)}
        ${estimates.map((e, i) => this.renderEstimate(draft, e, i, ro))}
        ${ro
          ? nothing
          : html`<button @click=${() => {
              const next: EstimateJson = { id: freeId("estimate", estimates.map((x) => x.id)), label: "New estimate", assumed_checkpoint_core: 70 };
              this.set("estimates", [...estimates, next]);
            }}>Add estimate</button>`}
      </div>

      <h3>Phases</h3>
      ${issuesAt(this.issues, "phases").map((i) => html`<div class="error">${i.message}</div>`)}
      ${draft.phases.map(
        (p, i) => html`<rs-phase-form
          .phase=${p}
          .index=${i}
          .count=${draft.phases.length}
          .issues=${this.issues}
          .phaseIds=${phaseIds}
          .disabled=${ro}
          .expanded=${this.expanded.has(i)}
          @phase-toggle=${(e: CustomEvent<{ index: number; expanded: boolean }>) => {
            const open = new Set(this.expanded);
            if (e.detail.expanded) open.add(e.detail.index);
            else open.delete(e.detail.index);
            this.expanded = open;
          }}
          @phase-change=${(e: CustomEvent<{ index: number; phase: PhaseJson }>) => {
            const phases = draft.phases.slice();
            phases[e.detail.index] = e.detail.phase;
            this.setPhases(phases);
          }}
          @phase-move=${(e: CustomEvent<{ index: number; by: -1 | 1 }>) => {
            const { index, by } = e.detail;
            this.setPhases(movePhase(draft.phases, index, by));
            const open = new Set(this.expanded);
            const a = open.has(index), b = open.has(index + by);
            open.delete(index); open.delete(index + by);
            if (a) open.add(index + by);
            if (b) open.add(index);
            this.expanded = open;
          }}
          @phase-remove=${(e: CustomEvent<{ index: number }>) => this.removePhase(e.detail.index)}
        ></rs-phase-form>`,
      )}
      ${ro
        ? nothing
        : html`<button @click=${() => {
            const phases = draft.phases.slice();
            // Before the last phase, which must turn the oven off.
            const at = Math.max(0, phases.length - 1);
            phases.splice(at, 0, newPhase(phaseIds));
            this.setPhases(phases);
            this.expanded = new Set([at]);
          }}>Add phase</button>`}
    `;
  }

  private async removePhase(index: number): Promise<void> {
    const draft = this.draft;
    if (!draft) return;
    const phase = draft.phases[index];
    const ok = await this.ask({
      title: "Remove phase?",
      text: `Remove "${phase.name || phase.id}" from the recipe?`,
      choices: [{ label: "Remove", value: true, kind: "danger" }],
    });
    if (!ok) return;
    this.setPhases(draft.phases.filter((_, i) => i !== index));
    this.expanded = new Set([...this.expanded].filter((i) => i !== index).map((i) => (i > index ? i - 1 : i)));
  }

  private renderEstimate(draft: RecipeJson, e: EstimateJson, i: number, ro: boolean) {
    const at = (field: string) => issuesAt(this.issues, `estimates[${i}].${field}`);
    const isDefault = (draft.default_estimate ?? draft.estimates?.[0]?.id) === e.id;
    return html`<div class="estimate">
      ${textField("Id", e.id, (v) => this.set(`estimates[${i}].id`, v), { issues: at("id"), disabled: ro })}
      ${textField("Label", e.label, (v) => this.set(`estimates[${i}].label`, v), { issues: at("label"), disabled: ro })}
      ${numberField("Core at checkpoint", e.assumed_checkpoint_core,
        (t) => this.set(`estimates[${i}].assumed_checkpoint_core`, numberOrUndefined(t)),
        { issues: at("assumed_checkpoint_core"), disabled: ro, unit: "°C", step: 0.5 })}
      <label class="default">
        <input type="radio" name="default" .checked=${isDefault} ?disabled=${ro}
          @change=${() => this.set("default_estimate", e.id)} />
        Default
      </label>
      ${ro
        ? html`<span></span>`
        : html`<button class="icon" title="Remove estimate" @click=${() => {
            const rest = clone(draft.estimates ?? []).filter((_, j) => j !== i);
            let next = setPath(draft, "estimates", rest.length ? rest : undefined);
            if (draft.default_estimate === e.id) next = setPath(next, "default_estimate", undefined);
            this.edit(next);
          }}>${icon(icons.close)}</button>`}
    </div>`;
  }
}
