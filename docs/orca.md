# Orca 使用

日常项目、worktree、agent 和终端使用 Orca。远程机器通过 Tailscale 互通，
SSH 别名、Orca 配对与主机地址只放本机。

## 开始使用

macOS 正式版安装并启动 Orca 后，确认 CLI 可用：

```sh
command -v orca
orca status --json
orca skills get orca-cli
```

命令以当前版本自带的 skill 和 `--help` 为准。
若设置了 `ORCA_CLI_COMMAND`，使用该可执行文件；开发版会话按 skill 选择 `orca-dev`。
Linux 在 Orca 托管终端外使用 `orca-ide`，避免误启动同名屏幕阅读器。

## 项目与工作区

```sh
orca repo add --path /absolute/path/to/repo --json
orca worktree current --json
orca worktree list --json
orca worktree create --name fix-example --no-parent --json
```

路径换成本机仓库目录。独立任务用 `--no-parent`；明确从当前工作区派生时用
`--parent-worktree active`。启动 agent 的参数按当前 skill 选择，不重复启动已有任务。

## 远程与维护

使用 `orca host list --json`、`orca environment list --json` 查看已配置的目标。
配对后按目标机器的仓库 ID 和目录选择项目；本机 cwd 不代表远端路径。
SSH 命令走登录 shell，Git 凭据与实际 push 能力分别核实。

Orca 的账户、配对码、主机清单、会话数据库和自有 hooks 不纳入 chezmoi。
Roost、cmux 和 OrbStack 的接入已退役；旧 hooks 的精确清理见[本机配置](configuration.md#关闭功能时的行为)。
源码删除不会自动删除其他机器上的遗留文件，更新时只处理已核实的退役目标。
