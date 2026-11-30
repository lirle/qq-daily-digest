#!/usr/bin/env python3
"""Markdown 大纲 -> SVG 思维导图（零第三方依赖）。

用法:
    python mindmap_svg.py mindmap.md -o mindmap.svg [--title 标题] [--theme print]

输入格式（见 references/04-mindmap.md）:
    # 根标题
    - 一级分支
      - 二级节点
        - 三级节点

输出: 左->右树形布局的 SVG，根在左，分支向右展开，每个一级分支一种颜色。
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from xml.sax.saxutils import escape

CODE_OK = 0
CODE_INPUT = 2
CODE_DATA = 3
CODE_INTERNAL = 4


class DataError(Exception):
    """大纲本身不满足出图条件（退出码 3）。"""


def fail(code: int, message: str) -> int:
    """往 stderr 写一条人话错误（首行即摘要），返回退出码。"""
    print(f"错误({code})：{message}", file=sys.stderr)
    return code

# ---------- 样式常量 ----------

PALETTE = [
    ("#1d4ed8", "#dbeafe"),  # 蓝
    ("#047857", "#d1fae5"),  # 绿
    ("#b45309", "#fef3c7"),  # 橙
    ("#7e22ce", "#f3e8ff"),  # 紫
    ("#be123c", "#ffe4e6"),  # 玫红
    ("#0e7490", "#cffafe"),  # 青
]

FONT_STACK = "'Microsoft YaHei','PingFang SC','Noto Sans CJK SC','Source Han Sans SC',sans-serif"

MAX_LINES = 3
LINE_GAP = 3.0
PAD_X = 12.0
PAD_Y = 8.0
H_GAP = 46.0
V_GAP = 12.0
MARGIN = 28.0

DEPTH_STYLE = {
    0: {"font": 18.0, "weight": "600", "max_chars": 16},
    1: {"font": 15.0, "weight": "600", "max_chars": 14},
    2: {"font": 13.0, "weight": "400", "max_chars": 16},
    3: {"font": 12.0, "weight": "400", "max_chars": 18},
}

THEMES = {
    "default": {"bg": "#f8fafc", "root_fill": "#0f172a", "root_text": "#ffffff", "edge_width": 2.0},
    "print": {"bg": "#ffffff", "root_fill": "#111827", "root_text": "#ffffff", "edge_width": 1.2},
}


def char_width(ch: str, font_size: float) -> float:
    """粗略字符宽度：CJK/全角按 1 个字宽，ASCII 按 0.55 个字宽。"""
    code = ord(ch)
    if code < 0x2E80:  # ASCII 与拉丁扩展
        if ch in "iljI.,:;'|!":
            return font_size * 0.32
        if ch in "mwMW@%":
            return font_size * 0.9
        return font_size * 0.56
    return font_size


def text_width(text: str, font_size: float) -> float:
    return sum(char_width(ch, font_size) for ch in text)


def wrap_text(text: str, font_size: float, max_chars: int) -> tuple[list[str], bool]:
    """按字数上限与视觉宽度折行，返回 (行列表, 是否被截断)。"""
    limit = max(max_chars, 4) * font_size * 1.02
    lines: list[str] = []
    current = ""
    current_w = 0.0
    for ch in text:
        w = char_width(ch, font_size)
        if current and current_w + w > limit:
            lines.append(current)
            current = ch
            current_w = w
        else:
            current += ch
            current_w += w
    if current:
        lines.append(current)
    truncated = False
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES]
        lines[-1] = lines[-1][:-1] + "…" if len(lines[-1]) > 1 else "…"
        truncated = True
    return lines, truncated


class Node:
    __slots__ = ("text", "children", "depth", "branch", "lines", "w", "h", "x", "y", "truncated")

    def __init__(self, text: str, depth: int, branch: int) -> None:
        self.text = text
        self.children: list[Node] = []
        self.depth = depth
        self.branch = branch
        self.lines: list[str] = []
        self.w = 0.0
        self.h = 0.0
        self.x = 0.0
        self.y = 0.0
        self.truncated = False


def strip_markup(text: str) -> str:
    for token in ("**", "__", "`", "*", "_"):
        text = text.replace(token, "")
    return " ".join(text.split())


def parse_outline(path: str) -> Node:
    """解析 Markdown 大纲，返回根节点。

    stack[i] 是深度为 i 的当前节点，stack[0] 恒为根。
    """
    root: Node | None = None
    stack: list[Node] = []
    with open(path, "r", encoding="utf-8-sig") as handle:
        for raw in handle:
            line = raw.rstrip("\r\n")
            if not line.strip():
                continue
            content = line.lstrip(" ")
            indent = len(line) - len(content)
            if content.startswith("#"):
                if root is None:
                    title = content.lstrip("#").strip()
                    root = Node(strip_markup(title), 0, 0)
                    stack = [root]
                continue
            if not content.startswith(("- ", "* ", "+ ")):
                continue
            text = strip_markup(content[2:].strip())
            if not text:
                continue
            if root is None:
                root = Node(text, 0, 0)
                stack = [root]
                continue
            depth = max(1, min(indent // 2 + 1, 3))
            del stack[depth:]
            if not stack:
                stack = [root]
            parent = stack[min(depth - 1, len(stack) - 1)]
            if parent.depth == 0:
                branch = len(parent.children)
            else:
                branch = parent.branch
            node = Node(text, parent.depth + 1, branch % len(PALETTE))
            parent.children.append(node)
            stack.append(node)
    if root is None:
        raise DataError(
            f"{path} 里没有找到可用的标题或列表节点；第一行写成 `# 标题`，"
            "下面用 `- 分支`（格式见 references/04-mindmap.md）。"
        )
    return root


def measure(node: Node, warnings: list[str]) -> None:
    style = DEPTH_STYLE.get(node.depth, DEPTH_STYLE[3])
    font_size = style["font"]
    node.lines, node.truncated = wrap_text(node.text, font_size, int(style["max_chars"]))
    if node.truncated:
        warnings.append(f"节点被截断：{node.text}")
    widest = max((text_width(line, font_size) for line in node.lines), default=font_size)
    node.w = widest + PAD_X * 2
    node.h = len(node.lines) * (font_size + LINE_GAP) + PAD_Y * 2 - LINE_GAP + 4
    for child in node.children:
        measure(child, warnings)


def layout(node: Node, cursor: list[float]) -> None:
    """后序遍历：叶子按顺序堆叠，父节点取子节点纵向中点。"""
    if not node.children:
        node.y = cursor[0] + node.h / 2
        cursor[0] += node.h + V_GAP
        return
    for child in node.children:
        layout(child, cursor)
    first = node.children[0]
    last = node.children[-1]
    node.y = (first.y + last.y) / 2


def column_widths(root: Node) -> dict[int, float]:
    widths: dict[int, float] = {}
    stack = [root]
    while stack:
        node = stack.pop()
        widths[node.depth] = max(widths.get(node.depth, 0.0), node.w)
        stack.extend(node.children)
    return widths


def assign_x(node: Node, col_x: dict[int, float]) -> None:
    node.x = col_x[node.depth]
    for child in node.children:
        assign_x(child, col_x)


def render(root: Node, theme_name: str, title_override: str | None) -> tuple[str, int, int, int]:
    warnings: list[str] = []
    measure(root, warnings)
    if title_override:
        root.text = title_override
        measure(root, [])

    cursor = [0.0]
    layout(root, cursor)

    widths = column_widths(root)
    col_x: dict[int, float] = {}
    acc = 0.0
    for depth in sorted(widths):
        col_x[depth] = acc
        acc += widths[depth] + H_GAP

    assign_x(root, col_x)

    max_x = 0.0
    max_y = 0.0
    stack = [root]
    count = 0
    max_depth = 0
    while stack:
        node = stack.pop()
        count += 1
        max_depth = max(max_depth, node.depth)
        max_x = max(max_x, node.x + node.w)
        max_y = max(max_y, node.y + node.h / 2)
        stack.extend(node.children)

    width = math.ceil(max_x + MARGIN * 2)
    height = math.ceil(max_y + MARGIN * 2)
    theme = THEMES.get(theme_name, THEMES["default"])

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="{FONT_STACK}">'
    )
    parts.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="{theme["bg"]}"/>')
    parts.append(f'<g transform="translate({MARGIN},{MARGIN})">')
    parts.append(_render_edges(root, theme))
    parts.append(_render_nodes(root, theme))
    parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts) + "\n", count, max_depth, width, height


def _render_edges(root: Node, theme: dict) -> str:
    out: list[str] = []
    stack = [root]
    while stack:
        node = stack.pop()
        for child in node.children:
            x1 = node.x + node.w
            y1 = node.y
            x2 = child.x
            y2 = child.y
            dx = max((x2 - x1) * 0.45, 18.0)
            stroke = PALETTE[child.branch % len(PALETTE)][0] if child.depth > 0 else "#475569"
            opacity = "0.85" if child.depth <= 1 else "0.6"
            width = theme["edge_width"] * (1.0 if child.depth <= 1 else 0.8)
            out.append(
                f'<path d="M {x1:.1f} {y1:.1f} C {x1 + dx:.1f} {y1:.1f}, {x2 - dx:.1f} {y2:.1f}, '
                f'{x2:.1f} {y2:.1f}" fill="none" stroke="{stroke}" stroke-width="{width:.2f}" '
                f'stroke-opacity="{opacity}"/>'
            )
            stack.append(child)
    return "".join(out)


def _render_nodes(root: Node, theme: dict) -> str:
    out: list[str] = []
    stack = [root]
    while stack:
        node = stack.pop()
        style = DEPTH_STYLE.get(node.depth, DEPTH_STYLE[3])
        font_size = style["font"]
        if node.depth == 0:
            fill, stroke, text_fill = theme["root_fill"], theme["root_fill"], theme["root_text"]
        else:
            stroke, fill = PALETTE[node.branch % len(PALETTE)]
            text_fill = "#0f172a"
        rx = 12.0 if node.depth == 0 else (9.0 if node.depth == 1 else 7.0)
        out.append(
            f'<rect x="{node.x:.1f}" y="{node.y - node.h / 2:.1f}" width="{node.w:.1f}" '
            f'height="{node.h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{1.6 if node.depth == 0 else 1.1}"/>'
        )
        line_h = font_size + LINE_GAP
        first_baseline = node.y - (len(node.lines) - 1) * line_h / 2 + font_size * 0.34
        spans = []
        for index, line in enumerate(node.lines):
            y = first_baseline + index * line_h
            spans.append(
                f'<tspan x="{node.x + PAD_X:.1f}" y="{y:.1f}">{escape(line)}</tspan>'
            )
        anchor = "start"
        out.append(
            f'<text font-size="{font_size}" font-weight="{style["weight"]}" fill="{text_fill}" '
            f'text-anchor="{anchor}" xml:space="preserve">{"".join(spans)}</text>'
        )
        stack.extend(reversed(node.children))
    return "".join(out)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Markdown 大纲转 SVG 思维导图")
    parser.add_argument("input", help="Markdown 大纲路径")
    parser.add_argument("-o", "--output", help="输出 SVG 路径（默认同名 .svg）")
    parser.add_argument("--title", help="覆盖根节点标题")
    parser.add_argument("--theme", choices=sorted(THEMES), default="default")
    args = parser.parse_args(argv)

    source = os.path.abspath(args.input)
    if not os.path.isfile(source):
        return fail(
            CODE_INPUT,
            f"找不到大纲文件：{source}；Windows 路径含空格时要加引号，"
            "并确认 mindmap.md 已经写出来了。",
        )
    output = args.output or (source.rsplit(".", 1)[0] + ".svg")

    try:
        root = parse_outline(source)
    except DataError as exc:
        return fail(CODE_DATA, str(exc))

    svg, count, depth, width, height = render(root, args.theme, args.title)
    try:
        with open(output, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(svg)
    except OSError as exc:
        return fail(CODE_INPUT, f"写不了输出文件（{output}）：{exc}；先确认目录存在且有写权限。")

    for line in _collect_warnings(root):
        print(f"warning: {line}")
    print(f"nodes={count} depth={depth} size={width}x{height} -> {output}")
    return CODE_OK


def _collect_warnings(root: Node) -> list[str]:
    out: list[str] = []
    stack = [root]
    while stack:
        node = stack.pop()
        if getattr(node, "truncated", False):
            out.append(f"节点被截断：{node.text}")
        stack.extend(node.children)
    return out


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:  # noqa: BLE001 - 兜底：未预期异常统一按内部错误退出
        print(f"错误({CODE_INTERNAL})：内部错误 {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(CODE_INTERNAL)
