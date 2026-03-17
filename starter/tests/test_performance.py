"""
tests/test_performance.py
Lab 8: Testing Workflow Setup

These tests run in the CI pipeline's performance testing stage.
They extend Lab 7's unit tests with SLO-aligned performance checks:
  - p99 latency must be <= 200ms under normal load
  - Error rate must be < 1% under normal load
  - The /health endpoint must respond within 50ms

Tests marked (PROVIDED) are complete.
Tests marked (TODO) are Tasks 3a and 3b.

Run locally from starter/:
    pip install -r novamart_api/requirements.txt pytest httpx
    pytest tests/test_performance.py -v

These tests run BEFORE the Kubernetes deployment stage in the GitHub Actions
workflow. If they fail, the deployment is blocked — the same gate logic as
verify_metrics.py in Lab 7, but at the HTTP API level rather than the model level.
"""

import sys
import os
import time
import statistics

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "novamart_api"))

import pytest
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)

# SLO thresholds — same values as in the lesson's Resource Limits discussion
P99_LATENCY_THRESHOLD_MS = 200.0
ERROR_RATE_THRESHOLD_PCT  = 1.0
HEALTH_LATENCY_THRESHOLD_MS = 50.0


# ── PROVIDED TESTS ─────────────────────────────────────────────────────────────

class TestHealthPerformance:
    """(PROVIDED) Health endpoint must be fast — it is called by K8s readiness probe."""

    def test_health_latency_under_threshold(self):
        """
        The readiness probe fires every 5 seconds for every pod.
        A slow /health endpoint can cause unnecessary pod restarts.
        Threshold: < 50ms (well below the 200ms SLO for inference).
        """
        latencies = []
        for _ in range(20):
            start = time.time()
            response = client.get("/health")
            latencies.append((time.time() - start) * 1000)
            assert response.status_code == 200

        p99 = statistics.quantiles(latencies, n=100)[98]
        assert p99 < HEALTH_LATENCY_THRESHOLD_MS, (
            f"/health p99 latency {p99:.1f}ms exceeds {HEALTH_LATENCY_THRESHOLD_MS}ms. "
            f"A slow health endpoint causes unnecessary readiness probe failures."
        )


class TestInferenceLatency:
    """(PROVIDED) Inference latency SLO: p99 < 200ms."""

    def test_single_request_latency(self):
        """A single warm request must respond within the SLO."""
        start = time.time()
        response = client.get("/recommend/user-1")
        latency_ms = (time.time() - start) * 1000
        assert response.status_code == 200
        assert latency_ms < P99_LATENCY_THRESHOLD_MS, (
            f"Single request latency {latency_ms:.1f}ms exceeds SLO {P99_LATENCY_THRESHOLD_MS}ms"
        )

    def test_p99_latency_under_load(self):
        """
        Send 50 sequential requests to a known user and check p99 latency.
        This simulates a single pod under moderate load.

        Note: the FastAPI TestClient is synchronous and single-threaded.
        This measures per-request latency, not concurrent throughput.
        True concurrent load testing would use locust or k6 against a live cluster.
        """
        latencies = []
        errors = 0

        for i in range(50):
            user_id = f"user-{(i % 100) + 1}"
            start = time.time()
            response = client.get(f"/recommend/{user_id}")
            latencies.append((time.time() - start) * 1000)
            if response.status_code >= 500:
                errors += 1

        p99 = statistics.quantiles(latencies, n=100)[98]
        error_rate = errors / 50 * 100

        assert p99 < P99_LATENCY_THRESHOLD_MS, (
            f"p99 latency {p99:.1f}ms exceeds SLO {P99_LATENCY_THRESHOLD_MS}ms"
        )
        assert error_rate < ERROR_RATE_THRESHOLD_PCT, (
            f"Error rate {error_rate:.1f}% exceeds threshold {ERROR_RATE_THRESHOLD_PCT}%"
        )


# ── TODO TESTS (Tasks 3a and 3b) ───────────────────────────────────────────────

class TestEdgeCasePerformance:
    """
    Task 3a: Write performance tests for two edge cases.

    These tests validate that the API degrades gracefully — returning the right
    HTTP error quickly — rather than blocking or timing out on bad input.

    A slow error response is almost as bad as a slow success response:
    if the client has to wait 5 seconds for a 404, it ties up a connection.
    """

    def test_unknown_user_404_is_fast(self):
        """
        TODO (Task 3a): An unknown user_id should return HTTP 404.
        The response must arrive in under 50ms — error paths should not
        be slower than success paths.

        Hint: measure the latency of 10 requests to /recommend/unknown-user-99999
        and assert the mean is below 50ms.
        """
        # YOUR CODE HERE
        pass

    def test_invalid_n_422_is_fast(self):
        """
        TODO (Task 3a): A request with n=0 should return HTTP 422 immediately.
        FastAPI validates query parameters before calling any application code,
        so validation errors should be extremely fast (< 20ms).

        Hint: measure the latency of 10 requests to /recommend/user-1?n=0
        and assert the mean is below 20ms.
        """
        # YOUR CODE HERE
        pass


class TestResourceEfficiency:
    """
    Task 3b: Write a test that validates the API's response payload size.

    Large payloads consume network bandwidth and inflate latency for mobile clients.
    The NovaMart API should return at most 10 recommendations per request even if
    the caller requests more (n > 10 should be capped, not rejected).
    """

    def test_recommendations_capped_at_ten(self):
        """
        TODO (Task 3b): Request n=50 recommendations.
        The API should return at most 10 — not 50 and not HTTP 422.
        This is a resource efficiency constraint, not a validation constraint.

        You will need to:
          1. Write the test assertion
          2. Update novamart_api/app.py to cap n at 10 (use min(n, 10) in the route)
          3. Update novamart_api/model.py if needed to support this cap

        The test should pass AFTER you make the code change.
        """
        # YOUR CODE HERE
        pass
