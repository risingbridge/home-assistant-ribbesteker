import { describe, expect, it } from "vitest";

import type { CookState, TimelineEntry } from "./api";
import { alertText, canIgnore, chartSpan, cookNow, coreEstimated, countdown, mergeHistory, ovenSteps, parseReading, probeText, stepNumber } from "./cook";

const iso = (minutes: number) => new Date(Date.UTC(2026, 11, 24, 10, 0) + minutes * 60000).toISOString();

const timeline: TimelineEntry[] = [
  { phase: "render", name: "Stage 1", start: iso(0), end: iso(60), status: "done", oven: { temp: 170, mode: "conventional" } },
  { phase: "slow", name: "Stage 2", start: iso(60), end: iso(300), status: "current", oven: { temp: 90, mode: "fan" } },
  { phase: "grill", name: "Grill", start: iso(300), end: iso(305), status: "planned", oven: null },
  { phase: "rest", name: "Rest", start: iso(305), end: iso(315), status: "planned", oven: { temp: null, mode: "off" } },
];

describe("history", () => {
  it("replaces on reset and adds only newer points", () => {
    const first = mergeHistory([[1, 10, null]], { reset: true, points: [[5, 20, 170]] });
    expect(first).toEqual([[5, 20, 170]]);
    const more = mergeHistory(first, { reset: false, points: [[5, 20, 170], [65, 22, 170]] });
    expect(more).toEqual([[5, 20, 170], [65, 22, 170]]);
    expect(mergeHistory(more, { reset: false, points: [] })).toBe(more);
  });
});

describe("clock", () => {
  it("runs at the dry run's speed", () => {
    const state = { now: iso(0), speed: 60 };
    expect(cookNow(state, 1000, 2000) - Date.parse(iso(0))).toBe(60_000);
    expect(cookNow({ ...state, speed: 1 }, 1000, 2000) - Date.parse(iso(0))).toBe(1000);
  });

  it("counts down in plain words", () => {
    expect(countdown(-5)).toBe("now");
    expect(countdown(30_000)).toBe("under a minute");
    expect(countdown(12 * 60_000)).toBe("12 min");
    expect(countdown(72 * 60_000)).toBe("1 h 12 min");
    expect(countdown(120 * 60_000)).toBe("2 h");
  });
});

describe("chart", () => {
  it("carries the oven over a keep phase and ends with off", () => {
    expect(ovenSteps(timeline).map((s) => s[2])).toEqual([170, 90, 90, null]);
  });

  it("spans the timeline and the history", () => {
    const state = { timeline } as CookState;
    const start = Date.parse(iso(0)) / 1000;
    expect(chartSpan(state, [], start + 60)).toEqual([start, start + 315 * 60]);
    expect(chartSpan(state, [[start - 600, 10, null]], start)[0]).toBe(start - 600);
  });

  it("numbers the steps", () => {
    expect(stepNumber({ timeline } as CookState)).toEqual([2, 4]);
    expect(stepNumber({ timeline: [] as TimelineEntry[] } as CookState)).toBeNull();
  });
});

describe("alerts", () => {
  it("has a text for every alert, and a fallback", () => {
    expect(alertText("probe_stale")).toContain("core thermometer");
    expect(alertText("something_new")).toBe("something new");
  });
});

describe("parseReading", () => {
  it("reads a comma or a point, with or without the unit", () => {
    expect(parseReading("61,5")).toBe(61.5);
    expect(parseReading(" 61.5 °C ")).toBe(61.5);
    expect(parseReading("70°")).toBe(70);
    expect(parseReading("0")).toBe(0);
  });
  it("refuses what is not a core temperature", () => {
    expect(parseReading("")).toBeNull();
    expect(parseReading("hot")).toBeNull();
    expect(parseReading("700")).toBeNull();
    expect(parseReading("-3")).toBeNull();
  });
});

describe("probeText", () => {
  const probe = { entity: "sensor.a", name: "Left", temperature: 52.5, status: "ok" as const, used: true };
  it("names the probe in use and the ones set aside", () => {
    expect(probeText(probe)).toBe("Left: 52.5 °C, in use");
    expect(probeText({ ...probe, used: false })).toBe("Left: 52.5 °C");
    expect(probeText({ ...probe, used: false, status: "moved" })).toBe("Left: 52.5 °C, pulled out?");
    expect(probeText({ ...probe, used: false, temperature: null, status: "no_reading" })).toBe("Left: —, no reading");
  });
});

describe("coreEstimated", () => {
  const cook = (core: number, probes: number[]) => ({
    core,
    probe: {
      entity: "sensor.a", manual: false, settable: false, reading_needed: false,
      probes: probes.map((t, i) => ({ entity: `${i}`, name: `${i}`, temperature: t, status: "ok" as const, used: i === 0 })),
    },
  });
  it("is when the core is below the probe in use", () => {
    expect(coreEstimated(cook(61, [67]))).toBe(true);
    expect(coreEstimated(cook(61, [61, 67]))).toBe(false);
    expect(coreEstimated(cook(61, []))).toBe(false);
  });
});

describe("ignoring a probe by hand", () => {
  const probe = (entity: string, status: "ok" | "no_reading" | "ignored") => ({
    entity, name: entity, temperature: 40, status, used: false,
  });
  it("says who set it aside", () => {
    expect(probeText(probe("Left", "ignored"))).toBe("Left: 40.0 °C, ignored by you");
  });
  it("is not possible for the last one left", () => {
    const [a, b] = [probe("a", "ok"), probe("b", "no_reading")];
    expect(canIgnore(a, [a, b])).toBe(true);
    const ignored = probe("b", "ignored");
    expect(canIgnore(a, [a, ignored])).toBe(false);
    expect(canIgnore(ignored, [a, ignored])).toBe(false);
  });
});
