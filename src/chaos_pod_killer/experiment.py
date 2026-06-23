from __future__ import annotations

import random
from dataclasses import dataclass

from .cluster import FakeCluster
from .policy import ChaosConfig


@dataclass
class ExperimentResult:
    service: str
    replicas_before: int
    desired_replicas: int
    kills_requested: int
    kills_applied: int
    replicas_after_kill: int
    recovery_seconds: int | None
    steady_state_held: bool
    blocked_reason: str | None


def run_experiment(
    cluster: FakeCluster,
    config: ChaosConfig,
    targets: list[str],
    kills_per_target: int = 1,
    seed: int | None = None,
) -> list[ExperimentResult]:
    """Kill up to `kills_per_target` replicas in each target service, in randomized order.

    Per-service min_healthy_replicas and the global max_kills_per_run budget
    are enforced before any kill executes — a blocked attempt never mutates
    cluster state. The per-service guard takes priority over the global
    budget when reporting why a kill was blocked, since "this would break
    the SLO" is more actionable than "we hit our quota".
    """
    rng = random.Random(seed)
    shuffled_targets = list(targets)
    rng.shuffle(shuffled_targets)

    results = []
    total_kills = 0

    for service in shuffled_targets:
        policy = config.services.get(service)
        state = cluster.services[service]
        replicas_before = state.healthy_replicas

        if policy is None or policy.excluded:
            results.append(
                ExperimentResult(
                    service, replicas_before, state.desired_replicas, kills_per_target,
                    0, replicas_before, None, True, "service excluded from chaos targeting",
                )
            )
            continue

        max_safe_kills = max(0, replicas_before - policy.min_healthy_replicas)
        remaining_budget = max(0, config.max_kills_per_run - total_kills)

        if max_safe_kills <= 0:
            blocked_reason = f"would drop below min_healthy_replicas={policy.min_healthy_replicas}"
            allowed_kills = 0
        elif remaining_budget <= 0:
            blocked_reason = "global max_kills_per_run reached"
            allowed_kills = 0
        else:
            blocked_reason = None
            allowed_kills = min(kills_per_target, max_safe_kills, remaining_budget)

        if allowed_kills <= 0:
            results.append(
                ExperimentResult(
                    service, replicas_before, state.desired_replicas, kills_per_target,
                    0, replicas_before, None, True, blocked_reason,
                )
            )
            continue

        applied = cluster.kill(service, allowed_kills)
        total_kills += applied
        replicas_after_kill = state.healthy_replicas
        steady_state_held = replicas_after_kill >= policy.min_healthy_replicas

        cluster.recover(service)

        results.append(
            ExperimentResult(
                service, replicas_before, state.desired_replicas, kills_per_target,
                applied, replicas_after_kill, state.respawn_seconds, steady_state_held, None,
            )
        )

    return results
