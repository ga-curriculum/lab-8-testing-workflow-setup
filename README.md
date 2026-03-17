# Lab 8: Testing Workflow Setup
**Course:** AI Systems Engineering & Reliability  
**Unit:** 3 — Continuous Integration and Deployment  
**Week:** 4, Class 8  
**Lab Time:** 60 minutes  

---

## Scenario Continuation: NovaMart AI Recommendation Engine

The NovaMart recommendation API now passes a four-stage CI pipeline (Lab 7). The next
step is production deployment: running the validated Docker image on Kubernetes so it
has high availability, automatic restarts, and traffic-based autoscaling.

In this lab you will:
1. Write the Kubernetes Deployment and Service manifests for the NovaMart API
2. Extend the CI/CD pipeline with performance tests and a Kubernetes deployment stage
3. Analyse 30 days of pod scaling data to identify two production incidents and
   produce a resource tuning recommendation

---

## Lab Objectives

By the end of this lab you will be able to:
- Write a Kubernetes Deployment with resource requests, limits, and health probes
- Configure a Kubernetes Service to expose the Deployment
- Extend a GitHub Actions workflow with a performance test stage and K8s deploy stage
- Interpret pod scaling metrics (CPU, memory, replica count, latency) to identify
  OOM events and HPA ceiling conditions

---

## Lab Format

**Component A — Kubernetes Manifests (Tasks 1–2, ~15 min)**  
Complete the TODO fields in `starter/k8s/deployment.yaml` and `starter/k8s/service.yaml`.

**Component B — Pipeline Extension (Tasks 3–4, ~25 min)**  
Add performance tests to `starter/tests/test_performance.py` and wire them
into `starter/.github/workflows/ai-cd-pipeline.yml`.

**Component C — Deployment Analysis (notebook, ~20 min)**  
`lab8_k8s_analysis_problems.ipynb` analyses 30 days of pod metrics and a load
test matrix to derive capacity planning recommendations.

---

## Deliverables

| # | Deliverable |
|---|------------|
| 1 | Completed `k8s/deployment.yaml` (Tasks 1a–1c) |
| 2 | Completed `k8s/service.yaml` (Tasks 2a–2b) |
| 3 | Performance tests (Task 3a) + n-cap code change (Task 3b) |
| 4 | Screenshot: GitHub Actions run with all 6 stages green |
| 5 | Completed notebook Parts 1–3 including OOM postmortem action item |

---

## File Structure

```
lab8/
├── README.md
├── requirements.txt                         ← notebook deps
├── lab8_k8s_analysis_problems.ipynb
├── lab8_k8s_analysis_solutions.ipynb        ← instructor only
├── starter/
│   ├── .github/
│   │   └── workflows/
│   │       └── ai-cd-pipeline.yml           ← Tasks 4a and 4b
│   ├── k8s/
│   │   ├── deployment.yaml                  ← Tasks 1a–1c
│   │   ├── service.yaml                     ← Tasks 2a–2b
│   │   └── hpa.yaml                         ← [STRETCH] Task 5
│   ├── novamart_api/                        ← from Lab 7 (already complete)
│   └── tests/
│       └── test_performance.py              ← Tasks 3a and 3b
├── solutions/
│   ├── .github/workflows/ai-cd-pipeline.yml
│   ├── k8s/{deployment.yaml, service.yaml}
│   └── test_performance_solution.py
└── data/
    ├── pod_scaling_events.csv               ← 720 rows (30 days × 24 hours)
    └── load_test_results.csv                ← 42 rows (6 replicas × 7 traffic levels)
```

---

## Environment Setup

**Minikube (for local Kubernetes):**

```bash
# Install Minikube (macOS/Linux)
brew install minikube          # macOS
# See https://minikube.sigs.k8s.io/docs/start/ for other platforms

# Start a local cluster using Docker as the driver
minikube start --driver=docker

# Verify the cluster is running
kubectl cluster-info
kubectl get nodes
```

**Python (for tests and notebook):**

```bash
pip install -r requirements.txt
pip install -r starter/novamart_api/requirements.txt pytest httpx
```

---

## Component A: Kubernetes Manifests

### Key Concepts

**Deployment:** Manages a set of identical pods. When a pod crashes, the Deployment
controller replaces it automatically. When you push a new image, it performs a rolling
update — replacing pods one at a time so the service stays live.

**Service:** Gives the Deployment a stable network endpoint. Without a Service, pods
are only reachable by their internal IP addresses, which change on every restart.

**Resource Requests vs. Limits:**

| Field | Meaning | Failure mode if exceeded |
|-------|---------|--------------------------|
| `requests.memory` | Guaranteed minimum — used by scheduler for pod placement | N/A (just a placement hint) |
| `limits.memory` | Hard ceiling — pod is killed (OOM) if exceeded | CrashLoopBackOff |
| `requests.cpu` | Guaranteed CPU share | N/A |
| `limits.cpu` | Throttled when exceeded | High latency (not killed) |

The 30-day data in `pod_scaling_events.csv` shows what happens when the memory limit is
too low: OOM evictions on Day 7 and CrashLoopBackOff until the pod restarts.

**Readiness Probe:** Kubernetes will not route traffic to a pod until its readiness
probe returns HTTP 200. The `deployment.yaml` uses `/health` as the readiness endpoint
— the same endpoint your performance tests call. This prevents users from hitting a pod
that is still loading model weights into memory.

**Liveness Probe:** If this fails 3 consecutive times, Kubernetes restarts the pod.
It is the cluster-level equivalent of the CI pipeline's reliability gate — continuous
monitoring rather than pre-deployment validation.

### Task 1 — Complete `k8s/deployment.yaml`

Three `# TODO` blocks to fill in:

**Task 1a:** Set `replicas: 2`

**Task 1b:** Set `image: novamart-api:latest`

**Task 1c:** Set resource requests and limits:
```yaml
resources:
  requests:
    cpu: "100m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
```

> Note: the notebook analysis will show that `512Mi` is too low (Day 7 OOM events).
> Your Part 3.2 action item will recommend raising it to `1Gi`. Leave it at `512Mi`
> for now so the OOM pattern in the data is reproducible.

### Task 2 — Complete `k8s/service.yaml`

**Task 2a:** Set the selector to `app: novamart-api`  
(must exactly match the pod labels in `deployment.yaml`)

**Task 2b:** Set `port: 80` and `targetPort: 8000`

### Apply the Manifests to Minikube

```bash
kubectl apply -f starter/k8s/deployment.yaml
kubectl apply -f starter/k8s/service.yaml

# Check status
kubectl get deployments
kubectl get pods -l app=novamart-api
kubectl get services

# Access the service
minikube service novamart-api-service --url
```

---

## Component B: Pipeline Extension

### Task 3a — Performance Tests

Open `starter/tests/test_performance.py`. Three tests in `TestEdgeCasePerformance` and
`TestResourceEfficiency` are marked `# TODO`.

**`test_unknown_user_404_is_fast`:** Measure mean latency of 10 requests to an unknown
user. Assert mean < 50ms. Error paths should not perform expensive lookups.

**`test_invalid_n_422_is_fast`:** Measure mean latency of 10 requests with `n=0`.
Assert mean < 20ms. FastAPI validates query params before any application code runs.

**`test_recommendations_capped_at_ten`:** Request `n=50`. Assert `len(recommendations) <= 10`
and `len(recommendations) > 0`.

### Task 3b — Cap Recommendations at 10

The `test_recommendations_capped_at_ten` test requires a code change in
`starter/novamart_api/app.py`. In the `/recommend` route, cap `n` before calling
`recommender.predict()`:

```python
n = min(n, 10)   # add this line before predict()
```

Run `pytest starter/tests/test_performance.py -v` and confirm all tests pass.

### Task 4a — Add Performance Tests to the Workflow

In `starter/.github/workflows/ai-cd-pipeline.yml`, replace the Stage 3 placeholder
with:

```yaml
- name: Stage 3 — Performance Tests
  run: |
    pytest starter/tests/test_performance.py -v --tb=short
```

### Task 4b — Add the Kubernetes Deployment Stage

Complete the Stage 6 step. The condition ensures deployment only happens on pushes
to `main`, not on pull requests:

```yaml
- name: Stage 6 — Deploy to Kubernetes
  if: success() && github.ref == 'refs/heads/main' && github.event_name == 'push'
  run: |
    kubectl apply -f starter/k8s/deployment.yaml
    kubectl apply -f starter/k8s/service.yaml
    kubectl rollout status deployment/novamart-api --timeout=120s
```

---

## Troubleshooting Reference

| Error | Cause | Fix |
|-------|-------|-----|
| `ImagePullBackOff` | K8s cannot find the image | Check `kubectl describe pod <name>` — verify image name matches what was built |
| `CrashLoopBackOff` | Pod starts then crashes repeatedly | Check `kubectl logs <pod-name>` — often OOM or missing env vars |
| `0/2 READY` after apply | Readiness probe failing | Pod may still be starting — wait 15s. If persistent: check `/health` is reachable at port 8000 |
| Service not reachable | Selector mismatch | Verify `spec.selector.app` in `service.yaml` matches `metadata.labels.app` in `deployment.yaml` |
| Minikube won't start | VT-x/AMD-v disabled or Docker conflict | Run `minikube start --driver=docker` |

---

## [STRETCH] Task 5 — Horizontal Pod Autoscaler

Complete the `# TODO` fields in `starter/k8s/hpa.yaml` (set `minReplicas: 2` and
`maxReplicas: 5`), then apply it:

```bash
kubectl apply -f starter/k8s/hpa.yaml
kubectl get hpa
```

The HPA watches CPU utilisation and scales between 2 and 5 replicas to keep average
CPU near 60%. The `pod_scaling_events.csv` data shows what happens when peak traffic
hits the 5-replica ceiling — your notebook Part 2.3 analysis recommends whether
`maxReplicas: 5` is sufficient.
