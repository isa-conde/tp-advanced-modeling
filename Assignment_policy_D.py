"""Policy D: coordinate compatible crate choice using network positions."""

from policy_experiments.core import CoordinatedRDC, Scenario, scenario_cli

SCENARIO = Scenario(
    name="d_coordination",
    description=(
        "Choose the compatible crate type with the strongest projected "
        "producer position, using Pooler positions as secondary criteria."
    ),
    rdc_cls=CoordinatedRDC,
    source_file=__file__,
)

if __name__ == "__main__":
    scenario_cli(SCENARIO)

