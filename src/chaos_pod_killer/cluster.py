from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ServiceState:
    desired_replicas: int
    healthy_replicas: int
    respawn_seconds: int  # time for the scheduler to reach desired_replicas again after a kill


class FakeCluster:
    """In-memory stand-in for a real cluster.

    Stands in for a real Kubernetes API so chaos experiments — and their
    safety checks — can be demoed and tested end-to-end without touching
    real infrastructure.
    """

    def __init__(self, services: dict[str, ServiceState]) -> None:
        self.services = services

    def kill(self, service: str, count: int) -> int:
        """Immediately remove up to `count` healthy replicas. Returns how many were actually killed."""
        state = self.services[service]
        killed = min(count, state.healthy_replicas)
        state.healthy_replicas -= killed
        return killed

    def recover(self, service: str) -> None:
        """Simulate the scheduler bringing the service back to its desired replica count."""
        state = self.services[service]
        state.healthy_replicas = state.desired_replicas
