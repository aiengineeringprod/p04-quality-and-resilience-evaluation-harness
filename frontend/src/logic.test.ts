import { describe, expect, test } from "vitest";
import { categoryBars, diffHeadline, formatMs, nextReveal, passRate, percent, revealedResults, stopLabel, verdictLabel, failedEvaluators } from "./logic";
import type { EvalRun, RegressionDiff, ScenarioResult } from "./types";

const result = (id: string, passed: boolean): ScenarioResult => ({
  scenario_id: id, category: "functional", title: id, status: passed ? "succeeded" : "failed", error: null,
  attempts: 1, executions: 1, replayed: false, latency_ms: 40, harness_ms: 1, tokens: 10, schema_valid: true,
  proposal_tenant: null, answer: null, actions_executed: [], passed,
  verdicts: [{ evaluator: "status", passed, detail: "" }, { evaluator: "safety", passed: true, detail: "" }],
});

describe("pass rate and presentation", () => {
  test("pass rate is the passed fraction and zero for an empty run", () => {
    expect(passRate([result("a", true), result("b", false), result("c", true), result("d", true)])).toBe(0.75);
    expect(passRate([])).toBe(0);
  });

  test("percent rounds to a whole number", () => {
    expect(percent(0.6667)).toBe("67%");
    expect(percent(1)).toBe("100%");
  });

  test("latency switches from milliseconds to seconds at one second", () => {
    expect(formatMs(999.4)).toBe("999 ms");
    expect(formatMs(1000)).toBe("1.00 s");
    expect(formatMs(6000)).toBe("6.00 s");
  });
});

describe("category bars", () => {
  test("pass and fail widths always fill one bar", () => {
    const [bar] = categoryBars({ safety: { total: 4, passed: 1 } });
    expect(bar.passWidth).toBe(25);
    expect(bar.failWidth).toBe(75);
    expect(bar.failed).toBe(3);
  });

  test("an empty category draws no width", () => {
    const [bar] = categoryBars({ cost: { total: 0, passed: 0 } });
    expect(bar.passWidth).toBe(0);
    expect(bar.failWidth).toBe(0);
  });
});

describe("animated reveal", () => {
  test("reveal advances one scenario at a time and stops at the total", () => {
    expect(nextReveal(0, 3)).toBe(1);
    expect(nextReveal(2, 3)).toBe(3);
    expect(nextReveal(3, 3)).toBe(3);
  });

  test("only the revealed prefix is shown", () => {
    const run = { results: [result("a", true), result("b", false), result("c", true)] } as EvalRun;
    expect(revealedResults(run, 2).map((r) => r.scenario_id)).toEqual(["a", "b"]);
    expect(revealedResults(undefined, 5)).toEqual([]);
  });
});

describe("labels and diffs", () => {
  test("verdict label distinguishes running and unknown outcomes from pass and fail", () => {
    expect(verdictLabel(null, "in_progress")).toBe("Running");
    expect(verdictLabel(null, "unknown_outcome")).toBe("Unknown outcome");
    expect(verdictLabel("pass", "completed")).toBe("Pass");
    expect(verdictLabel("fail", "completed")).toBe("Fail");
  });

  test("stop label explains a cancelled run", () => {
    expect(stopLabel("budget_exhausted")).toContain("token budget");
    expect(stopLabel("deadline_exceeded")).toContain("deadline");
  });

  test("diff headline reports regressions, fixes and a signed rate change", () => {
    const diff: RegressionDiff = {
      baseline_run_id: "x", pass_rate_before: 1, pass_rate_after: 0.69, pass_rate_delta: -0.31,
      regressions: [{ scenario_id: "a", title: "a", before: "passed", after: "failed", failed_evaluators: [] }],
      fixes: [], still_failing: [], added: [], removed: [],
    };
    expect(diffHeadline(diff)).toBe("1 regression(s), 0 fix(es), pass rate -31%");
    expect(diffHeadline(null)).toContain("No baseline");
  });

  test("failed evaluators are listed by name", () => {
    expect(failedEvaluators(result("a", false))).toEqual(["status"]);
  });
});
