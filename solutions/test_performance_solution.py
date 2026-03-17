"""
tests/test_performance.py — SOLUTION
Lab 8: Testing Workflow Setup — Tasks 3a and 3b
Instructor reference — do not distribute to students.
"""

import sys, os, time, statistics
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "novamart_api"))

import pytest
from fastapi.testclient import TestClient
from app import app

client = TestClient(app)

P99_LATENCY_THRESHOLD_MS    = 200.0
ERROR_RATE_THRESHOLD_PCT    = 1.0
HEALTH_LATENCY_THRESHOLD_MS = 50.0


class TestHealthPerformance:
    def test_health_latency_under_threshold(self):
        latencies = []
        for _ in range(20):
            start = time.time()
            response = client.get("/health")
            latencies.append((time.time() - start) * 1000)
            assert response.status_code == 200
        p99 = statistics.quantiles(latencies, n=100)[98]
        assert p99 < HEALTH_LATENCY_THRESHOLD_MS


class TestInferenceLatency:
    def test_single_request_latency(self):
        start = time.time()
        response = client.get("/recommend/user-1")
        latency_ms = (time.time() - start) * 1000
        assert response.status_code == 200
        assert latency_ms < P99_LATENCY_THRESHOLD_MS

    def test_p99_latency_under_load(self):
        latencies = []
        errors = 0
        for i in range(50):
            start = time.time()
            response = client.get(f"/recommend/user-{(i % 100) + 1}")
            latencies.append((time.time() - start) * 1000)
            if response.status_code >= 500:
                errors += 1
        p99 = statistics.quantiles(latencies, n=100)[98]
        error_rate = errors / 50 * 100
        assert p99 < P99_LATENCY_THRESHOLD_MS
        assert error_rate < ERROR_RATE_THRESHOLD_PCT


class TestEdgeCasePerformance:
    """Task 3a solutions."""

    def test_unknown_user_404_is_fast(self):
        # 404 errors must be fast — no slow db lookup should occur
        latencies = []
        for _ in range(10):
            start = time.time()
            response = client.get("/recommend/unknown-user-99999")
            latencies.append((time.time() - start) * 1000)
            assert response.status_code == 404
        mean_ms = statistics.mean(latencies)
        assert mean_ms < 50, (
            f"Unknown user 404 mean latency {mean_ms:.1f}ms is too slow (threshold: 50ms). "
            f"Error paths should not perform expensive lookups."
        )

    def test_invalid_n_422_is_fast(self):
        # 422 validation errors happen before any application code runs
        latencies = []
        for _ in range(10):
            start = time.time()
            response = client.get("/recommend/user-1?n=0")
            latencies.append((time.time() - start) * 1000)
            assert response.status_code == 422
        mean_ms = statistics.mean(latencies)
        assert mean_ms < 20, (
            f"Validation error 422 mean latency {mean_ms:.1f}ms exceeds 20ms. "
            f"FastAPI validates query params before application code — should be near-instant."
        )


class TestResourceEfficiency:
    """Task 3b solution."""

    def test_recommendations_capped_at_ten(self):
        # Requesting n=50 should return at most 10 recommendations
        response = client.get("/recommend/user-1?n=50")
        assert response.status_code == 200
        recs = response.json()["recommendations"]
        assert len(recs) <= 10, (
            f"API returned {len(recs)} recommendations for n=50. "
            f"Responses should be capped at 10 to limit payload size."
        )
        assert len(recs) > 0, "API returned an empty list for n=50"
