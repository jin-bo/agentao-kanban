# 安装路径详解

按你想跑哪个 executor 挑一条路径。**不要混装**:ACP 路径依赖外部 CLI 和
API key,而纯 mock 路径什么都不需要。

如果只想看怎么 5 分钟跑起来,先回 [README 的安装段](../README.md#安装)。

## 先决条件(所有模式共用)

- Python ≥ 3.12
- [`uv`](https://docs.astral.sh/uv/) (包管理)
- Git clone 后在仓库根目录 `uv sync` 一次

```bash
git clone https://github.com/jin-bo/agentao-kanban.git
cd agentao-kanban
uv sync
```

> `agentao` 已发布到 PyPI(≥ 0.6.0),`uv sync` 默认直接从 PyPI 拉,
> 不需要同级 `../agentao` 源码。只有同时在改 agentao 的开发者才需要在
> 当前虚拟环境里手动覆盖为本地 editable:
>
> ```bash
> uv sync
> uv pip install --editable ../agentao
> ```
>
> `uv` 0.11.x 不再接受把项目依赖 `sources` 写进 `uv.toml`。上面的做法只
> 覆盖当前 `.venv`,不会改仓库里的 `pyproject.toml`/`uv.lock`。

## 路径 A:纯 mock 模式(默认,推荐首次上手)

`MockAgentaoExecutor` 是离线状态机,不调用任何 LLM,也不读 `.agentao/`。
装完 `uv sync` 即可跑:

```bash
uv run python main.py                           # 内存态演示,最短闭环
uv run kanban card add --title T --goal G --priority HIGH
uv run kanban list
uv run kanban run                               # 跑到 idle
uv run kanban daemon                            # 前台 dispatcher,Ctrl-C 退出
uv run kanban daemon --once --poll-interval 0.2 # 单轮调试
uv run kanban daemon --detach                   # 后台,日志写 <board>/daemon.log
```

到这一步就完了,不要继续装下面的东西。

## 路径 B:agentao sub-agent 模式

用 `--executor agentao` 调四个本地 sub-agent(planner / worker / reviewer /
verifier)。额外要求:

1. `agentao` 包可用。`uv sync` 已经从 PyPI 装好(≥ 0.6.0);只有同时在改
   agentao 源码的开发者才需要按先决条件里的说明再执行一次
   `uv pip install --editable ../agentao` 覆盖当前 `.venv`。
2. sub-agent 定义:默认从 `kanban/defaults/*.md` 读,仓库已打包。若要本地
   改 prompt:

   ```bash
   mkdir -p .agentao/agents
   cp kanban/defaults/*.md .agentao/agents/
   ```

   `.agentao/` 已 `.gitignore`,不会被提交。

3. LLM 凭据(`OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL` 等)放在
   shell 环境变量或 `~/.env`。项目自己的 `.env` 只有在项目受信任后才会读取
   (授信命令见路径 C 第 2 步);在 git 仓库里默认启用 worktree 隔离,此时
   worker / reviewer / verifier 即使在受信任的项目里也读不到主目录的 `.env`,
   请用前两种方式,或加 `--no-worktree` 关闭隔离。

   看板放在 git 仓库的子目录时,只有 `.kanban/` 不足以让 agentao 把子目录当作
   项目根:它会改读外层仓库的 `.env`,`trust allow .` 信任的也是外层仓库。要用
   子目录的 `.env`,先在那里 `mkdir -p .agentao/agents`,再授信。

4. 跑:

   ```bash
   uv run kanban --executor agentao run
   uv run kanban --executor agentao daemon
   ```

## 路径 C:multi-backend + ACP 远端模式

`--executor multi-backend` 走 profile 路由,默认每个角色仍落到 `subagent`
backend(等同路径 B)。**只有**把卡上 `agent_profile` 手动 pin 到 `gemini-*`
profile,或让 router 选中,才会真正调 ACP 后端。此时额外要求:

1. 准备 ACP 服务器配置。仓库的 `docs/acp.sample.json` 是样板,拷到运行
   目录:

   ```bash
   mkdir -p .agentao
   cp docs/acp.sample.json .agentao/acp.json
   ```

   默认样板里的 `gemini-worker` / `gemini-reviewer` 都是 `npx
   @google/gemini-cli@latest --acp`。

2. 信任该项目。agentao 只为受信任的项目加载 `.agentao/acp.json`(它会
   启动外部命令),先检查文件内容,再在运行目录执行一次:

   ```bash
   uvx --from 'agentao[cli]>=0.6.0' agentao trust allow .
   ```

   (`agentao trust` 需要 `[cli]` extra,kanban 自身的依赖不含它。)

   未信任时,路由到 ACP profile 的卡会直接 BLOCKED,原因里带有上述命令;
   信任后 `kanban unblock` 即可,无需重启 daemon。

3. 准备外部 CLI 与凭据:

   - Node.js + `npx` 可用(让 `npx @google/gemini-cli@latest` 可跑)。
   - 导出 `GEMINI_API_KEY`(`acp.json` 里的 `env` 用 `$GEMINI_API_KEY`
     占位符,进程启动时展开)。须在启动 kanban 的 shell 中导出,项目 `.env`
     的值不会用于展开。

   ```bash
   export GEMINI_API_KEY=...
   npx @google/gemini-cli@latest --version   # 自检
   ```

4. (可选)调整 profile 路由。默认配置 `kanban/defaults/agent_profiles.yaml`
   已经声明了 `gemini-worker` / `gemini-reviewer` profile 但**不**作为默认;
   要按项目改,复制一份本地覆盖:

   ```bash
   mkdir -p .kanban
   cp docs/agent_profiles.sample.yaml .kanban/agent_profiles.yaml
   ```

5. 跑:

   ```bash
   uv run kanban --executor multi-backend daemon
   ```

   若一张卡被路由到 ACP profile 但 `.agentao/acp.json` 缺失 / 外部命令
   起不来,该卡会以 `FailureCategory=infrastructure` 进入重试/BLOCKED;
   其它仍走 subagent 的卡不受影响。

设计细节:[`agent-router-design.md`](agent-router-design.md)、
[`agent-profile-acp-design.md`](agent-profile-acp-design.md)。

## 自检

装完推荐跑一次:

```bash
uv run pytest -q                                # 单元+集成测试
uv run kanban doctor                            # 板 + 环境体检 (含 .kanban/、.daemon.lock 等)
uv run kanban doctor --fix                      # 一键修复可恢复的环境问题
```
