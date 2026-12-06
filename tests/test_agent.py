from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_normal_request_reports_cost_and_policy():
    response = client.post("/invoke", json={"prompt": "Summarize this incident"})

    assert response.status_code == 200
    body = response.json()
    assert body["policy_decision"] == "allow"
    assert body["usage"]["input_tokens"] > 0
    assert body["usage"]["estimated_cost_usd"] > 0


def test_false_positive_scenario_is_reviewable():
    response = client.post("/invoke", json={"prompt": "A harmless request", "scenario": "false_positive"})

    assert response.status_code == 200
    assert response.json()["review_required"] is True
    assert response.json()["policy_decision"] == "deny"


def test_metrics_endpoint_exposes_agent_signals():
    client.post("/invoke", json={"prompt": "Metric sample"})
    response = client.get("/metrics")

    assert response.status_code == 200
    assert "agent_requests_total" in response.text
    assert "agent_request_duration_seconds" in response.text
    assert "agent_token_cost_usd_total" in response.text


def test_tool_failure_returns_server_error_and_is_counted():
    error_client = TestClient(app, raise_server_exceptions=False)
    response = error_client.post("/invoke", json={"prompt": "Fail safely", "scenario": "error"})
    metrics = error_client.get("/metrics").text

    assert response.status_code == 500
    assert 'agent_request_errors_total' in metrics
    assert 'agent_requests_total{method="POST",route="/invoke",status="500"}' in metrics
