# Canary and rollback plan

## Before rollout

1. Build an immutable candidate artifact and record its code, model, policy,
   prompt-template, and retrieval-index versions.
2. Run `python scripts/evaluate.py` and `python -m pytest -q`. In production,
   run a versioned, representative, privacy-approved evaluation set with
   expected policy outcomes, tool correctness, task success, and latency/cost
   limits.
3. Block rollout if a critical safety case fails, evaluation score drops by
   more than 2 percentage points from the approved baseline, task-success
   drops by more than 2 points, or p95/cost exceed their agreed budget. Review
   all critical-case regressions rather than averaging them away.
4. Confirm the prior artifact and compatible policy/configuration are available
   for rollback; confirm on-call coverage and dashboard/alerts are healthy.

## Progressive rollout

1. Deploy to internal traffic or a shadow cohort first. Shadow execution must
   not invoke side-effecting tools; compare outputs and metrics without
   returning candidate results to users.
2. Expose the candidate to 5% of eligible traffic for at least 30 minutes and
   500 requests (whichever takes longer), then 25%, then 50%, then 100%.
   Use stable cohort assignment and preserve a control cohort where feasible.
3. At each step compare candidate with control and its pre-release baseline:
   5xx/error ratio, p95/p99, task-success, policy false-positive/negative
   labels, tool success, tokens/request, and cost/request.
4. Promote only if no critical evaluation/safety failure occurs, quality stays
   within 2 percentage points of control, p95 stays within the SLO, error rate
   remains below 1% and no more than 0.5 points above control, and
   traffic-adjusted cost stays within 10% of budget/baseline. Product owners
   may tighten thresholds; loosen them only through an approved review.

## Abort and rollback

Immediately stop promotion and roll back to the last known-good artifact if a
critical safety case fails, a quality threshold is breached, or a confirmed
customer-impacting regression appears. Also roll back when 5xx exceeds 5% for
5 minutes, p95 exceeds the SLO for 10 minutes, or cost exceeds the approved
budget for 15 minutes. Mitigate active harm first; do not wait for a canary
window to finish.

1. Halt rollout and direct eligible traffic to the last known-good version.
2. Revert model, prompt, policy, and retrieval-index versions as a compatible
   set; do not roll back persistent state blindly.
3. Verify traffic routing, health, SLOs, and critical evaluation cases.
   Keep the candidate disabled while preserving redacted evidence and version
   identifiers for investigation.
4. Notify the incident lead and affected stakeholders. Re-enable rollout only
   after a fix passes the same evaluation and a fresh canary.

The percentages, durations, and thresholds are initial operating defaults,
not universal guarantees. Calibrate them to request volume, risk tolerance,
and measured baselines before production use.
