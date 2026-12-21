"""Policy A: adaptive screening with an individual RFID condition tie-break."""

from policy_experiments.core import RFIDAdaptivePooler, Scenario, scenario_cli

SCENARIO = Scenario(
    name="a_rfid",
    description=(
        "Prioritize incoming ULs by washed-stock scarcity per crate type and "
        "break equal priorities using the share of dirty/broken RTIs."
    ),
    pooler_cls=RFIDAdaptivePooler,
    source_file=__file__,
)

if __name__ == "__main__":
    scenario_cli(SCENARIO)

