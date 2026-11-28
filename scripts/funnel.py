# -*- coding: utf-8 -*-
"""首次使用漏斗：算清哪一步在漏人，以及要多少人才能验证改动有效。

为什么需要这个脚本：
原型只是说明了「怎么设计」，说服不了任何人。产品要回答的是
「哪一步流失最多、改它值不值、改完要多少样本才能确认有效」。
这三个问题不算清楚，需求评审就会被问回去。

输入：埋点日志（user_id, event, detail, ts_ms）
输出：
1. 五步漏斗的到达人数与逐步转化率；
2. 最大流失点（绝对掉人最多的一步）；
3. 首次完成任务的中位耗时（对照 PRD 里 ≤90 秒的目标）；
4. 如果要让最大流失点提升 5 个百分点，每组需要多少样本才能测出来。

退出码恒为 0：这是分析工具，不是门禁。
"""
import csv
import os
import statistics
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_LOG = os.path.join(HERE, "data", "sample_events.csv")

# 五步漏斗：屏幕 -> 该屏的代表事件
STEPS = [
    ("S1 发现设备", "device_found"),
    ("S2 配对成功", "pair_success"),
    ("S3 唤醒成功", "wake_success"),
    ("S4 首个任务完成", "task_result"),
    ("S5 习惯设置完成", "habit_set"),
]

# 单侧 80% 把握度、双侧 95% 置信度的常用取值
Z_ALPHA = 1.959964
Z_BETA = 0.841621

TARGET_LIFT = 0.05


def load(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def reach(rows):
    """每个事件的去重用户数。"""
    hit = {}
    for r in rows:
        hit.setdefault(r["event"], set()).add(r["user_id"])
    return {k: len(v) for k, v in hit.items()}


def funnel(rows):
    counts = reach(rows)
    out = []
    prev = None
    for name, event in STEPS:
        n = counts.get(event, 0)
        rate = None if prev in (None, 0) else n / prev
        out.append({"step": name, "event": event, "users": n, "rate": rate})
        prev = n
    return out


def biggest_drop(steps):
    """绝对掉人最多的一步，返回 (上一步名, 本步名, 掉的人数)。"""
    worst = None
    for a, b in zip(steps, steps[1:]):
        lost = a["users"] - b["users"]
        if worst is None or lost > worst[2]:
            worst = (a["step"], b["step"], lost)
    return worst


def median_time_to_first_task(rows):
    """从首次看到 S1 到拿到首个任务结果的中位耗时（秒）。"""
    first_view, first_done = {}, {}
    for r in rows:
        uid = r["user_id"]
        ts = int(r["ts_ms"])
        if r["event"] == "screen_view" and r["detail"] == "s1":
            first_view[uid] = min(first_view.get(uid, ts), ts)
        elif r["event"] == "task_result":
            first_done[uid] = min(first_done.get(uid, ts), ts)
    spans = [(first_done[u] - first_view[u]) / 1000.0
             for u in first_done if u in first_view]
    return statistics.median(spans) if spans else None


def sample_size(p1, p2, alpha_z=Z_ALPHA, beta_z=Z_BETA):
    """两比例检验的每组样本量。p1 基线，p2 目标。"""
    if not 0 < p1 < 1 or not 0 < p2 <= 1 or p2 <= p1:
        return None
    pooled = (p1 + p2) / 2
    num = (alpha_z * (2 * pooled * (1 - pooled)) ** 0.5
           + beta_z * (p1 * (1 - p1) + p2 * (1 - p2)) ** 0.5) ** 2
    return int(num / (p2 - p1) ** 2) + 1


def report(rows, target_lift=TARGET_LIFT):
    steps = funnel(rows)
    lines = []
    lines.append("首次使用漏斗（每步为去重用户数）")
    lines.append("-" * 58)
    for s in steps:
        rate = "  -  " if s["rate"] is None else "%5.1f%%" % (s["rate"] * 100)
        lines.append("  %-16s %4d 人   逐步转化 %s" % (s["step"], s["users"], rate))

    top = steps[0]["users"] if steps else 0
    if top:
        lines.append("  %-16s %4d 人   全流程完成率 %5.1f%%"
                     % ("完成 S5", steps[-1]["users"], steps[-1]["users"] / top * 100))

    worst = biggest_drop(steps)
    if worst:
        lines.append("")
        lines.append("最大流失点：%s 到 %s，掉 %d 人" % worst)
        upper = next(s for s in steps if s["step"] == worst[0])
        lower = next(s for s in steps if s["step"] == worst[1])
        p1 = lower["users"] / upper["users"] if upper["users"] else 0
        n = sample_size(p1, min(p1 + target_lift, 1.0))
        lines.append("  该步当前转化 %.1f%%，若要做 +%.0f 个点的改动："
                     % (p1 * 100, target_lift * 100))
        if n:
            lines.append("  每组需要约 %d 人才能以 95%% 置信度、80%% 把握度测出差异"
                         % n)
            lines.append("  （即实验组 + 对照组共约 %d 人）" % (n * 2))
        else:
            lines.append("  当前转化已接近上限，无法再按该幅度提升")

    med = median_time_to_first_task(rows)
    if med is not None:
        lines.append("")
        lines.append("首次任务完成中位耗时：%.1f 秒（PRD 目标 ≤ 90 秒）" % med)
        lines.append("  %s" % ("达成" if med <= 90 else "未达成，需要压缩配对或唤醒步骤"))

    return "\n".join(lines)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    path = argv[0] if argv else DEFAULT_LOG
    if not os.path.exists(path):
        print("找不到日志：%s\n先跑 scripts/make_sample_log.py 生成合成样本" % path)
        return 2
    print(report(load(path)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
