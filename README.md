# Agent Observability & Incident Response

## Production operations review

See [OPERATIONS_REVIEW.md](OPERATIONS_REVIEW.md) for the architecture decision,
observability and query plan, initial SLIs/SLOs, cost controls, and on-call
responsibilities. Supporting artifacts: [CANARY_ROLLBACK.md](CANARY_ROLLBACK.md),
[RUNBOOK.md](RUNBOOK.md), and [POSTMORTEM_TEMPLATE.md](POSTMORTEM_TEMPLATE.md).

A runnable reference stack for instrumenting a production-style agent workflow.
The demo captures OpenTelemetry spans for policy evaluation, memory retrieval,
model calls, and tool calls; exports traces to Jaeger; exposes Prometheus
metrics; and provisions a Grafana dashboard and Prometheus alerts.

The agent is deterministic and self-contained: it does not call an external
model or require API keys. Token counts and USD cost are explicitly estimates
for exercising observability, not vendor billing data.

## Start the stack

Requirements: Docker Engine with the Compose plugin.

```powershell
docker compose up --build
```

Services:

| Service | URL | Purpose |
| --- | --- | --- |
| Agent API | http://localhost:8000/docs | Invoke the sample agent |
| Prometheus | http://localhost:9090 | Metrics and alert status |
| Grafana | http://localhost:3000 | Provisioned dashboard |
| Jaeger | http://localhost:16686 | Distributed traces |

Grafana anonymous access is enabled for local development only. Do not expose
this Compose configuration directly to the public internet.

## Send sample requests

```powershell
Invoke-RestMethod -Method Post `
  -Uri http://localhost:8000/invoke `
  -ContentType 'application/json' `
  -Body '{"prompt":"Summarize the incident","scenario":"normal"}'
```

Supported `scenario` values: `normal`, `false_positive`, `slow`, `expensive`,
and `error`. They exercise normal processing, a reviewable policy block,
latency, estimated spend, and a tool failure respectively. Use `error` or
`slow` several times to exercise alerts; Prometheus requires enough samples
for its query window and alert hold time.

## View observability data

- **Traces:** Jaeger > select service `incident-response-agent` > Find Traces.
  Each invocation contains `agent.request` and child spans
  `policy.evaluate`, `memory.retrieve`, `model.call`, and `tool.call` (the
  policy-block branch returns before model/tool calls).
- **Metrics:** `GET http://localhost:8000/metrics`, or query Prometheus at
  http://localhost:9090. Key series include `agent_requests_total`,
  `agent_request_duration_seconds`, `agent_request_errors_total`,
  `agent_model_tokens_total`, and `agent_token_cost_usd_total`.
- **Dashboard:** Grafana > Dashboards > Incident Response > Agent Observability.
  It shows request volume, error rate, p95 latency, estimated token cost, and
  input/output token totals.
- **Alerts:** Prometheus > Alerts. Rules cover error rate above 5%, invocation
  p95 latency above 2 seconds, and estimated token cost above $0.05 in five
  minutes. Alert notifications are not configured in this local demo.

## Evaluation and tests

Run the pre-deployment behavior check and unit tests:

```powershell
python -m pip install -r requirements.txt
python scripts/evaluate.py
python -m pytest -q
```

The evaluation verifies that a normal request is allowed and that the
intentional false-positive example is surfaced for human review.

## Incident response

See [RUNBOOK.md](RUNBOOK.md) for triage, trace investigation, rollback, and
recovery steps for a false-positive policy regression.

## Configuration and security

No live credentials are needed or included. In Compose, the app exports OTLP
traces to Jaeger at `http://jaeger:4317`. For a hosted backend, set
`OTEL_EXPORTER_OTLP_ENDPOINT` and the backend's supported authentication
mechanism through your secret manager or workload identity; do not put tokens
in this repository. Local non-Compose execution writes spans to stdout.
