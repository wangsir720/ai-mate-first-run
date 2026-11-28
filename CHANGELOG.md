# Changelog

## 0.2.0

- 新增 `scripts/funnel.py`：五步漏斗、最大流失点、两比例检验样本量、首次任务中位耗时。
- 新增 `scripts/make_sample_log.py` 与 `data/sample_events.csv`（合成日志，固定种子可复现）。
- 新增 `tests/test_funnel.py`，测试总数 20 → 32。
- `scripts/check_proto.py` 修正埋点解析：只扫 `<script>` 内代码并先剥注释，页面正文里的 `track(...)` 字样不再被当成埋点。
- README 补齐实测输出与已知局限。

## 0.1.0

- 首版：五屏首次使用原型 `prototype/index.html`，右侧实时埋点流。
- `docs/PRD.md`：目标、非目标、用户场景、五步方案、每步验收标准、失败兜底、埋点、版本边界、上线判据、风险、待验证假设。
- `docs/decisions.md`：D1–D7 关键取舍。
- `scripts/check_proto.py`：屏幕数与埋点事件双向一致性检查，不一致退出码 1。
- `tests/test_check_proto.py`：解析器、检查逻辑、真实仓库一致性、文件存在性共 20 项。
