"""Policy R: use otherwise idle screening capacity on accumulated stock."""

from policy_experiments.core import IdleRecoveryPooler, Scenario, scenario_cli

SCENARIO = Scenario(
    name="r_idle_recovery",
    description=(
        "Keep random incoming screening and use unused daily capacity to "
        "recover scarce ULs already held as unwashed stock."
    ),
    pooler_cls=IdleRecoveryPooler,
    source_file=__file__,
)

if __name__ == "__main__":
    scenario_cli(SCENARIO)

