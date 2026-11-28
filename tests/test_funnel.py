# -*- coding: utf-8 -*-
"""漏斗分析的测试。

重点验证三件事：逐步转化率算得对、最大流失点找得对、
样本量公式在已知输入下给出可复算的结果。
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "scripts"))

import funnel  # noqa: E402


def rows_of(spec):
    """spec: [(user_id, event), ...] -> 日志行"""
    return [{"user_id": str(u), "event": e, "detail": "", "ts_ms": "0"}
            for u, e in spec]


class TestFunnel(unittest.TestCase):
    def test_rate_uses_previous_step(self):
        rows = rows_of([(1, "device_found"), (2, "device_found"),
                        (1, "pair_success")])
        steps = funnel.funnel(rows)
        self.assertEqual(steps[0]["users"], 2)
        self.assertEqual(steps[1]["users"], 1)
        self.assertAlmostEqual(steps[1]["rate"], 0.5)

    def test_first_step_has_no_rate(self):
        steps = funnel.funnel(rows_of([(1, "device_found")]))
        self.assertIsNone(steps[0]["rate"])

    def test_dedup_by_user(self):
        rows = rows_of([(1, "device_found"), (1, "device_found"),
                        (1, "device_found")])
        self.assertEqual(funnel.funnel(rows)[0]["users"], 1)

    def test_missing_event_is_zero_not_crash(self):
        steps = funnel.funnel(rows_of([(1, "device_found")]))
        self.assertEqual(steps[-1]["users"], 0)

    def test_biggest_drop(self):
        rows = rows_of([(1, "device_found"), (2, "device_found"),
                        (3, "device_found"), (4, "device_found"),
                        (1, "pair_success"), (2, "pair_success"),
                        (3, "pair_success"),
                        (1, "wake_success")])
        got = funnel.biggest_drop(funnel.funnel(rows))
        self.assertEqual(got[0], "S2 配对成功")
        self.assertEqual(got[1], "S3 唤醒成功")
        self.assertEqual(got[2], 2)

    def test_median_time(self):
        rows = [
            {"user_id": "1", "event": "screen_view", "detail": "s1", "ts_ms": "1000"},
            {"user_id": "1", "event": "task_result", "detail": "note", "ts_ms": "61000"},
            {"user_id": "2", "event": "screen_view", "detail": "s1", "ts_ms": "1000"},
            {"user_id": "2", "event": "task_result", "detail": "note", "ts_ms": "31000"},
        ]
        self.assertAlmostEqual(funnel.median_time_to_first_task(rows), 45.0)

    def test_median_time_needs_both_ends(self):
        rows = [{"user_id": "1", "event": "task_result", "detail": "", "ts_ms": "9"}]
        self.assertIsNone(funnel.median_time_to_first_task(rows))


class TestSampleSize(unittest.TestCase):
    def test_grows_when_lift_shrinks(self):
        big = funnel.sample_size(0.80, 0.85)
        small = funnel.sample_size(0.80, 0.81)
        self.assertGreater(small, big)

    def test_known_magnitude(self):
        # 80% -> 85%，常规 95%/80% 参数下每组应在 800 人上下
        n = funnel.sample_size(0.80, 0.85)
        self.assertTrue(700 <= n <= 1100, n)

    def test_invalid_inputs(self):
        self.assertIsNone(funnel.sample_size(0.8, 0.8))
        self.assertIsNone(funnel.sample_size(1.0, 1.0))
        self.assertIsNone(funnel.sample_size(0.9, 0.85))


class TestReport(unittest.TestCase):
    def test_report_mentions_all_steps(self):
        rows = rows_of([(1, "device_found"), (2, "device_found"),
                        (1, "pair_success")])
        text = funnel.report(rows)
        for name, _ in funnel.STEPS:
            self.assertIn(name, text)

    def test_real_sample_log(self):
        path = os.path.join(HERE, "data", "sample_events.csv")
        if not os.path.exists(path):
            self.skipTest("样本日志未生成")
        rows = funnel.load(path)
        self.assertGreater(len(rows), 100)
        text = funnel.report(rows)
        self.assertIn("最大流失点", text)
        self.assertIn("首次任务完成中位耗时", text)


if __name__ == "__main__":
    unittest.main()
