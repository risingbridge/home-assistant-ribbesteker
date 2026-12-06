// The Ribbesteker sidebar panel (PLAN.md §9.6): the Cook tab, and the Recipes tab with the
// recipe list and the recipe editor.
// Home Assistant sets the `hass`, `narrow` and `panel` properties.

import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";

import type { Hass } from "./api";
import "./cook-view";
import "./recipe-editor";
import "./recipe-list";
import { fire, icon, icons, shared, type AskOptions, type Choice } from "./ui";

interface Notice {
  text: string;
  error: boolean;
}

type View = { name: "list" } | { name: "editor"; recipeId: string | null };

@customElement("ribbesteker-panel")
export class RibbestekerPanel extends LitElement {
  @property({ attribute: false }) hass?: Hass;
  @property({ type: Boolean }) narrow = false;

  @state() private tab: "cook" | "recipes" = "cook";
  @state() private view: View = { name: "list" };
  @state() private notice?: Notice;
  @state() private dialog?: AskOptions<unknown> & { resolve: (value: unknown) => void };
  private noticeTimer?: number;

  static styles = [
    shared,
    css`
      :host {
        display: block;
        min-height: 100vh;
        background: var(--primary-background-color, #fafafa);
      }
      header {
        display: flex;
        align-items: center;
        gap: 8px;
        height: var(--header-height, 56px);
        padding: 0 12px;
        background: var(--app-header-background-color, var(--primary-color));
        color: var(--app-header-text-color, #fff);
        position: sticky;
        top: 0;
        z-index: 2;
      }
      header .title {
        font-size: 20px;
        margin-left: 4px;
      }
      header button.icon {
        color: inherit;
      }
      nav {
        display: flex;
        gap: 4px;
        margin-left: 16px;
        align-self: stretch;
      }
      nav button {
        border: none;
        border-radius: 0;
        color: inherit;
        opacity: 0.75;
        padding: 0 14px;
        border-bottom: 3px solid transparent;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        font-size: 13px;
      }
      nav button[aria-selected="true"] {
        opacity: 1;
        border-bottom-color: currentColor;
      }
      nav button:not(:disabled):hover {
        background: rgba(255, 255, 255, 0.12);
      }
      main {
        max-width: 1100px;
        margin: 0 auto;
        padding: 16px;
      }
      .notice {
        position: fixed;
        left: 50%;
        bottom: 24px;
        transform: translateX(-50%);
        background: var(--primary-text-color, #333);
        color: var(--primary-background-color, #fff);
        padding: 10px 18px;
        border-radius: 8px;
        z-index: 10;
        max-width: 90vw;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
      }
      .notice.error {
        background: var(--error-color, #db4437);
        color: #fff;
      }
      .scrim {
        position: fixed;
        inset: 0;
        background: rgba(0, 0, 0, 0.4);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 20;
        padding: 16px;
      }
      .dialog {
        background: var(--card-background-color, #fff);
        border-radius: 12px;
        padding: 20px;
        max-width: 480px;
        width: 100%;
        box-shadow: 0 4px 24px rgba(0, 0, 0, 0.3);
      }
      .dialog p {
        white-space: pre-line;
        line-height: 1.4;
      }
      .dialog .row {
        justify-content: flex-end;
      }
    `,
  ];

  connectedCallback(): void {
    super.connectedCallback();
    this.addEventListener("rs-notice", this.onNotice as EventListener);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this.removeEventListener("rs-notice", this.onNotice as EventListener);
  }

  private onNotice = (e: CustomEvent<Notice>): void => {
    this.notice = e.detail;
    window.clearTimeout(this.noticeTimer);
    this.noticeTimer = window.setTimeout(() => (this.notice = undefined), e.detail.error ? 8000 : 3500);
  };

  /** Ask the user to choose. Resolves null if the dialog is dismissed. */
  private ask = <T,>(options: AskOptions<T>): Promise<T | null> =>
    new Promise((resolve) => {
      this.dialog = { ...(options as AskOptions<unknown>), resolve: resolve as (v: unknown) => void };
    });

  private answer(value: unknown): void {
    const dialog = this.dialog;
    this.dialog = undefined;
    dialog?.resolve(value);
  }

  render() {
    if (!this.hass) return nothing;
    return html`
      <header>
        ${this.narrow
          ? html`<button class="icon" title="Menu" @click=${() => fire(this, "hass-toggle-menu")}>
              ${icon(icons.menu, 24)}
            </button>`
          : nothing}
        <span class="title">Ribbesteker</span>
        <nav role="tablist">
          ${(["cook", "recipes"] as const).map(
            (tab) => html`<button role="tab" aria-selected=${this.tab === tab} @click=${() => (this.tab = tab)}>
              ${tab === "cook" ? "Cook" : "Recipes"}
            </button>`,
          )}
        </nav>
      </header>
      <main>
        ${this.tab === "cook"
          ? html`<rs-cook-view .hass=${this.hass} .ask=${this.ask} .narrow=${this.narrow}></rs-cook-view>`
          : this.view.name === "list"
          ? html`<rs-recipe-list
              .hass=${this.hass}
              .ask=${this.ask}
              @open-recipe=${(e: CustomEvent<{ id: string | null }>) =>
                (this.view = { name: "editor", recipeId: e.detail.id })}
            ></rs-recipe-list>`
          : html`<rs-recipe-editor
              .hass=${this.hass}
              .ask=${this.ask}
              .recipeId=${this.view.recipeId}
              .narrow=${this.narrow}
              @close-editor=${() => (this.view = { name: "list" })}
            ></rs-recipe-editor>`}
      </main>
      ${this.notice
        ? html`<div class="notice ${this.notice.error ? "error" : ""}" role="status">${this.notice.text}</div>`
        : nothing}
      ${this.dialog
        ? html`<div class="scrim" @click=${(e: Event) => e.target === e.currentTarget && this.answer(null)}>
            <div class="dialog" role="dialog" aria-modal="true">
              <h2>${this.dialog.title}</h2>
              <p>${this.dialog.text}</p>
              <div class="row">
                <button @click=${() => this.answer(null)}>Cancel</button>
                ${this.dialog.choices.map(
                  (c: Choice<unknown>) =>
                    html`<button class=${c.kind ?? ""} @click=${() => this.answer(c.value)}>${c.label}</button>`,
                )}
              </div>
            </div>
          </div>`
        : nothing}
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "ribbesteker-panel": RibbestekerPanel;
  }
}
