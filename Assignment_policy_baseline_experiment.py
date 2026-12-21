"""Baseline under the common-demand experimental protocol."""

from policy_experiments.core import Scenario, scenario_cli

SCENARIO = Scenario(
    name="baseline",
    description="Final corrected baseline with random incoming screening.",
    source_file=__file__,
)

if __name__ == "__main__":
    scenario_cli(SCENARIO)

