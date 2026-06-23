from __future__ import annotations

from pathlib import Path

import click

from .experiment import run_experiment
from .policy import build_cluster, load_policy
from .report import render_markdown, render_table


@click.command()
@click.option("--policy", "policy_path", required=True, type=click.Path(exists=True), help="Chaos policy YAML.")
@click.option(
    "--targets",
    default=None,
    help="Comma-separated services to target. Defaults to every service in the policy (excluded ones are still reported, just skipped).",
)
@click.option("--kills-per-target", default=1, show_default=True, type=int)
@click.option("--seed", default=None, type=int, help="Random seed for reproducible target ordering.")
@click.option("--format", "fmt", type=click.Choice(["table", "markdown"]), default="table")
@click.option("--output", "output_path", type=click.Path(), default=None, help="Write markdown report to a file.")
@click.option("--fail-on-violation", is_flag=True, help="Exit 1 if any experiment broke steady state.")
def main(
    policy_path: str,
    targets: str | None,
    kills_per_target: int,
    seed: int | None,
    fmt: str,
    output_path: str | None,
    fail_on_violation: bool,
) -> None:
    """Run a chaos experiment: kill replicas across target services and measure recovery, gated by safety policy."""
    config = load_policy(policy_path)
    cluster = build_cluster(config)
    target_list = targets.split(",") if targets else list(config.services.keys())

    results = run_experiment(cluster, config, target_list, kills_per_target=kills_per_target, seed=seed)

    if fmt == "table":
        render_table(results)
    else:
        markdown = render_markdown(results)
        if output_path:
            Path(output_path).write_text(markdown + "\n")
        else:
            click.echo(markdown)

    if fail_on_violation and any(not r.steady_state_held for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
