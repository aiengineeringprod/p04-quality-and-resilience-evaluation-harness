# ADR 0002: LangChain and LangGraph are not used

**Status:** accepted

## Context
The implementation standard lists LangGraph for stateful workflows and LangChain for model abstractions
"where the project uses them". This PRD asks for the harness to be used "only where it fits" and says
not to depend on one framework without justification.

## Decision
The harness calls no model. Its work is a fixed loop: load a scenario, call the target, gate the
proposal, score it with evaluators, and persist. A graph framework would add a dependency and state
model without changing any behaviour a scenario can observe. The runner is plain async Python, so each
step is directly testable.

## Consequences
- No LangChain or LangGraph dependency. This is a deliberate deviation from the standard's default
  stack, recorded here.
- If a future release evaluates a live model through LangChain, the adapter belongs behind the target
  contract and this decision should be revisited.
