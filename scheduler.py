from typing import List, Dict, Tuple
from models import (
    Dough, BreadType, Oven, Proofer, ProductionPlan,
    get_default_bread_types
)
import copy


class Scheduler:
    def __init__(self, num_ovens: int = 2, oven_capacity: int = 4,
                 proofer_capacity: int = 8, overproof_threshold: float = 0.2):
        self.num_ovens = num_ovens
        self.oven_capacity = oven_capacity
        self.proofer_capacity = proofer_capacity
        self.overproof_threshold = overproof_threshold

    def create_plan(self, bread_quantities: dict) -> ProductionPlan:
        bread_types = {bt.name: bt for bt in get_default_bread_types()}
        ovens = [Oven(id=i, capacity=self.oven_capacity) for i in range(1, self.num_ovens + 1)]
        proofer = Proofer(capacity=self.proofer_capacity)

        doughs = []
        dough_id = 1
        for bread_name, quantity in bread_quantities.items():
            if bread_name not in bread_types:
                continue
            bt = bread_types[bread_name]
            for _ in range(quantity):
                doughs.append(Dough(id=dough_id, bread_type=bt))
                dough_id += 1

        return ProductionPlan(
            bread_quantities=bread_quantities,
            ovens=ovens,
            proofer=proofer,
            doughs=doughs
        )

    def schedule(self, plan: ProductionPlan) -> ProductionPlan:
        plan = copy.deepcopy(plan)

        if not plan.doughs:
            return plan

        doughs_sorted = sorted(
            plan.doughs,
            key=lambda d: (d.bread_type.proof_time + d.bread_type.bake_time),
            reverse=True
        )

        proofer_timeline = []
        oven_timelines = {oven.id: [] for oven in plan.ovens}

        for dough in doughs_sorted:
            bt = dough.bread_type

            earliest_proof_start = self._find_earliest_proof_start(
                proofer_timeline, 0, bt.proof_time
            )

            proof_end = earliest_proof_start + bt.proof_time

            oven_id, bake_start = self._find_earliest_oven(
                plan.ovens, oven_timelines, proof_end, bt.bake_time
            )

            if bake_start > proof_end:
                actual_proof_time = bake_start - earliest_proof_start
                max_allowed = bt.proof_time * (1 + self.overproof_threshold)

                if actual_proof_time > max_allowed:
                    new_proof_start = self._find_earliest_proof_start(
                        proofer_timeline,
                        bake_start - bt.proof_time,
                        bt.proof_time
                    )
                    if new_proof_start > earliest_proof_start:
                        earliest_proof_start = new_proof_start
                        proof_end = earliest_proof_start + bt.proof_time
                        oven_id, bake_start = self._find_earliest_oven(
                            plan.ovens, oven_timelines, proof_end, bt.bake_time
                        )

            dough.proof_start = earliest_proof_start
            dough.proof_end = earliest_proof_start + bt.proof_time
            dough.bake_start = bake_start
            dough.bake_end = bake_start + bt.bake_time
            dough.oven_id = oven_id

            proofer_timeline.append((earliest_proof_start, bake_start))
            oven_timelines[oven_id].append((bake_start, bake_start + bt.bake_time))

        self._assign_mix_shape_times(plan.doughs)
        self._recalculate_overproof(plan.doughs)

        return plan

    def _find_earliest_proof_start(self, proofer_slots, earliest_start, duration):
        candidate_time = earliest_start

        while True:
            max_count = 0
            for i in range(duration):
                t = candidate_time + i
                count = sum(1 for (s, e) in proofer_slots if s <= t < e)
                max_count = max(max_count, count)

            if max_count < self.proofer_capacity:
                return candidate_time

            candidate_time += 1

    def _find_earliest_oven(self, ovens, oven_timelines, earliest_start, bake_time):
        best_oven = None
        best_time = float('inf')

        for oven in ovens:
            slots = oven_timelines[oven.id]
            time = self._find_earliest_oven_slot(slots, earliest_start, bake_time, oven.capacity)
            if time < best_time:
                best_time = time
                best_oven = oven.id

        return best_oven, best_time

    def _find_earliest_oven_slot(self, slots, earliest_start, bake_time, capacity):
        candidate_time = earliest_start

        while True:
            max_count = 0
            for i in range(bake_time):
                t = candidate_time + i
                count = sum(1 for (s, e) in slots if s <= t < e)
                max_count = max(max_count, count)

            if max_count < capacity:
                return candidate_time

            candidate_time += 1

    def _assign_mix_shape_times(self, doughs):
        doughs_sorted = sorted(doughs, key=lambda d: d.proof_start)

        current_time = 0
        for dough in doughs_sorted:
            bt = dough.bread_type

            earliest_mix_start = dough.proof_start - bt.mix_time - bt.shape_time

            if earliest_mix_start >= current_time:
                mix_start = earliest_mix_start
            else:
                mix_start = current_time

            dough.mix_start = mix_start
            dough.mix_end = mix_start + bt.mix_time
            dough.shape_start = dough.mix_end
            dough.shape_end = dough.shape_start + bt.shape_time

            if dough.shape_end > dough.proof_start:
                dough.proof_start = dough.shape_end
                dough.proof_end = dough.proof_start + bt.proof_time

            current_time = dough.mix_end

    def _recalculate_overproof(self, doughs):
        for dough in doughs:
            bt = dough.bread_type
            actual_proof_time = dough.bake_start - dough.proof_start
            max_allowed_proof = bt.proof_time * (1 + self.overproof_threshold)
            if actual_proof_time > max_allowed_proof:
                dough.is_overproof = True
                dough.overproof_minutes = actual_proof_time - bt.proof_time
            else:
                dough.is_overproof = False
                dough.overproof_minutes = 0

    def adjust_dough_proof_start(self, plan: ProductionPlan, dough_id: int,
                                 new_proof_start: int) -> Tuple[ProductionPlan, List[str]]:
        plan = copy.deepcopy(plan)
        warnings = []

        target_dough = None
        for dough in plan.doughs:
            if dough.id == dough_id:
                target_dough = dough
                break

        if target_dough is None:
            warnings.append(f"找不到编号为 {dough_id} 的面团")
            return plan, warnings

        bt = target_dough.bread_type

        if new_proof_start < 0:
            new_proof_start = 0
            warnings.append("发酵开始时间不能为负数，已调整为0")

        old_proof_start = target_dough.proof_start
        old_bake_start = target_dough.bake_start

        target_dough.proof_start = new_proof_start
        target_dough.proof_end = new_proof_start + bt.proof_time

        if target_dough.bake_start < target_dough.proof_end:
            target_dough.bake_start = target_dough.proof_end
            target_dough.bake_end = target_dough.bake_start + bt.bake_time
            warnings.append("入炉时间已自动调整到发酵结束之后")

        target_dough.shape_end = new_proof_start
        target_dough.shape_start = target_dough.shape_end - bt.shape_time
        target_dough.mix_end = target_dough.shape_start
        target_dough.mix_start = target_dough.mix_end - bt.mix_time

        if target_dough.mix_start < 0:
            target_dough.mix_start = 0
            target_dough.mix_end = bt.mix_time
            target_dough.shape_start = target_dough.mix_end
            target_dough.shape_end = target_dough.shape_start + bt.shape_time
            warnings.append("和面时间不能为负数，已自动调整")

        self._resolve_conflicts(plan, target_dough, warnings)
        self._recalculate_overproof(plan.doughs)

        return plan, warnings

    def adjust_dough_bake_start(self, plan: ProductionPlan, dough_id: int,
                                new_bake_start: int) -> Tuple[ProductionPlan, List[str]]:
        plan = copy.deepcopy(plan)
        warnings = []

        target_dough = None
        for dough in plan.doughs:
            if dough.id == dough_id:
                target_dough = dough
                break

        if target_dough is None:
            warnings.append(f"找不到编号为 {dough_id} 的面团")
            return plan, warnings

        bt = target_dough.bread_type

        if new_bake_start < target_dough.proof_end:
            new_bake_start = target_dough.proof_end
            warnings.append(f"入炉时间不能早于发酵结束时间，已调整为 {new_bake_start}")

        target_dough.bake_start = new_bake_start
        target_dough.bake_end = new_bake_start + bt.bake_time

        self._resolve_conflicts(plan, target_dough, warnings)
        self._recalculate_overproof(plan.doughs)

        return plan, warnings

    def _resolve_conflicts(self, plan, changed_dough, warnings):
        other_doughs = [d for d in plan.doughs if d.id != changed_dough.id]

        max_iterations = 100
        iteration = 0
        has_conflict = True

        while has_conflict and iteration < max_iterations:
            has_conflict = False
            iteration += 1

            max_time = max(d.bake_end for d in plan.doughs)

            for t in range(max_time + 1):
                proofer_doughs = [
                    d for d in plan.doughs
                    if d.proof_start <= t < d.bake_start
                ]
                if len(proofer_doughs) > self.proofer_capacity:
                    sorted_by_start = sorted(proofer_doughs, key=lambda d: d.proof_start)
                    to_shift = sorted_by_start[self.proofer_capacity:]

                    for d in to_shift:
                        if d.id == changed_dough.id:
                            continue
                        bt = d.bread_type
                        new_proof_start = t + 1
                        if new_proof_start > d.proof_start:
                            d.proof_start = new_proof_start
                            d.proof_end = new_proof_start + bt.proof_time
                            if d.bake_start < d.proof_end:
                                d.bake_start = d.proof_end
                                d.bake_end = d.bake_start + bt.bake_time
                            has_conflict = True
                            warnings.append(
                                f"面团 #{d.id} ({d.bread_type.name}) 发酵开始时间调整到 {new_proof_start} 分钟"
                            )

            for oven in plan.ovens:
                for t in range(max_time + 1):
                    oven_doughs = [
                        d for d in plan.doughs
                        if d.oven_id == oven.id and d.bake_start <= t < d.bake_end
                    ]
                    if len(oven_doughs) > oven.capacity:
                        sorted_by_bake = sorted(oven_doughs, key=lambda d: d.bake_start)
                        to_shift = sorted_by_bake[oven.capacity:]

                        for d in to_shift:
                            if d.id == changed_dough.id:
                                continue
                            bt = d.bread_type
                            new_bake_start = t + 1
                            if new_bake_start > d.bake_start and new_bake_start >= d.proof_end:
                                d.bake_start = new_bake_start
                                d.bake_end = new_bake_start + bt.bake_time
                                has_conflict = True
                                warnings.append(
                                    f"面团 #{d.id} ({d.bread_type.name}) 入炉时间调整到 {new_bake_start} 分钟"
                                )

    def get_total_time(self, plan: ProductionPlan) -> int:
        if not plan.doughs:
            return 0
        return max(d.bake_end for d in plan.doughs if d.bake_end is not None)

    def get_proofer_utilization(self, plan: ProductionPlan) -> Dict[int, int]:
        if not plan.doughs:
            return {}

        max_time = self.get_total_time(plan)
        utilization = {}

        for t in range(max_time + 1):
            count = sum(
                1 for d in plan.doughs
                if d.proof_start <= t < d.bake_start
            )
            utilization[t] = count

        return utilization

    def get_oven_utilization(self, plan: ProductionPlan, oven_id: int) -> Dict[int, int]:
        if not plan.doughs:
            return {}

        max_time = self.get_total_time(plan)
        utilization = {}

        for t in range(max_time + 1):
            count = sum(
                1 for d in plan.doughs
                if d.oven_id == oven_id and d.bake_start <= t < d.bake_end
            )
            utilization[t] = count

        return utilization
