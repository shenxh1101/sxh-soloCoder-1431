import csv
from typing import List
from models import Dough, ProductionPlan, Task, TaskType


class CSVExporter:
    def export_dough_schedule(self, plan: ProductionPlan, filename: str) -> str:
        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow([
                '面团编号', '面包种类', '发酵时间(分)', '烘烤时间(分)', '烤箱温度(°C)',
                '和面开始', '和面结束', '整形开始', '整形结束',
                '发酵开始', '发酵结束', '入炉时间', '出炉时间',
                '烤箱编号', '是否发酵超时', '超时分钟数'
            ])

            for dough in sorted(plan.doughs, key=lambda d: d.id):
                bt = dough.bread_type
                writer.writerow([
                    dough.id,
                    bt.name,
                    bt.proof_time,
                    bt.bake_time,
                    bt.oven_temp,
                    dough.mix_start,
                    dough.mix_end,
                    dough.shape_start,
                    dough.shape_end,
                    dough.proof_start,
                    dough.proof_end,
                    dough.bake_start,
                    dough.bake_end,
                    dough.oven_id if dough.oven_id else '',
                    '是' if dough.is_overproof else '否',
                    dough.overproof_minutes if dough.is_overproof else 0
                ])

        return filename

    def export_task_list(self, tasks: List[Task], filename: str) -> str:
        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow([
                '时间(分)', '时间(HH:MM)', '任务类型', '描述',
                '面团编号', '面包种类', '烤箱编号'
            ])

            for task in tasks:
                hours = task.time // 60
                mins = task.time % 60
                time_str = f"{hours:02d}:{mins:02d}"
                writer.writerow([
                    task.time,
                    time_str,
                    task.task_type.value,
                    task.description,
                    task.dough_id if task.dough_id else '',
                    task.bread_name if task.bread_name else '',
                    task.oven_id if task.oven_id else ''
                ])

        return filename

    def export_summary(self, plan: ProductionPlan, filename: str) -> str:
        total_time = max(d.bake_end for d in plan.doughs) if plan.doughs else 0
        total_doughs = len(plan.doughs)
        overproof_count = sum(1 for d in plan.doughs if d.is_overproof)

        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['项目', '数值'])
            writer.writerow(['总面团数', total_doughs])
            writer.writerow(['总生产时间(分钟)', total_time])
            writer.writerow(['总生产时间(小时:分钟)',
                             f"{total_time // 60}:{total_time % 60:02d}"])
            writer.writerow(['烤箱数量', len(plan.ovens)])
            writer.writerow(['每台烤箱容量(盘)', plan.ovens[0].capacity if plan.ovens else 0])
            writer.writerow(['醒发箱容量(个)', plan.proofer.capacity])
            writer.writerow(['发酵超时时面团数', overproof_count])
            writer.writerow([])
            writer.writerow(['面包种类', '数量', '发酵时间(分)', '烘烤时间(分)'])

            from models import get_default_bread_types
            bread_types = {bt.name: bt for bt in get_default_bread_types()}
            for name, qty in plan.bread_quantities.items():
                bt = bread_types.get(name)
                if bt:
                    writer.writerow([name, qty, bt.proof_time, bt.bake_time])

        return filename
