# dotfiles

个人用户环境的 chezmoi source tree，`.chezmoiroot` 指向 `home/`。日常直接用原生 `chezmoi` 管理配置，用 `scripts/software` 管理软件与 skills。常驻服务器（服务、防火墙、备份、监控）在独立的 `infra` 仓库维护。

## 文档导航

| 文档 | 内容 |
| --- | --- |
| [配置与功能参考](docs/configuration.md) | `core`/`full`、本机 `[data]` 键、Zsh/代理/工具、Vim/Tmux/Yazi、终端、Git/SSH、`~/workspace` |
| [新机初始化与迁移](docs/setup.md) | `chezmoi init/apply`、`scripts/software`（brew/apt/Miniforge/skills）、macOS 与 Linux 步骤 |
| [AI Agents、Skills 与 MCP](docs/agents.md) | Claude Code 设置合并、共享 skills 清单、`op-automation`、`lark-cli-mcp`、Orca |
| [本地测试与 CI](docs/testing.md) | `./scripts/test`、`check-linux`、`verify-terminals`、GitHub Actions |
| [依赖锁](locks/README.md) | 外部插件、字体和 Miniforge 的版本锁 |

## 日常使用

```sh
cd ~/.local/share/chezmoi
chezmoi status          # 或 make status
chezmoi diff            # 或 make diff
git pull --ff-only
chezmoi apply           # 或 make apply（写入前可加 -n/--dry-run）
chezmoi verify          # 或 make verify
```

离线或仅更新自有配置时跳过外部资源：

```sh
chezmoi apply --override-data '{"skip_externals":true}' --refresh-externals=never
```

软件维护与配置应用分开，默认 `plan`（只读），执行直接连终端：

```sh
./scripts/software packages                 # plan（brew）
./scripts/software packages install
./scripts/software packages upgrade
./scripts/software packages install --manager apt
./scripts/software miniforge apply
./scripts/software skills audit
```

macOS 系统偏好通过 `bash scripts/manual/macos-defaults.sh --check|--apply|--restore <backup>` 手动管理。

## 验证

```sh
./scripts/test all
./scripts/verify-terminals
```

详情见 [docs/testing.md](docs/testing.md)。
