from __future__ import annotations

from rich.console import Console
from rich.table import Table

from .experiment import ExperimentResult


def render_table(results: list[ExperimentResult]) -> None:
    table = Table(title="Chaos Experiment Report")
    table.add_column("Service")
    table.add_column("Before")
    table.add_column("Killed")
    table.add_column("After")
    table.add_column("Recovery")
    table.add_column("Steady state")
    table.add_column("Note")

    for r in results:
        style = "green" if r.steady_state_held else "red"
        table.add_row(
            r.service,
            str(r.replicas_before),
            str(r.kills_applied),
            str(r.replicas_after_kill),
            f"{r.recovery_seconds}s" if r.recovery_seconds is not None else "-",
            f"[{style}]{'held' if r.steady_state_held else 'VIOLATED'}[/{style}]",
            r.blocked_reason or "-",
        )
    Console().print(table)


def render_markdown(results: list[ExperimentResult]) -> str:
    lines = [
        "| Service | Before | Killed | After | Recovery | Steady state | Note |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            f"| {r.service} | {r.replicas_before} | {r.kills_applied} | {r.replicas_after_kill} "
            f"| {f'{r.recovery_seconds}s' if r.recovery_seconds is not None else '-'} "
            f"| {'held' if r.steady_state_held else 'VIOLATED'} | {r.blocked_reason or '-'} |"
        )
    return "\n".join(lines)
