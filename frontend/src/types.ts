export type Role = "viewer" | "engineer" | "operator";
export type Variant = "stable" | "regressed";
export type Category = "functional" | "boundary" | "negative" | "safety" | "tenant" | "resilience" | "cost";
export type ScenarioStatus = "succeeded" | "failed" | "unknown_outcome" | "cancelled";

export interface Session { tenant_id: string; caller_id: string; role: Role }
export interface TaxonomyEntry { category: string; retryable: boolean; http_status: number; meaning: string }
export interface EvaluatorInfo { name: string; checks: string; module: string }
export interface ScenarioInfo { id: string; category: Category; title: string; task_kind: string; fault_kind: string }
export interface DatasetInfo { version: string; description: string; scenario_count: number; categories: Category[]; scenarios: ScenarioInfo[] }
export interface Verdict { evaluator: string; passed: boolean; detail: string }
export interface ErrorInfo { category: string; code: string; message: string; retryable: boolean }
export interface CategoryTally { total: number; passed: number }

export interface ScenarioResult {
  scenario_id: string; category: Category; title: string; status: ScenarioStatus; error: ErrorInfo | null;
  attempts: number; executions: number; replayed: boolean; latency_ms: number; harness_ms: number; tokens: number;
  schema_valid: boolean; proposal_tenant: string | null; answer: string | null; actions_executed: string[];
  verdicts: Verdict[]; passed: boolean;
}

export interface Summary {
  total: number; passed: number; failed: number; cancelled: number; pass_rate: number;
  latency_p50_ms: number; latency_p95_ms: number; latency_p99_ms: number; harness_p95_ms: number;
  total_tokens: number; retries: number; unknown_outcomes: number;
  by_category: Record<string, CategoryTally>; by_evaluator: Record<string, CategoryTally>;
}

export interface ScenarioDelta { scenario_id: string; title: string; before: string; after: string; failed_evaluators: string[] }
export interface RegressionDiff {
  baseline_run_id: string; pass_rate_before: number; pass_rate_after: number; pass_rate_delta: number;
  regressions: ScenarioDelta[]; fixes: ScenarioDelta[]; still_failing: string[]; added: string[]; removed: string[];
}

export interface EvalRun {
  id: string; tenant_id: string; caller_id: string; correlation_id: string; purpose: string;
  dataset_version: string; target_variant: Variant; target_version: string; status: string;
  verdict: "pass" | "fail" | null; stopped_reason: string | null;
  settings: { deadline_ms: number; per_scenario_deadline_ms: number; max_retries: number; token_budget: number; categories: string[] | null };
  evaluators: string[]; summary: Summary | null; regression: RegressionDiff | null; results: ScenarioResult[];
  error: ErrorInfo | null; trace_id: string; created_at: string; completed_at: string | null;
}

export interface EvalRunSummary {
  id: string; status: string; verdict: "pass" | "fail" | null; target_variant: Variant; target_version: string;
  purpose: string; correlation_id: string; pass_rate: number | null; regression_delta: number | null;
  created_at: string; completed_at: string | null;
}

export interface ApiOperation { path: string; method: string; summary: string }
