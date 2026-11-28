# -*- coding: utf-8 -*-
"""原型与 PRD 的一致性检查。

做这个脚本的原因：PRD 和实现对不上，是产品岗最常被吐槽的问题——
文档里写了埋点，原型里没上报；原型里报了事件，文档里没定义。
两边只要有一边是摆设，数据上线就永远对不齐。

检查三件事：
1. 原型里的屏幕数量是否等于 PRD 声明的步数；
2. PRD 里声明的每个埋点事件，原型里是否真的上报；
3. 原型里上报的每个事件，PRD 里是否有定义。

有差异时退出码 1，可以直接挂在提交前。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROTO = os.path.join(HERE, "prototype", "index.html")
PRD = os.path.join(HERE, "docs", "PRD.md")


def load(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def proto_screens(html):
    return sorted(set(re.findall(r'id="s(\d+)"', html)), key=int)


def proto_events(html):
    """原型里真正调用 track("xxx") 的事件名。

    只扫描 <script> 里的代码，并先剥掉注释：
    页面正文里出现 track("xxx") 这样的字样只是文案，不是埋点，不能算进去。
    """
    code = "\n".join(re.findall(r"<script[^>]*>(.*?)</script>", html, re.S))
    code = re.sub(r"/\*.*?\*/", " ", code, flags=re.S)
    code = re.sub(r"//[^\n]*", " ", code)
    return sorted(set(re.findall(r'track\(\s*"([a-z0-9_]+)"', code)))


def prd_events(text):
    """PRD 中「埋点：」段落里用反引号标出的事件名。

    支持续行：埋点写得长时会被折成多行，续行以两个空格缩进，不能只看首行。
    """
    lines = text.splitlines()
    found = set()
    i = 0
    while i < len(lines):
        if "埋点：" in lines[i]:
            block = [lines[i]]
            j = i + 1
            while j < len(lines) and lines[j].startswith("  ") and "埋点：" not in lines[j]:
                block.append(lines[j])
                j += 1
            for seg in block:
                for name in re.findall(r"`([a-z][a-z0-9_]+)`", seg):
                    found.add(name)
            i = j
            continue
        i += 1
    return sorted(found)


def prd_steps(text):
    """PRD 方案的表格里，形如 | 01 | 的行数。"""
    return sorted(set(re.findall(r"^\|\s*(\d{2})\s*\|", text, re.M)), key=int)


def check(proto_path=None, prd_path=None, quiet=False):
    html, prd = load(proto_path or PROTO), load(prd_path or PRD)
    screens = proto_screens(html)
    steps = prd_steps(prd)
    p_events = set(proto_events(html))
    d_events = set(prd_events(prd))

    problems = []

    if len(screens) != len(steps):
        problems.append("屏幕数与 PRD 步数不一致：原型 %d 屏（%s），PRD %d 步（%s）"
                        % (len(screens), ",".join(screens), len(steps), ",".join(steps)))

    missing_in_proto = sorted(d_events - p_events)
    missing_in_prd = sorted(p_events - d_events)

    for e in missing_in_proto:
        problems.append("PRD 声明了埋点但没有实现：%s" % e)
    for e in missing_in_prd:
        problems.append("原型上报了 PRD 里没定义的事件：%s" % e)

    if not quiet:
        print("原型屏幕：%s" % ", ".join("s" + s for s in screens))
        print("PRD 步骤：%s" % ", ".join("第 " + s + " 步" for s in steps))
        print("原型事件 %d 个 / PRD 事件 %d 个" % (len(p_events), len(d_events)))
        print("-" * 56)

        if problems:
            for p in problems:
                print("  ✗ %s" % p)
            print("\n结论：不一致 %d 项" % len(problems))
        else:
            print("  ✓ 屏幕数一致")
            print("  ✓ 埋点双向对齐，无孤立事件")
            print("\n结论：一致")

    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(check())
