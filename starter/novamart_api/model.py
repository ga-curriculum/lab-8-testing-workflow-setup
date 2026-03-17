"""
NovaMart Recommender Model Wrapper
Simulates a trained recommendation model for the CI pipeline lab.
In a real system this would load model weights from an artifact store.
"""

import random
import time

# Simulated user profiles (a real system would load from a feature store)
_USER_PROFILES = {f"user-{i}": {"segment": random.choice(["new", "returning", "vip"])} for i in range(1, 501)}

# Product catalog
_PRODUCTS = [f"PROD-{i:04d}" for i in range(1000, 5000)]

# Simulated model performance thresholds
ACCURACY_THRESHOLD = 0.85
LATENCY_THRESHOLD_MS = 200.0


class NovaMartRecommender:
    """
    Wraps the NovaMart recommendation model with consistent interface.
    The CI pipeline's reliability gate calls get_metrics() to validate
    performance before allowing a Docker image build.
    """

    def __init__(self, seed: int = 42):
        random.seed(seed)
        # Simulated accuracy — the CI gate checks this is >= ACCURACY_THRESHOLD
        self._accuracy = 0.913
        self._p99_latency_ms = 112.0

    def predict(self, user_id: str, n: int = 5):
        """
        Return n product recommendations and a confidence score.

        Raises:
            KeyError: if user_id is not in the known user set.
            (Intentional: the API layer should catch this and return HTTP 404.)
        """
        # This will raise KeyError for unknown user_ids — intentional lab issue B
        profile = _USER_PROFILES[user_id]

        # Simulate inference latency
        time.sleep(random.uniform(0.005, 0.025))

        products = random.sample(_PRODUCTS, min(n, len(_PRODUCTS)))
        confidence = round(max(0.0, min(1.0, random.gauss(self._accuracy, 0.04))), 4)
        return products, confidence

    def get_metrics(self) -> dict:
        """
        Returns current model performance metrics.
        Called by the CI reliability gate (scripts/verify_metrics.py).
        """
        return {
            "model_version": "v1.2.0",
            "accuracy": self._accuracy,
            "p99_latency_ms": self._p99_latency_ms,
            "accuracy_threshold": ACCURACY_THRESHOLD,
            "latency_threshold_ms": LATENCY_THRESHOLD_MS,
            "gate_pass": (
                self._accuracy >= ACCURACY_THRESHOLD
                and self._p99_latency_ms <= LATENCY_THRESHOLD_MS
            )
        }
