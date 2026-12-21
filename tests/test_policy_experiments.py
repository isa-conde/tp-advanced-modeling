"""Focused tests for policy decisions and common-demand controls."""

import random
import unittest
from unittest.mock import patch

import Assignment_code_baseline_corrected as b
from Assignment_policy_G import GlobalSelectionPooler
from policy_experiments.core import (
    AggregateAdaptivePooler,
    CoordinatedRDC,
    IdleRecoveryPooler,
    RFIDAdaptivePooler,
    demand_plan_hash,
    generate_demand_plan,
    run_scenario,
    Scenario,
)
from test_baseline_corrections import SMALL_MODEL


class PolicyExperimentTests(unittest.TestCase):
    def setUp(self):
        state = random.getstate()
        self.addCleanup(random.setstate, state)
        settings = patch.multiple(b, **SMALL_MODEL)
        settings.start()
        self.addCleanup(settings.stop)
        random.seed(42)

    def model(self, pooler_cls=None, rdc_cls=None):
        return b.CLSC_Model(
            pooler_cls=pooler_cls,
            rdc_cls=rdc_cls,
            external_demand_plan={},
        )

    def unit_load(self, model, crate_type, dirty=False):
        rtis = [
            b.RTI_Agent(model, crate_type=crate_type, washed=False)
            for _ in range(b.UL_SIZE)
        ]
        for rti in rtis:
            rti.dirty = dirty
        return b.UnitLoad(crate_type=crate_type, rtis=rtis)

    def test_external_demand_plan_is_stable_and_seed_specific(self):
        first = generate_demand_plan(101, 10, 7000, 1000)
        repeated = generate_demand_plan(101, 10, 7000, 1000)
        other = generate_demand_plan(102, 10, 7000, 1000)
        self.assertEqual(demand_plan_hash(first), demand_plan_hash(repeated))
        self.assertNotEqual(demand_plan_hash(first), demand_plan_hash(other))

    def test_a0_prioritizes_the_scarce_type(self):
        model = self.model(pooler_cls=AggregateAdaptivePooler)
        pool = model.pool_agent
        type_1, type_4 = b.CrateType.TYPE_1, b.CrateType.TYPE_4
        pool.washed_stock_pool[type_1].extend(
            self.unit_load(model, type_1) for _ in range(10)
        )
        pool.order_book.append(
            b.OrderLine("PRO_2", "POOL_1", "x", type_4, 3, "UL", 1, 0,
                        needs_washed=True)
        )
        candidates = [
            self.unit_load(model, type_1),
            self.unit_load(model, type_4),
        ]
        selected = pool._adaptive_select(
            candidates, 1, use_condition=False
        )
        self.assertIs(selected[0].crate_type, type_4)

    def test_a_rfid_uses_condition_only_as_a_tie_break(self):
        model = self.model(pooler_cls=RFIDAdaptivePooler)
        pool = model.pool_agent
        crate_type = b.CrateType.TYPE_1
        clean = self.unit_load(model, crate_type, dirty=False)
        dirty = self.unit_load(model, crate_type, dirty=True)
        selected = pool._adaptive_select(
            [clean, dirty], 1, use_condition=True
        )
        self.assertIs(selected[0], dirty)

    def test_r_uses_idle_capacity_without_exceeding_the_limit(self):
        model = self.model(pooler_cls=IdleRecoveryPooler)
        pool = model.pool_agent
        for stock in pool.unwashed_stock_pool.values():
            stock.clear()
        crate_type = b.CrateType.TYPE_1
        pool.unwashed_stock_pool[crate_type].extend(
            self.unit_load(model, crate_type) for _ in range(4)
        )
        pool.recover_with_idle_capacity()
        self.assertEqual(len(pool.processing_buffer),
                         b.POOL_SCREENING_CAPACITY)
        self.assertEqual(
            model.policy_diagnostics["screened_idle_ul"],
            b.POOL_SCREENING_CAPACITY,
        )

    def test_d_prefers_the_stronger_producer_position(self):
        model = self.model(rdc_cls=CoordinatedRDC)
        producer = model.producers_by_id["PRO_1"]
        first, second = producer.product.compatible_crates
        producer.forward_stock_pro[first].clear()
        producer.forward_stock_pro[second].extend(
            b.RTI_Agent(model, crate_type=second)
            for _ in range(20)
        )
        selected = model.rdc_agent.select_order_crate_type(
            producer, first, quantity=2
        )
        self.assertIs(selected, second)

    def test_g_can_select_stored_dirty_over_incoming_clean(self):
        with patch.object(b, "POOL_SCREENING_CAPACITY", 1):
            model = self.model(pooler_cls=GlobalSelectionPooler)
            pool = model.pool_agent
            for stock in pool.unwashed_stock_pool.values():
                stock.clear()
            crate_type = b.CrateType.TYPE_1
            stored_dirty = self.unit_load(
                model, crate_type, dirty=True
            )
            incoming_clean = self.unit_load(
                model, crate_type, dirty=False
            )
            pool.unwashed_stock_pool[crate_type].append(stored_dirty)
            model.condition_rng = random.Random(999)
            pool.receive_uls([incoming_clean])
            pool.screen_global_candidates()
            self.assertIn(stored_dirty, pool.processing_buffer)
            self.assertIn(
                incoming_clean, pool.unwashed_stock_pool[crate_type]
            )

    def test_run_scenario_records_requested_screening_capacity(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            result = run_scenario(
                Scenario(name="capacity_test", description="test"),
                seed=101,
                days=1,
                demand_mean=0,
                demand_std=0,
                output=Path(directory),
                screening_capacity=3,
            )
        self.assertEqual(
            result["metadata"]["screening_capacity_ul_per_day"], 3
        )
        self.assertEqual(b.POOL_SCREENING_CAPACITY, 3)


if __name__ == "__main__":
    unittest.main()

