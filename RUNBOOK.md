# Agent incident-response runbook

## Common response

For any scenario, acknowledge the alert, note start time and affected release,
and identify an incident lead if customer impact is ongoing. Use the Grafana
dashboard at `http://localhost:3000` for traffic, errors, p95, and estimated
cost; inspect traces in Jaeger at `http://localhost:16686` by service
`incident-response-agent`. Follow request -> policy -> retrieval -> model ->
tool spans and correlate with non-sensitive release/version labels. Do not
copy prompts, completions, personal information, or secrets into tickets.
Pause rollout while investigating a suspected release regression.

## 1. False-positive policy regression or model drift

**Signals:** increased reviewed benign denials, lower evaluation score,
complaints, drift in labeled task outcomes, or a sudden policy-decision
distribution change. A deny count alone is not proof of false positives.

1. Compare policy/model/prompt/index versions and quality labels with the
   control cohort and last known-good release. Inspect `policy.evaluate`
   attributes and approved, redacted evaluation examples.
2. Halt promotion. Have the policy/model owner review severity and verify
   whether the behavior is a real regression or expected guardrail behavior.
3. If confirmed, route to last known-good compatible versions. Do not disable
   safety controls ad hoc. Escalate potential unsafe output or action to the
   incident lead immediately.
4. Replay critical allow/deny and task-success cases offline. Resume only when
   evaluations pass and a fresh canary meets [promotion gates](CANARY_ROLLBACK.md).

## 2. Latency regression

**Signals:** `AgentLatencyP95High`, breached p95/p99 SLO, increased timeouts,
or rising duration in a model/tool/retrieval child span.

1. Confirm impact and compare p50/p95/p99 with request volume and the control
   version. Use trace duration to find whether model, retrieval, tool, or queue
   time dominates.
2. Check dependency health, saturation, retries, model-region/version changes,
   retrieval index behavior, and recent rollout/config changes.
3. Stop promotion. Reduce optional expensive work or shift traffic to a
   healthy dependency only through an approved safe fallback; retain policy
   enforcement and idempotency for tools.
4. Roll back if the p95 breach persists for 10 minutes or impacts critical
   workflows. Verify recovery against SLO and critical evaluations before
   closing.

## 3. Cost spike

**Signals:** `AgentTokenCostSpike`, spend above tenant/request budget, tokens
per request increase, or provider billing differs from the estimated metric.

1. Establish whether the increase is due to traffic, tokens/request, retries,
   model mix, or output/retrieval growth. Compare estimate with authoritative
   provider billing; the local demo values are illustrative only.
2. Inspect model spans for input/output usage and version metadata. Use the
   billing system for tenant attribution; avoid customer IDs as Prometheus
   labels.
3. Halt rollout if candidate cost is outside its gate. Apply approved token
   limits, timeouts, retry limits, or safe degradation of optional work.
   Never disable required policy checks to reduce cost.
4. Roll back a release-linked spike. Verify cost/request and task quality
   recover together; document budget owner and any customer impact.

## Recovery and review

Resolve alerts only after the relevant signals are healthy for at least
15 minutes and the incident lead agrees. Preserve redacted version identifiers,
queries, and trace IDs. Create a [post-mortem](POSTMORTEM_TEMPLATE.md), add
regression cases, assign corrective-action owners, and update canary thresholds
or this runbook where evidence requires.

## Safe local alert exercise

With the demo stack running, send repeated `{"prompt":"sample","scenario":"error"}`
requests to `/invoke` to exercise errors, or use `scenario:"slow"` for latency.
The Prometheus rules need enough samples and their configured hold time to
fire. `scenario:"false_positive"` produces a reviewable simulated block.
Restore normal traffic after testing. The local demo does not page an external
on-call service.
