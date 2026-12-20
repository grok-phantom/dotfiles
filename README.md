# dotfiles

个人用户环境的 chezmoi source tree，`.chezmoiroot` 指向 `home/`。机器服务、防火墙、系统级代理等在独立 infra 仓库维护。

## 文档导航

| 主题 | 文档 |
| --- | --- |
| 仓库管理的功能与目录位置 | [功能总览](docs/features.md) |
| 配置更新、软件、shell 和小工具命令 | [命令速查](docs/commands.md) |
| core/full、平台守卫、本机 data 与环境变量 | [本机配置参考](docs/configuration.md) |
| Ubuntu 26.04 / 24.04 x86_64 部署与 apt | [Linux 部署](docs/linux.md) |
| 新 Mac 迁移、SSH、签名与代理 | [多 Mac 迁移](docs/multi-mac.md) |
| 代码目录、外置盘与仓库清单 | [Workspace](docs/workspace.md) |
| Orca 项目、worktree 与远程环境 | [Orca 使用](docs/orca.md) |
| Ghostty、iTerm2 与回退 | [终端](docs/terminals.md) |
| 本地测试与 CI | [测试说明](docs/testing.md) |
| 外部插件、字体与 Miniforge 锁 | [依赖锁](locks/README.md) |
| Claude Code / Codex 共用 skill | [Agent skills](docs/agent-skills.md) |
| 本地 MCP 服务与 1Password 服务账号 | [MCP 服务](docs/mcp.md) |

## 日常更新

需要 Python 3.9+、Git、chezmoi（本次验证版本 v2.75.0）。

```sh
cd ~/.local/share/chezmoi
./scripts/dotfiles                    # status（默认）
./scripts/dotfiles fetch              # 只拉取，不合并
git diff HEAD..FETCH_HEAD
./scripts/dotfiles apply --pull       # fast-forward 并 apply + verify
./scripts/dotfiles verify
```

`--pull` 与 `--dry-run` 不能混用：先 `fetch` 审阅 `git diff HEAD..FETCH_HEAD`，再 `apply --pull`；预览当前 `HEAD` 的目标差异用 `./scripts/dotfiles apply --dry-run` 或 `./scripts/dotfiles diff`。

| 子命令 | 行为 |
| --- | --- |
| `status`（默认） | `chezmoi status --exclude=scripts` |
| `diff` | `chezmoi diff --exclude=scripts` |
| `fetch` | 要求 clean source，`git fetch` 指定 remote/branch |
| `apply` | 可选 `--dry-run` / `-n` 或 `--pull`（fast-forward `FETCH_HEAD`）；写入后自动 `verify` |
| `verify` | `chezmoi verify --exclude=scripts` |

配置更新不执行 `.chezmoiscripts`，也不调用包管理器；默认尊重本机 `data.profile`（未设置回落到 `full`），加 `--no-externals` 跳过外部资源，加 `--profile core|full` 临时覆盖。`Makefile` 提供 `make status`、`make diff`、`make apply`、`make verify`、`make test`。失败时直接打印子命令的报错输出。

## Profile

| 选择 | 范围 |
| --- | --- |
| `core` | Git、基础 Zsh、开发小工具、pip/uv 配置 |
| `full`（默认） | 加上 OMZ、Vim、Tmux、Yazi、终端、Conda 初始化及锁定外部资源 |
| `--no-externals` | 跳过 `.chezmoiexternal.toml.tmpl`（离线或仅更新自有配置） |

从 `full` 切回 `core` 只忽略对应目标，不删除已生成文件或卸载软件。外部目录使用 `exact` 管理，首次或升级锁后建议先 `--dry-run` 预览。

## 软件维护

软件入口与配置更新分开，默认 `plan`（只读）；写入直接执行，不再强制要求 `--yes` 或干净 Git 工作区。

```sh
./scripts/software packages                 # plan（默认）
./scripts/software packages install
./scripts/software packages upgrade
./scripts/software packages verify

# Debian / Ubuntu / Pop!_OS / Raspbian
./scripts/software packages plan --manager apt
./scripts/software packages install --manager apt --interactive

./scripts/software miniforge
./scripts/software miniforge apply
./scripts/software miniforge apply --update-existing
./scripts/software miniforge verify

./scripts/software skills plan
./scripts/software skills install
./scripts/software skills upgrade
./scripts/software skills audit
```

Homebrew 需要预装且 `data.homebrew=true`；需要管理员密码的 cask 或 apt 操作加 `--interactive`。Miniforge 固定在 `locks/miniforge.json`（下载后校验 SHA-256），安装到 `$HOME/opt/miniforge3`。系统偏好通过 `bash scripts/manual/macos-defaults.sh --check|--apply|--restore <backup>` 手动管理。

## 首次使用

新机先 `chezmoi init`（不加 `--apply`），再按平台参考：

- [Ubuntu 26.04 / 24.04 x86_64](docs/linux.md)
- [多 Mac 迁移](docs/multi-mac.md)
- [本机配置](docs/configuration.md)
- [Workspace](docs/workspace.md)

## 升级锁与回退

外部锁在 `home/.chezmoidata/external-lock.json`（记录 commit、URL 与 SHA-256），更新流程见 [locks/README.md](locks/README.md)。回退优先用 `git revert` 提交新改动后重新 `apply` 与 `verify`。

## 验证

```sh
./scripts/test all
./scripts/verify-terminals
```

需要 Python 3.11+、Git、chezmoi、Bash、Zsh。详情见 [docs/testing.md](docs/testing.md)。
