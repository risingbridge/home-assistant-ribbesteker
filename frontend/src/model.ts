// Pure helpers for editing recipe JSON. The form changes recipes only through these, so
// the form ↔ JSON mapping is covered by unit tests (model.test.ts).

import type { CoreEndJson, EndJson, Issue, OvenJson, PhaseJson, RecipeJson } from "./api";

export const FORMAT = "ribbesteker-recipe";
export const SCHEMA_VERSION = 1;
export const MAX_OVEN_TEMP = 210;
const ID_RE = /^[a-z0-9][a-z0-9_]{0,63}$/;

export type EndKind = "time" | "confirm" | "core";
export type OvenKind = "keep" | "off" | "heat";

/** A deep copy, so edits never change the object the caller still holds. */
export function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

/** The smallest valid recipe: prepare and put it in, cook for an hour, rest. */
export function newRecipe(id = "my_recipe"): RecipeJson {
  return {
    format: FORMAT,
    schema_version: SCHEMA_VERSION,
    id,
    name: "My recipe",
    language: "en",
    phases: [
      {
        id: "preheat",
        name: "Preheat",
        oven: { temp: 180, mode: "fan" },
        before_start: { lead_minutes: 15 },
        starts_cook: true,
        end: "confirm",
        nominal_minutes: 15,
        deadline_minutes: 60,
        on_deadline: "oven_off",
        action: { text: "Put it in the oven and confirm.", needs_confirm: true },
      },
      { id: "cook", name: "Cook", oven: { temp: 180, mode: "fan" }, duration_minutes: 60 },
      {
        id: "rest",
        name: "Rest",
        oven: "off",
        duration_minutes: 10,
        action: { text: "Take it out and let it rest.", needs_confirm: true },
      },
    ],
  };
}

/** Turn any text into an id the validator accepts, or "" if nothing is left. */
export function slugify(text: string): string {
  return text
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/æ/g, "ae")
    .replace(/ø/g, "o")
    .replace(/å/g, "a")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 64);
}

export function isValidId(id: string): boolean {
  return ID_RE.test(id);
}

/** An id that is not in ``taken``: base, base_2, base_3 … within 64 characters. */
export function freeId(base: string, taken: Iterable<string>): string {
  const used = new Set(taken);
  const root = slugify(base) || "recipe";
  if (!used.has(root)) return root;
  for (let n = 2; ; n++) {
    const suffix = `_${n}`;
    const candidate = root.slice(0, 64 - suffix.length) + suffix;
    if (!used.has(candidate)) return candidate;
  }
}

/** An editable copy of a recipe (built-in ones are read-only). */
export function duplicate(recipe: RecipeJson, taken: Iterable<string>): RecipeJson {
  const copy = clone(recipe);
  copy.id = freeId(`${recipe.id}_copy`, taken);
  copy.name = `${recipe.name} (copy)`;
  return copy;
}

// ----- phases --------------------------------------------------------------------

export function endKind(phase: PhaseJson): EndKind {
  const end = phase.end ?? "time";
  if (end === "confirm") return "confirm";
  if (typeof end === "object") return "core";
  return "time";
}

/** Change how a phase ends, moving its length to the field that kind uses. */
export function setEndKind(phase: PhaseJson, kind: EndKind): PhaseJson {
  const p = clone(phase);
  const length = p.duration_minutes ?? p.nominal_minutes ?? 60;
  delete p.duration_minutes;
  delete p.nominal_minutes;
  if (kind !== "confirm") {
    delete p.deadline_minutes;
    delete p.on_deadline;
  }
  if (kind === "time") {
    delete p.end;
    p.duration_minutes = length;
  } else if (kind === "confirm") {
    p.end = "confirm";
    p.nominal_minutes = length;
    if (p.oven !== "off") {
      p.deadline_minutes ??= length * 4;
      p.on_deadline ??= "oven_off";
    }
  } else {
    const previous = typeof phase.end === "object" ? phase.end : undefined;
    const end: CoreEndJson = previous ?? {
      core_at_least: 60,
      min_minutes: Math.max(1, Math.round(length / 2)),
      max_minutes: length * 2,
    };
    p.end = end;
    p.nominal_minutes = length;
  }
  return p;
}

export function ovenKind(phase: PhaseJson): OvenKind {
  const oven = phase.oven ?? "keep";
  if (oven === "keep" || oven === "off") return oven;
  return "heat";
}

export function setOvenKind(phase: PhaseJson, kind: OvenKind): PhaseJson {
  const p = clone(phase);
  if (kind === "heat") {
    const current = p.oven;
    p.oven = typeof current === "object" ? current : { temp: 180, mode: "fan" };
  } else {
    p.oven = kind;
  }
  return p;
}

export function isBeforeStart(phase: PhaseJson): boolean {
  return phase.before_start !== undefined;
}

export function newPhase(taken: Iterable<string>): PhaseJson {
  return { id: freeId("phase", taken), name: "New phase", oven: "keep", duration_minutes: 30 };
}

/** Move phase ``index`` up (-1) or down (+1). Out of range: unchanged. */
export function movePhase(phases: PhaseJson[], index: number, by: -1 | 1): PhaseJson[] {
  const to = index + by;
  if (index < 0 || index >= phases.length || to < 0 || to >= phases.length) return phases;
  const copy = phases.slice();
  [copy[index], copy[to]] = [copy[to], copy[index]];
  return copy;
}

// ----- generic path updates ----------------------------------------------------------

type Key = string | number;

/** Parse "phases[2].oven.temp" into ["phases", 2, "oven", "temp"]. */
export function parsePath(path: string): Key[] {
  const keys: Key[] = [];
  for (const part of path.split(".")) {
    if (!part) continue;
    const match = /^([^[\]]*)((?:\[\d+\])*)$/.exec(part);
    if (!match) {
      keys.push(part);
      continue;
    }
    if (match[1]) keys.push(match[1]);
    for (const index of match[2].matchAll(/\[(\d+)\]/g)) keys.push(Number(index[1]));
  }
  return keys;
}

export function getPath(obj: unknown, path: string): unknown {
  let value: unknown = obj;
  for (const key of parsePath(path)) {
    if (value === null || typeof value !== "object") return undefined;
    value = (value as Record<Key, unknown>)[key];
  }
  return value;
}

/** A copy of ``obj`` with ``path`` set. ``undefined`` or "" removes an object key. */
export function setPath<T>(obj: T, path: string, value: unknown): T {
  const keys = parsePath(path);
  const root = clone(obj) as unknown as Record<Key, unknown>;
  let node = root;
  keys.forEach((key, i) => {
    const last = i === keys.length - 1;
    if (last) {
      if ((value === undefined || value === "") && !Array.isArray(node)) delete node[key];
      else node[key] = value;
      return;
    }
    if (node[key] === null || typeof node[key] !== "object") {
      node[key] = typeof keys[i + 1] === "number" ? [] : {};
    }
    node = node[key] as Record<Key, unknown>;
  });
  return root as unknown as T;
}

/** Number input to JSON: "" is "not set", anything else a number. */
export function numberOrUndefined(text: string): number | undefined {
  if (text.trim() === "") return undefined;
  const value = Number(text.replace(",", "."));
  return Number.isFinite(value) ? value : undefined;
}

// ----- validation issues ---------------------------------------------------------------

/** Issues exactly at ``path``. */
export function issuesAt(issues: Issue[], path: string): Issue[] {
  return issues.filter((i) => i.path === path);
}

/** Issues at ``prefix`` or anywhere below it. */
export function issuesUnder(issues: Issue[], prefix: string): Issue[] {
  return issues.filter(
    (i) => i.path === prefix || i.path.startsWith(prefix + ".") || i.path.startsWith(prefix + "["),
  );
}

// ----- JSON text ------------------------------------------------------------------------

export function toJsonText(recipe: RecipeJson): string {
  return JSON.stringify(recipe, null, 2);
}

export function parseJsonText(text: string): { recipe: RecipeJson } | { error: string } {
  try {
    const value = JSON.parse(text) as unknown;
    if (value === null || typeof value !== "object" || Array.isArray(value)) {
      return { error: "The JSON must be an object." };
    }
    return { recipe: value as RecipeJson };
  } catch (err) {
    return { error: err instanceof Error ? err.message : String(err) };
  }
}

// ----- display ----------------------------------------------------------------------------

/** 245 → "4 h 5 min". */
export function formatMinutes(minutes: number): string {
  const total = Math.round(minutes);
  const sign = total < 0 ? "−" : "";
  const h = Math.floor(Math.abs(total) / 60);
  const m = Math.abs(total) % 60;
  if (h && m) return `${sign}${h} h ${m} min`;
  if (h) return `${sign}${h} h`;
  return `${sign}${m} min`;
}

/** 245 → "4:05", for a time axis from the start. */
export function formatClock(minutes: number): string {
  const total = Math.round(minutes);
  const sign = total < 0 ? "−" : "";
  const abs = Math.abs(total);
  return `${sign}${Math.floor(abs / 60)}:${String(abs % 60).padStart(2, "0")}`;
}

/** "keep", "off" or "170 °C top and bottom", to follow "oven". */
export function describeOven(oven: OvenJson | undefined): string {
  if (oven === undefined || oven === "keep") return "keep";
  if (oven === "off") return "off";
  return `${oven.temp} °C ${oven.mode === "fan" ? "fan" : "top and bottom"}`;
}

/** A validator path for people: "phases[3].oven.temp" → "Phase 4 (Stage 2) › oven › temp". */
export function describePath(path: string, recipe: RecipeJson): string {
  if (!path) return "Recipe";
  const keys = parsePath(path);
  const parts: string[] = [];
  for (let i = 0; i < keys.length; i++) {
    const key = keys[i];
    const next = keys[i + 1];
    if ((key === "phases" || key === "estimates") && typeof next === "number") {
      const item = (recipe[key] as { name?: string; label?: string; id?: string }[] | undefined)?.[next];
      const title = item?.name || item?.label || item?.id;
      parts.push(`${key === "phases" ? "Phase" : "Estimate"} ${next + 1}${title ? ` (${title})` : ""}`);
      i++;
    } else if (typeof key === "number") {
      parts.push(`row ${key + 1}`);
    } else {
      parts.push(key.replaceAll("_", " "));
    }
  }
  return parts.join(" › ");
}

export function describeEnd(phase: PhaseJson): string {
  const end: EndJson = phase.end ?? "time";
  if (isBeforeStart(phase) && end === "time") return `${phase.before_start!.lead_minutes} min before start`;
  if (end === "confirm") return "when confirmed";
  if (typeof end === "object") return `core ≥ ${end.core_at_least} °C`;
  return phase.duration_minutes !== undefined ? formatMinutes(phase.duration_minutes) : "";
}
