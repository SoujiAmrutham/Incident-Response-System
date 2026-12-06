# Production operations architecture review

**Status:** Proposed | **Scope:** Agent API, policy, retrieval, model, tools
**Decision owners:** Service owner and on-call lead | **Review cadence:** Quarterly

## ADR: operate the agent as a measurable, reversible service

**Decision.** Instrument every user request as a correlated OpenTelemetry trace.
Emit bounded-cardinality Prometheus metrics for traffic, failures, latency,
model token usage, estimated/actual spend, and policy outcomes. Route traces to
a protected OTLP-compatible backend and metrics to Prometheus; use Grafana for
service dashboards and alert evaluation. Keep traces and metrics free of raw
prompts, completions, retrieved documents, credentials, and direct identifiers.
Use request IDs and non-sensitive release/model/prompt-template versions to
correlate evidence. Apply retention, access controls, and trace sampling to
production privacy and volume requirements.

The included local demo implements spans for request, policy, retrieval, model,
and tool work; Prometheus request/error/latency/token/cost metrics; Jaeger,
Prometheus, and Grafana wiring; and example alerts. It prints traces to stdout
when no OTLP endpoint is configured. USD and token values in this deterministic
demo are illustrative estimates, not provider billing. Production rollout
must connect the real model billing source and add privacy-reviewed user
feedback / labeled quality outcomes.

### SLIs, SLOs, and paging objectives

Starting objectives for a customer-facing synchronous agent; baseline with
production traffic and adjust with the service owner before adopting:

| SLI | Initial SLO / alert | Measurement |
| --- | --- | --- |
| Availability | 99.9% successful eligible requests per rolling 30 days; page on 5xx > 5% for 5 minutes | `1 - sum(rate(agent_requests_total{route="/invoke",status=~"5.."}[5m])) / clamp_min(sum(rate(agent_requests_total{route="/invoke"}[5m])), 0.001)` |
| Latency | p95 <= 2 s and p99 <= 5 s over 30 days; warn if p95 > 2 s for 5 minutes | `histogram_quantile(0.95, sum by (le) (rate(agent_request_duration_seconds_bucket{route="/invoke"}[5m])))` |
| Quality / safety | No release if critical evaluation cases regress; investigate false-positive/negative feedback against a labeled baseline | Release evaluation report and human-reviewed outcome labels; not inferable from latency or deny counts alone |
| Cost | Per-request and per-tenant budget set by product; alert on spend > budget or > 20% above traffic-adjusted baseline | `increase(agent_token_cost_usd_total[1h])` for demo; production uses provider-reconciled spend and tenant-safe aggregation |

Use multi-window burn-rate alerts for paging once sufficient traffic exists;
the included alert rules are intentionally simple local examples. Keep alert
thresholds actionable, route to the owning on-call rotation, and link each
alert to a dashboard and runbook. Assign an incident commander for sustained
customer impact; service on-call owns triage, mitigation, and status updates.

### Cost and change controls

- Set per-request token ceilings, model/tool timeouts, bounded retries, and
  circuit breakers. Do not retry non-idempotent tools without an idempotency
  key.
- Cache only where data-isolation and freshness rules permit. Track cost per
  request and tenant using bounded labels or a billing store, not unbounded
  Prometheus labels.
- Set budget alerts and a safe degraded mode (for example, reject optional
  expensive work) that never silently weakens policy enforcement.
- Require evaluation, canary gates, an identified rollback version, and
  release-owner/on-call coverage before production rollout.

## Tracing and metrics plan

| Signal | Dimensions / contents | Destination and query |
| --- | --- | --- |
| Request trace | `agent.request` parent; `policy.evaluate`, `memory.retrieve`, `model.call`, `tool.call` children; duration, outcome, release/model/template versions; no raw user content | OTLP -> Jaeger (local) or approved protected trace backend. Filter service and time window; inspect child-span duration/errors and policy reason. |
| Request metrics | Counter by bounded route/status; duration histogram by route; 5xx counter | Prometheus scrape `/metrics`. Request rate: `sum(rate(agent_requests_total{route="/invoke"}[5m]))`; error ratio and p95 use SLI formulas above. |
| Model usage and spend | Input/output token counters and cost counter; production also records provider/model and reconciled billed usage outside high-cardinality labels | Prometheus for trends; billing ledger for authoritative spend. `sum(agent_model_tokens_total)` and `increase(agent_token_cost_usd_total[1h])`. |
| Quality / policy outcomes | Decision counts plus delayed, human-reviewed false-positive/negative labels and evaluation score by release | Store aggregate metrics in Prometheus; retain detailed labeled examples only in an access-controlled evaluation system with approved retention. Compare canary and baseline cohorts. |

**On-call responsibilities.** The primary on-call acknowledges actionable
alerts, establishes impact and a timeline, and uses traces/metrics to identify
the failing stage. The incident commander coordinates mitigation and updates.
The release owner can halt or roll back deployment. The model/policy owner
provides domain review for drift or policy changes. Handoffs include current
impact, mitigation, owner, and next update time.

## Related operating procedures

- [Three-scenario incident runbook](RUNBOOK.md)
- [Canary and rollback gates](CANARY_ROLLBACK.md)
- [Agentic failure post-mortem template](POSTMORTEM_TEMPLATE.md)
