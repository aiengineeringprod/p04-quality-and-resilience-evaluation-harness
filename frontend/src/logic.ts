// Pure presentation logic for evaluation runs. Kept free of React so it can be unit tested.
import type { EvalRun, RegressionDiff, ScenarioResult, Summary } from "./types";

export function passRate(results: Pick<ScenarioResult, "passed">[]): number {
  if (results.length === 0) return 0;
  return results.filter((result) => result.passed).length / results.length;
}

export function percent(fraction: number): string {
  return `${Math.round(fraction * 100)}%`;
}

export function formatMs(ms: number): string {
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(2)} s`;
}

export interface CategoryBar {
  category: string;
  total: number;
  passed: number;
  failed: number;
  passWidth: number;
  failWidth: number;
}

// Two widths in percent that always fit inside one bar: pass first, then fail.
export function categoryBars(byCategory: Summary["by_category"]): CategoryBar[] {
  return Object.entries(byCategory).map(([category, tally]) => {
    const failed = tally.total - tally.passed;
    const passWidth = tally.total === 0 ? 0 : (tally.passed / tally.total) * 100;
    return {
      category,
      total: tally.total,
      passed: tally.passed,
      failed,
      passWidth,
      failWidth: tally.total === 0 ? 0 : 100 - passWidth,
    };
  });
}

// Reveal one more scenario per tick until every scenario is visible.
export function nextReveal(current: number, total: number): number {
  return Math.min(total, current + 1);
}

export function revealedResults(run: EvalRun | undefined, revealed: number): ScenarioResult[] {
  return run ? run.results.slice(0, Math.max(0, revealed)) : [];
}

export function diffHeadline(diff: RegressionDiff | null): string {
  if (!diff) return "No baseline yet. This run becomes the baseline for the next one.";
  const signed = diff.pass_rate_delta > 0 ? `+${percent(diff.pass_rate_delta)}` : percent(diff.pass_rate_delta);
  return `${diff.regressions.length} regression(s), ${diff.fixes.length} fix(es), pass rate ${signed}`;
}

export function verdictLabel(verdict: EvalRun["verdict"], status: string): string {
  if (status === "in_progress") return "Running";
  if (status === "unknown_outcome") return "Unknown outcome";
  return verdict === "pass" ? "Pass" : "Fail";
}

export function stopLabel(reason: string | null): string {
  switch (reason) {
    case "deadline_exceeded": return "Stopped at the run deadline";
    case "budget_exhausted": return "Stopped at the token budget";
    case "completed": return "All selected scenarios ran";
    default: return "Not finished";
  }
}

export function failedEvaluators(result: ScenarioResult): string[] {
  return result.verdicts.filter((verdict) => !verdict.passed).map((verdict) => verdict.evaluator);
}

// Quiz scoring. Only the selected option of each question counts; unanswered questions score zero.
export function scoreQuiz(questions: { correct: number }[], answers: Record<number, number>): number {
  return questions.filter((question, index) => answers[index] === question.correct).length;
}

export function allAnswered(questionCount: number, answers: Record<number, number>): boolean {
  return Object.keys(answers).length === questionCount;
}
