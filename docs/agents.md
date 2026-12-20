# AI Agents、Skills、MCP 与 Orca

## Claude Code 设置合并

`home/private_dot_claude/modify_private_settings.json` 只合并代理与 `automation_git` 环境变量，保留用户其他字段：

- `claude_proxy = true`：写入 `HTTP(S)_PROXY` / `NO_PROXY`（大小写）。
- `automation_git = true`：写入 `GIT_CONFIG_COUNT=6` 与对应的 `gh` HTTPS 凭据 + 本地签名钥；关闭时移除这组托管键。
- 无变更时原样透传 `~/.claude/settings.json`，`env` 清空时移除空对象。

## 共享 Skills

正本在 `~/.agents/skills/<name>`（Codex 直接读取），`~/.claude/skills/<name>` 是指向正本的相对软链。清单见 [home/.chezmoidata/skills.yaml](../home/.chezmoidata/skills.yaml)：

- `local`：仓库内自维护 skill（`home/dot_agents/skills/`）。
- `upstream`：由固定版本的 `npx skills` 安装和更新（支持 `os`、`requires`）。
- `external`：工具自带，不干预。
- `kept`：公开清单留空；本机私有 skill 写进 `~/.config/chezmoi/chezmoi.toml` 的 `data.skills_kept`。
- `codex_only`：不软链进 `~/.claude/skills`。
- `retired`：`skills install` 会移入 `~/.local/state/dotfiles/skills-backup/`。

```sh
./scripts/software skills plan
./scripts/software skills install
./scripts/software skills upgrade
./scripts/software skills verify
./scripts/software skills audit
```

## 1Password 服务账号（`op-automation`）

定时器、SSH 会话和 GUI App 拉起的进程无法连 1Password 桌面 App，统一经 `~/bin/op-automation op ...` 读取专用 Automation vault。令牌查找顺序：`OP_SERVICE_ACCOUNT_TOKEN` → `~/.config/op/service-account.cred`（systemd 256+）→ `~/.config/op/service-account-token`（0600，macOS / Ubuntu 24.04）。

写入或轮换令牌（使用 `op-automation-store` 原子写入，勿直接 shell 重定向）：

```sh
op-automation-store 'op://<vault>/<service account item>/credential'
op-automation op whoami   # 应显示 SERVICE_ACCOUNT
```

## MCP 服务（飞书与飞书项目）

飞书和飞书项目由常驻 Linux 服务器上的 `lark-cli-mcp`（见 `infra` 仓库）统一提供，客户端经 SSH 按会话启动：

```sh
/usr/bin/ssh -T -o BatchMode=yes -o ConnectTimeout=10 <server> /usr/local/libexec/lark-cli-mcp --backend lark
/usr/bin/ssh -T -o BatchMode=yes -o ConnectTimeout=10 <server> /usr/local/libexec/lark-cli-mcp --backend project
```

- Claude Code：`claude mcp add -s user feishu -- /usr/bin/ssh -T -o BatchMode=yes <server> /usr/local/libexec/lark-cli-mcp --backend lark`
- Codex：`codex mcp add feishu -- /usr/bin/ssh -T -o BatchMode=yes <server> /usr/local/libexec/lark-cli-mcp --backend lark`
- Gemini 桌面 App：命令填 `/usr/bin/ssh`，参数填上面 `ssh` 之后的部分。

## Orca

日常 agent 工作使用 Orca（在托管终端外 Linux 用 `orca-ide`）。常用命令：

```sh
orca repo add --path /absolute/path/to/repo --json
orca worktree current --json
orca worktree list --json
```

具体参数先运行 `orca skills get orca-cli` 查看。
