# chaos-pod-killer

![CI](https://github.com/somasundarv/chaos-pod-killer/actions/workflows/ci.yml/badge.svg)

A mini Chaos Monkey: kills replicas across target services and measures
recovery, gated by a safety policy. The interesting part isn't the killing —
any `kubectl delete pod` does that — it's making sure a chaos run can never
itself cause an outage: a per-service **min-healthy-replicas guard**, an
**exclusion list** for things that should never be chaos targets (a
database, say), and a global **blast-radius cap** on kills per run.

## How it works

1. **Policy** (`policy.py`) — per service: desired replica count, simulated
   respawn time, `min_healthy_replicas`, and an `excluded` flag. Plus one
   global `max_kills_per_run`.
2. **Cluster** (`cluster.py`) — `FakeCluster`, an in-memory stand-in for a
   real Kubernetes API. `kill()` removes healthy replicas; `recover()`
   simulates the scheduler bringing the service back to its desired count.
   This is what makes the safety logic fully testable without touching real
   infrastructure.
3. **Experiment** (`experiment.py`) — for each target, in randomized order:
   - excluded → skip, report why
   - killing would drop below `min_healthy_replicas` → block, report why
     (checked **before** the global budget — "this breaks the SLO" beats
     "we're out of quota" as an explanation)
   - global `max_kills_per_run` already spent → block, report why
   - otherwise → kill, record replicas before/after, recovery time, and
     whether steady state held

## Usage

```bash
pip install -e .

chaos-pod-killer --policy examples/chaos_policy.yaml --seed 42 --format markdown
```

### Example

`examples/chaos_policy.yaml` has 5 services chosen to exercise every safety
outcome: `max_kills_per_run: 2`, one service excluded outright, one pinned
at its min-healthy floor, and three candidates that could legitimately be
killed (so the global cap has to pick which two win):

```
| Service | Before | Killed | After | Recovery | Steady state | Note |
|---|---|---|---|---|---|---|
| user-profile-service | 2 | 0 | 2 | - | held | would drop below min_healthy_replicas=2 |
| recommendation-engine | 3 | 1 | 2 | 40s | held | - |
| search-service | 4 | 1 | 3 | 20s | held | - |
| billing-database | 3 | 0 | 3 | - | held | service excluded from chaos targeting |
| checkout-service | 5 | 0 | 5 | - | held | global max_kills_per_run reached |
```

`recommendation-engine` and `search-service` happened to win the random
ordering this run; `checkout-service` was equally eligible but the budget
ran out first. Re-run with a different `--seed` and the two winners change,
but never more than `max_kills_per_run` total kills land, and
`user-profile-service`/`billing-database` are never touched no matter what.

Gate CI/ops tooling on it:

```bash
chaos-pod-killer --policy examples/chaos_policy.yaml --fail-on-violation
```

## Policy format

```yaml
max_kills_per_run: 2

services:
  - name: checkout-service
    desired_replicas: 5
    respawn_seconds: 25
    min_healthy_replicas: 2
    excluded: false   # default
```

## Development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check .
```

## Roadmap

- Real `KubernetesExecutor` (actually delete a pod via the k8s API), behind
  an explicit opt-in flag — kept out of this version so cloning and running
  it can never touch a real cluster by accident.
- Steady-state hypothesis beyond replica count (error rate, latency) pulled
  from Prometheus during the experiment window.
- Scheduled chaos runs restricted to business hours, so on-call is staffed
  when something doesn't recover as expected.

## License

MIT
