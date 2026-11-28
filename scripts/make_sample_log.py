# -*- coding: utf-8 -*-
"""生成一份合成的首次使用埋点日志，用来验证漏斗脚本。

重要：这是构造出来的演示数据，不是真实用户数据。
目的是让 funnel.py 有东西可算、让口径可以被复核，
不是为了声称跑过任何真实用户。
"""
import csv
import os
import random

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "data", "sample_events.csv")

# 每一屏的到达人数（从 120 人开箱开始，按设计目标逐级衰减）
# 这里故意让第 3 屏（首次唤醒）掉得最多，用来验证脚本能定位最大流失点
ARRIVE = {
    "s1": 120,
    "s2": 116,
    "s3": 109,
    "s4": 88,
    "s5": 74,
}

TASKS = ["find_phone", "note", "remind"]


def build(seed=20261128):
    rng = random.Random(seed)
    rows = []
    for uid in range(1, ARRIVE["s1"] + 1):
        t = 0
        for screen, count in ARRIVE.items():
            if uid > count:
                break
            t += rng.randint(1200, 3600)
            rows.append((uid, "screen_view", screen, t))
            if screen == "s1":
                # 找设备 + 配对：真实首次使用里最花时间的一段
                t += rng.randint(5000, 14000)
                rows.append((uid, "device_found", "", t))
            elif screen == "s2":
                rows.append((uid, "pair_start", "", t))
                wait = rng.randint(8000, 22000)
                rows.append((uid, "pair_success", "", t + wait))
                t += wait
            elif screen == "s3":
                rows.append((uid, "wake_attempt", "", t))
                wait = rng.randint(800, 3000)
                rows.append((uid, "wake_success", "", t + wait))
                t += wait
            elif screen == "s4":
                task = rng.choice(TASKS)
                rows.append((uid, "task_pick", task, t))
                wait = rng.randint(4000, 12000)
                rows.append((uid, "task_result", task, t + wait))
                t += wait
            elif screen == "s5":
                rows.append((uid, "habit_set", rng.choice(["on", "skip"]), t))
    return rows


def main():
    rows = build()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["user_id", "event", "detail", "ts_ms"])
        w.writerows(rows)
    users = len({r[0] for r in rows})
    print("已写入 %s" % OUT)
    print("事件 %d 条 / 用户 %d 人（合成数据，仅用于验证分析脚本）" % (len(rows), users))


if __name__ == "__main__":
    main()
