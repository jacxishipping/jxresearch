"""Prometheus metrics instrumentation for API, collectors, model router, and pipeline."""

from prometheus_client import Counter, Gauge, Histogram

RESEARCH_JOBS_TOTAL = Counter(
    "jx_research_jobs_total",
    "Total research jobs executed",
    ["stage", "status"],
)

DOCUMENTS_COLLECTED_TOTAL = Counter(
    "jx_documents_collected_total",
    "Total documents collected by connector",
    ["connector", "license_category"],
)

MODEL_TOKENS_TOTAL = Counter(
    "jx_model_tokens_total",
    "Total LLM/embedding tokens consumed",
    ["provider", "model", "direction"],
)

MODEL_COST_USD_TOTAL = Counter(
    "jx_model_cost_usd_total",
    "Estimated model spend in USD",
    ["provider", "model"],
)

MODEL_LATENCY_SECONDS = Histogram(
    "jx_model_latency_seconds",
    "Model router call latency in seconds",
    ["provider", "task_type"],
)

PENDING_APPROVALS_GAUGE = Gauge(
    "jx_pending_approvals",
    "Current number of pending human approvals",
)

ACTIVE_CAMPAIGNS_GAUGE = Gauge(
    "jx_active_campaigns",
    "Current number of active research campaigns",
)
