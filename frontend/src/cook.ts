// Pure helpers for the Cook tab (tested in cook.test.ts).

import type { CookState, HistoryPoint, TimelineEntry, ProbeReading } from "./api";

export const STATUS_TEXT: Record<CookState["status"], string> = {
  idle: "Ready for a cook",
  scheduled: "Scheduled",
  preparing: "Preparing",
  cooking: "Cooking",
  attention: "Your turn",
  problem: "Problem",
  resting: "Resting",
  done: "Done",
  aborted: "Aborted",
};

/** Short texts for the alert ids (the notifications say more). */
export const ALERT_TEXT: Record<string, string> = {
  probe_stale: "No reading from the core thermometer. Check the probe.",
  probe_implausible: "The core reading looks wrong. Is the probe touching bone, or out in the air?",
  core_behind: "The core is behind the recipe, so this step has been extended.",
  probe_moved: "The core temperature dropped suddenly. Is the probe back in the thickest part?",
  checkpoint_no_probe: "No core reading at the checkpoint; the plan uses your estimate.",
  core_low_at_exit: "The core is low for the end of this step.",
  deadline_passed: "Nobody confirmed in time, so the oven has been turned off.",
  core_target_not_reached: "The core did not reach its target in time.",
  oven_not_following: "The oven did not follow. Set it by hand, then press Oven set.",
};

export function alertText(id: string): string {
  return ALERT_TEXT[id] ?? id.replaceAll("_", " ");
}

/** The history after a message: a reset replaces it, otherwise points are added. */
export function mergeHistory(previous: HistoryPoint[], part: CookState["history"]): HistoryPoint[] {
  if (part.reset) return part.points.slice();
  if (!part.points.length) return previous;
  const last = previous.length ? previous[previous.length - 1][0] : -Infinity;
  return previous.concat(part.points.filter((p) => p[0] > last));
}

/** The cook's clock now (ms), from the server time in the last message. */
export function cookNow(state: Pick<CookState, "now" | "speed">, receivedAt: number, realNow: number): number {
  return Date.parse(state.now) + (realNow - receivedAt) * state.speed;
}

/** "1 h 12 min", "12 min", "under a minute"; past times are "now". */
export function countdown(ms: number): string {
  if (ms <= 0) return "now";
  const minutes = Math.ceil(ms / 60000);
  if (minutes <= 1) return "under a minute";
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h && m) return `${h} h ${m} min`;
  if (h) return `${h} h`;
  return `${m} min`;
}

/** "14:35", or "Thu 14:35" when it is not the same day as ``nowMs``. */
export function formatTime(at: string | number | null, nowMs: number, locale?: string): string {
  if (at === null) return "—";
  const date = new Date(typeof at === "number" ? at : Date.parse(at));
  const time = date.toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  if (new Date(nowMs).toDateString() === date.toDateString()) return time;
  return `${date.toLocaleDateString(locale, { weekday: "short" })} ${time}`;
}

/** The oven target per phase as [start s, end s, °C or null when off]; "keep" carries on. */
export function ovenSteps(timeline: TimelineEntry[]): [number, number, number | null][] {
  const steps: [number, number, number | null][] = [];
  let temp: number | null = null;
  for (const entry of timeline) {
    if (entry.oven) temp = entry.oven.mode === "off" ? null : entry.oven.temp;
    if (entry.end === null) continue;
    steps.push([Date.parse(entry.start) / 1000, Date.parse(entry.end) / 1000, temp]);
  }
  return steps;
}

/** The time span the chart shows, in epoch seconds. */
export function chartSpan(state: CookState, history: HistoryPoint[], nowS: number): [number, number] {
  const starts = [
    ...state.timeline.map((t) => Date.parse(t.start) / 1000),
    ...(history.length ? [history[0][0]] : []),
  ];
  const ends = [
    nowS,
    ...state.timeline.map((t) => (t.end ? Date.parse(t.end) / 1000 : nowS)),
    ...(history.length ? [history[history.length - 1][0]] : []),
  ];
  const from = starts.length ? Math.min(...starts) : nowS;
  const to = Math.max(...ends, from + 3600);
  return [from, to];
}

/** The phase number among the cook's phases, e.g. [3, 9]. */
export function stepNumber(state: CookState): [number, number] | null {
  const index = state.timeline.findIndex((t) => t.status === "current");
  return index < 0 ? null : [index + 1, state.timeline.length];
}

/** A hand-entered core reading: "61,5" or "61.5 °C" → 61.5. Null if it is not 0–120 °C. */
export function parseReading(text: string): number | null {
  const cleaned = text.trim().replace(",", ".").replace(/\s*°?\s*C?$/i, "");
  if (cleaned === "") return null;
  const value = Number(cleaned);
  if (!Number.isFinite(value) || value < 0 || value > 120) return null;
  return value;
}

const PROBE_TEXT: Record<ProbeReading["status"], string> = {
  ok: "",
  no_reading: "no reading",
  implausible: "wrong reading",
  moved: "pulled out?",
  not_rising: "not in the meat?",
  ignored: "ignored by you",
};

/** One of several probes in a line: "Left: 52.5 °C, in use", "Right: 22.0 °C, pulled out?". */
export function probeText(probe: ProbeReading): string {
  const value = probe.temperature === null ? "—" : `${probe.temperature.toFixed(1)} °C`;
  const note = probe.status === "ok" ? (probe.used ? "in use" : "") : PROBE_TEXT[probe.status];
  return `${probe.name}: ${value}${note ? `, ${note}` : ""}`;
}

/** Can this probe be set aside by hand? Not the last one the user has left in use. */
export function canIgnore(probe: ProbeReading, probes: ProbeReading[]): boolean {
  return probe.status !== "ignored" && probes.some((p) => p.entity !== probe.entity && p.status !== "ignored");
}

/** The coldest probe dropped out, so the core is taken to be below the ones left. */
export function coreEstimated(cook: Pick<CookState, "core" | "probe">): boolean {
  const used = cook.probe.probes.find((p) => p.used);
  if (!used || used.temperature === null || cook.core === null) return false;
  return used.temperature - cook.core > 0.2;
}
