"""Policy G: select daily screening from incoming and stored unwashed ULs."""

import Assignment_code_baseline_corrected as b
from policy_experiments.core import PolicyPoolerBase, Scenario, scenario_cli


class GlobalSelectionPooler(PolicyPoolerBase):
    """Choose the best 20 ULs from the full accessible unwashed pool.

    Type scarcity remains the primary service criterion. Individual dirty or
    broken share is the RFID tie-break. Unlike A+R, stored ULs compete with
    incoming ULs even on days when one or more trucks arrive.
    """

    def __init__(self, model, pool_id):
        super().__init__(model, pool_id)
        self.incoming_uls_today = []
        diagnostics = self.model.policy_diagnostics
        diagnostics.setdefault("screened_storage_ul", 0)
        diagnostics.setdefault("storage_selection_days", 0)

    def _adaptive_select(self, candidates, quantity, use_condition):
        """Equivalent adaptive choice with condition shares cached per UL.

        Global selection evaluates a much larger candidate set than A. The
        shared implementation intentionally favors clarity, but would recount
        200 individual RTIs for every candidate and every one of the 20 slots.
        Caching the immutable daily share preserves the exact priority rule.
        """
        remaining = list(candidates)
        selected = []
        open_washed, virtual_available = self._scarcity_inputs()
        condition_share = {
            ul.id: self._condition_share(ul) if use_condition else 0.0
            for ul in remaining
        }
        while remaining and len(selected) < quantity:
            def priority(ul):
                ct = ul.crate_type
                scarcity = ((open_washed[ct] + b.TRUCK_CAPACITY)
                            / (virtual_available[ct] + 1))
                return scarcity, condition_share[ul.id]

            chosen = max(remaining, key=priority)
            remaining.remove(chosen)
            selected.append(chosen)
            virtual_available[chosen.crate_type] += 1
        return selected

    def receive_uls(self, uls):
        current_step = self.model.steps
        for ul in uls:
            for rti in ul.rtis:
                self.evaluate_rti_condition(rti, current_step)
                rti.location = b.LocationType.POOL
                rti.arrival_time_at_node = current_step
                rti.detention_time = 0
        self.incoming_uls_today.extend(uls)

    def screen_global_candidates(self):
        stored = [
            ul for stock in self.unwashed_stock_pool.values() for ul in stock
        ]
        incoming = list(self.incoming_uls_today)
        candidates = stored + incoming
        quantity = min(len(candidates), b.POOL_SCREENING_CAPACITY)
        selected = self._adaptive_select(
            candidates, quantity, use_condition=True
        )
        selected_ids = {ul.id for ul in selected}
        stored_ids = {ul.id for ul in stored}
        incoming_ids = {ul.id for ul in incoming}

        selected_stored = [
            ul for ul in selected if ul.id in stored_ids
        ]
        selected_incoming = [
            ul for ul in selected if ul.id in incoming_ids
        ]
        for ul in selected_stored:
            self.unwashed_stock_pool[ul.crate_type].remove(ul)
        for ul in incoming:
            if ul.id not in selected_ids:
                self.unwashed_stock_pool[ul.crate_type].append(ul)

        self._queue_for_processing(
            selected_incoming, self.model.steps, "incoming"
        )
        self._queue_for_processing(
            selected_stored, self.model.steps, "storage"
        )
        if selected_stored:
            self.model.policy_diagnostics["storage_selection_days"] += 1
        self.incoming_uls_today.clear()

    def step(self):
        self.screen_global_candidates()
        super().step()


SCENARIO = Scenario(
    name="g_global_selection",
    description=(
        "Select each day's screening from incoming and stored unwashed ULs, "
        "prioritizing type scarcity and then individual dirty/broken share."
    ),
    pooler_cls=GlobalSelectionPooler,
    source_file=__file__,
)


if __name__ == "__main__":
    scenario_cli(SCENARIO)

