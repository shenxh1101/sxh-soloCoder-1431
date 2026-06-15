from models import get_default_bread_types
from scheduler import Scheduler
from task_list import TaskListGenerator
from csv_exporter import CSVExporter


def test_basic_scheduling():
    print("=" * 70)
    print("测试1: 基本排程功能")
    print("=" * 70)

    scheduler = Scheduler(num_ovens=2, oven_capacity=4, proofer_capacity=8)
    bread_types = {bt.name: bt for bt in get_default_bread_types()}

    quantities = {
        "吐司": 3,
        "法棍": 4,
        "可颂": 2,
        "贝果": 5,
        "全麦包": 3,
        "甜面包": 6,
    }

    print("\n生产计划:")
    for name, qty in quantities.items():
        bt = bread_types[name]
        print(f"  {name}: {qty}个 (发酵{bt.proof_time}分, 烘烤{bt.bake_time}分)")

    total_doughs = sum(quantities.values())
    print(f"\n总面团数: {total_doughs}")

    plan = scheduler.create_plan(quantities)
    plan = scheduler.schedule(plan)

    total_time = scheduler.get_total_time(plan)
    print(f"\n总生产时间: {total_time} 分钟 ({total_time // 60}小时{total_time % 60}分钟)")

    print(f"\n排程详情 (按编号排序):")
    print(f"{'编号':<6}{'种类':<8}{'和面':<8}{'整形':<8}{'发酵开始':<10}"
          f"{'发酵结束':<10}{'入炉':<8}{'出炉':<8}{'烤箱':<6}")
    print("-" * 72)

    for dough in sorted(plan.doughs, key=lambda d: d.id):
        bt = dough.bread_type
        print(f"{dough.id:<6}{bt.name:<8}"
              f"{dough.mix_start:<8}"
              f"{dough.shape_start:<8}"
              f"{dough.proof_start:<10}"
              f"{dough.proof_end:<10}"
              f"{dough.bake_start:<8}"
              f"{dough.bake_end:<8}"
              f"#{dough.oven_id:<5}")

    return plan, scheduler


def test_task_list(plan):
    print("\n" + "=" * 70)
    print("测试2: 生产任务单生成")
    print("=" * 70)

    generator = TaskListGenerator()
    tasks = generator.generate(plan)

    print(f"\n总任务数: {len(tasks)}")
    print("\n时间轴任务单 (前40条):")
    timeline = generator.format_timeline(tasks[:40])
    print(timeline)

    return tasks


def test_overproof_warnings(plan):
    print("\n" + "=" * 70)
    print("测试3: 发酵超时预警")
    print("=" * 70)

    generator = TaskListGenerator()
    overproof_doughs = generator.get_overproof_doughs(plan)

    if overproof_doughs:
        print(f"\n⚠️  发现 {len(overproof_doughs)} 个发酵超时的面团:")
        for dough in sorted(overproof_doughs, key=lambda d: d.overproof_minutes, reverse=True):
            bt = dough.bread_type
            actual = dough.bake_start - dough.proof_start
            print(f"  🔴 #{dough.id} {bt.name}: 标准{bt.proof_time}分, "
                  f"实际{actual}分, 超时+{dough.overproof_minutes}分")
    else:
        print("\n✅ 所有面团发酵时间正常！")

    return overproof_doughs


def test_csv_export(plan, tasks):
    print("\n" + "=" * 70)
    print("测试4: CSV导出")
    print("=" * 70)

    exporter = CSVExporter()

    try:
        f1 = exporter.export_dough_schedule(plan, "test_dough_schedule.csv")
        print(f"✅ 面团排程表已导出: {f1}")

        f2 = exporter.export_task_list(tasks, "test_task_list.csv")
        print(f"✅ 生产任务单已导出: {f2}")

        f3 = exporter.export_summary(plan, "test_summary.csv")
        print(f"✅ 生产汇总表已导出: {f3}")

    except Exception as e:
        print(f"❌ 导出失败: {e}")


def test_capacity_constraints(plan):
    print("\n" + "=" * 70)
    print("测试5: 容量约束验证")
    print("=" * 70)

    max_time = max(d.bake_end for d in plan.doughs)
    proofer_violations = []
    oven_violations = []

    for t in range(max_time + 1):
        proofer_count = sum(
            1 for d in plan.doughs
            if d.proof_start <= t < d.bake_start
        )
        if proofer_count > 8:
            proofer_violations.append((t, proofer_count))

        for oven_id in [1, 2]:
            oven_count = sum(
                1 for d in plan.doughs
                if d.oven_id == oven_id and d.bake_start <= t < d.bake_end
            )
            if oven_count > 4:
                oven_violations.append((t, oven_id, oven_count))

    if proofer_violations:
        print(f"\n❌ 醒发箱容量违规 {len(proofer_violations)} 处:")
        for t, count in proofer_violations[:10]:
            print(f"   时间 {t}分钟: {count} 个面团 (上限8个)")
    else:
        print("\n✅ 醒发箱容量约束满足 (最多8个)")

    if oven_violations:
        print(f"\n❌ 烤箱容量违规 {len(oven_violations)} 处:")
        for t, oven_id, count in oven_violations[:10]:
            print(f"   时间 {t}分钟, 烤箱{oven_id}: {count} 盘 (上限4盘)")
    else:
        print("✅ 烤箱容量约束满足 (每台最多4盘)")

    return len(proofer_violations) == 0 and len(oven_violations) == 0


def test_manual_adjust(plan, scheduler):
    print("\n" + "=" * 70)
    print("测试6: 手动调整排程")
    print("=" * 70)

    print("\n调整前（部分面团）:")
    for dough in sorted(plan.doughs, key=lambda d: d.id)[:6]:
        actual_proof = dough.bake_start - dough.proof_start
        print(f"  #{dough.id} {dough.bread_type.name}: "
              f"发酵开始={dough.proof_start}, 入炉={dough.bake_start}, "
              f"实际发酵={actual_proof}分 (标准{dough.bread_type.proof_time}分)")

    dough_id = 1
    new_proof_start = 30
    print(f"\n--- 调整面团 #{dough_id} 的发酵开始时间为 {new_proof_start} 分钟 ---")
    plan, warnings = scheduler.adjust_dough_proof_start(plan, dough_id, new_proof_start)

    if warnings:
        print("\n系统提示:")
        for w in warnings:
            print(f"  ⚠️  {w}")

    print("\n调整后（部分面团）:")
    for dough in sorted(plan.doughs, key=lambda d: d.id)[:6]:
        actual_proof = dough.bake_start - dough.proof_start
        overproof_str = "🔴超时" if dough.is_overproof else "✅正常"
        print(f"  #{dough.id} {dough.bread_type.name}: "
              f"发酵开始={dough.proof_start}, 入炉={dough.bake_start}, "
              f"实际发酵={actual_proof}分 {overproof_str}")

    return plan


def test_high_volume():
    print("\n" + "=" * 70)
    print("测试7: 大批量生产测试")
    print("=" * 70)

    scheduler = Scheduler(num_ovens=2, oven_capacity=4, proofer_capacity=8)

    quantities = {
        "吐司": 10,
        "法棍": 10,
        "可颂": 8,
        "贝果": 12,
        "全麦包": 8,
        "甜面包": 15,
    }

    total = sum(quantities.values())
    print(f"\n总面团数: {total} 个")

    plan = scheduler.create_plan(quantities)
    plan = scheduler.schedule(plan)

    total_time = scheduler.get_total_time(plan)
    print(f"总生产时间: {total_time} 分钟 ({total_time // 60}小时{total_time % 60}分钟)")

    max_proofer = 0
    for t in range(total_time + 1):
        count = sum(1 for d in plan.doughs if d.proof_start <= t < d.bake_start)
        max_proofer = max(max_proofer, count)
    print(f"醒发箱最大使用量: {max_proofer} 个 (容量8个)")

    for oven_id in [1, 2]:
        max_load = 0
        for t in range(total_time + 1):
            count = sum(1 for d in plan.doughs if d.oven_id == oven_id and d.bake_start <= t < d.bake_end)
            max_load = max(max_load, count)
        print(f"烤箱{oven_id}最大负载: {max_load} 盘 (容量4盘)")

    overproof = [d for d in plan.doughs if d.is_overproof]
    print(f"发酵超时时面团: {len(overproof)} 个")

    all_valid = True
    for t in range(total_time + 1):
        proofer_count = sum(1 for d in plan.doughs if d.proof_start <= t < d.bake_start)
        if proofer_count > 8:
            all_valid = False
            break
        for oid in [1, 2]:
            oven_count = sum(1 for d in plan.doughs if d.oven_id == oid and d.bake_start <= t < d.bake_end)
            if oven_count > 4:
                all_valid = False
                break
        if not all_valid:
            break

    if all_valid:
        print("✅ 所有容量约束均满足")
    else:
        print("❌ 存在容量约束违规")

    return plan


if __name__ == '__main__':
    print("\n🚀 开始运行测试...\n")

    plan, scheduler = test_basic_scheduling()
    tasks = test_task_list(plan)
    test_overproof_warnings(plan)
    test_csv_export(plan, tasks)
    all_valid = test_capacity_constraints(plan)
    plan = test_manual_adjust(plan, scheduler)
    test_high_volume()

    print("\n" + "=" * 70)
    print("所有测试完成！")
    print("=" * 70)
