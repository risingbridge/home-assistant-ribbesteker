// Types for recipe JSON and the websocket API (PLAN.md §9.7).

export interface Hass {
  callWS<T>(msg: Record<string, unknown>): Promise<T>;
  language?: string;
  locale?: { language?: string };
}

export type OvenMode = "conventional" | "fan";
export type OvenJson = "keep" | "off" | { temp: number; mode: OvenMode };
export type CoreEndJson = { core_at_least: number; min_minutes: number; max_minutes: number };
export type EndJson = "time" | "confirm" | CoreEndJson;

export interface ActionJson {
  text: string;
  needs_confirm?: boolean;
  reminder_minutes?: number;
  urgent?: boolean;
}

export interface CheckpointJson {
  sets_duration_of: string;
  table: [number, number][];
  round_minutes?: number;
  min_minutes: number;
  max_minutes: number;
}

export interface ExitGuardJson {
  min_core: number;
  extend_minutes: number;
  max_extension_minutes: number;
}

export interface PhaseJson {
  id: string;
  name: string;
  oven?: OvenJson;
  end?: EndJson;
  duration_minutes?: number;
  nominal_minutes?: number;
  before_start?: { lead_minutes: number };
  starts_cook?: boolean;
  deadline_minutes?: number;
  on_deadline?: "next" | "oven_off";
  action?: ActionJson;
  expected_core_at_end?: number;
  checkpoint?: CheckpointJson;
  exit_guard?: ExitGuardJson;
  exit_warning?: { core_below: number };
}

export interface EstimateJson {
  id: string;
  label: string;
  assumed_checkpoint_core: number;
}

export interface RecipeJson {
  format: "ribbesteker-recipe";
  schema_version: number;
  id: string;
  name: string;
  description?: string;
  source_url?: string;
  language?: string;
  default_estimate?: string;
  estimates?: EstimateJson[];
  phases: PhaseJson[];
}

export interface RecipeSummary {
  id: string;
  name: string;
  description: string;
  language: string | null;
  builtin: boolean;
  in_use: boolean;
}

export interface Issue {
  path: string;
  message: string;
}

export interface SimTimelineEntry {
  phase: string;
  name: string;
  start_minutes: number;
  end_minutes: number | null;
}

export interface SimResult {
  recipe_id: string;
  estimate: string | null;
  start: string;
  finished_at: string | null;
  total_minutes: number;
  timeline: SimTimelineEntry[];
  curve: { columns: ["minutes", "core", "oven"]; points: [number, number, number][] };
  alerts: string[];
  durations: Record<string, number>;
}

export interface WsError {
  code: string;
  message: string;
}

const P = "ribbesteker/recipes/";

export const api = {
  list: (hass: Hass) => hass.callWS<{ recipes: RecipeSummary[] }>({ type: P + "list" }),
  get: (hass: Hass, recipe_id: string) =>
    hass.callWS<{ recipe: RecipeJson; builtin: boolean; in_use: boolean }>({ type: P + "get", recipe_id }),
  validate: (hass: Hass, recipe: unknown) =>
    hass.callWS<{ valid: boolean; issues: Issue[] }>({ type: P + "validate", recipe }),
  save: (hass: Hass, recipe: RecipeJson) =>
    hass.callWS<{ recipe_id: string }>({ type: P + "save", recipe }),
  delete: (hass: Hass, recipe_id: string) => hass.callWS<null>({ type: P + "delete", recipe_id }),
  import: (hass: Hass, recipe: unknown, on_conflict: "replace" | "keep_both") =>
    hass.callWS<{ recipe_id: string }>({ type: P + "import", recipe, on_conflict }),
  export: (hass: Hass, recipe_id: string) =>
    hass.callWS<{ filename: string; recipe: RecipeJson }>({ type: P + "export", recipe_id }),
  simulate: (hass: Hass, recipe: RecipeJson, estimate?: string) =>
    hass.callWS<SimResult>({ type: P + "simulate", recipe, ...(estimate ? { estimate } : {}) }),
};

export function errorMessage(err: unknown): string {
  if (err && typeof err === "object" && "message" in err) return String((err as WsError).message);
  return String(err);
}
