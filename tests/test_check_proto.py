# -*- coding: utf-8 -*-
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

from scripts.check_proto import (check, prd_events, prd_steps, proto_events,
                                 proto_screens)

PROTO = os.path.join(HERE, "prototype", "index.html")
PRD = os.path.join(HERE, "docs", "PRD.md")

HTML = """
<section id="s1"></section><section id="s2"></section>
<script>
track("screen_view", {step:1});
track( "pair_start", {});
track("wake_success", {hold_ms:900});
</script>
"""

PRD_TEXT = """
| 步 | 屏幕 |
|---|---|
| 01 | 发现 |
| 02 | 配对 |
- 埋点：`screen_view`、`pair_start`、
  `wake_success`（hold_ms）
"""


def tmp_file(content, suffix):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "x" + suffix)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    return p


class TestParsers(unittest.TestCase):
    def test_screens_sorted_numerically(self):
        got = proto_screens('<div id="s10"></div><div id="s2"></div>')
        self.assertEqual(got, ["2", "10"])

    def test_screens_dedup(self):
        self.assertEqual(proto_screens('id="s1" id="s1"'), ["1"])

    def test_events_from_track_calls(self):
        self.assertEqual(proto_events(HTML), ["pair_start", "screen_view", "wake_success"])

    def test_events_ignore_body_text(self):
        # 页面正文里写 track("xxx") 只是文案，不能算作埋点
        got = proto_events('<p>track("nope")</p><script>track("real");</script>')
        self.assertEqual(got, ["real"])

    def test_events_ignore_comments(self):
        got = proto_events('<script>// track("ghost")\ntrack("real");</script>')
        self.assertEqual(got, ["real"])

    def test_prd_events_single_line(self):
        self.assertIn("screen_view", prd_events("- 埋点：`screen_view`"))

    def test_prd_events_continuation_line(self):
        got = prd_events(PRD_TEXT)
        self.assertIn("wake_success", got)

    def test_prd_events_all_present(self):
        got = prd_events(PRD_TEXT)
        self.assertEqual(got, ["pair_start", "screen_view", "wake_success"])

    def test_prd_steps(self):
        self.assertEqual(prd_steps(PRD_TEXT), ["01", "02"])

    def test_prd_events_empty_when_no_block(self):
        self.assertEqual(prd_events("普通文字 `abc`"), [])


class TestCheck(unittest.TestCase):
    def test_real_repo_is_consistent(self):
        self.assertEqual(check(PROTO, PRD, quiet=True), 0)

    def test_mismatched_event_detected(self):
        html = tmp_file('<div id="s1"></div>', ".html")
        prd = tmp_file("| 01 | x |\n- 埋点：`ghost_event`", ".md")
        self.assertEqual(check(html, prd, quiet=True), 1)

    def test_extra_event_in_proto_detected(self):
        html = tmp_file('<div id="s1"></div><script>track("extra_one")</script>', ".html")
        prd = tmp_file("| 01 | x |\n- 埋点：`known_one`", ".md")
        self.assertEqual(check(html, prd, quiet=True), 1)

    def test_step_count_mismatch_detected(self):
        html = tmp_file('<div id="s1"></div><div id="s2"></div>', ".html")
        prd = tmp_file("| 01 | x |\n- 埋点：", ".md")
        self.assertEqual(check(html, prd, quiet=True), 1)

    def test_consistent_pair_passes(self):
        html = tmp_file('<div id="s1"></div><script>track("a_event")</script>', ".html")
        prd = tmp_file("| 01 | x |\n- 埋点：`a_event`", ".md")
        self.assertEqual(check(html, prd, quiet=True), 0)

    def test_quiet_suppresses_output(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            check(PROTO, PRD, quiet=True)
        self.assertEqual(buf.getvalue(), "")


class TestRepoFiles(unittest.TestCase):
    def test_prd_exists(self):
        self.assertTrue(os.path.exists(PRD))

    def test_prototype_is_single_file(self):
        files = os.listdir(os.path.join(HERE, "prototype"))
        self.assertEqual(files, ["index.html"])

    def test_decisions_doc_exists(self):
        self.assertTrue(os.path.exists(os.path.join(HERE, "docs", "decisions.md")))

    def test_prototype_has_five_screens(self):
        html = open(PROTO, encoding="utf-8").read()
        self.assertEqual(len(proto_screens(html)), 5)


if __name__ == "__main__":
    unittest.main()
