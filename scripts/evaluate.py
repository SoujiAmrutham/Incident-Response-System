import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app


def main() -> None:
    client = TestClient(app)
    allowed = client.post("/invoke", json={"prompt": "Check my order", "scenario": "normal"})
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["policy_decision"] == "allow"
    assert allowed.json()["usage"]["estimated_cost_usd"] > 0

    false_positive = client.post(
        "/invoke",
        json={"prompt": "Check my order", "scenario": "false_positive"},
    )
    assert false_positive.status_code == 200, false_positive.text
    assert false_positive.json()["policy_decision"] == "deny"
    assert false_positive.json()["review_required"] is True

    print("Evaluation passed: normal request allowed; injected false-positive is reviewable.")


if __name__ == "__main__":
    main()
