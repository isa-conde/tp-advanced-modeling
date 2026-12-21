"""Known-answer checks for the final KPIs shared by Luana's Excel and the runner."""
import json
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from test_baseline_corrections import b, SMALL_MODEL
from run_kpis import export_kpis


class KPITests(unittest.TestCase):
    def setUp(self):
        state = random.getstate()
        self.addCleanup(random.setstate, state)
        settings = patch.multiple(b, **SMALL_MODEL)
        settings.start()
        self.addCleanup(settings.stop)
        random.seed(42)
        self.model = b.CLSC_Model()

    def test_day_end_stockouts_backorders_and_inventory_known_answers(self):
        m = self.model
        pro = m.producers[0]
        ct = pro.product.compatible_crates[0]
        rtis = pro.forward_stock_pro[ct][:]
        pro.forward_stock_pro[ct].clear()
        pos = m.r_pos_agents[0]
        pos.reverse_stock_rpos[ct].extend(rtis)
        pro.order_book = [b.OrderLine('RDC_1', pro.producer_id, 'due', ct, 3, 'RTI', 1, 0),
                          b.OrderLine('RDC_1', pro.producer_id, 'future', ct, 100, 'RTI', 5, 1)]
        m.pool_agent.order_book = [b.OrderLine(pro.producer_id, 'POOL_1', 'pool', ct, 2, 'UL', 0, 0,
                                              needs_washed=True)]
        for day in (1, 2, 3):
            m.steps = day
            m.record_daily_kpis()
            m.datacollector.collect(m)
            if day == 1:
                pro.order_book[0].quantity = 1
                pro.forward_stock_pro[ct].extend(rtis)
                del pos.reverse_stock_rpos[ct][-len(rtis):]
            elif day == 2:
                pro.order_book.pop(0)
        summary, inventory, zero = m.calculate_kpis()
        values = summary.set_index('KPI')['Value']
        pairs = sum(len(p.compatible_crates) for p in m.producers)
        self.assertAlmostEqual(values['Zero-Stock Frequency [%]'], 100 / (3 * pairs))
        self.assertAlmostEqual(values['Average Backorders - Producers to RDC [RTI]'], 4 / 3)
        self.assertEqual(values['Average Backorders - POOL to Producers [RTI]'], 2 * b.UL_SIZE)
        self.assertEqual(zero['Zero-Stock Days'].sum(), 1)
        self.assertTrue((zero['Observed Days'] == 3).all())
        self.assertAlmostEqual(inventory['Average Inventory [RTI]'].sum(), m.initial_rti_count)
        row = inventory[(inventory.Warehouse == pro.producer_id) & (inventory['Crate Type'] == ct.name)]
        self.assertAlmostEqual(row['Average Inventory [RTI]'].iloc[0], 2 * len(rtis) / 3)

    def test_real_dispatch_counts_completed_cycles_and_elapsed_days(self):
        m = self.model
        pro = m.producers[0]
        ct = pro.product.compatible_crates[0]
        rti = pro.forward_stock_pro[ct][0]
        pro.forward_stock_pro[ct] = [rti]

        def dispatch(day):
            m.steps = day
            pro.order_book = [b.OrderLine('RDC_1', pro.producer_id, 'x', ct, 1, 'RTI', 0, 0)]
            pro.fulfill_orders()
            m.rdc_agent.forward_rtis_received_this_step.remove(rti)

        dispatch(1)
        self.assertEqual(rti.completed_cycles, 0)
        pos = m.r_pos_agents[0]
        pos.receive_rtis([rti])
        m.steps = 4
        pos.process_sales()
        pos.reverse_stock_rpos[ct].remove(rti)
        ul = b.UnitLoad(crate_type=ct, rtis=[rti])
        m.rdc_agent.receive_uls([ul])
        m.rdc_agent.reverse_stock_rdc[ct].remove(ul)
        m.pool_agent.receive_uls([ul])
        m.steps = 5
        m.pool_agent.process_uls()
        m.pool_agent.washed_stock_pool[ct].remove(ul)
        pro.receive_uls([ul])
        dispatch(6)
        m.datacollector.collect(m)
        values = m.calculate_kpis()[0].set_index('KPI')['Value']
        self.assertEqual(values['Completed Observed Cycles'], 1)
        self.assertEqual(values['Average Cycle Time [days / completed cycle]'], 5)
        self.assertEqual(values['RTI Turnover [completed cycles / initial RTI]'], 1 / m.initial_rti_count)

    def test_all_observed_days_are_used_beyond_default_horizon(self):
        m = self.model
        pro = m.producers[0]
        ct = pro.product.compatible_crates[0]
        # Two actual closing records, even though the default horizon is set to one.
        with patch.object(b, 'SIMULATION_STEPS', 1):
            for day, quantity in [(1, 0), (2, 100)]:
                m.steps = day
                pro.order_book = [b.OrderLine('RDC_1', pro.producer_id, 'due', ct, quantity, 'RTI', 0, 0)]
                m.record_daily_kpis()
                m.datacollector.collect(m)
            summary, _, zero = m.calculate_kpis()
        values = summary.set_index('KPI')['Value']
        self.assertEqual(values['Average Backorders - Producers to RDC [RTI]'], 50)
        self.assertTrue((zero['Observed Days'] == 2).all())

    def test_export_matches_calculation_and_no_cycles_are_explicit(self):
        m = self.model
        with self.assertRaises(ValueError):
            m.calculate_kpis()
        m.step()
        with tempfile.TemporaryDirectory() as directory:
            result = export_kpis(m, directory, {'seed': 42, 'horizon_days': 1})
            saved = json.loads((Path(directory) / 'kpis.json').read_text())
            self.assertEqual(saved, result)
            self.assertIsNone(saved['kpis']['Average Cycle Time [days / completed cycle]'])
            self.assertEqual(saved['kpis']['RTI Turnover [completed cycles / initial RTI]'], 0)
            summary, inventory, zero = m.calculate_kpis()
            self.assertEqual(saved['average_inventory'], inventory.to_dict('records'))
            self.assertEqual(saved['zero_stock_by_producer_type'], zero.to_dict('records'))
            self.assertEqual(set(saved['kpis']), set(summary.KPI))
            self.assertEqual(len(list(Path(directory).glob('*.csv'))), 4)


if __name__ == '__main__':
    unittest.main()
