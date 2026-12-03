import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from prometheus_client import Counter, Histogram

SERVICE = "p04-evaluation-harness"
tracer = trace.get_tracer(SERVICE, "1.0.0")
runs = Counter("p04_runs", "Evaluation runs by verdict", ["variant", "verdict"])
scenarios = Counter("p04_scenarios", "Scenario outcomes", ["category", "status"])
evaluator_checks = Counter("p04_evaluator_checks", "Evaluator verdicts", ["evaluator", "passed"])
retries = Counter("p04_retries", "Attempts scheduled for retry", ["category"])
policy_denials = Counter("p04_policy_denials", "Gate refusals", ["code"])
tokens = Counter("p04_tokens", "Tokens charged by the target", ["variant"])
run_duration = Histogram(
    "p04_run_duration_seconds",
    "Harness wall time for one evaluation run",
    ["variant"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30),
)


def configure_tracing() -> TracerProvider:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    provider = TracerProvider(resource=Resource.create({"service.name": SERVICE}))
    trace.set_tracer_provider(provider)
    if not endpoint:
        return provider
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint.rstrip('/')}/v1/traces"))
    )
    return provider
