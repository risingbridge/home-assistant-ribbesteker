// The Recipes tab: built-in and own recipes, with new, import, duplicate, export, delete.

import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";

import { api, errorMessage, type Hass, type RecipeSummary } from "./api";
import { duplicate, parseJsonText } from "./model";
import { download, fire, notice, pickFile, shared, type Ask } from "./ui";

@customElement("rs-recipe-list")
export class RecipeList extends LitElement {
  @property({ attribute: false }) hass!: Hass;
  @property({ attribute: false }) ask!: Ask;

  @state() private recipes?: RecipeSummary[];
  @state() private error?: string;
  @state() private busy = false;

  static styles = [
    shared,
    css`
      .toolbar {
        margin-bottom: 16px;
      }
      .recipe {
        display: flex;
        gap: 16px;
        align-items: flex-start;
        flex-wrap: wrap;
        padding: 14px 16px;
      }
      .recipe .text {
        flex: 1 1 280px;
        min-width: 0;
        cursor: pointer;
      }
      .recipe .name {
        font-size: 16px;
        font-weight: 500;
        margin-bottom: 4px;
      }
      .recipe .description {
        color: var(--secondary-text-color);
        line-height: 1.35;
        margin-top: 4px;
      }
      .recipe .actions {
        display: flex;
        gap: 4px;
        flex-wrap: wrap;
      }
      code {
        font-size: 12px;
        color: var(--secondary-text-color);
      }
    `,
  ];

  connectedCallback(): void {
    super.connectedCallback();
    void this.load();
  }

  private async load(): Promise<void> {
    try {
      this.recipes = (await api.list(this.hass)).recipes;
      this.error = undefined;
    } catch (err) {
      this.error = errorMessage(err);
    }
  }

  private open(id: string | null): void {
    fire(this, "open-recipe", { id });
  }

  private async run(action: () => Promise<void>): Promise<void> {
    this.busy = true;
    try {
      await action();
    } catch (err) {
      notice(this, errorMessage(err), true);
    } finally {
      this.busy = false;
      await this.load();
    }
  }

  private duplicate(summary: RecipeSummary): Promise<void> {
    return this.run(async () => {
      const { recipe } = await api.get(this.hass, summary.id);
      const copy = duplicate(recipe, this.recipes?.map((r) => r.id) ?? []);
      const { recipe_id } = await api.save(this.hass, copy);
      notice(this, `Saved a copy: ${copy.name}`);
      this.open(recipe_id);
    });
  }

  private export(summary: RecipeSummary): Promise<void> {
    return this.run(async () => {
      const { filename, recipe } = await api.export(this.hass, summary.id);
      download(filename, recipe);
    });
  }

  private async delete(summary: RecipeSummary): Promise<void> {
    const ok = await this.ask({
      title: "Delete recipe?",
      text:
        `"${summary.name}" will be deleted. This cannot be undone; export it first if you may want it back.` +
        (summary.in_use ? "\n\nThe running cook has its own copy and is not affected." : ""),
      choices: [{ label: "Delete", value: true, kind: "danger" }],
    });
    if (!ok) return;
    await this.run(async () => {
      await api.delete(this.hass, summary.id);
      notice(this, `Deleted ${summary.name}`);
    });
  }

  private async import(): Promise<void> {
    const file = await pickFile();
    if (!file) return;
    const parsed = parseJsonText(file.text);
    if ("error" in parsed) {
      notice(this, `${file.name} is not valid JSON: ${parsed.error}`, true);
      return;
    }
    const data = parsed.recipe;
    const existing = this.recipes?.find((r) => r.id === data.id);
    let onConflict: "replace" | "keep_both" = "keep_both";
    if (existing) {
      const choices =
        existing.builtin
          ? [{ label: "Import as a copy", value: "keep_both" as const, kind: "primary" as const }]
          : [
              { label: "Keep both", value: "keep_both" as const },
              { label: "Replace", value: "replace" as const, kind: "danger" as const },
            ];
      const choice = await this.ask({
        title: "A recipe with this id exists",
        text: existing.builtin
          ? `"${existing.name}" is built in and cannot be replaced. The import gets a new id.`
          : `"${existing.name}" has the id ${existing.id}. Replace it, or keep both (the import gets a new id)?`,
        choices,
      });
      if (!choice) return;
      onConflict = choice;
    }
    await this.run(async () => {
      const { recipe_id } = await api.import(this.hass, data, onConflict);
      notice(this, `Imported ${data.name ?? recipe_id}`);
    });
  }

  render() {
    if (this.error) {
      return html`<div class="card error">Could not load the recipes: ${this.error}</div>`;
    }
    if (!this.recipes) return html`<div class="muted">Loading…</div>`;
    const builtin = this.recipes.filter((r) => r.builtin);
    const own = this.recipes.filter((r) => !r.builtin);
    return html`
      <div class="row toolbar">
        <h2>Recipes</h2>
        <span class="spacer"></span>
        <button ?disabled=${this.busy} @click=${() => this.import()}>Import</button>
        <button class="primary" ?disabled=${this.busy} @click=${() => this.open(null)}>New recipe</button>
      </div>
      <h3>Your recipes</h3>
      ${own.length
        ? own.map((r) => this.renderRecipe(r))
        : html`<div class="card muted">
            None yet. Duplicate a built-in recipe to change it, or import a JSON file.
          </div>`}
      <h3>Built in</h3>
      ${builtin.map((r) => this.renderRecipe(r))}
    `;
  }

  private renderRecipe(r: RecipeSummary) {
    return html`<div class="card recipe">
      <div class="text" @click=${() => this.open(r.id)}>
        <div class="name">
          ${r.name}
          ${r.in_use ? html`<span class="badge accent">In use</span>` : nothing}
          ${r.language ? html`<span class="badge">${r.language}</span>` : nothing}
        </div>
        <code>${r.id}</code>
        ${r.description ? html`<div class="description">${r.description}</div>` : nothing}
      </div>
      <div class="actions">
        <button ?disabled=${this.busy} @click=${() => this.open(r.id)}>${r.builtin ? "View" : "Edit"}</button>
        <button ?disabled=${this.busy} @click=${() => this.duplicate(r)}>Duplicate</button>
        <button ?disabled=${this.busy} @click=${() => this.export(r)}>Export</button>
        ${r.builtin
          ? nothing
          : html`<button class="danger" ?disabled=${this.busy} @click=${() => this.delete(r)}>Delete</button>`}
      </div>
    </div>`;
  }
}
