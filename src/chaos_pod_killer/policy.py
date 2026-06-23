from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from .cluster import FakeCluster, ServiceState


@dataclass
class ServicePolicy:
    name: str
    desired_replicas: int
    respawn_seconds: int
    min_healthy_replicas: int
    excluded: bool = False


@dataclass
class ChaosConfig:
    max_kills_per_run: int
    services: dict[str, ServicePolicy]


def load_policy(path: str | Path) -> ChaosConfig:
    data = yaml.safe_load(Path(path).read_text())
    services = {
        e["name"]: ServicePolicy(
            name=e["name"],
            desired_replicas=e["desired_replicas"],
            respawn_seconds=e.get("respawn_seconds", 30),
            min_healthy_replicas=e.get("min_healthy_replicas", 1),
            excluded=e.get("excluded", False),
        )
        for e in data["services"]
    }
    return ChaosConfig(max_kills_per_run=data.get("max_kills_per_run", 5), services=services)


def build_cluster(config: ChaosConfig) -> FakeCluster:
    """Bootstrap a fully-healthy FakeCluster from the policy's desired replica counts."""
    services = {
        name: ServiceState(
            desired_replicas=p.desired_replicas,
            healthy_replicas=p.desired_replicas,
            respawn_seconds=p.respawn_seconds,
        )
        for name, p in config.services.items()
    }
    return FakeCluster(services)
