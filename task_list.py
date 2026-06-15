from typing import List
from models import Dough, Task, TaskType, ProductionPlan


class TaskListGenerator:
    def generate(self, plan: ProductionPlan) -> List[Task]:
        tasks = []

        for dough in plan.doughs:
            bt = dough.bread_type

            tasks.append(Task(
                time=dough.mix_start,
                task_type=TaskType.MIX,
                description=f"开始和面 - {bt.name} #{dough.id}",
                dough_id=dough.id,
                bread_name=bt.name
            ))

            tasks.append(Task(
                time=dough.shape_start,
                task_type=TaskType.SHAPE,
                description=f"开始整形 - {bt.name} #{dough.id}",
                dough_id=dough.id,
                bread_name=bt.name
            ))

            tasks.append(Task(
                time=dough.proof_start,
                task_type=TaskType.PROOF,
                description=f"放入醒发箱 - {bt.name} #{dough.id}",
                dough_id=dough.id,
                bread_name=bt.name
            ))

            tasks.append(Task(
                time=dough.bake_start,
                task_type=TaskType.BAKE,
                description=f"入炉烘烤 - {bt.name} #{dough.id} (烤箱{dough.oven_id}, {bt.oven_temp}°C)",
                dough_id=dough.id,
                bread_name=bt.name,
                oven_id=dough.oven_id
            ))

            tasks.append(Task(
                time=dough.bake_end,
                task_type=TaskType.BAKE,
                description=f"出炉 - {bt.name} #{dough.id} (烤箱{dough.oven_id})",
                dough_id=dough.id,
                bread_name=bt.name,
                oven_id=dough.oven_id
            ))

        tasks.sort(key=lambda t: (t.time, self._task_priority(t.task_type)))
        return tasks

    def _task_priority(self, task_type: TaskType) -> int:
        priorities = {
            TaskType.BAKE: 0,
            TaskType.PROOF: 1,
            TaskType.SHAPE: 2,
            TaskType.MIX: 3,
            TaskType.COOL: 4,
        }
        return priorities.get(task_type, 10)

    def format_timeline(self, tasks: List[Task]) -> str:
        lines = []
        current_time = -1

        for task in tasks:
            if task.time != current_time:
                current_time = task.time
                time_str = self._format_time(task.time)
                lines.append(f"\n{'='*60}")
                lines.append(f"  {time_str}")
                lines.append(f"{'='*60}")

            marker = "  "
            if task.task_type == TaskType.BAKE:
                if "出炉" in task.description:
                    marker = "🔴 "
                else:
                    marker = "🔥 "
            elif task.task_type == TaskType.PROOF:
                marker = "🌡️  "
            elif task.task_type == TaskType.SHAPE:
                marker = "✋  "
            elif task.task_type == TaskType.MIX:
                marker = "🥣 "

            lines.append(f"  {marker}{task.description}")

        return "\n".join(lines)

    def _format_time(self, minutes: int) -> str:
        hours = minutes // 60
        mins = minutes % 60
        return f"第 {minutes:3d} 分钟 ({hours:02d}:{mins:02d})"

    def get_proofer_status_at_time(self, plan: ProductionPlan, time: int) -> List[Dough]:
        in_proofer = []
        for dough in plan.doughs:
            if dough.proof_start <= time < dough.bake_start:
                in_proofer.append(dough)
        return in_proofer

    def get_oven_status_at_time(self, plan: ProductionPlan, time: int) -> dict:
        oven_status = {}
        for oven in plan.ovens:
            oven_status[oven.id] = []

        for dough in plan.doughs:
            if dough.bake_start <= time < dough.bake_end:
                oven_status[dough.oven_id].append(dough)

        return oven_status

    def get_overproof_doughs(self, plan: ProductionPlan) -> List[Dough]:
        return [d for d in plan.doughs if d.is_overproof]
