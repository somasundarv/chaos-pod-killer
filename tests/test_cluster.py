from chaos_pod_killer.cluster import FakeCluster, ServiceState


def test_kill_caps_at_available_healthy_replicas():
    cluster = FakeCluster({"svc": ServiceState(desired_replicas=3, healthy_replicas=2, respawn_seconds=10)})
    killed = cluster.kill("svc", count=5)
    assert killed == 2
    assert cluster.services["svc"].healthy_replicas == 0


def test_recover_restores_desired_replicas():
    cluster = FakeCluster({"svc": ServiceState(desired_replicas=3, healthy_replicas=0, respawn_seconds=10)})
    cluster.recover("svc")
    assert cluster.services["svc"].healthy_replicas == 3
