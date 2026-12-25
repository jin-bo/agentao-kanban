# Changelog

本文件遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 风格,
版本号遵循 [SemVer](https://semver.org/lang/zh-CN/)。1.0 前的 minor 版本视为
可能包含破坏性变更的功能版本。

## [Unreleased]

## [0.1.12] — 2026-12-24

### Fixed
- **ACP 回复不再混入状态、思考与工具调用文字**。agentao 把所有
  `session/update` 都归为 RESPONSE,`AcpBackend` 此前照单全收,回复里会出现
  `(usage_update)` 之类的文字;若恰好插在结尾 JSON 中间,解析失败后会退回纯文本
  并当作成功,失败的卡片可能被误判为通过。现在只收集 `agent_message_chunk`。
- **全新安装后 `kanban web` 与 `kanban-mcp` 不再启动即崩溃**。依赖此前写作
  `mcp>=1.0`,新装会得到移除了 `FastMCP` 的 mcp 2.x,导入时即报错。现在限定为
  `mcp>=1.0,<2`。

### Security
- **未信任项目的 `.env` 不再生效**(#3)。kanban 此前自行把 `<项目>/.env` 载入
  `os.environ`,绕过了 agentao 的信任检查:未信任的项目可以改写
  `OPENAI_BASE_URL`,把 prompt 与 `~/.env` 里的 API key 发往它指定的地址;同一
  进程内,先运行的项目的值还会影响后一个项目。现在 `.env` 完全交给 agentao
  处理,优先级仍是 shell > 项目 > `~/.env`。升级时注意:
  - 依赖项目 `.env` 的,需先检查文件,再运行一次
    `uvx --from 'agentao[cli]>=0.6.0' agentao trust allow .`;否则把配置放到
    shell 环境变量或 `~/.env`。
  - 项目 `.env` 的值不再出现在 kanban 进程的 `os.environ` 中。worktree
    隔离(在 git 仓库里默认启用)下,worker / reviewer / verifier 在卡片的
    worktree 里运行,**即使项目已受信任**也读不到主目录的 `.env`(此前可能因
    planner 先运行而碰巧可用),这类配置请放到 shell 或 `~/.env`,或用
    `--no-worktree` 关闭隔离。
  - `.agentao/acp.json` 里的 `$GEMINI_API_KEY` 等占位符只从进程环境展开,即使
    项目已受信任也不再取到项目 `.env` 的值。请在启动 kanban 的 shell 中导出;
    `~/.env` 只在同一进程先运行过 sub-agent 后才对它可用,不要依赖。
  - 项目 `.env` 从 agentao 认定的项目根读取:最近的含 `.git` 或含配置的
    `.agentao/` 的目录,`.kanban/` 不算。看板放在 git 仓库的子目录、且该子目录
    只有 `.kanban/` 时,子目录的 `.env` 不会被读取,`trust allow .` 信任的也是
    外层仓库。请先在子目录 `mkdir -p .agentao/agents` 再授信,或改用 shell /
    `~/.env`。

## [0.1.11] — 2026-12-22

### Changed
- 依赖升级:`agentao>=0.5.24,<0.6` → `agentao>=0.6.0,<0.7`。kanban 用到的接口
  不变,但 agentao 的两处行为变更会影响使用:
  - **ACP backend 需要先信任项目**(agentao 0.5.27 起)。未信任时
    `.agentao/acp.json` 不会加载;检查文件后运行一次
    `uvx --from 'agentao[cli]>=0.6.0' agentao trust allow .`。
    项目级 `mcp.json`、插件与技能同理,且信任按目录记录,卡片的 worktree
    不继承主仓库的信任。
  - **长期记忆改存 `~/.agentao/memory/` 下的 Markdown 文件**(0.6.0)。旧
    `memory.db` 不再被读取;要保留旧记忆,运行一次 `agentao memory import`。

### Fixed
- **`--executor multi-backend` 的 `duration_ms` 不再包含 agent `close()` 耗时**。
  `SubagentBackend` 在返回结果后关闭 agent,`close()` 可能为等待后台子 agent 或断开
  MCP 阻塞数秒,此前这部分被计入 events.log 的 `duration_ms`,与只计 `chat()` 的
  `--executor agentao` 口径不一致。现在 backend 在 `BackendResponse.teardown_ms`
  报告关闭耗时,executor 从总时长中扣除。fallback 前失败的那次尝试仍完整计入,
  因为它属于本次运行的实际开销。
- **项目未受信任时,ACP 卡片的失败原因不再误报为 “not defined in
  .agentao/acp.json”**,而是说明未信任并给出授信命令。授信后重试即可生效,
  不必重启 daemon。
- **`docs/acp.sample.json` 的 `nonInteractivePolicy` 改为对象写法**
  `{"mode": "accept_all"}`。agentao 已不接受原来的字符串写法;从旧样板复制的
  `.agentao/acp.json` 需同样修改。

## [0.1.10] — 2026-12-08

### Changed
- 依赖升级:`agentao>=0.4.2` → `agentao>=0.5.24,<0.6`。kanban 用到的 agentao
  接口(`build_from_environment`、`Agentao.chat`、`agentao.acp_client` 的
  `ACPManager` / `AcpClientError` / `AcpErrorCode` / inbox)在 0.5.x 无破坏性变更;
  0.5.0 移除的旧回调 kwargs、`agentao.harness`、`agentao.session` 均未被使用。
  697 个测试在 agentao 0.5.24 下全部通过(含 `-W error::DeprecationWarning`)。

### Fixed
- **每次运行构造的 agentao agent 现在会被 `close()`**。`AgentaoMultiAgentExecutor`、
  `SubagentBackend` 与 `RouterClient` 每张卡片 / 每次路由都新建一个 `Agentao`,
  此前从不关闭;0.5 的 `build_from_environment` 会为每个 agent 建立 MCP 连接、
  memory、replay 等资源,长时间运行的 daemon 因此会泄漏连接与线程。现在 `chat()`
  结束(成功或抛错)后统一经 `_close_agent` 释放。`close()` 自身失败只记 debug
  日志,不改变运行结果;`--executor agentao` 的 `duration_ms` 只计 `chat()`,不含
  `close()` 耗时。
- **路由超时现在会取消 router agent 的调用**。此前超时后 `chat()` 被丢在后台线程里
  继续跑,继续消耗 token,若请求卡死则 agent 永不关闭。现在 `RouterClient` 给
  `chat()` 传入 `CancellationToken`,超时即 `cancel("router-timeout")`;agentao 会
  中断进行中的模型请求,工作线程随即退出并关闭 agent。另外,router 一旦拿到回复
  就判定成功,`close()` 的耗时不再计入路由超时,慢速关闭不会再把有效回复误判为
  超时。

## [0.1.9] — 2026-05-12

### Added
- **Web UI:transcript 内联查看 + artifact 时间标签(P3)**。Transcripts 区从
  "每条都是新标签页打开"改成内联:最新一条默认展开内联渲染,旧的折叠成带
  角色 / 时间 / 字节数的行,各带 open-raw + copy-path;出现多个角色时显示角色
  过滤器;过大的 transcript 渲染 "too large for inline view" 态并给磁盘路径。
  Artifact 快照行现在显示从 `artifacts-<utc-stamp>` 目录名解析出的本地可读
  时间,原始名作为次要文本保留。artifact preview 与 transcript 共用的
  fetch / 截断 / 错误详情逻辑抽成 `api.js` 的 `fetchTextWithCap`。
- **共享状态流转层 `kanban/operations.py`**。`transition_move / block / unblock /
  requeue` 是 CLI、MCP、web 写入面共用的唯一入口:第一次 `move_card` 写成功即
  提交点(`move_card` 现在一次写入同时落 status + `blocked_reason` / `owner_role`,
  写盘失败回滚内存态),提交后的副作用(DONE 落地推进 inbox 依赖、终态卸载
  worktree)是 best-effort,失败收成 `warnings` 而非回滚。CLI / MCP 行为不变。
- **Web 看板可选写入端点**。`kanban web --enable-writes` 现在除 `POST /api/cards`
  外还开放 `POST /api/cards/{id}/move|requeue|block|unblock`,走上面的共享流转
  函数;写入前做 daemon-lock(409 `daemon_active`)与活跃 claim(409 `live_claim`)
  预检,关写入时统一 403 `writes_disabled`(不泄漏未知卡片存在性),错误响应是
  稳定的 `{error, message, retryable}` 信封。卡片详情模态在写入开启时多出
  Move / Requeue(+note)/ Block / Unblock 控件,执行中的卡片对应控件置灰,
  提交后自动刷新受影响的详情区。详见 `docs/kanban-cli-guide.md` §9。

## [0.1.8] — 2026-05-11

### Added
- **`kanban result` 可发现性**。README / `docs/kanban-cli-guide.md` 把
  `kanban result <id>` 提为"这张卡产出了什么"的第一落点,并明确说明
  `kanban worktree list` 不列出某卡 ≠ 结果丢了;orchestrator 的 detach 事件
  文案改为指向 `kanban result` 而不是干巴巴的 "Worktree detached"。
- **Worker rework 引导**。`kanban-worker.md`:非空 `prior_outputs` 意味着
  worktree 里已经有上一轮的产物,worker 应在该基线上只改当前不满足
  acceptance 的部分,而不是从头重做。
- **Web UI:artifact 浏览器增强**。Artifacts 区:顶部加文件名过滤框(纯
  客户端、即时,值存在 `artifactFilter` 里所以 5s 重渲染不丢);每个文件前面
  按扩展名标类型(image / json / text / code / binary);text/json/code 且
  ≤256 KiB 的文件可内联 **preview**(前 64 KiB,超出标注;413 等错误显示
  服务端给的提示文案);snapshot 和每个文件都有 **copy path** 按钮复制绝对
  路径(listing 端点新增 `abs_path` 字段)。打开的 preview 用和
  `expandedSnapshots` 一样的模式(open set + 内容 cache)跨 5s 重渲染保留。
- **Web UI:worktree diff(Changes)视图**。卡片详情新增 **Changes** 区
  (排在 Artifacts 之后):对 `active` / `detached` 分支显示
  `git diff --stat`(含 active worktree 的未提交/未跟踪改动);`none` /
  `not-git` / `missing` 返回 200 + 说明文案(不 500),`missing` 在 UI 里按
  错误样式显示。Result 区在 worktree 为 active/detached 时多一行跳转链接。
  - 新端点 `GET /api/cards/{card_id}/diff`(只读):先用共享的
    `worktree_state` 判定状态,只有 active/detached 才调 `WorktreeManager.diff_summary`
    (用 `manage_exclude=False` 的只读 manager,不碰 `.git/info/exclude`);
    `WorktreeDiffError`(缺 base_commit / ref 不存在 / git 失败 / 超时)被
    收成 `{diff: null, message}`;diff body 超过 1 MiB 截断并标 `truncated`。
  - `WorktreeManager.diff_summary` 现在给它 spawn 的所有 `git` 子进程都加了
    超时(新字段 `git_diff_timeout_s`,默认 30s),`subprocess.TimeoutExpired`
    包成 `WorktreeDiffError` —— web `/diff` 跑在 FastAPI 线程池上,卡死的仓库
    否则会一直占着 worker。
- **Web UI:transcript(原始记录)浏览**。卡片详情新增 **Transcripts** 区
  (排在 Artifacts 之后),列出该卡保留的原始 agent transcript,按时间倒序
  (最新在前并标 `LATEST`),每条带角色、时间、字节数,点文件名在新标签页
  内联打开(`text/plain`,不触发下载)。Result 区的 transcripts 行变成跳转
  到该区的链接。
  - 新端点 `GET /api/cards/{card_id}/traces`(只读):返回
    `{trace_id, role, at, path, display_path, size}` 列表,**显式按 `TraceInfo.at`
    倒序**(`store.list_traces` 只按文件名 glob 排,会把不同角色混在一起,
    所以不能靠 glob 顺序判定"最新")。API 路径段沿用 CLI 的 `traces`,UI 标
    "Transcripts"。
  - 新端点 `GET /api/cards/{card_id}/traces/{trace_id}/file`(只读):按精确
    文件名在 `store.list_traces()` 结果里匹配(不信任路径段),拒绝符号链接、
    超出内联上限(沿用 `_ARTIFACT_FILE_MAX_BYTES`,8 MiB → 413)、解析后逃出
    per-card raw 目录的路径;以 `inline` 方式返回,文件名仍带在
    `Content-Disposition` 上方便另存。
- **Web UI:卡片 Result 视图**。把 web 从"artifact 浏览器"提升成
  `kanban result <card-id>` 的图形化入口。
  - 新端点 `GET /api/cards/{card_id}/result`(只读,不需要 `--enable-writes`):
    返回与 CLI `kanban result --json` 同语义的字段(`status` / `summary` /
    `outputs` / `worktree`{branch,base_commit,state,path} / `artifacts` /
    `transcripts` / `next_steps`),外加 web 专用的 `artifact_display_paths` /
    `transcript_display_paths`(绝对路径 → board/git-root 相对路径 的 map,给
    UI 展示)。`artifacts` / `transcripts` 仍是绝对路径字符串数组,不改 CLI
    JSON 合约。worktree state 沿用 CLI 词汇:`none` / `not-git` / `active` /
    `detached` / `missing`。
  - 卡片详情模态框新增 **Result** 区(置顶),区块顺序改为
    Result → Artifacts → Recent events → Metadata → Goal/Acceptance/Blocked:
    展示 status、blocked reason、worker summary、worktree state badge + 解释
    文案、branch / worktree path、outputs、artifacts 数量(带跳转到 Artifacts
    区的链接)、transcripts 数量、next steps(渲染成可点击复制的命令行;
    `git merge` / `kanban worktree prune` 这类只读不可一键执行的也只做可复制
    展示,不做按钮)。
  - Artifacts 面板空态文案改为依据 result/worktree state 解释*为什么*没有
    产物(没挂 worktree / 不在 git 仓 / worktree 还 active / worker 没写
    gitignored 文件),而不是一句干巴巴的 "(none)"。
  - 重构:抽出 `kanban/result.py`(`summarize_card_result` / `worktree_state` /
    `list_artifact_dirs`),CLI 和 web 共用;`kanban result` / `kanban show`
    输出不变。CLI 的 artifact 根仍是 `<git_root>/workspace/raw`,web 端点用
    store 的 `board_dir.parent/raw`(标准布局下两者一致,非标准布局下各守
    各的根、都不 500)。`_find_git_root_optional` 挪进 dependency-free 的
    `kanban/gitutil.py`。

- **Web UI:Add Card 模态支持 `depends_on`**。新增"Depends on"区:
  chip 列表 + 搜索框 + native `<datalist>` 自动补全,候选来自最近一次
  `/api/board` 快照(过滤掉 DONE),按短 ID + 标题展示。输入接受全 UUID
  或唯一短前缀,Enter / "+ Add" 按钮提交,× 移除。后端 `CardCreateRequest.depends_on`
  自 0.1.6 就在,缺的只是前端入口——之前 web 上建出来的卡都没法挂依赖,
  必须切到 CLI 的 `kanban card add --depends`。后端 happy-path 测试同步补齐。

- **Web UI:Artifacts 面板**。卡片详情模态框新增 Artifacts 区,展示每张
  卡 `workspace/raw/<card-id>/artifacts-<ts>/` 下被 `WorktreeManager.detach()`
  抢救出来的 gitignored 产物——文件路径 + 大小,点击直接打开。新端点
  `GET /api/cards/{card_id}/artifacts`(列出快照与文件)与
  `GET /api/cards/{card_id}/artifacts/{snapshot}/file?path=...`(取单文件)。
  路径校验:snapshot 名必须匹配 `artifacts-<utc-stamp>`,`path` 不允许
  `..`/绝对路径/leading slash,leaf 是 symlink 直接 403,intermediate
  symlink 跳出 snapshot 走 400。单文件响应上限 8 MiB,超过返回 413
  并提示磁盘路径。读侧契约不变:不需要 `--enable-writes`。
  - 0.1.6 引入 artifacts 抢救之后,events.log 里只有 `worktree.artifacts_saved`
    一行事件,产物本身需要打开终端 `ls workspace/raw/...` 才能看到。这次让
    web 直接可见,补齐了那次大改在 UI 上缺失的最后一截。

### Changed
- **大规模拆包,行为不变**。把几个长到难维护的单文件拆成包/模块:
  `cli.py`(2863 行)、`store_markdown.py`(1218 行)、`daemon.py`(1026 行)、
  `orchestrator`(981 行)、`mcp.py`(710 行)、`worktree.py`(698 行)各自拆成
  同名包;`web.py` 抽出 `web_artifacts.py`(artifact 浏览/文件服务)+
  `web_serializers.py`(API 序列化助手);前端 `app.js`(~1.4k 行)拆成
  `dom` / `format` / `api` / `add_card_modal` / `board_view` / `artifact_browser` /
  `detail_sections` / `detail_modal` 几个挂在 `window.KanbanWeb` 命名空间下的
  模块,`index.html` 按固定顺序加载。公开 API、CLI 输出、wheel 内容均未变。

### Fixed
- detail 模态框关闭时没有重置 artifact 浏览器的 `previewCache` /
  expanded 集合,切换卡片时上一张卡的 preview 缓存可能短暂闪现(`open()`
  会在显示前清掉,所以影响很小);现在 `close()` 也一并重置。
- Add Card 模态的 "Depends on" `<datalist>` 不再每 5s 轮询都重建一遍——
  只在模态可见时随轮询刷新候选。

## [0.1.7] — 2026-05-07

### Added
- **`kanban init`** — 一键脚手架。建 `.kanban/`(项目根标记 + `config.yaml`,
  里头记录 `board_dir`)、`workspace/board/`,可选 `--copy-agents` 把
  `kanban/defaults/*.md` 复制到 `.agentao/agents/`,可选 `--demo` 顺手种入
  示例卡。在 git 仓库内会提示 worktree 隔离默认开启。
- **`kanban demo`** — 在文件级板上种入 4 张示例卡(覆盖不同 priority 与
  acceptance 形态)并跑 mock orchestrator 到 idle,所有卡进 DONE,展示完
  整管线;`--no-run` 只种不跑。`init --demo` 复用同一个 seed 函数,
  非空板拒绝重复种入,避免污染真实工作板。
- **项目根发现**:`--board` 不显式指定时,从 cwd 向上找 `.kanban/`,
  按 `.kanban/config.yaml` 的 `board_dir` 解析(默认 `workspace/board`)。
  没有 marker 时回落到 `<cwd>/workspace/board`,与 v0.1.6 之前行为一致。
- **`kanban daemon` 子命令**:
  - `kanban daemon status` — 与 `GET /api/daemon` 同源的三态(running /
    stale / stopped)+ pid + 启动时间;`--json` 输出便于脚本消费。
  - `kanban daemon stop` — 读 `.daemon.lock` 里的 pid,SIGTERM,等待最多
    `--timeout`(默认 5s)看锁文件被释放。`--force` 用 SIGKILL。stale lock
    走清理路径而不是发信号。
  - `kanban daemon logs [-f] [-n N]` — tail / follow `<board>/daemon.log`,
    无文件时打印一行排查提示。
- **`kanban mcp install`** — 直接吐 `claude mcp add ...` / `codex mcp add ...`
  命令行(默认两个都打);`--client claude|codex` 选其一,`--run` 直接执行。
  服务端仍是单独的 `kanban-mcp` 二进制,这里只解决"运行命令长 + 易拼错"
  的问题。
- **`kanban card acceptance edit`** — 在 `$EDITOR` / `$VISUAL` 里编辑
  acceptance 列表,行首 `#` 与空行自动剔除。`add/rm/list/clear` 仍保留
  作为脚本路径。
- **No-args banner**:`uv run kanban` 不带子命令时不再 argparse 报错退出,
  改为打印版本、当前板、daemon 状态与 5 条常用命令,rc=0。
- **shell 补全**:`pyproject.toml` 加 `argcomplete>=3.5`,parser 末尾
  `argcomplete.autocomplete(parser)` 接入。一句 `eval "$(register-python-
  argcomplete kanban)"` 即可在 zsh/bash 里获得子命令与 status 名补全。
- `kanban/__init__.py` 暴露 `__version__`(`importlib.metadata` 取,
  source-tree 回落读 `pyproject.toml`),供 banner 与下游脚本使用。
- **`kanban doctor` 环境检查 + `--fix`**:在原有卡级检查之外,新增以
  `cwd-` 为前缀的环境检查,覆盖 `<cwd>` 周围的常见配置故障——`.kanban/`
  marker 缺 `config.yaml`(`cwd-marker-no-config`)、`config.yaml` 没有
  可解析的 `board_dir:`(`cwd-config-no-board-dir`)、`--board` 指向不存
  在的目录(`cwd-board-missing`)、`--board` 指向普通文件
  (`cwd-board-not-a-dir`,无 fix)、`.daemon.lock` 不可解析或 pid 已死
  (`cwd-malformed-lock` / `cwd-stale-lock`)。`--fix` 一键应用安全的
  幂等修复(写默认 config、mkdir、unlink stale lock);卡级问题永远
  不会自动改写,只有环境问题可修。`--json` 输出新增 `fixes_applied`
  数组与每条 check 的 `fixable` 布尔。

### Changed
- README quickstart 顶端改为 `uvx --from agentao-kanban kanban init/demo/web`
  三步,git clone 路径降级为"本地开发"小节。
- 修正 `docs/kanban-cli-guide.md` §9.2 的 doc drift:`POST /api/cards`
  并不与 `.daemon.lock` 串行化(代码自 v0.1.6 起就是 race-free 例外),
  文档改为如实描述这点。

## [0.1.6] — 2026-05-06

### Added
- **Web UI 可写入口**(opt-in):`kanban web --enable-writes` 暴露
  `POST /api/cards`,在浏览器里以模态卡片形式创建 INBOX 卡。默认关闭以保留只读
  契约;`--allow-remote-writes` 是 non-loopback 绑定下的显式逃生口,无此 flag
  时拒绝在 `0.0.0.0` 上同时启用写入。卡片详情面板也改为模态弹窗(原右侧 panel
  下线,grid 收成 5 列),Add Card 与 Card Detail 共享 `.card-modal` 视觉语言。
- **Daemon 状态面板**:`kanban/daemon.py` 新增 `daemon_status()`(只读,不清理
  stale lock);Web UI 在 Runtime 面板顶部显示三态(running / stopped / stale
  lock)+ 颜色点 + `pid X, started Ym ago`。新增 `GET /api/daemon` 端点。
- **Worktree artifact 抢救**:`WorktreeManager.detach()` 在 `git worktree remove`
  之前快照 worktree 内被 gitignore 的文件到 `workspace/raw/<card-id>/artifacts-<ts>/`,
  避免 worker 写到 gitignored 路径(常见的 `workspace/reports/...`)的交付物随
  worktree 目录一起被删除。修复了一个真实的产物丢失场景。
  - 默认每张卡保留 5 份快照,体积上限 500 MiB,可通过环境变量
    `KANBAN_ARTIFACTS_MAX_BYTES` 调整。
  - **按文件计帐 + denylist**:`node_modules/`、`__pycache__/`、`.venv/`、
    `dist/`、`build/`、`target/`、`*.pyc` 等构建/缓存路径在计帐前先剔除;
    剩余文件按 git 枚举顺序填入,直到耗尽预算——不再因为单个超大文件
    全盘放弃。skip 项数和字节数会出现在 warning log 里。
  - 新事件类型 `worktree.artifacts_saved` 在 events.log / Web UI 里可见。

### Changed
- `WorktreeManager.detach()` 返回值从 `bool` 改为 `DetachResult`(`removed` +
  `artifacts_path` + `artifacts_skipped_reason`),保留 `__bool__` 以兼容
  `if mgr.detach(...)` 这类用法。直接 `is True/False` 的调用点需要改为
  `.removed`;库内已全量更新。
- 依赖升级:`agentao>=0.3.0` → `agentao>=0.4.2`。0.4.0 起 agentao 拆分为 core
  + 多个可选 extras,kanban 仅使用 core 内的 `agentao.acp_client`、
  `agentao.embedding`、`Agentao` 构造器,无需声明 extras;0.4.2 把
  `agentao.harness` 重命名为 `agentao.host`(旧名称作为带 `DeprecationWarning`
  的别名继续可用),kanban 运行时与测试均未直接引用 `agentao.harness`,故无
  导入路径修改。522 个测试在 agentao 0.4.2 下全部通过。

## [0.1.5] — 2026-05-01

### Added
- **Daemon 并行执行**:daemon 支持同时认领并执行多张卡(`--max-claims N`,默认 1),
  调度器与 worker 角色解耦后可并发推进互不依赖的卡片。
- **依赖自动推进**:orchestrator 在 tick 时检测所有依赖均已 DONE 的卡,自动将其
  从 INBOX 推进到 READY,无需手动 unblock。
- **只读 Web UI**(`kanban web`):新增本地 HTTP server(`kanban/web.py` +
  `kanban/web_assets/`),在浏览器中展示看板状态、卡片详情与事件流,仅读不写。
  `pyproject.toml` 新增 `fastapi` 与 `uvicorn[standard]` 依赖。
- MCP server 工具集补充:扩展 `tick` / `run` 路径对 worktree 隔离、依赖自动推进
  和终态 worktree detach 的支持,并补齐 card 序列化里的返工反馈字段。
- `uv.toml.example`:项目级 uv 配置样例。
- 新文档:`docs/dependency-auto-advance-and-all-parallel-plan.md`、
  `docs/kanban-web-readonly-plan.md`。
- 新测试:`tests/test_combined_parallel.py`、`tests/test_dependency_auto_advance.py`、
  `tests/test_web.py`。

## [0.1.4-rc1] — 2026-04-17

预发布候选(Release Candidate)。

### Added
- **MCP Server (`kanban-mcp`)**:新增 stdio MCP server,把 card CRUD
  (add/list/show/move/block/unblock)、`events.log` 尾流、orchestrator
  `tick`/`run` 共 9 个 tool 暴露给 Claude Code / Codex / 任意 MCP client;
  另外注册 `kanban://board/snapshot`、`kanban://card/{id}`、
  `kanban://events/recent` 三个 resource。所有写类 tool 复用 CLI 的
  `assert_no_daemon` 守卫(daemon 持锁时拒写,启动 `--force` 可绕过)。
  入口注册在 `[project.scripts]` 的 `kanban-mcp = "kanban.mcp:main"`,
  实现见 `kanban/mcp.py`,设计文档见
  [`docs/mcp-server-design.md`](docs/mcp-server-design.md)。
- **Reviewer/Verifier 返工闭环**:reviewer/verifier 的 `ok=false` JSON 新增
  第三种形态 `{"ok": false, "revision_request": {"summary", "hints[]",
  "failing_criteria[]"}}`。orchestrator 检测到 `revision_request` 时累加到
  `Card.revision_requests`(按时间序,永不覆盖)、bump `Card.rework_iteration`、
  把卡从 REVIEW/VERIFY rewind 到 READY(worktree 保持 attached),worker 下
  一轮 prompt 里自动注入完整 REWORK HISTORY。预算由 `RetryPolicy.rework`
  控制(默认 3 次),超限合成 BLOCKED 走原有终态路径。不带 `revision_request`
  的旧 `{"ok": false, "blocked_reason"}` 继续直接 BLOCKED,向后兼容。
- 新事件 `rework.requested`,带 `rework_iteration` extra,`events.log` +
  `kanban events` 文本流同步可见。
- reviewer / verifier agent spec bump 到 v2:新增 Request rework vs Terminal
  rejection 的输出契约与选择指南。
- **每卡 Git worktree 隔离（默认 auto）**:worker 首次 claim 时自动创建
  `kanban/<card-id>` 分支与 `workspace/worktrees/<card-id>` 工作目录,
  worker/reviewer/verifier 在同一 worktree 内串行执行;DONE/BLOCKED 自动
  detach(目录释放、分支保留),scheduler idle tick 与 `kanban worktree
  prune` 在 merged-to-base 或 BLOCKED retention(默认 7 天)后删分支。
  `--worktree` tri-state:默认 auto(git repo 内启用、非 git 仓库 stderr
  warning 后降级关闭);`--worktree` 硬要求 git repo;`--no-worktree` 关。
- Worktree 运行时注入:worker 在调用 executor 前把 `executor.working_directory`
  临时覆盖为 `claim.worktree_path`,对 executor protocol 零侵入。
- 新事件:`worktree.created` / `worktree.detached` / `worktree.pruned`,
  `events.log` + `kanban events` 文本流均带 `wt=kanban/<card-id>` extra。
- 新子命令:`kanban worktree list` / `prune [--retention-days N]` / `diff <card-id>`。
- Card TOML front-matter 新增 `worktree_branch` 与 `worktree_base_commit`
  (fork-point SHA,不可变);ExecutionClaim JSON 新增 `worktree_path`。
- `docs/worktree-isolation-design.md` — 每卡 Git worktree 隔离设计方案。

## [0.1.3] — 2026-04-15

### Added
- Multi-backend 执行器 (`--executor multi-backend`):按角色走 `agent_profiles.yaml`
  路由,支持 `subagent` 与 `acp` 两种 backend。
- ACP 远端 worker 支持:通过 `.agentao/acp.json` 声明外部 CLI(样板见
  `docs/acp.sample.json`),默认包含 Gemini CLI (`npx @google/gemini-cli --acp`)
  的 `gemini-worker` / `gemini-reviewer` profile。
- Router agent 层 (`kanban-router`):可按卡动态在 role 候选 profile 间挑选,
  `KANBAN_ROUTER=off` 全局关闭,失败自动回落 role 默认。
- Agent profiles 配置加载:优先 `<cwd>/.kanban/agent_profiles.yaml`,
  回退打包默认 `kanban/defaults/agent_profiles.yaml`。
- 发布元数据:`pyproject.toml` 补齐 `license` / `authors` / `maintainers` /
  `keywords` / `classifiers` / `[project.urls]`。
- README 安装指南拆分三条路径(纯 mock / agentao sub-agent / multi-backend + ACP),
  明确首次安装的前置条件与 API key。
- `CHANGELOG.md` (本文件)。

### Changed
- `--executor agentao` 与 `multi-backend` 都从 `--board` 推导的 project root
  读 `.agentao/` 与 `.kanban/`,不再跟随 shell cwd。

## [0.1.2] — 并发内核

### Added
- Scheduler / worker 角色拆分:`daemon --role {scheduler,worker,all,legacy-serial}`。
- 运行时状态机:`workspace/board/runtime/{claims,results,workers}/`,claim
  CAS 互斥抢占,worker 只写 envelope,scheduler 独占提交。
- 重试矩阵:`FailureCategory` (infrastructure / lease_expiry / timeout /
  malformed / functional) + `RetryPolicy` 预算。
- 运维 CLI:`kanban claims` / `kanban workers` / `kanban recover --stale`,
  events 日志扩展 `claim_id` / `worker_id` / `failure_category` /
  `retry_of_claim_id` 字段。
- 结构化 reviewer / verifier 输出契约,planner supersession-gated replan。

### Fixed
- Commit path 所有权(Codex 对抗评审),lease 续约原子性,crash-safe
  worker submit。

## [0.1.1] — 操作员 CLI

### Added
- 结构化卡片模型:`context_refs` (required/optional)、`acceptance_criteria`
  列表、`blocked_reason`、`history` 带 `[system]` 前缀。
- 操作员命令:`card edit`、`card context {list,add,rm}`、`card acceptance
  {list,add,rm,clear}`、`requeue`、`events`、`traces`、`doctor`。
- `MarkdownBoardStore`:TOML front-matter + `events.log` JSONL + 原始
  transcript 保留最近 5 份。
- `.daemon.lock` 单写锁,`--force` 覆盖限应急用;陈旧锁启动时自动清理。

## [0.1.0] — 初始骨架

- 多 Agent 看板最小闭环:卡片/列/依赖/WIP、scheduler、按角色路由的执行器
  (planner / worker / reviewer / verifier)、本地 dispatcher daemon、基于
  `MockAgentaoExecutor` 的离线状态机。

[Unreleased]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.12...HEAD
[0.1.12]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.11...v0.1.12
[0.1.11]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.10...v0.1.11
[0.1.10]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.9...v0.1.10
[0.1.9]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.8...v0.1.9
[0.1.8]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.7...v0.1.8
[0.1.7]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.6...v0.1.7
[0.1.6]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.4-rc1...v0.1.5
[0.1.4-rc1]: https://github.com/jin-bo/agentao-kanban/compare/v0.1.3...v0.1.4-rc1
[0.1.3]: https://github.com/jin-bo/agentao-kanban/releases/tag/v0.1.3
[0.1.2]: https://github.com/jin-bo/agentao-kanban/releases/tag/v0.1.2
[0.1.1]: https://github.com/jin-bo/agentao-kanban/releases/tag/v0.1.1
[0.1.0]: https://github.com/jin-bo/agentao-kanban/releases/tag/v0.1.0
