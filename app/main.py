import time
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import Response
from opentelemetry.trace import Status, StatusCode
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from app.observability import tracer


REQUESTS = Counter(
    "agent_requests_total",
    "Number of agent requests by route and HTTP status.",
    ("method", "route", "status"),
)
REQUEST_ERRORS = Counter("agent_request_errors_total", "Number of agent requests that returned a 5xx status.")
REQUEST_DURATION = Histogram(
    "agent_request_duration_seconds",
    "Agent request duration in seconds.",
    ("method", "route"),
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
)
MODEL_TOKENS = Counter("agent_model_tokens_total", "Estimated tokens processed by the model.", ("direction",))
TOKEN_COST = Counter("agent_token_cost_usd_total", "Estimated cumulative model cost in USD.")

app = FastAPI(title="Incident Response Agent", version="1.0.0")


class AgentRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    scenario: Literal["normal", "false_positive", "slow", "expensive", "error"] = "normal"


def _route_label(path: str) -> str:
    if path in {"/health", "/invoke", "/metrics"}:
        return path
    return "/other"


@app.middleware("http")
async def observe_http_request(request: Request, call_next):
    route = _route_label(request.url.path)
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        REQUESTS.labels(request.method, route, str(status_code)).inc()
        REQUEST_DURATION.labels(request.method, route).observe(time.perf_counter() - started)
        if status_code >= 500:
            REQUEST_ERRORS.inc()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/invoke")
def invoke(payload: AgentRequest):
    scenario = payload.scenario
    with tracer.start_as_current_span("agent.request") as request_span:
        request_span.set_attribute("agent.scenario", scenario)
        request_span.set_attribute("agent.prompt.length", len(payload.prompt))

        with tracer.start_as_current_span("policy.evaluate") as policy_span:
            blocked = scenario == "false_positive"
            policy_span.set_attribute("policy.decision", "deny" if blocked else "allow")
            policy_span.set_attribute(
                "policy.reason",
                "simulated_false_positive" if blocked else "no_policy_match",
            )

        with tracer.start_as_current_span("memory.retrieve") as memory_span:
            memory_span.set_attribute("memory.index", "demo-knowledge-base")
            memory_span.set_attribute("memory.results", 1)

        if blocked:
            return {
                "status": "blocked",
                "answer": "The request was blocked by the demo policy.",
                "policy_decision": "deny",
                "review_required": True,
            }

        if scenario == "slow":
            time.sleep(2.2)

        input_tokens = max(1, len(payload.prompt.split()))
        output_tokens = 120 if scenario == "expensive" else 24
        cost_usd = (input_tokens + output_tokens) * 0.00001
        MODEL_TOKENS.labels("input").inc(input_tokens)
        MODEL_TOKENS.labels("output").inc(output_tokens)
        TOKEN_COST.inc(cost_usd)

        with tracer.start_as_current_span("model.call") as model_span:
            model_span.set_attribute("model.name", "demo-model")
            model_span.set_attribute("gen_ai.usage.input_tokens", input_tokens)
            model_span.set_attribute("gen_ai.usage.output_tokens", output_tokens)
            model_span.set_attribute("gen_ai.cost.usd", cost_usd)
            answer = f"Demo response for: {payload.prompt}"

        with tracer.start_as_current_span("tool.call") as tool_span:
            tool_span.set_attribute("tool.name", "lookup_demo_record")
            if scenario == "error":
                error = RuntimeError("Simulated downstream tool failure")
                tool_span.record_exception(error)
                tool_span.set_status(Status(StatusCode.ERROR, str(error)))
                request_span.record_exception(error)
                request_span.set_status(Status(StatusCode.ERROR, str(error)))
                raise error
            tool_span.set_attribute("tool.status", "success")

        return {
            "status": "completed",
            "answer": answer,
            "policy_decision": "allow",
            "review_required": False,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens, "estimated_cost_usd": cost_usd},
        }
