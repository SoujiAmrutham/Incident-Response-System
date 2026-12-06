# Incident runbook: false-positive policy regression

## Trigger

Use this runbook when users report harmless requests being blocked or the
`AgentErrorRateHigh` / `AgentLatencyP95High` alert fires after an agent release.
The `false_positive` sample mode intentionally simulates a false-positive
policy decision; it is for testing only.

## Triage

1. Acknowledge the alert and note its start time, affected release, and request
   examples. Do not copy prompts containing personal or secret data into tickets.
2. Open the **Agent Observability** Grafana dashboard at
   `http://localhost:3000`. Compare request volume, error rate, p95 latency, and
   estimated token cost against the prior period.
3. Open Jaeger at `http://localhost:16686`, select
   `incident-response-agent`, and inspect `agent.request` traces. Check the
   `policy.evaluate` decision/reason, then retrieval, model, and tool spans.
4. Determine whether the change is a policy regression, an upstream/tool
   failure, or expected traffic/cost growth. Correlate by time and scenario;
   never infer correctness from aggregate metrics alone.

## Mitigation and recovery

1. If a release introduced the regression, pause rollout and roll back to the
   last known-good version. If rollback is unavailable, disable the affected
   policy rule only through the approved change path; do not bypass safety
   controls ad hoc.
2. Notify the incident lead and support team, and record the mitigation and
   customer impact in the incident log.
3. Replay the affected evaluation cases in a safe environment. Confirm benign
   requests are allowed, genuinely disallowed requests remain blocked, and
   errors/latency/cost return to baseline.
4. Resolve the alert only after the signal remains healthy for at least 15
   minutes. Add a regression test and update the policy before resuming rollout.

## Safe local alert exercise

Start the stack, then send repeated requests with
`{"prompt":"sample","scenario":"error"}` to `/invoke` to exercise the error
signal, or `{"prompt":"sample","scenario":"slow"}` to exercise latency. Alerts
need multiple samples and their configured `for` durations before firing.
Restore normal traffic after the exercise. The stack is a local demo and does
not send notifications to an external paging service.
