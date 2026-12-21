"""Policy A+R: adaptive incoming screening plus idle-capacity recovery."""

from policy_experiments.core import (
    AdaptiveRecoveryPooler,
    Scenario,
    scenario_cli,
)

SCENARIO = Scenario(
    name="ar_adaptive_recovery",
    description=(
        "Combine RFID-adaptive incoming screening with recovery of scarce "
        "unwashed stock whenever screening capacity would otherwise be idle."
    ),
    pooler_cls=AdaptiveRecoveryPooler,
    source_file=__file__,
)

if __name__ == "__main__":
    scenario_cli(SCENARIO)

