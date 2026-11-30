---
name: qq-daily-digest
description: 汇总 QQ 群当天 08:00 起的聊天，产出内容总结、待办清单与 SVG 思维导图，按 references 固定格式落盘；输入默认走 QQ 导出 txt 或粘贴文本，装了可选 NapCat 插件时可只给群号实时拉取。
whenToUse: 用户要求总结/汇总某个 QQ 群今天的聊天，或要群聊日报、待办清单、群聊思维导图时。
---

# QQ 群聊日报（从当天 08:00 起）

按用户勾选的产物类型交付：**内容总结**、**待办清单**、**思维导图（SVG）**，外加一份可回溯的归一化记录。

本技能的产物格式全部由 `references/` 定义。**写任何产物之前，先读对应的 reference**；不要凭印象自创结构。

## 第一次用：先问三个问题

`settings.json` 还不存在时，**先别开始总结**：按 `references/08-onboarding.md` 用一次 `ask_user_question`，按顺序问「导入方式 → 默认群 → 默认产物」，把答案写进 settings 再往下走。之后每次运行直接读 settings；用户当次说的群号 / 时间窗 / 产物覆盖它。

## 输入（按优先级，取第一个可用的）

1. **`qq_group_messages` 工具**（装了可选插件才有）：插件 `qq-onebot` 通过本地 NapCat 的 OneBot 11 HTTP 接口拉群历史。用户给了群号就用用户的群号，否则用 settings 里的默认群（`group.id`）。没装插件时本条不可用，直接看下一条。
2. **QQ 导出 txt**：用户给出文件路径（QQ「消息管理器」导出），用 `scripts/qq_txt.py` 解析当天 08:00 起的记录。
3. **粘贴文本**：用户直接把聊天贴进对话，按 `references/01-normalize.md` 手工归一化。

工具报错（连不上 NapCat、token 不对）时不要停下：按顺序回退到 2、3，并在交付时说明用了哪条路径、为什么降级。判定见 `references/00-sources.md`。

**NapCat 没装或没启动**时先看 `references/09-napcat-setup.md`：只读检查随便做，但下载、解压、建目录、删除这类动用户文件的操作，**必须先给出方案并拿到用户明确同意**，一次只确认一步；需要管理员权限的步骤交给用户自己做。

## 可选依赖：qq-onebot 插件

三个工具（`qq_group_messages` / `qq_group_list` / `qq_onebot_status`）来自独立插件 `qq-onebot`，**不随本技能发布**：

| 装了插件 | 没装插件 |
|---|---|
| 输入源 1 可用：只给群号就能拉 | 技能照常可用：走输入源 2（导出 txt）或 3（粘贴） |

- 安装：DSH 侧边栏 **Plugins** → 添加插件 → 选插件包目录（或装发布版），装完调 `qq_onebot_status` 验证。
- 技能里不含插件代码，**也不会替用户安装**。检测到工具不存在时，只提示一次安装方式，然后降级，不要每轮都劝。
- 「插件没装 / NapCat 没装 / HTTP 服务没开」三者的区分见 `references/09-napcat-setup.md` 第 0 节。

## 执行流程

0. **读配置**：`settings.json` 不存在 → 走 `references/08-onboarding.md` 的三问；存在则取 `input`（走哪个源）、`group.id`（默认群）、`artifacts`（生成哪些产物）、`start_time`（默认 08:00）。用户当次说的覆盖它，但不回写 settings（除非用户说「以后都这样」）。
1. **定窗口**：目标日 = 今天（`Asia/Shanghai`，除非用户另说），起点取 `start_time`（默认 08:00），终点 = 当前时刻或用户指定。起点之前的一律丢弃。
2. **取原始记录**：按上面的优先级拿消息，按 `references/01-normalize.md` 归一化，写成 `<产物目录>/transcript.md`。条数、跨度、缺失项都记下来。
3. **读规范再写产物**：只写 `artifacts` 里勾选的（默认全选）：
   - `references/02-summary.md` → `summary.md`
   - `references/03-todos.md` → `todos.md`
   - `references/04-mindmap.md` → `mindmap.md`（大纲）
4. **出图**：勾了思维导图才做。用大纲生成 SVG：
   `python <技能目录>/scripts/mindmap_svg.py "<产物目录>/mindmap.md" -o "<产物目录>/mindmap.svg"`
   Python 路径先用 `load_workspace_dependencies` 取。生成后确认每个一级分支的文字都在 SVG 里（脚本自带自检输出）。
5. **自检并交付**：逐条过 `references/06-quality.md`，然后在回答里给出产物目录、时间窗、消息条数、输入来源（含降级说明），并用 `present` 交出本次生成的产物。

产物目录与命名固定见 `references/05-output.md`（默认 `<工作目录>/qq-digest/<YYYY-MM-DD>/`）。

## 失败处理

工具的 `ONEBOT_*` 错误、脚本的退出码、每一类该怎么改，统一按 `references/07-errors.md` 处置。要点：

- 退出码：`0` 成功、`2` 输入不可用、`3` 数据不满足、`4` 内部错误；stderr 首行是 `错误(码)：…`，直接照它改参数。
- **同一条失败命令最多重试一次，且必须换参数**：`2` 改路径/参数，`3` 换日期或换数据源，`4` 不重试。
- 换源顺序固定：`qq_group_messages` → 导出 txt → 粘贴；三个都失败就写 `RUN-FAILED.md`，**不要产出空壳当成果**。
- 部分成功照常交付，但产物头部 `｜状态:` 必须如实写：`完整` / `降级（原因）` / `数据为空` / `部分失败（哪个产物、退出码）`。
- 装 / 启动 NapCat 阶段的失败用 `NAPCAT_*` 码（见 `references/09-napcat-setup.md` §7）：命中停手条件就写 `SETUP-LOG.md`、降级到 txt，**不要让整件事卡死在装环境上**。

## 硬约束

- **不臆造**：任何数字、责任人、截止时间都必须能指回一条具体消息；推断出来的要标注 `(推断)`。
- **不改窗口**：08:00 之前的内容不进正文。需要交代背景时单开「背景」小节并标明时间。
- **不泄露**：OneBot 的 access token 不写进任何产物，也不要回显到回答里。
- **不越权**：只读消息，不发送、不 @ 人、不操作群。
- **空窗口直说**：该时段没有实质讨论就写「该时段无实质讨论」，不要用套话凑字数。

## 资源

| 文件 | 用途 |
|---|---|
| `references/00-sources.md` | 三种输入源的判定、调用方式与降级规则 |
| `references/01-normalize.md` | 归一化：字段、清洗、去重、窗口截断、`transcript.md` 格式 |
| `references/02-summary.md` | 内容总结的固定章节、篇幅与引用规则 |
| `references/03-todos.md` | 待办清单的列定义、识别规则、优先级与缺失值处理 |
| `references/04-mindmap.md` | 思维导图分支结构、节点约束与 SVG 生成方式 |
| `references/05-output.md` | 产物目录、文件命名、编码与元信息头 |
| `references/06-quality.md` | 交付前检查清单 |
| `references/07-errors.md` | 退出码契约、错误分类与处置、产物状态标记、失败落盘格式 |
| `references/08-onboarding.md` | 首次加载的三问（导入方式/默认群/默认产物）、settings 结构与跳过规则 |
| `references/09-napcat-setup.md` | 三层依赖（插件/NapCat/HTTP）怎么分、检测、分级引导、动文件前的确认卡与权限红线 |
| `scripts/qq_txt.py` | 解析 QQ 导出的 txt，按日期与 08:00 截窗 |
| `scripts/mindmap_svg.py` | Markdown 大纲 → SVG 思维导图（零依赖） |
