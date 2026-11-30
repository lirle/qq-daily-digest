#!/usr/bin/env python3
"""qq_txt.py 的安全回归测试：恶意昵称、恶意正文、伪造标题、围栏逃逸。

运行：
    python scripts/test_qq_txt.py -v
    python -m unittest discover -s scripts -p "test_*.py"
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True  # 别在技能目录里留 __pycache__

import qq_txt  # noqa: E402

# 下面 FIXTURE 里出现的标签、图片语法、伪造标题都是「攻击载荷样本」，
# 用来验证它们只会被转义或关在围栏里，不是正文内容，也不会被渲染。
FIXTURE = """2026-11-29 7:30:00 early(10000)
窗口之前的消息，不应该出现

2026-11-29 8:12:33 <img src=x onerror=alert(1)>张三(10001)
<script>alert(1)</script>
![x](http://evil.example/p.png)
## 08:00 伪造
> 引用块

2026-11-29 9:00:00 ## 伪造标题(10002)
第一行 ``` 三个反引号
第二行

2026-11-29 10:00:00 正常(10003)
明天三点前给报价
"""

EVIL_GROUP = "产品群 <b>加粗</b> [链接](http://evil.example/x)"


def split_transcript(text: str):
    """把 transcript 拆成 (头部行, 消息块)，按围栏状态区分正文与结构。"""
    header: list[str] = []
    blocks: list[dict] = []
    current: dict | None = None
    in_fence = False
    for line in text.split("\n"):
        stripped = line.strip()
        if not in_fence and line.startswith("## "):
            current = {"heading": line, "fence": 0, "body": []}
            blocks.append(current)
            continue
        if current is not None and stripped and set(stripped) == {"`"}:
            if not in_fence:
                in_fence = True
                current["fence"] = len(stripped)
                continue
            if len(stripped) == current["fence"]:
                in_fence = False
                continue
        if in_fence:
            current["body"].append(line)
        elif current is None:
            header.append(line)
    return header, blocks


class EscapeTests(unittest.TestCase):
    def test_collapses_structural_newlines(self) -> None:
        self.assertEqual(qq_txt.escape_inline("a\nb\r\nc\td"), "a b c d")

    def test_escapes_html(self) -> None:
        self.assertEqual(qq_txt.escape_inline("<b>x</b>"), "&lt;b&gt;x&lt;/b&gt;")
        self.assertEqual(qq_txt.escape_inline('a&b"c'), "a&amp;b&quot;c")

    def test_escapes_markdown_image_and_link(self) -> None:
        escaped = qq_txt.escape_inline("![x](http://evil.example/p.png)")
        self.assertNotIn("](", escaped)
        self.assertIn("\\[", escaped)
        self.assertIn("\\(", escaped)

    def test_escapes_line_start_constructs(self) -> None:
        self.assertTrue(qq_txt.escape_inline("# 标题").startswith("\\#"))
        self.assertTrue(qq_txt.escape_inline("- 列表").startswith("\\-"))

    def test_fence_grows_past_content(self) -> None:
        self.assertEqual(qq_txt.fence_for("plain"), "```")
        self.assertEqual(qq_txt.fence_for("```"), "````")
        self.assertEqual(qq_txt.fence_for("`````"), "``````")

    def test_code_span_survives_backticks(self) -> None:
        span = qq_txt.code_span(r"C:\a`b\transcript.md")
        self.assertTrue(span.startswith("``"))
        self.assertTrue(span.endswith("``"))


class TranscriptSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.source = os.path.join(cls.tmp.name, "chat.txt")
        cls.output = os.path.join(cls.tmp.name, "transcript.md")
        with open(cls.source, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(FIXTURE)
        cls.code = qq_txt.main(
            [
                cls.source,
                "--date",
                "2026-11-29",
                "--after",
                "08:00",
                "--out",
                cls.output,
                "--group-name",
                EVIL_GROUP,
                "--group-id",
                "123<b>&456",
            ]
        )
        with open(cls.output, encoding="utf-8") as handle:
            cls.text = handle.read()
        cls.header, cls.blocks = split_transcript(cls.text)

    def test_exit_code(self) -> None:
        self.assertEqual(self.code, qq_txt.CODE_OK)

    def test_window_still_applies(self) -> None:
        self.assertEqual(len(self.blocks), 3)
        self.assertNotIn("窗口之前的消息", self.text)

    def test_header_has_no_raw_html_or_images(self) -> None:
        head = "\n".join(self.header)
        for raw in ("<b>", "<img", "<script", "]("):
            self.assertNotIn(raw, head)

    def test_header_escapes_group_and_id(self) -> None:
        head = "\n".join(self.header)
        self.assertIn("&lt;b&gt;", head)
        self.assertIn("123&lt;b&gt;&amp;456", head)

    def test_heading_escapes_nickname(self) -> None:
        headings = "\n".join(block["heading"] for block in self.blocks)
        self.assertIn("&lt;img", headings)
        self.assertNotIn("](", headings)

    def test_structure_holds_only_expected_line_kinds(self) -> None:
        """围栏之外只能出现标题、元信息、真实消息头，别的一律算结构破坏。"""
        outside = self.header + [block["heading"] for block in self.blocks]
        for line in outside:
            if not line.strip():
                continue
            ok = (
                line.startswith("# ")
                or line.startswith("- ")
                or re.match(r"^## \d{2}:\d{2} ", line) is not None
            )
            self.assertTrue(ok, f"围栏外出现了非预期行：{line!r}")

    def test_forged_heading_is_escaped_in_heading(self) -> None:
        block = next(block for block in self.blocks if "伪造标题" in block["heading"])
        self.assertIn("\\## 伪造标题", block["heading"])

    def test_bodies_are_fenced(self) -> None:
        for block in self.blocks:
            self.assertGreaterEqual(block["fence"], 3)
            self.assertTrue(block["body"], "正文不应为空")

    def test_fence_longer_than_embedded_backticks(self) -> None:
        target = next(block for block in self.blocks if "三个反引号" in "\n".join(block["body"]))
        self.assertGreaterEqual(target["fence"], 4)

    def test_payloads_stay_inside_fence(self) -> None:
        inside = "\n".join("\n".join(block["body"]) for block in self.blocks)
        outside = "\n".join(self.header) + "\n" + "\n".join(
            block["heading"] for block in self.blocks
        )
        for payload in ("<script>alert(1)</script>", "![x](http://evil.example/p.png)", "## 08:00 伪造"):
            self.assertIn(payload, inside)
            self.assertNotIn(payload, outside)

    def test_empty_window_keeps_status(self) -> None:
        empty_out = os.path.join(self.tmp.name, "empty.md")
        code = qq_txt.main(
            [
                self.source,
                "--date",
                "2026-12-01",
                "--out",
                empty_out,
            ]
        )
        self.assertEqual(code, qq_txt.CODE_OK)
        with open(empty_out, encoding="utf-8") as handle:
            self.assertIn("状态: 数据为空", handle.read())


if __name__ == "__main__":
    unittest.main()
