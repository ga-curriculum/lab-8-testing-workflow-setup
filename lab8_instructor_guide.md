# Instructor Guide: Lab 8 — Testing Workflow Setup
**Course:** AI Systems Engineering & Reliability  
**Week:** 4, Class 8 | **Lab Time:** 60 minutes  

> **Internal document — do not distribute to students.**

---

## Lab Purpose

Lab 8 has three distinct payoffs that build on each other:

1. **YAML literacy:** Students write their first Kubernetes manifests — moving from
   Docker (one container on one machine) to Kubernetes (containers managed by a
   cluster). The TODO tasks in `deployment.yaml` and `service.yaml` are minimal
   but force students to understand the key fields.

2. **The CI/CD chain closes:** The performance test stage (Task 3/4) extends Lab 7's
   pipeline with API-level SLO validation. For the first time, the full chain is:
   lint → unit test → performance test → model gate → Docker build → K8s deploy.
   Students can trace the path from a code commit to a live Kubernetes rollout.

3. **Reliability incident analysis:** The notebook's OOM event (Day 7) and HPA ceiling
   event (Day 14) are derived from the same class of real-world Kubernetes failures
   the lesson discusses. Students produce an action item in the Lab 6 postmortem
   format — reinforcing the cross-lab continuity.

---

## Pre-Lab Checklist

- [ ] Minikube is running on your demo machine: `minikube start --driver=docker`
- [ ] Lab 7's `novamart_api/` files are in `starter/` (app.py with Lab 7 bugs fixed)
- [ ] Run `pytest starter/tests/test_performance.py -v` and confirm provided tests pass
- [ ] Run solutions notebook end-to-end and confirm clean output
- [ ] Have `kubectl get pods --watch` open in a terminal tab for the live demo

**Important:** The starter `test_performance.py` has `pass` in the three TODO tests —
they pass vacuously. The teaching moment (same as Lab 7 Task 3) is that `pass` is
not a test, it is a lie. Students need to write real assertions.

---

## Suggested Lab Pacing (60 minutes)

| Time | Activity | Notes |
|------|----------|-------|
| 0:00–0:15 | Tasks 1–2: K8s YAML | Students complete the TODO fields. Most will finish in 10 min. Circulate to check selector mismatches (the most common error). |
| 0:15–0:20 | `kubectl apply` + verify | Students apply the manifests to Minikube. Watch for `ImagePullBackOff` — most common if the image hasn't been built locally first. |
| 0:20–0:35 | Tasks 3–4: performance tests + workflow | Task 3b (n-cap) is the code change that should make `test_recommendations_capped_at_ten` pass. Task 4 is two YAML edits. |
| 0:35–0:55 | Notebook Parts 1–3 | Parts 1.1–1.2 (OOM + ceiling) are the priority. Part 3.2 (action item) closes the Lab 6 loop. |
| 0:55–0:60 | Debrief | Use the questions below. |

---

## Teaching Notes

### Tasks 1–2: Kubernetes YAML

**The selector/label contract is the most important concept.** The most common error
students make is writing `selector: app: novamart_api` (underscore) in the Service
while the Deployment uses `app: novamart-api` (hyphen). The Service routes no traffic.
There are no error messages — the pods show as Running, the Service shows as active,
but `curl <service-url>` times out.

Pre-empt this: before students start, show the selector/label relationship on the
whiteboard: *"The Service's selector is a search query. It finds pods whose labels
match. If the search query doesn't match any pods, the service has zero endpoints."*

**The readiness probe:** Students will see `0/2 READY` for the first 10 seconds after
`kubectl apply`. Some will think the deployment failed. Explain: the readiness probe's
`initialDelaySeconds: 10` means K8s waits 10 seconds before checking `/health`. This
is intentional — the model takes time to load. Without it, K8s would send traffic to a
pod that hasn't finished initialising.

### Task 3: Performance Tests

**The n-cap task (3b)** is intentionally minimal: one line of code (`n = min(n, 10)`)
in `app.py`. The point is not the code change itself — it is the development workflow:
write a failing test → observe the failure → make the minimal code change → tests pass
→ push → pipeline validates.

**Expected test latency values** on a typical laptop (FastAPI TestClient, no network):
- `/health` p99: typically 3–8ms (well under 50ms threshold)
- `/recommend` mean under load: typically 25–60ms (well under 200ms threshold)
- Unknown user 404 mean: typically 3–10ms
- Invalid n=0 422 mean: typically 1–5ms

If students see latencies dramatically higher than these, they may have forgotten to
install `httpx` or are running against a slow machine.

### Task 4b: K8s Deployment Stage

**The `if:` condition** is worth explaining: `github.ref == 'refs/heads/main' &&
github.event_name == 'push'` ensures the deployment only happens on merged commits to
`main`, not on PR branches. This is the standard pattern for production deployment gates
— PRs run tests but do not deploy; merges to `main` trigger deployment.

For the lab environment (Minikube), the Stage 6 command will fail in GitHub Actions
runners because they do not have access to the local Minikube cluster. This is expected
and should be discussed: in a real deployment, this step would use a cloud provider's
kubectl setup action (e.g., `azure/k8s-set-context` or `aws-actions/amazon-eks-login`)
to authenticate against the production cluster. Seeing Stage 6 fail gracefully in the
runner while working locally reinforces the real-world workflow.

### Notebook: Part 1.1 — OOM Event

Expected output: Day 7, Hours 2–4, memory_mi_per_pod ~490–508Mi against a 512Mi limit.
CrashLoopBackOff for 3 hours. Students who ask "why didn't the alert fire?" should be
directed to Lab 6 (INC-002): the alert for pod restart events had been disabled during
the same noisy-alert cleanup sprint that disabled the pipeline job failure alert.
The two incidents share a root cause.

### Notebook: Part 2.2 — Latency Heatmap

The heatmap is the most visually striking output in the notebook. The key reading:
- Green (< 100ms): under-loaded — could scale down
- Yellow/Orange (100–200ms): within SLO but approaching capacity
- Red (> 200ms): SLO violated — scale up or reject traffic

At 300 req/min, 3 replicas keeps the p99 within SLO. At 400 req/min, you need 4.
At 500 req/min, even 6 replicas are borderline. This maps directly to the Day 14 HPA
ceiling event in Part 1.2: the cluster hit 5 replicas and couldn't scale further,
causing red-zone latency for a 2-hour window.

---

## Debrief Questions (5 minutes)

1. *"The readiness probe calls `/health` before sending traffic to a pod. Your
   performance tests also call `/health` to check latency. Are these redundant?"*  
   Looking for: No — different failure modes. The readiness probe checks liveness at
   startup (pod still loading). The performance test checks steady-state latency under
   load (SLO compliance). A pod can pass the readiness probe on startup but fail the
   performance test under load — these are two points on the same reliability chain.

2. *"On Day 7, three pods were in CrashLoopBackOff for 3 hours. How many replicas were
   serving traffic during that window? Was the service 'down'?"*  
   Looking for: The Deployment had 2 replicas configured. During CrashLoopBackOff,
   K8s keeps trying to restart the failed pod, so one pod may briefly be Running while
   the other crashes. In the worst case, both pods crash simultaneously and no traffic
   is served — the service is down. With 3 replicas and `maxUnavailable: 1`, one crash
   is absorbed. This is the motivation for running at least 3 replicas in production.

3. *"The Stage 6 K8s deploy runs `kubectl rollout status --timeout=120s`. What happens
   if the new pod crashes during the rolling update — does the old pod come back?"*  
   Looking for: Yes — Kubernetes's rolling update pauses when the new pod fails the
   readiness probe. The old pod stays running. `kubectl rollout undo deployment/novamart-api`
   reverts to the previous image. This is the automated rollback the lesson references
   under MTTR improvement.

4. *"How does the performance test gate in Stage 3 and the readiness probe in the
   Deployment YAML catch different classes of model degradation?"*  
   Looking for: Stage 3 catches degradation before deployment (pre-flight). The
   readiness probe catches startup-time failures (post-deployment). A model that
   passes Stage 3 in the CI environment but OOMs in production (different memory
   limit) would be caught by the readiness probe failing repeatedly → CrashLoopBackOff.
   Both are needed.

---

## Common Issues

| Issue | Likely Cause | Fix |
|-------|-------------|-----|
| `ImagePullBackOff` | Image not built/tagged before `kubectl apply` | Run `docker build -t novamart-api:latest starter/novamart_api/` first. For Minikube: `eval $(minikube docker-env)` then rebuild |
| Service returns `Connection refused` | Selector mismatch between Service and Deployment | `kubectl describe service novamart-api-service` and check "Endpoints" — if empty, the selector is wrong |
| `0/2 READY` stuck after 60s | `/health` not reachable inside pod | `kubectl exec -it <pod> -- curl localhost:8000/health` to diagnose |
| Performance test 422 is slow (> 20ms) | `httpx` not installed, or test client overhead | `pip install httpx` — FastAPI TestClient requires it |
| Stage 6 fails in GitHub Actions | No Minikube/K8s access in runner | Expected for local lab — discuss cloud K8s setup (EKS, AKS) as the production pattern |

---

## Grading Notes

Minimum for a passing grade:
- [ ] `deployment.yaml` has all TODO fields completed (replicas, image, resources)
- [ ] `service.yaml` has correct selector and ports
- [ ] `kubectl get pods` shows `2/2 READY`
- [ ] Task 3a: three performance tests with real assertions (not `pass`)
- [ ] Task 3b: `n = min(n, 10)` applied; `test_recommendations_capped_at_ten` passes
- [ ] Notebook Part 1.1: OOM event identified (Day 7, Hours 2–4)
- [ ] Notebook Part 1.2: HPA ceiling event identified (Day 14, latency degradation quantified)
- [ ] Notebook Part 3.2: OOM action item written with specific memory value (`1Gi`)

Stretch problems (HPA task, capacity model, cost analysis) are not required.
The cost analysis (4.2) is the best cross-concept problem in the lab — students who
connect the HPA's scaling behaviour to infrastructure cost savings are demonstrating
the "Evaluate" LO most concretely.
