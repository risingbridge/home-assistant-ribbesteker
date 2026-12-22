// Types for recipe JSON and the websocket API (PLAN.md §9.7).

export interface Hass {
  callWS<T>(msg: Record<string, unknown>): Promise<T>;
  callService(domain: string, service: string, data?: Record<string, unknown>): Promise<unknown>;
  connection: {
    subscribeMessage<T>(callback: (msg: T) => void, msg: Record<string, unknown>): Promise<() => Promise<void>>;
  };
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

// ----- the cook (websocket ribbesteker/cook/*) --------------------------------------

export interface CookOven {
  temp: number | null;
  mode: "conventional" | "fan" | "off";
  text: string;
}

export interface TimelineEntry {
  phase: string;
  name: string;
  start: string;
  end: string | null;
  status: "done" | "current" | "planned";
  oven: { temp: number | null; mode: "conventional" | "fan" | "off" } | null;
}

/** [epoch seconds, core °C, oven °C] */
export type HistoryPoint = [number, number | null, number | null];

export interface RecipeChoice {
  id: string;
  name: string;
  default_estimate: string | null;
  estimates: { id: string; label: string }[];
}

export interface DryRunInfo {
  speed: number;
  auto_confirm: boolean;
  oven: boolean;
  oven_temperature: number;
}

export interface ProbeReading {
  entity: string;
  name: string;
  temperature: number | null;
  status: "ok" | "no_reading" | "implausible" | "moved" | "not_rising" | "ignored";
  /** The coldest one, which the core comes from. */
  used: boolean;
}

export interface CookState {
  configured: true;
  name: string;
  now: string;
  speed: number;
  dry_run: DryRunInfo | null;
  active: boolean;
  status: "idle" | "scheduled" | "preparing" | "cooking" | "attention" | "problem" | "resting" | "done" | "aborted";
  urgent: boolean;
  since: string | null;
  recipe: { id: string; name: string } | null;
  phase: string;
  phase_name: string;
  phase_started_at: string | null;
  awaiting_confirm: boolean;
  action: { text: string; urgent: boolean; needs_confirm: boolean } | null;
  next_phase: string | null;
  next_phase_name: string | null;
  next_phase_at: string | null;
  predicted_finish: string | null;
  start_time: string | null;
  estimate: string | null;
  checkpoint_core: number | null;
  core: number | null;
  core_rate: number | null;
  expected_core: number | null;
  core_eta: string | null;
  alerts: string[];
  /** The probe. ``manual``: readings are entered by hand; ``settable``: a helper we can set. */
  probe: {
    entity: string;
    manual: boolean;
    settable: boolean;
    reading_needed: boolean;
    /** Each probe, when there are several. */
    probes: ProbeReading[];
  };
  oven: {
    target: CookOven | null;
    pending: CookOven | null;
    failed: string | null;
    controllable: boolean;
    control: boolean;
    verified: boolean;
    temperature: number | null;
  };
  timeline: TimelineEntry[];
  expected_curve: [number, number][];
  selection: {
    recipe: string;
    estimate: string | null;
    start_time: string | null;
    recipes: RecipeChoice[];
  };
  history: { reset: boolean; points: HistoryPoint[] };
}

export type CookMessage = CookState | { configured: false };

export const cookApi = {
  subscribe: (hass: Hass, callback: (msg: CookMessage) => void) =>
    hass.connection.subscribeMessage<CookMessage>(callback, { type: "ribbesteker/cook/subscribe" }),
  select: (hass: Hass, data: { recipe?: string; estimate?: string; start_time?: string | null }) =>
    hass.callWS<null>({ type: "ribbesteker/cook/select", ...data }),
  ovenControl: (hass: Hass, enabled: boolean) =>
    hass.callWS<null>({ type: "ribbesteker/cook/oven_control", enabled }),
  service: (hass: Hass, service: string, data: Record<string, unknown> = {}) =>
    hass.callService("ribbesteker", service, data),
};
