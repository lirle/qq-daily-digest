# 首次加载：三问配置（onboarding）

用户第一次用这个技能时，不要直接开始总结，先按顺序问三个问题并记住答案。

## 何时触发

| 情况 | 动作 |
|---|---|
| `settings.json` 不存在 | 走下面的三问 |
| `settings.json` 存在但 JSON 坏了 / `version` 不是 1 | 先把它改名成 `settings.broken.json`，再走三问 |
| 用户说「重新配置」「换个默认群」「以后不要思维导图」 | **只问相关的那一题**，不要重问三题 |

## settings 位置

优先 `$env:DSH_HOME\qq-digest\settings.json`，没有 `DSH_HOME` 时用 `C:\Users\<用户名>\.dsh\qq-digest\settings.json`。

```powershell
$home_ = if ($env:DSH_HOME) { $env:DSH_HOME } else { Join-Path $env:USERPROFILE '.dsh' }
$dir = Join-Path $home_ 'qq-digest'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Join-Path $dir 'settings.json'
```

用 `write` 工具写 UTF-8 JSON，不要用 `Set-Content`（中文会乱码）。

## 三问（顺序固定，一次问完）

用一次 `ask_user_question`，三个问题按 1→2→3 排列，不要让用户分三轮回答。

### Q1 导入方式

- 标题：`导入方式`
- 选项：
  - `NapCat 插件（推荐）` — 需另装可选插件 `qq-onebot`；装好后只给群号就能拉
  - `导出 txt 文件` — 每次手动从消息管理器导出
  - `粘贴聊天文本` — 直接把聊天贴进对话
- 记为 `input`：`onebot` / `txt` / `paste`
- 用户选了 `onebot` 但插件不存在：照写 `input: onebot`（这是他的意图），在交付时提示一次安装方式；**不要因此重问 Q1**，也不要建议他去装 NapCat 来解决插件缺失。

### Q2 默认群

- 标题：`默认群`
- 不给预设选项，让用户直接填**群号**或**群名**；允许答「每次再指定」。
- 记为 `group.id`（数字）与 `group.label`（群名或群号原文）。
- 用户只给群名又选了 onebot：装好插件后用 `qq_group_list` 匹配成群号再写回 `group.id`。

### Q3 默认产物

- 标题：`默认产物`，`multi_select: true`
- 选项：
  - `内容总结（summary.md）`
  - `待办清单（todos.md）`
  - `思维导图（mindmap.svg）`
  - `归一化记录（transcript.md，便于回溯）`
- 记为 `artifacts` 数组，元素只能是：`summary` / `todos` / `mindmap` / `transcript`。

## 写完的 settings 长这样

```json
{
  "version": 1,
  "onboarded_at": "2026-11-29T14:20:00+08:00",
  "skipped": false,
  "defaulted": [],
  "input": "onebot",
  "group": { "id": 123456789, "label": "产品群" },
  "artifacts": ["summary", "todos", "mindmap", "transcript"],
  "start_time": "08:00",
  "time_zone": "Asia/Shanghai",
  "output_dir": ""
}
```

| 字段 | 必填 | 说明 |
|---|---|---|
| `version` | 是 | 固定 `1` |
| `onboarded_at` | 是 | 本次写入时间（本地时区 ISO） |
| `skipped` | 是 | 用户整轮跳过时为 `true` |
| `defaulted` | 否 | 哪几题用了默认值，如 `["input", "group"]` |
| `input` | 是 | `onebot` / `txt` / `paste` |
| `group.id` | 否 | 群号；答「每次再指定」时为 `null` |
| `group.label` | 否 | 群名或原始文字 |
| `artifacts` | 是 | 至少一项 |
| `start_time` | 否 | 默认 `08:00`，用户没提就别问 |
| `time_zone` | 否 | 默认 `Asia/Shanghai` |
| `output_dir` | 否 | 空 = 默认 `<工作目录>/qq-digest/<日期>/` |
| `setup` | 否 | 安装状态，如 `{"napcat":"failed","code":"NAPCAT_HTTP_OFF","at":"…"}`；下次运行先看它，避免重复踩坑 |

## 跳过与失败

- **某一题跳过**：用默认值（`input: onebot`、`group` 留空、`artifacts` 全选），把题号写进 `defaulted`，继续走流程，不要反复追问。
- **整轮跳过**：写 `skipped: true` + 默认值，本次照默认跑；以后不再追问，直到用户说「重新配置」。
- **写不进去**（目录无权限）：只在本轮对话里记住答案，交付时说明「配置未能保存，下次会再问」；**不要假装已保存**。
- **读完发现群号变了**：以本次用户给的为准，并顺手更新 `group`，别悄悄沿用旧的。

## 之后每次运行

1. 先读 settings，按 `input` 走对应输入源、按 `group.id` 当默认群、按 `artifacts` 决定生成哪几个文件。
2. 用户当次明确说的（群号、时间窗、"这次不要导图"）**覆盖** settings，但不改 settings（除非用户说「以后都这样」）。
3. `artifacts` 里没勾的产物不生成；勾了的缺一个没生成，就在交付里写 `状态: 部分失败`。
4. 用户改了偏好并说「以后都这样」→ 只更新对应字段，`onboarded_at` 改成当前时间。

## 调试：不想被问

开发或调试时想跳过提问，直接手写一份 `settings.json`（字段见上表），技能检测到文件存在就不再问。

想重新触发三问，删掉这个文件即可；想只改一项，改对应字段，不用删。
