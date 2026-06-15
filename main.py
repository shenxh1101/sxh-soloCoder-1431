import sys
import os
from models import get_default_bread_types, ProductionPlan
from scheduler import Scheduler
from task_list import TaskListGenerator
from csv_exporter import CSVExporter


class BakerySchedulerCLI:
    def __init__(self):
        self.scheduler = Scheduler(num_ovens=2, oven_capacity=4, proofer_capacity=8)
        self.task_generator = TaskListGenerator()
        self.csv_exporter = CSVExporter()
        self.plan = None
        self.tasks = None
        self.bread_types = get_default_bread_types()

    def run(self):
        self._print_welcome()

        while True:
            self._print_menu()
            choice = input("\n请选择操作 [0-8]: ").strip()

            if choice == '0':
                print("\n感谢使用，再见！👋")
                break
            elif choice == '1':
                self._input_production_plan()
            elif choice == '2':
                self._run_scheduling()
            elif choice == '3':
                self._view_schedule()
            elif choice == '4':
                self._view_task_list()
            elif choice == '5':
                self._adjust_schedule()
            elif choice == '6':
                self._view_overproof_warnings()
            elif choice == '7':
                self._export_csv()
            elif choice == '8':
                self._show_system_info()
            else:
                print("\n❌ 无效的选择，请重新输入。")

    def _print_welcome(self):
        print("\n" + "="*70)
        print("  🍞 烘焙连锁店面团发酵进度与生产排程系统 🍞")
        print("="*70)
        print()
        print("  烤箱数量: 2台   |   每台容量: 4盘   |   醒发箱容量: 8个")
        print("  发酵超时预警阈值: 20%")
        print()

    def _print_menu(self):
        print("\n" + "-"*70)
        print("  主菜单")
        print("-"*70)
        print("  1. 录入生产计划")
        print("  2. 自动排程")
        print("  3. 查看排程表（面团详情）")
        print("  4. 查看生产任务单（时间轴）")
        print("  5. 手动调整排程")
        print("  6. 发酵超时预警")
        print("  7. 导出CSV文件")
        print("  8. 系统参数设置")
        print("  0. 退出系统")
        print("-"*70)

        if self.plan and self.plan.doughs and self.plan.doughs[0].bake_start is not None:
            total = len(self.plan.doughs)
            time = self.scheduler.get_total_time(self.plan)
            overproof = sum(1 for d in self.plan.doughs if d.is_overproof)
            status_str = f"已排程 {total} 个面团, 总时长 {time} 分钟"
            if overproof > 0:
                status_str += f" (超时{overproof}个)"
            print(f"  当前状态: {status_str}")
        elif self.plan:
            print(f"  当前状态: 已录入 {len(self.plan.doughs)} 个面团，未排程")
        else:
            print("  当前状态: 未录入生产计划")

    def _input_production_plan(self):
        print("\n" + "="*70)
        print("  录入生产计划")
        print("="*70)
        print("\n请输入每种面包的生产数量（个面团），直接回车表示0个：")
        print()

        quantities = {}
        for i, bt in enumerate(self.bread_types, 1):
            while True:
                try:
                    qty_str = input(f"  {i}. {bt.name:<6} (发酵{bt.proof_time:3d}分, 烘烤{bt.bake_time:2d}分): ").strip()
                    if qty_str == '':
                        qty = 0
                    else:
                        qty = int(qty_str)
                    if qty < 0:
                        print("     ❌ 数量不能为负数，请重新输入。")
                        continue
                    quantities[bt.name] = qty
                    break
                except ValueError:
                    print("     ❌ 请输入有效的数字。")

        total = sum(quantities.values())
        print(f"\n✅ 生产计划录入完成，共 {total} 个面团。")

        if total == 0:
            print("⚠️  生产数量为0，请重新录入。")
            return

        self.plan = self.scheduler.create_plan(quantities)
        self.tasks = None

    def _run_scheduling(self):
        if self.plan is None:
            print("\n❌ 请先录入生产计划。")
            return

        print("\n" + "="*70)
        print("  正在执行自动排程...")
        print("="*70)

        self.plan = self.scheduler.schedule(self.plan)
        self.tasks = self.task_generator.generate(self.plan)

        total_time = self.scheduler.get_total_time(self.plan)
        total_doughs = len(self.plan.doughs)

        print(f"\n✅ 排程完成！")
        print(f"   总面团数: {total_doughs} 个")
        print(f"   总生产时间: {total_time} 分钟 ({total_time // 60}小时{total_time % 60}分钟)")

        proofer_util = self.scheduler.get_proofer_utilization(self.plan)
        max_proofer = max(proofer_util.values()) if proofer_util else 0
        print(f"   醒发箱最大使用量: {max_proofer} 个 / {self.scheduler.proofer_capacity} 个")

        for oven in self.plan.ovens:
            oven_util = self.scheduler.get_oven_utilization(self.plan, oven.id)
            max_load = max(oven_util.values()) if oven_util else 0
            print(f"   烤箱{oven.id}最大负载: {max_load} 盘 / {oven.capacity} 盘")

        overproof = [d for d in self.plan.doughs if d.is_overproof]
        if overproof:
            print(f"   ⚠️  发酵超时时面团: {len(overproof)} 个")
        else:
            print(f"   ✅ 所有面团发酵时间均正常")

    def _view_schedule(self):
        if self.plan is None or self.plan.doughs[0].bake_start is None:
            print("\n❌ 请先录入生产计划并执行排程。")
            return

        print("\n" + "="*70)
        print("  排程表 - 面团详情")
        print("="*70)

        print(f"\n{'编号':<6}{'种类':<8}{'和面':<8}{'整形':<8}{'发酵开始':<10}"
              f"{'发酵结束':<10}{'入炉':<8}{'出炉':<8}{'烤箱':<6}{'状态':<12}")
        print("-" * 92)

        for dough in sorted(self.plan.doughs, key=lambda d: d.id):
            bt = dough.bread_type
            actual_proof = dough.bake_start - dough.proof_start
            status = "正常"
            if dough.is_overproof:
                status = f"超时+{dough.overproof_minutes}分"
            status_marker = "🔴" if dough.is_overproof else "✅"

            print(f"{dough.id:<6}{bt.name:<8}"
                  f"{dough.mix_start:<8}"
                  f"{dough.shape_start:<8}"
                  f"{dough.proof_start:<10}"
                  f"{dough.proof_end:<10}"
                  f"{dough.bake_start:<8}"
                  f"{dough.bake_end:<8}"
                  f"#{dough.oven_id:<5}"
                  f"{status_marker} {status:<10}")

        print("-" * 92)
        total_time = self.scheduler.get_total_time(self.plan)
        overproof_count = sum(1 for d in self.plan.doughs if d.is_overproof)
        print(f"总生产时间: {total_time} 分钟 | 面团总数: {len(self.plan.doughs)} | 发酵超时: {overproof_count} 个")

    def _view_task_list(self):
        if self.plan is None or self.plan.doughs[0].bake_start is None:
            print("\n❌ 请先录入生产计划并排程。")
            return

        if self.tasks is None:
            self.tasks = self.task_generator.generate(self.plan)

        print("\n" + "="*70)
        print("  生产任务单（时间轴）")
        print("="*70)

        timeline = self.task_generator.format_timeline(self.tasks)
        print(timeline)

        total = len(self.tasks)
        print(f"\n共 {total} 条任务记录。")

    def _adjust_schedule(self):
        if self.plan is None or self.plan.doughs[0].bake_start is None:
            print("\n❌ 请先录入生产计划并排程。")
            return

        print("\n" + "="*70)
        print("  手动调整排程")
        print("="*70)
        print("\n提示：您可以调整某个面团的发酵开始时间或入炉时间，")
        print("     系统会自动检测并解决冲突，重新计算后续任务。")

        while True:
            print("\n" + "-" * 50)
            print("  手动调整菜单")
            print("-" * 50)
            print("  1. 查看面团列表（简要）")
            print("  2. 调整面团发酵开始时间")
            print("  3. 调整面团入炉时间")
            print("  4. 查看面团详细信息")
            print("  5. 重新自动排程（撤销手动调整）")
            print("  0. 返回主菜单")
            print("-" * 50)

            choice = input("\n请选择 [0-5]: ").strip()

            if choice == '0':
                break
            elif choice == '1':
                self._list_doughs_brief()
            elif choice == '2':
                self._adjust_proof_start()
            elif choice == '3':
                self._adjust_bake_start()
            elif choice == '4':
                self._view_dough_detail()
            elif choice == '5':
                self._run_scheduling()
                self.tasks = self.task_generator.generate(self.plan)
            else:
                print("❌ 无效选择。")

    def _list_doughs_brief(self):
        print("\n  面团列表（按编号排序）:")
        print(f"  {'编号':<6}{'种类':<8}{'发酵开始':<10}{'入炉':<8}"
              f"{'实际发酵':<12}{'烤箱':<6}{'状态':<8}")
        print("  " + "-" * 58)

        for dough in sorted(self.plan.doughs, key=lambda d: d.id):
            bt = dough.bread_type
            actual_proof = dough.bake_start - dough.proof_start
            status = "正常" if not dough.is_overproof else "超时"
            status_marker = "🔴" if dough.is_overproof else "✅"
            print(f"  {dough.id:<6}{bt.name:<8}"
                  f"{dough.proof_start:<10}"
                  f"{dough.bake_start:<8}"
                  f"{actual_proof}/{bt.proof_time}分   "
                  f"#{dough.oven_id:<5}"
                  f"{status_marker} {status:<6}")

    def _adjust_proof_start(self):
        try:
            dough_id = int(input("\n请输入要调整的面团编号: ").strip())
        except ValueError:
            print("❌ 请输入有效的编号。")
            return

        target_dough = None
        for dough in self.plan.doughs:
            if dough.id == dough_id:
                target_dough = dough
                break

        if target_dough is None:
            print(f"❌ 找不到编号为 {dough_id} 的面团。")
            return

        bt = target_dough.bread_type
        actual_proof = target_dough.bake_start - target_dough.proof_start
        print(f"\n当前面团 #{dough_id} ({bt.name}):")
        print(f"  当前发酵开始时间: {target_dough.proof_start} 分钟")
        print(f"  标准发酵时间: {bt.proof_time} 分钟")
        print(f"  当前入炉时间: {target_dough.bake_start} 分钟")
        print(f"  实际发酵时长: {actual_proof} 分钟")
        print(f"  状态: {'超时+' + str(target_dough.overproof_minutes) + '分' if target_dough.is_overproof else '正常'}")

        try:
            new_time_str = input(f"\n请输入新的发酵开始时间 (分钟): ").strip()
            new_time = int(new_time_str)
        except ValueError:
            print("❌ 请输入有效的数字。")
            return

        self.plan, warnings = self.scheduler.adjust_dough_proof_start(
            self.plan, dough_id, new_time
        )
        self.tasks = self.task_generator.generate(self.plan)

        if warnings:
            print("\n📢 系统提示:")
            for w in warnings:
                print(f"   ⚠️  {w}")

        updated_dough = None
        for d in self.plan.doughs:
            if d.id == dough_id:
                updated_dough = d
                break

        if updated_dough:
            bt = updated_dough.bread_type
            actual_proof = updated_dough.bake_start - updated_dough.proof_start
            print(f"\n✅ 调整完成！")
            print(f"  新发酵开始时间: {updated_dough.proof_start} 分钟")
            print(f"  新入炉时间: {updated_dough.bake_start} 分钟")
            print(f"  实际发酵时长: {actual_proof} 分钟 (标准{bt.proof_time}分钟)")
            if updated_dough.is_overproof:
                print(f"  ⚠️  发酵超时: +{updated_dough.overproof_minutes} 分钟")
            else:
                print(f"  ✅ 发酵时间正常")

    def _adjust_bake_start(self):
        try:
            dough_id = int(input("\n请输入要调整的面团编号: ").strip())
        except ValueError:
            print("❌ 请输入有效的编号。")
            return

        target_dough = None
        for dough in self.plan.doughs:
            if dough.id == dough_id:
                target_dough = dough
                break

        if target_dough is None:
            print(f"❌ 找不到编号为 {dough_id} 的面团。")
            return

        bt = target_dough.bread_type
        actual_proof = target_dough.bake_start - target_dough.proof_start
        print(f"\n当前面团 #{dough_id} ({bt.name}):")
        print(f"  当前入炉时间: {target_dough.bake_start} 分钟")
        print(f"  发酵结束时间: {target_dough.proof_end} 分钟")
        print(f"  实际发酵时长: {actual_proof} 分钟 (标准{bt.proof_time}分钟)")
        print(f"  烤箱: #{target_dough.oven_id}")

        try:
            new_time_str = input(f"\n请输入新的入炉时间 (分钟): ").strip()
            new_time = int(new_time_str)
        except ValueError:
            print("❌ 请输入有效的数字。")
            return

        self.plan, warnings = self.scheduler.adjust_dough_bake_start(
            self.plan, dough_id, new_time
        )
        self.tasks = self.task_generator.generate(self.plan)

        if warnings:
            print("\n📢 系统提示:")
            for w in warnings:
                print(f"   ⚠️  {w}")

        updated_dough = None
        for d in self.plan.doughs:
            if d.id == dough_id:
                updated_dough = d
                break

        if updated_dough:
            bt = updated_dough.bread_type
            actual_proof = updated_dough.bake_start - updated_dough.proof_start
            print(f"\n✅ 调整完成！")
            print(f"  新入炉时间: {updated_dough.bake_start} 分钟")
            print(f"  出炉时间: {updated_dough.bake_end} 分钟")
            print(f"  实际发酵时长: {actual_proof} 分钟 (标准{bt.proof_time}分钟)")
            if updated_dough.is_overproof:
                print(f"  ⚠️  发酵超时: +{updated_dough.overproof_minutes} 分钟")
            else:
                print(f"  ✅ 发酵时间正常")

    def _view_dough_detail(self):
        try:
            dough_id = int(input("\n请输入面团编号: ").strip())
        except ValueError:
            print("❌ 请输入有效的编号。")
            return

        target_dough = None
        for dough in self.plan.doughs:
            if dough.id == dough_id:
                target_dough = dough
                break

        if target_dough is None:
            print(f"❌ 找不到编号为 {dough_id} 的面团。")
            return

        bt = target_dough.bread_type
        actual_proof = target_dough.bake_start - target_dough.proof_start

        print(f"\n  面团 #{dough_id} 详细信息")
        print(f"  {'-'*40}")
        print(f"  面包种类: {bt.name}")
        print(f"  烤箱温度: {bt.oven_temp}°C")
        print(f"  {'-'*40}")
        print(f"  和面: {target_dough.mix_start} ~ {target_dough.mix_end} 分钟 ({bt.mix_time}分钟)")
        print(f"  整形: {target_dough.shape_start} ~ {target_dough.shape_end} 分钟 ({bt.shape_time}分钟)")
        print(f"  发酵: {target_dough.proof_start} ~ {target_dough.bake_start} 分钟")
        print(f"       标准发酵: {bt.proof_time}分钟, 实际: {actual_proof}分钟")
        print(f"  烘烤: {target_dough.bake_start} ~ {target_dough.bake_end} 分钟 ({bt.bake_time}分钟)")
        print(f"  烤箱: #{target_dough.oven_id}")
        print(f"  {'-'*40}")

        if target_dough.is_overproof:
            print(f"  状态: 🔴 发酵超时 +{target_dough.overproof_minutes} 分钟")
        else:
            print(f"  状态: ✅ 正常")

    def _view_overproof_warnings(self):
        if self.plan is None or self.plan.doughs[0].bake_start is None:
            print("\n❌ 请先录入生产计划并排程。")
            return

        print("\n" + "="*70)
        print("  ⚠️  发酵超时预警")
        print("="*70)

        overproof_doughs = self.task_generator.get_overproof_doughs(self.plan)
        threshold_pct = int(self.scheduler.overproof_threshold * 100)

        if not overproof_doughs:
            print(f"\n  ✅ 所有面团发酵时间正常，无超时情况。")
            print(f"     (预警阈值: 超过标准发酵时间 {threshold_pct}%)")
            return

        print(f"\n  预警阈值: 超过标准发酵时间 {threshold_pct}%")
        print(f"  超时时面团数量: {len(overproof_doughs)} / {len(self.plan.doughs)} 个")
        print()

        print(f"  {'编号':<6}{'种类':<8}{'标准(分)':<10}{'实际(分)':<10}"
              f"{'超时(分)':<10}{'状态'}")
        print("  " + "-" * 58)

        for dough in sorted(overproof_doughs, key=lambda d: d.overproof_minutes, reverse=True):
            bt = dough.bread_type
            actual = dough.bake_start - dough.proof_start
            print(f"  🔴 {dough.id:<4}{bt.name:<8}"
                  f"{bt.proof_time:<10}"
                  f"{actual:<10}"
                  f"+{dough.overproof_minutes:<9}"
                  f"超时")

        print("\n  建议优化方案:")
        print("    1. 增加醒发箱容量")
        print("    2. 调整生产顺序，优先安排发酵时间长的面团")
        print("    3. 增加烤箱数量或容量")
        print("    4. 使用手动调整功能微调排程")
        print("    5. 考虑将部分面团分批生产")

    def _export_csv(self):
        if self.plan is None or self.plan.doughs[0].bake_start is None:
            print("\n❌ 请先录入生产计划并排程。")
            return

        print("\n" + "="*70)
        print("  导出CSV文件")
        print("="*70)
        print("\n请选择要导出的内容:")
        print("  1. 面团排程详情表")
        print("  2. 生产任务单（时间轴）")
        print("  3. 生产汇总表")
        print("  4. 全部导出")
        print("  0. 返回")

        choice = input("\n请选择 [0-4]: ").strip()

        if choice == '0':
            return

        default_name = input("请输入文件名前缀 (默认: bakery): ").strip()
        if not default_name:
            default_name = "bakery"

        exported = []

        try:
            if choice in ('1', '4'):
                filename = f"{default_name}_dough_schedule.csv"
                self.csv_exporter.export_dough_schedule(self.plan, filename)
                exported.append(filename)

            if choice in ('2', '4'):
                if self.tasks is None:
                    self.tasks = self.task_generator.generate(self.plan)
                filename = f"{default_name}_task_list.csv"
                self.csv_exporter.export_task_list(self.tasks, filename)
                exported.append(filename)

            if choice in ('3', '4'):
                filename = f"{default_name}_summary.csv"
                self.csv_exporter.export_summary(self.plan, filename)
                exported.append(filename)

            print(f"\n✅ 成功导出 {len(exported)} 个文件:")
            for f in exported:
                print(f"   - {os.path.abspath(f)}")

        except Exception as e:
            print(f"\n❌ 导出失败: {e}")

    def _show_system_info(self):
        print("\n" + "="*70)
        print("  系统参数设置")
        print("="*70)

        print(f"\n当前参数:")
        print(f"  烤箱数量: {self.scheduler.num_ovens} 台")
        print(f"  每台烤箱容量: {self.scheduler.oven_capacity} 盘")
        print(f"  醒发箱容量: {self.scheduler.proofer_capacity} 个")
        print(f"  发酵超时预警阈值: {int(self.scheduler.overproof_threshold * 100)}%")

        print("\n面包种类参数:")
        for bt in self.bread_types:
            print(f"  {bt.name}: 发酵{bt.proof_time}分, 烘烤{bt.bake_time}分, "
                  f"{bt.oven_temp}°C, 和面{bt.mix_time}分, 整形{bt.shape_time}分")

        print("\n说明: 如需修改系统参数，请在代码中调整 Scheduler 的初始化参数。")
        print("      面包种类参数在 models.py 的 get_default_bread_types() 函数中定义。")


def main():
    cli = BakerySchedulerCLI()
    cli.run()


if __name__ == '__main__':
    main()
