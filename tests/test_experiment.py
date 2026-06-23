from pathlib import Path

from chaos_pod_killer.cluster import FakeCluster, ServiceState
from chaos_pod_killer.experiment import run_experiment
from chaos_pod_killer.policy import ChaosConfig, ServicePolicy, build_cluster, load_policy

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_excluded_service_is_always_skipped_and_unmutated():
    config = ChaosConfig(
        max_kills_per_run=5,
        services={"db": ServicePolicy(name="db", desired_replicas=3, respawn_seconds=10, min_healthy_replicas=1, excluded=True)},
    )
    cluster = FakeCluster({"db": ServiceState(desired_replicas=3, healthy_replicas=3, respawn_seconds=10)})

    results = run_experiment(cluster, config, ["db"], kills_per_target=1, seed=1)

    assert results[0].kills_applied == 0
    assert results[0].blocked_reason == "service excluded from chaos targeting"
    assert cluster.services["db"].healthy_replicas == 3


def test_min_healthy_guard_blocks_kill_and_never_mutates_state():
    config = ChaosConfig(
        max_kills_per_run=5,
        services={"svc": ServicePolicy(name="svc", desired_replicas=2, respawn_seconds=10, min_healthy_replicas=2)},
    )
    cluster = FakeCluster({"svc": ServiceState(desired_replicas=2, healthy_replicas=2, respawn_seconds=10)})

    results = run_experiment(cluster, config, ["svc"], kills_per_target=1, seed=1)

    assert results[0].kills_applied == 0
    assert results[0].blocked_reason == "would drop below min_healthy_replicas=2"
    assert cluster.services["svc"].healthy_replicas == 2


def test_global_cap_blocks_excess_kills_across_services():
    config = ChaosConfig(
        max_kills_per_run=1,
        services={
            "a": ServicePolicy(name="a", desired_replicas=5, respawn_seconds=10, min_healthy_replicas=1),
            "b": ServicePolicy(name="b", desired_replicas=5, respawn_seconds=10, min_healthy_replicas=1),
        },
    )
    cluster = FakeCluster(
        {
            "a": ServiceState(desired_replicas=5, healthy_replicas=5, respawn_seconds=10),
            "b": ServiceState(desired_replicas=5, healthy_replicas=5, respawn_seconds=10),
        }
    )

    results = run_experiment(cluster, config, ["a", "b"], kills_per_target=1, seed=7)

    applied = [r for r in results if r.kills_applied > 0]
    blocked = [r for r in results if r.kills_applied == 0]
    assert len(applied) == 1
    assert len(blocked) == 1
    assert blocked[0].blocked_reason == "global max_kills_per_run reached"


def test_successful_kill_reports_recovery_seconds_and_steady_state_held():
    config = ChaosConfig(
        max_kills_per_run=5,
        services={"svc": ServicePolicy(name="svc", desired_replicas=5, respawn_seconds=42, min_healthy_replicas=2)},
    )
    cluster = FakeCluster({"svc": ServiceState(desired_replicas=5, healthy_replicas=5, respawn_seconds=42)})

    results = run_experiment(cluster, config, ["svc"], kills_per_target=1, seed=1)

    result = results[0]
    assert result.kills_applied == 1
    assert result.replicas_after_kill == 4
    assert result.recovery_seconds == 42
    assert result.steady_state_held is True
    assert cluster.services["svc"].healthy_replicas == 5  # recovered back to desired


def test_end_to_end_example_fixture_respects_all_safety_constraints():
    config = load_policy(EXAMPLES / "chaos_policy.yaml")
    cluster = build_cluster(config)

    results = run_experiment(cluster, config, list(config.services.keys()), kills_per_target=1, seed=42)
    by_service = {r.service: r for r in results}

    assert by_service["billing-database"].blocked_reason == "service excluded from chaos targeting"
    assert by_service["user-profile-service"].blocked_reason == "would drop below min_healthy_replicas=2"

    total_applied = sum(r.kills_applied for r in results)
    assert total_applied == config.max_kills_per_run  # exactly the global budget, never more

    candidates = {"checkout-service", "recommendation-engine", "search-service"}
    cap_blocked = [r for r in results if r.service in candidates and r.blocked_reason == "global max_kills_per_run reached"]
    assert len(cap_blocked) == 1  # exactly one candidate loses out to the global cap
