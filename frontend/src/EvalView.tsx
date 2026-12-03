import { useEffect, useState } from "react";
import type { CSSProperties } from "react";
import { Check, GitCompare, ShieldAlert, Timer, X } from "lucide-react";
import { categoryBars, diffHeadline, failedEvaluators, formatMs, nextReveal, percent, revealedResults, stopLabel, verdictLabel } from "./logic";
import type { EvalRun, RegressionDiff, ScenarioResult, Summary } from "./types";

const TICK_MS = 140;

export function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function"
    && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

// Reveals scenarios one by one for a finished run, so the evaluation reads as a live run.
// With reduced motion, or when no run is selected, everything is shown at once.
export function useReveal(run: EvalRun | undefined): number {
  const total = run?.results.length ?? 0;
  const [revealed, setRevealed] = useState(() => (prefersReducedMotion() ? total : 0));
  useEffect(() => {
    if (!run) return undefined;
    if (prefersReducedMotion()) {
      setRevealed(total);
      return undefined;
    }
    setRevealed(0);
    const timer = window.setInterval(() => {
      setRevealed((current) => {
        const next = nextReveal(current, total);
        if (next >= total) window.clearInterval(timer);
        return next;
      });
    }, TICK_MS);
    return () => window.clearInterval(timer);
  }, [run?.id, total]);
  return revealed;
}

export function StatusPill({ status }: { status: string }) {
  return <span className={`status status-${status}`}><span />{status.replace("_", " ")}</span>;
}

export function VerdictPill({ verdict, status }: { verdict: EvalRun["verdict"]; status: string }) {
  const label = verdictLabel(verdict, status);
  const tone = label === "Pass" ? "pass" : label === "Running" ? "running" : "fail";
  return <span className={`verdict verdict-${tone}`} role="status">{label}</span>;
}

export function RunStats({ run }: { run: EvalRun }) {
  const summary = run.summary;
  const tiles: [string, string, string][] = summary ? [
    ["PASS RATE", percent(summary.pass_rate), `${summary.passed} of ${summary.total} scenarios`],
    ["LATENCY p50 / p95", `${formatMs(summary.latency_p50_ms)} / ${formatMs(summary.latency_p95_ms)}`, `p99 ${formatMs(summary.latency_p99_ms)}, simulated dependency time`],
    ["TOKENS CHARGED", String(summary.total_tokens), `${summary.retries} retried attempt(s) included`],
    ["UNKNOWN OUTCOMES", String(summary.unknown_outcomes), "Never retried, never counted as success"],
  ] : [["STATUS", "Running", "Waiting for the run to finish"]];
  return <div className="stat-grid eval-stats">{tiles.map(([label, value, caption]) =>
    <article className="stat-card" key={label}><span>{label}</span><strong>{value}</strong><small>{caption}</small></article>)}</div>;
}

export function CategoryBars({ summary }: { summary: Summary }) {
  return <div className="bar-panel" aria-label="Pass and fail by category">
    <div className="bar-legend"><span className="legend pass">passed</span><span className="legend fail">failed</span></div>
    {categoryBars(summary.by_category).map((bar) =>
      <div className="bar-row" key={bar.category}>
        <span className="bar-label">{bar.category}<small>{bar.passed}/{bar.total}</small></span>
        <div className="pf-bar" role="img" aria-label={`${bar.category}: ${bar.passed} passed, ${bar.failed} failed`}>
          <span className="pf-pass" style={{ "--w": `${bar.passWidth}%` } as CSSProperties} />
          <span className="pf-fail" style={{ "--w": `${bar.failWidth}%` } as CSSProperties} />
        </div>
      </div>)}
  </div>;
}

export function EvaluatorStrip({ result }: { result: ScenarioResult }) {
  return <div className="evaluator-strip" aria-label="Evaluator verdicts">{result.verdicts.map((verdict) =>
    <span key={verdict.evaluator} title={`${verdict.evaluator}: ${verdict.detail}`}
      className={`ev-chip ${verdict.passed ? "ok" : "bad"}`}>
      {verdict.passed ? <Check size={11} /> : <X size={11} />}{verdict.evaluator}</span>)}</div>;
}

export function ScenarioList({ results, total }: { results: ScenarioResult[]; total: number }) {
  return <ol className="scenario-list" aria-label="Scenario results">
    {results.map((result) => <li className={`scenario-row ${result.passed ? "row-pass" : "row-fail"}`} key={result.scenario_id}>
      <div className="scenario-head">
        <span className="scenario-id">{result.scenario_id}</span>
        <span className="chip">{result.category}</span>
        <span className="scenario-title">{result.title}</span>
        <StatusPill status={result.status} />
        <span className={`result-mark ${result.passed ? "ok" : "bad"}`}>{result.passed ? "PASS" : "FAIL"}</span>
      </div>
      <div className="pf-bar slim" aria-hidden="true"><span className={result.passed ? "pf-pass" : "pf-fail"} style={{ "--w": "100%" } as CSSProperties} /></div>
      <div className="scenario-meta">
        <span>{result.attempts} attempt(s)</span><span>{formatMs(result.latency_ms)}</span>
        <span>{result.tokens} tokens</span>{result.replayed && <span>replayed, not re-executed</span>}
        {result.error && <code>{result.error.code}</code>}
      </div>
      <EvaluatorStrip result={result} />
      {!result.passed && <p className="failure-note"><ShieldAlert size={13} /> Failed: {failedEvaluators(result).join(", ")}</p>}
    </li>)}
    {results.length < total && <li className="scenario-row pending"><span>{total - results.length} more scenario(s) to show...</span></li>}
  </ol>;
}

export function RegressionPanel({ diff }: { diff: RegressionDiff | null }) {
  return <article className="card regression-panel" aria-label="Regression diff">
    <div className="card-heading"><div><span className="eyebrow">REGRESSION DIFF</span><h2>Against the baseline</h2></div><GitCompare className="teal" size={20} /></div>
    <p className="outcome-sentence">{diffHeadline(diff)}</p>
    {diff && <>
      <div className="diff-columns">
        <div><h3 className="diff-title bad">Regressions</h3>{diff.regressions.length === 0 ? <p className="muted small">None.</p> :
          <ul>{diff.regressions.map((item) => <li key={item.scenario_id}><code>{item.scenario_id}</code> passed before, now fails
            <small>{item.failed_evaluators.join(", ")}</small></li>)}</ul>}</div>
        <div><h3 className="diff-title good">Fixes</h3>{diff.fixes.length === 0 ? <p className="muted small">None.</p> :
          <ul>{diff.fixes.map((item) => <li key={item.scenario_id}><code>{item.scenario_id}</code> now passes</li>)}</ul>}</div>
      </div>
      <p className="muted small">Still failing: {diff.still_failing.length ? diff.still_failing.join(", ") : "none"}.
        {diff.added.length > 0 && ` Added: ${diff.added.length}.`}{diff.removed.length > 0 && ` Removed: ${diff.removed.length}.`}</p>
    </>}
  </article>;
}

export function RunDetail({ run, revealed }: { run: EvalRun; revealed: number }) {
  const shown = revealedResults(run, revealed);
  return <section className="run-detail fade-in" aria-label="Evaluation run">
    <div className="run-head card">
      <div><span className="eyebrow">RUN {run.id.slice(0, 8)} / {run.target_variant.toUpperCase()}</span>
        <h2>{run.target_version}</h2>
        <p className="muted small">{run.purpose} | correlation {run.correlation_id} | {stopLabel(run.stopped_reason)}</p></div>
      <VerdictPill verdict={run.verdict} status={run.status} />
    </div>
    {run.summary && <RunStats run={run} />}
    <div className="run-grid">
      <article className="card">
        <div className="card-heading"><div><span className="eyebrow">SCENARIOS</span><h2>Scenario results</h2></div><Timer className="teal" size={20} /></div>
        <ScenarioList results={shown} total={run.results.length} />
      </article>
      <div className="run-side">
        {run.summary && <article className="card"><span className="eyebrow">PASS / FAIL BY CATEGORY</span><CategoryBars summary={run.summary} /></article>}
        <RegressionPanel diff={run.regression} />
      </div>
    </div>
  </section>;
}
