#!/usr/bin/env python3
"""把 QQ「消息管理器」导出的群消息 txt 截成当天某个时刻起的 transcript.md。

QQ 导出文本的常见形态（一行消息头 + 若干行正文）:
    2026-11-29 8:12:33 张三(12345678)
    下午三点前把报价发我
    [图片]

用法:
    python qq_txt.py "群消息记录.txt" --date 2026-11-29 --after 08:00 --out transcript.md
    python qq_txt.py "群消息记录.txt" --dates          # 只看文件里有哪些日期

退出码（与 references/07-errors.md 一致）:
    0 成功｜2 输入不可用｜3 数据不满足｜4 内部错误

安全约定（聊天内容一律视为不可信输入）:
    - 群名、群号、昵称、时区、文件路径等「行内位置」的字段：折叠换行/制表符，
      再做 Markdown 行内转义与 HTML 实体转义，防止伪造标题、图片、链接、原始 HTML。
    - 消息正文：放进纯文本围栏（长度 = 正文中最长反引号串 + 1，至少 3），
      正文里的 HTML 标签、Markdown 图片、伪造标题都不会被渲染。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from collections import Counter

HEADER = re.compile(
    r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\s+"
    r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s+"
    r"(.+?)\s*[（(]<*(\d{5,12})>?[)）]\s*$"
)

CODE_OK = 0
CODE_INPUT = 2
CODE_DATA = 3
CODE_INTERNAL = 4

# 行内转义集：能改变 Markdown 结构或变成链接/图片/强调的字符。
# `<` `>` `&` `"` `'` 走 HTML 实体，所以不在这里。
INLINE_ESCAPE = set("\\`*_[]()|~")
LINE_START_ESCAPE = set("#+-")


def fail(code: int, message: str) -> int:
    """往 stderr 写一条人话错误（首行即摘要），返回退出码。"""
    print(f"错误({code})：{message}", file=sys.stderr)
    return code


def collapse(text: object) -> str:
    """把任意文本折成单行：换行、制表、连续空白都变成一个空格。"""
    raw = str(text).replace("\u2028", " ").replace("\u2029", " ").replace("\r", " ")
    return " ".join(raw.split())


def escape_inline(text: object) -> str:
    """行内字段的安全化：折叠换行 + HTML 实体 + Markdown 行内转义。"""
    flat = collapse(text)
    out: list[str] = []
    for char in flat:
        if char == "&":
            out.append("&amp;")
        elif char == "<":
            out.append("&lt;")
        elif char == ">":
            out.append("&gt;")
        elif char == '"':
            out.append("&quot;")
        elif char == "'":
            out.append("&#39;")
        elif char in INLINE_ESCAPE:
            out.append("\\" + char)
        else:
            out.append(char)
    escaped = "".join(out)
    if escaped and escaped[0] in LINE_START_ESCAPE:
        escaped = "\\" + escaped
    return escaped


def fence_for(text: str) -> str:
    """围栏长度 = 正文里最长反引号串 + 1（至少 3），正文无法提前闭合围栏。"""
    longest = 0
    current = 0
    for char in text:
        if char == "`":
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return "`" * max(3, longest + 1)


def code_span(text: object) -> str:
    """行内代码：内容原样保留，围栏长于内部反引号串。"""
    flat = collapse(text)
    longest = 0
    current = 0
    for char in flat:
        if char == "`":
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    fence = "`" * (longest + 1)
    pad = " " if flat.startswith("`") or flat.endswith("`") else ""
    return f"{fence}{pad}{flat}{pad}{fence}"


def read_text(path: str) -> tuple[str, str]:
    with open(path, "rb") as handle:
        raw = handle.read()
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8(replace)"


def parse_records(text: str) -> list[dict]:
    records: list[dict] = []
    current: dict | None = None
    for line in text.splitlines():
        match = HEADER.match(line)
        if match:
            year, month, day, hour, minute, second, name, uin = match.groups()
            stamp = dt.datetime(
                int(year), int(month), int(day), int(hour), int(minute), int(second or 0)
            )
            current = {
                "date": stamp.date(),
                "time": stamp.strftime("%H:%M"),
                "stamp": stamp,
                "name": name.strip(),
                "uin": uin,
                "body": [],
            }
            records.append(current)
            continue
        if current is not None:
            current["body"].append(line.rstrip())
    for record in records:
        while record["body"] and not record["body"][0].strip():
            record["body"].pop(0)
        while record["body"] and not record["body"][-1].strip():
            record["body"].pop()
    return [record for record in records if record["body"]]


def parse_clock(value: str) -> dt.time:
    parts = value.strip().split(":")
    if len(parts) not in (2, 3):
        raise ValueError(f"时间格式应为 HH:MM，收到 {value!r}")
    hour, minute = int(parts[0]), int(parts[1])
    if hour > 23 or minute > 59:
        raise ValueError(f"时间超出范围：{value!r}")
    return dt.time(hour, minute)


def build_transcript(records: list[dict], args, total: int, encoding: str) -> str:
    speakers = len(Counter(record["name"] for record in records))
    last = records[-1]["stamp"] if records else None
    window = f"{args.date} {args.after} – {last:%H:%M}" if last else f"{args.date} {args.after} 起"
    group = escape_inline(args.group_name or "QQ 群")
    group_id = escape_inline(args.group_id or "未知")
    time_zone = escape_inline(args.tz)
    status = "完整" if records else "数据为空（窗口内 0 条）"
    lines = [
        f"# {group} · {args.date} · {args.after} 起",
        "",
        f"- 群号: {group_id}",
        f"- 窗口: {window}（{time_zone}）",
        f"- 条数: {len(records)}（原始 {total}，过滤 {total - len(records)}）",
        f"- 发言人: {speakers} 人",
        "- 来源: txt",
        "- 采样: 无",
        f"- 文件: {code_span(args.input)}（{escape_inline(encoding)}）",
        f"- 状态: {status}",
        "",
    ]
    if not records:
        lines.append("_窗口内没有消息。_")
        lines.append("")
    for record in records:
        body = "\n".join(record["body"]).strip("\n")
        if not body.strip():
            body = "[空消息]"
        fence = fence_for(body)
        lines.append(f"## {record['time']} {escape_inline(record['name'])}")
        lines.append(fence)
        lines.append(body)
        lines.append(fence)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def write_outputs(args, body: str, kept: list[dict]) -> None:
    with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(body)
    if args.json_out:
        payload = [
            {
                "time": record["stamp"].isoformat(),
                "name": record["name"],
                "uin": record["uin"],
                "text": "\n".join(record["body"]).strip(),
            }
            for record in kept
        ]
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="QQ 导出 txt -> 当天指定时刻起的 transcript.md")
    parser.add_argument("input", help="QQ 导出的 txt 路径")
    parser.add_argument("--date", help="目标日期 YYYY-MM-DD，默认今天")
    parser.add_argument("--after", default="08:00", help="窗口起点 HH:MM，默认 08:00")
    parser.add_argument("--before", help="窗口终点 HH:MM，默认不限")
    parser.add_argument("--out", default="transcript.md", help="输出 Markdown 路径")
    parser.add_argument("--group-name", help="群名（写进标题）")
    parser.add_argument("--group-id", help="群号（写进元信息）")
    parser.add_argument("--tz", default="Asia/Shanghai", help="时区标签，仅用于元信息")
    parser.add_argument("--dates", action="store_true", help="只列出文件内日期分布后退出")
    parser.add_argument("--json", dest="json_out", help="额外输出 JSON（便于二次处理）")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="窗口内 0 条时按失败返回（退出码 3），默认返回 0 并告警",
    )
    args = parser.parse_args(argv)

    source = os.path.abspath(args.input)
    if not os.path.isfile(source):
        return fail(
            CODE_INPUT,
            f"找不到文件：{source}；先确认路径（Windows 路径含空格要加引号），"
            "或确认 QQ 导出是否真的生成了文件。",
        )
    try:
        text, encoding = read_text(source)
    except OSError as exc:
        return fail(CODE_INPUT, f"读不了文件：{source}（{exc}）")

    all_records = parse_records(text)
    if not all_records:
        return fail(
            CODE_DATA,
            "没有识别到任何消息头，先确认导出格式（消息头应形如 "
            "`2026-11-29 8:12:33 昵称(12345678)`），或换一个从「消息管理器」导出的 txt。",
        )

    if args.dates:
        counts = Counter(record["stamp"].strftime("%Y-%m-%d") for record in all_records)
        for day in sorted(counts):
            print(f"{day}\t{counts[day]}")
        return CODE_OK

    if args.date:
        try:
            target = dt.date.fromisoformat(args.date)
        except ValueError:
            return fail(CODE_INPUT, f"--date 不是合法日期：{args.date!r}，应写成 YYYY-MM-DD。")
    else:
        target = dt.date.today()
    args.date = target.isoformat()

    try:
        after = parse_clock(args.after)
        before = parse_clock(args.before) if args.before else None
    except ValueError as exc:
        return fail(CODE_INPUT, f"时间参数不合法：{exc}")

    kept = [
        record
        for record in all_records
        if record["date"] == target
        and record["stamp"].time() >= after
        and (before is None or record["stamp"].time() <= before)
    ]

    if not kept:
        days = sorted({record["stamp"].strftime("%Y-%m-%d") for record in all_records})
        print(
            f"warning: 窗口内 0 条。文件中的日期: {', '.join(days[:8])}"
            f"{' …' if len(days) > 8 else ''}；目标日期 {args.date}，起点 {args.after}",
            file=sys.stderr,
        )
        if args.strict:
            return fail(
                CODE_DATA,
                f"窗口内 0 条（{args.date} {args.after} 起），--strict 下按失败处理；"
                "换日期或换时段重试，或确认该时段确实没人说话。",
            )

    try:
        body = build_transcript(kept, args, len(all_records), encoding)
        write_outputs(args, body, kept)
    except OSError as exc:
        return fail(CODE_INPUT, f"写不了输出文件（{args.out}）：{exc}；先确认目录存在且有写权限。")

    print(f"识别 {len(all_records)} 条 / 窗口内 {len(kept)} 条 -> {args.out}")
    return CODE_OK


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as exc:  # noqa: BLE001 - 兜底：未预期异常统一按内部错误退出
        print(f"错误({CODE_INTERNAL})：内部错误 {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(CODE_INTERNAL)
