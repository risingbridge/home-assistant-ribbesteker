import { describe, expect, it } from "vitest";

import type { PhaseJson } from "./api";
import {
  describeEnd,
  duplicate,
  endKind,
  formatClock,
  describePath,
  formatMinutes,
  freeId,
  getPath,
  issuesAt,
  issuesUnder,
  movePhase,
  newRecipe,
  numberOrUndefined,
  ovenKind,
  parseJsonText,
  parsePath,
  setEndKind,
  setOvenKind,
  setPath,
  slugify,
} from "./model";

const timed: PhaseJson = { id: "cook", name: "Cook", oven: { temp: 180, mode: "fan" }, duration_minutes: 60 };

describe("ids", () => {
  it("slugifies names, Norwegian letters too", () => {
    expect(slugify("Langtidsstekt ribbe (NRK)")).toBe("langtidsstekt_ribbe_nrk");
    expect(slugify("Pinnekjøtt på rist")).toBe("pinnekjott_pa_rist");
    expect(slugify("Ærlig talt")).toBe("aerlig_talt");
    expect(slugify("!!!")).toBe("");
  });

  it("finds a free id", () => {
    expect(freeId("test", [])).toBe("test");
    expect(freeId("test", ["test", "test_2"])).toBe("test_3");
    expect(freeId("x".repeat(70), ["x".repeat(64)])).toHaveLength(64);
  });

  it("duplicates with a new id and name, without touching the original", () => {
    const original = newRecipe("ribbe");
    const copy = duplicate(original, ["ribbe", "ribbe_copy"]);
    expect(copy.id).toBe("ribbe_copy_2");
    expect(copy.name).toBe("My recipe (copy)");
    copy.phases[0].name = "Changed";
    expect(original.phases[0].name).toBe("Preheat");
  });
});

describe("end rules", () => {
  it("time → confirm keeps the length as the planning length and adds a deadline", () => {
    const p = setEndKind(timed, "confirm");
    expect(p.end).toBe("confirm");
    expect(p.nominal_minutes).toBe(60);
    expect(p.duration_minutes).toBeUndefined();
    expect(p.deadline_minutes).toBe(240);
    expect(p.on_deadline).toBe("oven_off");
    expect(endKind(p)).toBe("confirm");
  });

  it("confirm with the oven off needs no deadline", () => {
    const p = setEndKind({ ...timed, oven: "off" }, "confirm");
    expect(p.deadline_minutes).toBeUndefined();
  });

  it("time → core → time round-trips the length", () => {
    const core = setEndKind(timed, "core");
    expect(core.end).toEqual({ core_at_least: 60, min_minutes: 30, max_minutes: 120 });
    expect(core.nominal_minutes).toBe(60);
    expect(endKind(core)).toBe("core");
    const back = setEndKind(core, "time");
    expect(back.end).toBeUndefined();
    expect(back.duration_minutes).toBe(60);
    expect(back.nominal_minutes).toBeUndefined();
  });

  it("confirm → time drops the deadline", () => {
    const p = setEndKind(setEndKind(timed, "confirm"), "time");
    expect(p.deadline_minutes).toBeUndefined();
    expect(p.on_deadline).toBeUndefined();
  });
});

describe("oven", () => {
  it("switches between keep, off and heat, remembering nothing it should not", () => {
    expect(ovenKind({ id: "a", name: "A" })).toBe("keep");
    expect(setOvenKind(timed, "off").oven).toBe("off");
    expect(setOvenKind({ id: "a", name: "A", oven: "off" }, "heat").oven).toEqual({ temp: 180, mode: "fan" });
    expect(setOvenKind(timed, "heat").oven).toEqual({ temp: 180, mode: "fan" });
  });
});

describe("paths", () => {
  it("parses validator paths", () => {
    expect(parsePath("phases[2].oven.temp")).toEqual(["phases", 2, "oven", "temp"]);
    expect(parsePath("phases[0].checkpoint.table[1][0]")).toEqual(["phases", 0, "checkpoint", "table", 1, 0]);
    expect(parsePath("name")).toEqual(["name"]);
  });

  it("sets and removes values without changing the input", () => {
    const recipe = newRecipe();
    const changed = setPath(recipe, "phases[1].oven.temp", 200);
    expect(getPath(changed, "phases[1].oven.temp")).toBe(200);
    expect(getPath(recipe, "phases[1].oven.temp")).toBe(180);
    const removed = setPath(changed, "description", "");
    expect("description" in removed).toBe(false);
    const created = setPath(recipe, "phases[1].exit_warning.core_below", 90);
    expect(created.phases[1].exit_warning).toEqual({ core_below: 90 });
  });

  it("reads numbers from inputs", () => {
    expect(numberOrUndefined("")).toBeUndefined();
    expect(numberOrUndefined("12,5")).toBe(12.5);
    expect(numberOrUndefined("abc")).toBeUndefined();
  });

  it("describes paths for people", () => {
    const recipe = newRecipe();
    expect(describePath("phases[1].oven.temp", recipe)).toBe("Phase 2 (Cook) › oven › temp");
    expect(describePath("phases[7].name", recipe)).toBe("Phase 8 › name");
    expect(describePath("phases[0].checkpoint.table[1]", recipe)).toBe("Phase 1 (Preheat) › checkpoint › table › row 2");
    expect(describePath("default_estimate", recipe)).toBe("default estimate");
    expect(describePath("", recipe)).toBe("Recipe");
  });

  it("finds issues at and below a path", () => {
    const issues = [
      { path: "phases[1].oven.temp", message: "too hot" },
      { path: "phases[10].name", message: "missing" },
      { path: "phases[1]", message: "odd" },
    ];
    expect(issuesUnder(issues, "phases[1]")).toHaveLength(2);
    expect(issuesAt(issues, "phases[1].oven.temp")).toHaveLength(1);
  });
});

describe("phases", () => {
  it("moves phases within bounds", () => {
    const phases = newRecipe().phases;
    expect(movePhase(phases, 1, -1).map((p) => p.id)).toEqual(["cook", "preheat", "rest"]);
    expect(movePhase(phases, 0, -1)).toBe(phases);
    expect(movePhase(phases, 2, 1)).toBe(phases);
  });

  it("describes how a phase ends", () => {
    expect(describeEnd(timed)).toBe("1 h");
    expect(describeEnd({ id: "t", name: "T", before_start: { lead_minutes: 60 } })).toBe("60 min before start");
    expect(describeEnd(setEndKind(timed, "core"))).toBe("core ≥ 60 °C");
  });
});

describe("JSON text and display", () => {
  it("parses JSON objects only", () => {
    expect(parseJsonText('{"id": "a"}')).toEqual({ recipe: { id: "a" } });
    expect("error" in parseJsonText("[1]")).toBe(true);
    expect("error" in parseJsonText("{")).toBe(true);
  });

  it("formats durations", () => {
    expect(formatMinutes(245)).toBe("4 h 5 min");
    expect(formatMinutes(60)).toBe("1 h");
    expect(formatMinutes(15)).toBe("15 min");
    expect(formatClock(245)).toBe("4:05");
    expect(formatClock(-15)).toBe("−0:15");
  });
});
