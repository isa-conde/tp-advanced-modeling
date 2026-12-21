"""Policy A0: adaptive screening by aggregate crate-type scarcity."""

from policy_experiments.core import (
    AggregateAdaptivePooler,
    Scenario,
    scenario_cli,
)

SCENARIO = Scenario(
    name="a0_aggregate",
    description=(
        "Prioritize incoming ULs by washed-stock scarcity per crate type; "
        "do not use individual dirty/broken condition."
    ),
    pooler_cls=AggregateAdaptivePooler,
    source_file=__file__,
)

if __name__ == "__main__":
    scenario_cli(SCENARIO)

