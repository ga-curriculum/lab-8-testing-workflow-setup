"""
NovaMart Recommendation API
Lab 7: CI Pipeline Builder

This is the service students are building a CI pipeline to protect.
The pipeline validates this code via:
  1. Linting (flake8)
  2. Unit tests (pytest)
  3. Model reliability gate (scripts/verify_metrics.py)
  4. Docker image build

There are two intentional issues in this file for the lab:
  - Issue A: The /recommend route does not validate that `n` is positive
  - Issue B: predict() has no error handling for unknown user_ids

Students discover these through the test suite and fix them as part of Task 3.
"""

import os
import time
import random
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from model import NovaMartRecommender

app = FastAPI(
    title="NovaMart Recommendation API",
    description="Product recommendation service for NovaMart AI platform",
    version="1.2.0"
)

MODEL_VERSION = os.getenv("MODEL_VERSION", "v1.2.0")
recommender = NovaMartRecommender()


class RecommendationResponse(BaseModel):
    user_id: str
    model_version: str
    confidence: float
    recommendations: list[str]
    latency_ms: float


@app.get("/health")
def health():
    return {"status": "healthy", "model_version": MODEL_VERSION}


@app.get("/recommend/{user_id}", response_model=RecommendationResponse)
def recommend(
    user_id: str,
    n: int = Query(default=5, description="Number of recommendations to return")
):
    """
    Generate product recommendations for a user.

    Issue A (intentional): No validation that n > 0.
    A request with n=0 or n=-1 should return HTTP 422, but currently
    returns an empty list with HTTP 200.
    """
    start = time.time()

    # Issue B (intentional): recommender.predict() will raise KeyError
    # for unknown user_ids, which surfaces as an unhandled 500 error.
    # Should be caught and returned as HTTP 404.
    products, confidence = recommender.predict(user_id, n=n)

    latency_ms = round((time.time() - start) * 1000, 2)

    return RecommendationResponse(
        user_id=user_id,
        model_version=MODEL_VERSION,
        confidence=confidence,
        recommendations=products,
        latency_ms=latency_ms
    )


@app.get("/model/metrics")
def model_metrics():
    """Returns current model performance metrics for the CI reliability gate."""
    return recommender.get_metrics()
