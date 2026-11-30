# NapCat 未安装时的引导与安装协助

用户选了 NapCat 方式，但本机还没装、没启动或没开 HTTP 服务时，按本文件走。

**核心原则：只读检查随便做；一旦要下载、解压、写目录、删除、改系统设置，先给方案、拿到用户明确同意再动手，一次只确认一步。**

## 0. 先分清缺的是哪一层

这是三件独立的东西，缺哪个修哪个，别一上来就让人重装：

| 层 | 怎么确认（只读） | 缺了的表现 | 处置 |
|---|---|---|---|
| ① 插件（DSH 侧） | 工具列表里有没有 `qq_group_messages`；调用报 unknown tool | 工具不存在 | **不是故障**：插件是可选依赖。提示一次安装方式（Plugins → 添加插件），然后降级到 txt / 粘贴 |
| ② NapCat（系统侧） | 第 1 节的进程 / 目录检查 | 有目录没进程，或痕迹都没有 | 走第 2 节引导安装（动文件前必须确认） |
| ③ HTTP 服务（NapCat 里） | 3000 端口是否在听 | 有进程但端口不通，报 `ONEBOT_OFFLINE` | 走第 3 节：WebUI 里开 HTTP 服务器 |

规则：

- 只有 ① 装了，才谈得上 ② 和 ③。**① 没装时不要让用户去装 NapCat**，装了也调用不到。
- ① 缺失只提示一次（同一会话内），用户说「先不用」就不再提；它不算错误，不写 `SETUP-LOG.md`。
- ②③ 的失败码与处置在第 7 节；① 的缺失走 `07-errors.md` 的 C 表。
- 本技能发布时不含插件，所以读者装完技能后大概率是 ① 缺失状态——这是正常的，不是装坏了。

## 1. 先判断属于哪种情况（只读，无需确认）

```powershell
# 有没有 NapCat 进程
Get-Process | Where-Object { $_.ProcessName -match 'napcat' } | Select-Object ProcessName, Id

# 3000（OneBot HTTP）和 6099（WebUI）有没有在听
foreach ($p in 3000, 6099) { "$p -> " + (Test-NetConnection 127.0.0.1 -Port $p -InformationLevel Quiet -WarningAction SilentlyContinue) }

# 常见落点有没有安装痕迹
'~/NapCat', '~/Desktop/NapCat', '~/Downloads/NapCat', '~/AppData/Roaming/NapCat', 'C:\NapCat' |
  ForEach-Object { $p = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($_); "$p -> " + (Test-Path -LiteralPath $p) }

# QQ 本身装没装、跑没跑
Get-Process | Where-Object { $_.ProcessName -eq 'QQ' } | Select-Object Id
Get-ChildItem 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall','HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall' -ErrorAction SilentlyContinue |
  ForEach-Object { $_.GetValue('DisplayName') } | Where-Object { $_ -like '*QQ*' }
```

另外直接调 `qq_onebot_status`：能连上就说明装好且在跑，直接进入业务。

| 判定 | 依据 | 下一步 |
|---|---|---|
| 已装已跑 | `qq_onebot_status` 成功 | 不用管，继续总结 |
| 已装没跑 / 没开 HTTP | 有目录或进程，但 3000 连不上 | 走第 3 节「已装但没跑」 |
| 没装 | 目录、进程、端口都没有 | 走第 2 节「引导安装」 |
| 装了第三方 OneBot 实现（LLOneBot 等） | 用户自己说，或端口能通但这套工具拉不到 | 只要求它兼容 OneBot 11 的 `get_group_msg_history`；不强迫换装 |

## 2. 引导安装：四级，从「什么都不做」开始

按顺序推进，**能用低一级就不要用高一级**。

| 级别 | 做什么 | 要不要确认 | 备注 |
|---|---|---|---|
| A | 只给教程和官方链接，让用户自己装 | 不需要 | 默认停在这里；用户说「你帮我弄」才往下 |
| B | 用户自己下载完，我帮他检查文件、解压、跑起来 | 需要确认目标路径 | 解压、建目录属于写文件 |
| C | 我代下载 | 需要确认 | 必须先报来源 URL、大小、落盘路径 |
| D | 我代启动 / 代配置 | 需要确认 | 只碰用户目录，不碰 QQ 安装目录 |

### A. 给用户的说明（可直接用）

- 官方仓库：<https://github.com/NapNeko/NapCatQQ>，在 **Releases** 页取最新版。
- 两种包：`NapCat.Shell.Windows.OneKey.zip`（内置 QQ，解压即用，无界面）；或者自己装 QQ NT 再用需要自备 QQ 的 `NapCat.Shell` 包。具体文件名以当次 Release 页面为准。
- QQ NT 版本要求较新（官方当前要求 ≥ 9.9.27，太旧会起不来）；如果本机 QQ 太旧，先升级 QQ。
- **建议用小号登录**：这类协议端属于第三方工具，有账号风险，不要让主号承担。
- 解压到用户目录即可（例如 `%USERPROFILE%\NapCat`），不需要管理员权限，也不要放进 `C:\Program Files`。
- 启动后看控制台输出的 WebUI 地址与**随机密钥**；打开 WebUI → 扫码登录 → 「网络配置」新增 **HTTP 服务器**：端口 `3000`、令牌可留空或设随机串。

### B/C/D. 要动文件时：先出确认卡，再执行

执行前必须向用户展示这五项，然后**等一句明确的「可以 / 执行」**：

```
即将执行：
1) 用什么：Invoke-WebRequest 下载 NapCat 发布包
2) 来源：https://github.com/NapNeko/NapCatQQ/releases/download/<tag>/<file>.zip（官方仓库 Releases）
3) 落到哪：C:\Users\<你>\NapCat\（新建该目录）
4) 会写/删什么：只新增上述目录及解压出的文件；不删除、不覆盖任何现有文件
5) 怎么撤销：删除 C:\Users\<你>\NapCat 即可；不动 QQ 本体和系统设置
```

确认规则：

- **一次确认可以覆盖一条连贯动作链**（例如「下载到 X 并解压到 X」），但确认卡里必须把每一步列全，不能省。
- **删除、覆盖用户已有文件必须单独确认**，不能塞进下载那一批里。
- 用户沉默、只回表情、说「随便」都不算确认；要明确的肯定答复。
- 用户改主意就停下，已下载的文件问一句「要删掉吗」，**不要自作主张删**。
- 任何一步需要管理员权限（UAC、注册表、`C:\Program Files`、系统目录）→ **不代做**，把命令原文交给用户自己执行；也**不要请求**用户为这个技能提高 DSH 的权限模式。

## 3. 已装但没跑 / 没开 HTTP

1. 让用户从安装目录启动（`launcher.bat` 或 `NapCatWinBootMain.exe` 之类，以实际文件为准）；需要 QQ 的方案要先开 QQ。
2. 首次启动会打印 WebUI 地址（默认 `http://127.0.0.1:6099`）和随机密钥。
3. WebUI → 「网络配置」→ 新增 HTTP 服务器：
   - 端口 `3000`（被占用就换，比如 3001）
   - 令牌：**优先留空**——HTTP 服务器只监听 `127.0.0.1`，本机调用不需要令牌
   - 确实要设令牌时，**不要**写进插件的 `cordis.patch.yml`，用宿主环境变量注入（见 3.1）
   - 开启后重启该服务
4. 回到 DSH 调 `qq_onebot_status` 验证；成功后把群号写进 settings。

### 3.1 令牌（可选）放哪里

按安全性从高到低三档，取最高一档够用的：

| 档位 | 做法 | 适用 |
|---|---|---|
| 不设令牌（推荐） | NapCat 的 HTTP 服务器令牌留空，只听 `127.0.0.1` | 单机自用 |
| 宿主环境变量 | 写进 `$DSH_HOME\.env`：`QQ_ONEBOT_ACCESS_TOKEN=你的令牌`；或 `setx QQ_ONEBOT_ACCESS_TOKEN "你的令牌"`（Windows 用户环境变量） | 要令牌但不想落明文配置 |
| 兼容字段 | 插件 `cordis.patch.yml` 的 `accessToken`（明文，仅为旧配置保留） | 不建议新装使用 |

规则：

- 优先级：环境变量 `QQ_ONEBOT_ACCESS_TOKEN` **高于**配置里的 `accessToken`；两者都空就按「无令牌」调用。
- 改完**重启 DSH**：宿主在启动时冻结环境快照，运行中改环境变量不生效。
- `.env` 只属于本机用户，不要提交到仓库；也不要贴进对话、产物或日志。
- `qq_onebot_status` 会返回 `token_source`（`env` / `config` / `none`），只报来源，**不回显令牌本身**。

## 4. 权限红线（不论用户 DSH 权限多高都不跳过）

- 不请求提高 DSH 的权限模式或沙箱权限；需要更高权限的步骤交给用户手动执行。
- 不请求管理员 / UAC 提权。
- 不关闭、不绕过杀毒软件或系统防护。
- 不改注册表、不写 `C:\Program Files`、`C:\Windows`、`System32`。
- 不修改、不删除用户已装 QQ 的任何文件；不卸载 QQ。
- 不索取 QQ 账号密码；登录只由用户自己在 NapCat 界面完成（扫码或密码）。
- 不把 access token 写进产物、日志或回答里。
- 不静默创建目录或下载文件；没有确认就没有写操作。

## 5. 安装完成后的验收

1. `qq_onebot_status` → `ok: true`，能看到登录 QQ 号。
2. `qq_group_list` → 能看到目标群（说明登录有效、群可见）。
3. `qq_group_messages({ group_id })` → 能拿到今天 08:00 起的消息。
4. 把 `input: onebot`、`group.id` 写进 `settings.json`（见 `08-onboarding.md`）。

任何一步不过，就停在对应环节，把错误码和 stderr 首行交给用户，不要继续后面的步骤。

## 6. 卸载 / 回滚

- 只删 NapCat 自己的目录（默认 `%USERPROFILE%\NapCat`），**先确认**，并说明「QQ 本体和聊天记录不受影响」。
- 不删 QQ 的 `Documents\Tencent Files`、`AppData\Roaming\Tencent` 等数据目录。
- 关掉 HTTP 服务器也是一种「回滚」：插件只会报 `ONEBOT_OFFLINE`，不影响其他功能。

## 7. 失败处理（这一阶段自己的报错契约）

安装/启动阶段没有脚本退出码，用 `NAPCAT_*` 错误码汇报；处置与 `07-errors.md` 同一套思路：**先判性质，再决定重试、改配置还是停手**。

### 7.1 三条原则

1. **不静默重试**：同一阶段最多重试 1 次，且必须换变量（换镜像、换端口、换版本）。
2. **不掩盖**：失败就说失败，不许「再试几次看起来好了」；一次成功但日志有报错，要写进交付。
3. **不越权**：失败不能成为提权、关杀软、删用户文件的理由。

### 7.2 错误码总表

| 阶段 | 码 | 判定依据 | 处置 | 可重试 |
|---|---|---|---|---|
| 检测 | `NAPCAT_DETECT_UNKNOWN` | 某项检测命令本身失败（无权限、命令不存在、受约束模式） | 该项记为「无法判定」，**结论只能是「未确认」，不能下「未安装」**；改用用户口述或让它给安装路径 | 改法后可再试 1 次 |
| 下载 | `NAPCAT_DOWNLOAD_NETWORK` | 超时、DNS、代理失败 | 报网络错误原文；让用户确认代理/镜像，或改走「用户自己下载」 | 1 次 |
| 下载 | `NAPCAT_DOWNLOAD_NOT_FOUND` | HTTP 404、资产名变了 | 打开 Release 页面确认当前文件名；不要猜 URL | 换版本后 1 次 |
| 下载 | `NAPCAT_DOWNLOAD_PARTIAL` | 文件大小与 Content-Length 不符、中断 | 删掉半截文件（**需确认**）后重下一次 | 1 次 |
| 下载 | `NAPCAT_DOWNLOAD_BLOCKED` | 被杀软/策略拦截、写入被拒 | 停手，告诉用户是安全软件拦的；**不关杀软、不加白名单**，由用户决定 | 不重试 |
| 解压 | `NAPCAT_EXTRACT_CORRUPT` | 解压报损坏、CRC 错 | 重新下载一次；仍坏就换包（OneKey ↔ 普通包） | 1 次 |
| 解压 | `NAPCAT_EXTRACT_NOSPACE` | 磁盘空间不足 | 给可用空间与所需空间，让用户清空间或换盘 | 清空间后 1 次 |
| 解压 | `NAPCAT_EXTRACT_ACL` | 目标目录无写权限 | 换到用户目录（`%USERPROFILE%`）；**不请求管理员** | 换路径后 1 次 |
| 启动 | `NAPCAT_LAUNCH_EXIT` | 进程起来即退出 | 收集控制台首屏报错；查 QQ 版本与「媒体基础」依赖 | 不重试，先修因 |
| 启动 | `NAPCAT_QQ_VERSION` | 提示版本不匹配 / 要求升级 QQ | 让用户升级 QQ（≥ 官方要求版本）后重启 | 升级后 1 次 |
| 启动 | `NAPCAT_QQ_NOT_RUNNING` | 需要自备 QQ 的包，但 QQ 没开 | 让用户先登录 QQ，再启动 NapCat | 开 QQ 后 1 次 |
| 端口 | `NAPCAT_PORT_BUSY` | 3000/6099 被其他进程占用 | 查出占用进程（只读），换端口并同步改插件 `baseUrl` | 换端口后 1 次 |
| 登录 | `NAPCAT_LOGIN_FAILED` | 扫码/密码登录失败 | 核对是哪个号、网络是否正常；建议用小号 | 建议最多 2 次 |
| 登录 | `NAPCAT_LOGIN_RISK` | 风控、需要验证、异地登录拦截 | **停手**：这类只能用户自己在手机 QQ 上处理，不要反复试 | 不重试 |
| 接口 | `NAPCAT_HTTP_OFF` | 3000 能连但接口报错、或状态页显示 HTTP 未启用 | 引导在 WebUI 开 HTTP 服务器并重启该服务 | 配置后 1 次 |
| 接口 | `NAPCAT_TOKEN_MISMATCH` | 401/403（对应插件 `ONEBOT_AUTH`） | 把 NapCat 令牌放进环境变量 `QQ_ONEBOT_ACCESS_TOKEN` 后重启 DSH；不要写进配置文件（见 3.1） | 改环境后 1 次 |
| 接口 | `NAPCAT_UNSUPPORTED` | 能连上但 `get_group_msg_history` 不可用（对应 `ONEBOT_RETCODE`） | 该实现不兼容；降级到导出 txt，不要硬凑 | 不重试 |
| 流程 | `NAPCAT_CONSENT_DECLINED` | 用户明确拒绝某项文件操作 | 停下，降级到 txt/粘贴；**不要把拒绝当失败反复问** | 不重试 |
| 流程 | `NAPCAT_NEED_ADMIN` | 某步必须提权 | **不代做**，把命令原文交给用户自己执行 | 由用户决定 |
| 流程 | `NAPCAT_ABORTED` | 达到重试上限 | 停手、落盘 `SETUP-LOG.md`、降级 | 不重试 |

### 7.3 停手条件

满足任一条就停，不再尝试：

- 同一阶段连续失败 **2 次**；
- 整件事累计失败 **3 次**；
- 命中 `NAPCAT_NEED_ADMIN`、`NAPCAT_DOWNLOAD_BLOCKED`、`NAPCAT_LOGIN_RISK`、`NAPCAT_CONSENT_DECLINED` 中任意一个；
- 用户说「算了」「先不装了」。

停手时给用户的交接信息（一个块，别散着说）：

```
卡在哪：第 3 步「打开 HTTP 服务器」（NAPCAT_HTTP_OFF）
我做了什么：启动 NapCat 成功（PID 1234），WebUI 已打开
报错原文：<首行>
下一步二选一：
  A. 你在 WebUI「网络配置」里手动开 HTTP 服务器（端口 3000），我等你
  B. 先不用 NapCat，把聊天记录导出成 txt 发我，今天照样出日报
```

### 7.4 症状 → 码（快速对照）

| 现象 | 码 |
|---|---|
| 一启动就退出 / 黑框闪退 | `NAPCAT_LAUNCH_EXIT`，多半伴随 `NAPCAT_QQ_VERSION` |
| WebUI 打不开 | `NAPCAT_PORT_BUSY`（6099） |
| 3000 被占用 | `NAPCAT_PORT_BUSY`，换端口并改 `baseUrl` |
| 401 | `NAPCAT_TOKEN_MISMATCH` |
| 扫码登录失败 / 要验证 | `NAPCAT_LOGIN_FAILED` / `NAPCAT_LOGIN_RISK` |
| Windows Server / 精简系统起不来 | `NAPCAT_LAUNCH_EXIT`，先装「媒体基础」组件 |
| 能连上但拉不到历史 | `NAPCAT_UNSUPPORTED` → 降级 txt |
| 检测命令本身报错 | `NAPCAT_DETECT_UNKNOWN`（不许当成「未安装」） |

### 7.5 失败落盘

停手时在 `$env:DSH_HOME\qq-digest\SETUP-LOG.md` 追加一条（不覆盖历史）：

```markdown
## 2026-11-29 14:40 · 失败 · NAPCAT_HTTP_OFF
- 阶段: 配置 HTTP 服务器
- 命令/操作: 启动 NapCat（PID 1234），请求 http://127.0.0.1:3000/get_login_info
- 错误首行: 连不上 NapCat 的 OneBot HTTP 服务（http://127.0.0.1:3000，ECONNREFUSED）
- 副作用: 已创建 C:\Users\lirle\NapCat\（约 210 MB）
- 用户选择: 待定（A 手动开 HTTP / B 改走 txt）
```

同时把 `settings.json` 的 `setup` 记成 `{"napcat":"failed","code":"NAPCAT_HTTP_OFF","at":"..."}`（字段见 `08-onboarding.md`），下次运行先看它，别重复踩同一个坑。

### 7.6 装不上也要能出日报

NapCat 只是「输入源 1」。装不上时**不要卡住整个任务**：

1. 明确告诉用户「NapCat 这条路暂时不通」，给出原因码；
2. 立刻降级：`QQ 导出 txt` → 粘贴文本（见 `00-sources.md`）；
3. 产物头写 `状态: 降级（来源 txt：NapCat 未就绪，NAPCAT_HTTP_OFF）`；
4. `settings.input` **保持 `txt`**（或干脆不写），不要因为「本来想用 NapCat」就把配置写成 `onebot`。

## 8. 不要做

- 不要替用户点「同意」、不要替用户接受协议。
- 不要在没确认的情况下 `Remove-Item` 任何目录。
- 不要因为「用户很急」就跳过确认。
- 不要把安装失败归结为用户操作问题；先说清卡在哪一步、缺什么。
- 不要把 `NAPCAT_DETECT_UNKNOWN` 当成「没装」，然后劝用户重装已有的东西。
- 不要在失败后擅自删除已下载的包或安装目录（要先问）。
- 不要谎报「已经装好了」；没验证通过就写「未完成」。
- 用户拒绝后，不要换个说法把同一件事再问一遍。
