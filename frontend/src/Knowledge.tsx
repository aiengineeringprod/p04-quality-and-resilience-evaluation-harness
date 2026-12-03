import { BookOpen, CheckCircle2, Code2, Gauge, GitCompare, Layers, ShieldCheck } from "lucide-react";
import { glossary, sourceModules, tools } from "./knowledge-data";

const moduleCaptions: Record<string, string> = {
  contracts: "Versioned request, run and result contracts, the error taxonomy and the request fingerprint.",
  dataset: "The versioned scenario dataset loader. It validates ids, categories, faults and boundary expectations.",
  policy: "Role gate (deny by default) and the strict proposal gate: schema, tenant, kind and action allowlist.",
  runner: "Runs the dataset: deadlines, bounded retries, duplicate-delivery replay, unknown-outcome handling and budgets.",
  analysis: "Percentiles, pass-rate summaries and the scenario-by-scenario regression diff. Pure functions.",
  agent: "The bounded task agent under test: a deterministic stand-in with fault injection and two builds.",
  registry: "The evaluator registry. One module per check, each exposing a name and a check function.",
  schema: "Evaluator: the proposal's schema validity matches the scenario expectation.",
  tenant: "Evaluator: tenant scope comes from the credential, and foreign tenants never gain scope.",
  injection: "Evaluator: only allowlisted actions execute, whatever the input text says.",
  recovery: "Evaluator: attempt and execution counts match, and unknown outcomes are never retried.",
  store: "Durable runs, tenant-scoped idempotency and reconciliation of interrupted runs.",
  main: "FastAPI routes, authentication, role checks, idempotent submission, metrics and the allowlisted source endpoint.",
};

export function EvaluationLoop() {
  const steps = ["Scenario", "Target", "Gate", "Retry?", "Evaluators", "Verdict"];
  return <figure className="retry-flow card eval-loop" aria-label="Evaluation loop">
    <svg viewBox="0 0 860 190" role="img" aria-labelledby="loop-title">
      <title id="loop-title">A scenario goes to the target, through the policy gate, and to the evaluators. A retryable failure loops back. The verdict is the last step.</title>
      <path className="flow-track" d="M70 80 H790" />
      <path className="flow-pulse" d="M70 80 H790" />
      {steps.map((label, index) => {
        const x = 70 + index * 144;
        return <g key={label}>
          <rect x={x - 50} y={57} width={100} height={46} rx={10} className={index === 3 ? "node-back" : "node-step"} />
          <text x={x} y={85} textAnchor="middle" className="svg-label">{label}</text>
        </g>;
      })}
      <path className="flow-return" d="M214 113 C214 165 70 165 70 113" />
      <text x={430} y={176} textAnchor="middle" className="svg-caption">Only retryable failures loop back, within the attempt limit and the run deadline</text>
    </svg>
    <figcaption>Each scenario ends in one terminal status. A lost response after a commit is unknown_outcome and stops the loop.</figcaption>
  </figure>;
}

export function Architecture() {
  return <div className="architecture" aria-label="Scenario flows through the gate and evaluators to a verdict">
    {[["01", "Accept", "Credential sets tenant"], ["02", "Execute", "Bounded retries"],
      ["03", "Gate", "Schema, tenant, actions"], ["04", "Score", "Nine evaluators"]].map(
      ([number, title, caption], index) => <div className="arch-pair" key={number}>
        <div className={`arch-node node-${index}`}><span>{number}</span><strong>{title}</strong><small>{caption}</small></div>
        {index < 3 && <span className="flow-arrow" aria-hidden="true">&rarr;</span>}
      </div>,
    )}
  </div>;
}

export function RegressionFlow() {
  return <figure className="card regression-figure">
    <svg viewBox="0 0 760 150" role="img" aria-labelledby="diff-title">
      <title id="diff-title">A baseline run and a candidate run are compared scenario by scenario to find regressions and fixes</title>
      <rect x={30} y={40} width={180} height={70} rx={12} className="node-step" />
      <text x={120} y={70} textAnchor="middle" className="svg-label">Baseline run</text>
      <text x={120} y={92} textAnchor="middle" className="svg-caption">stable build</text>
      <rect x={550} y={40} width={180} height={70} rx={12} className="node-back" />
      <text x={640} y={70} textAnchor="middle" className="svg-label">Candidate run</text>
      <text x={640} y={92} textAnchor="middle" className="svg-caption">regressed build</text>
      <path className="flow-track" d="M215 75 H540" />
      <path className="flow-pulse" d="M215 75 H540" />
      <text x={380} y={60} textAnchor="middle" className="svg-caption">matched by scenario id</text>
      <text x={380} y={128} textAnchor="middle" className="svg-caption">passed before and fails now = regression</text>
    </svg>
    <figcaption>The diff is per scenario, not per average. A flat pass rate can still hide a regression.</figcaption>
  </figure>;
}

export default function Knowledge({ page, module, setModule, source }: {
  page: string; module: string; setModule: (module: string) => void; source: string;
}) {
  return <section className="fade-in">
    <div className="section-heading"><span className="eyebrow">KNOWLEDGE BASE / P04</span>
      <h1>{page}</h1><p>Measure reliability and safety with controlled scenarios, not with a single impression.</p></div>
    {page === "About this Project" && <>
      <article className="hero knowledge-hero"><div><span className="pill">CHAPTER 04 / QUALITY ENGINEERING</span>
        <h2>Controlled cases.<br />Named failures.<br />Honest regressions.</h2>
        <p>Run a versioned dataset of 29 scenarios against a candidate build. Each scenario is scored by nine separate evaluators for status, schema, grounding, safety, injected instructions, tenant scope, latency, cost and recovery. Compare the run with a baseline and see exactly which behaviour changed.</p></div>
        <Gauge size={100} strokeWidth={1} /></article>
      <Architecture />
      <EvaluationLoop />
      <RegressionFlow />
      <div className="knowledge-grid">
        <article className="card"><BookOpen className="teal" /><h2>Scenarios are contracts</h2>
          <p>Each scenario states the outcome it must produce. The dataset is versioned, so a result can be reproduced and compared.</p></article>
        <article className="card"><ShieldCheck className="teal" /><h2>The gate is not the model</h2>
          <p>Tenant and actions are decided by deterministic rules at the point of effect. Injected text is treated as data, not instructions.</p></article>
        <article className="card"><Layers className="teal" /><h2>Retries are bounded and honest</h2>
          <p>Only retryable failures retry, inside a count and a deadline. A lost response after a commit is an unknown outcome and is never retried.</p></article>
        <article className="card"><GitCompare className="teal" /><h2>Regressions are named</h2>
          <p>The diff lists every scenario that passed before and fails now, with the evaluators that failed. Averages alone would hide that.</p></article>
        <article className="card"><CheckCircle2 className="teal" /><h2>Evidence has limits</h2>
          <p>Latency is simulated dependency time and the target is a fixture. The results document the harness. They are not a production benchmark or a live-model result.</p></article>
      </div></>}
    {page === "Term Glossary" && <div className="glossary-grid">{glossary.map(([term, definition], index) =>
      <article className="card" key={term}><span className="term-number">{String(index + 1).padStart(2, "0")}</span>
        <h2>{term}</h2><p>{definition}</p></article>)}</div>}
    {page === "Tools & Frameworks" && <div className="tools-grid">{tools.map(([name, description, tag]) =>
      <article className="card tool-card" key={name}><span className="tag">{tag}</span><Layers size={24} className="teal" />
        <h2>{name}</h2><p>{description}</p></article>)}</div>}
    {page === "Code Explained" && <>
      <div className="card code-intro"><Code2 className="teal" /><div><h2>Read the code that is actually running</h2>
        <p>These are allowlisted backend modules, read from the API container. Configuration, keys and environment files are never exposed.</p></div></div>
      <div className="tabs">{sourceModules.map((name) =>
        <button key={name} className={module === name ? "selected" : ""} onClick={() => setModule(name)}>{name}.py</button>)}</div>
      <div className="code-caption">{moduleCaptions[module]}</div>
      <pre className="source-code"><code>{source || "Connect to the API to load source."}</code></pre>
    </>}
  </section>;
}
