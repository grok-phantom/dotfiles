# 新机初始化与平台迁移

需要 Git、Python 3.9+ 和 `chezmoi`。先初始化（不加 `--apply`）并预览，再写入：

```sh
chezmoi init <repo-url>
chezmoi status
chezmoi diff
chezmoi apply -n        # 预览
chezmoi apply
chezmoi verify
```

## 软件维护（`scripts/software`）

`scripts/software` 与配置应用分离，默认 `plan`（只读），写入动作直接连接终端执行（需要输入 `sudo` 或 cask 密码时直接交互）。

```sh
# Homebrew（macOS / Linuxbrew，需已安装 brew）
./scripts/software packages plan
./scripts/software packages install
./scripts/software packages upgrade
./scripts/software packages verify

# apt（Debian / Ubuntu 系列）
./scripts/software packages plan --manager apt
./scripts/software packages install --manager apt
./scripts/software packages upgrade --manager apt
./scripts/software packages verify --manager apt

# Miniforge（SHA-256 锁定在 locks/miniforge.json，安装到 ~/opt/miniforge3）
./scripts/software miniforge plan
./scripts/software miniforge apply
./scripts/software miniforge verify

# Agent skills（详见 docs/agents.md）
./scripts/software skills plan
./scripts/software skills install
./scripts/software skills upgrade
./scripts/software skills audit
```

清单源文件：[packages.yaml](../home/.chezmoidata/packages.yaml)。`package_cask_exclude` 可在单机排除个别 macOS cask（不卸载已装应用）。

## macOS 迁移

1. 装好 Homebrew、1Password App（开启 SSH agent）、`chezmoi`，按上面初始化并 `chezmoi apply`。
2. 个人 SSH 主机优先在 `[data]` 设 `ssh_personal_fleet = "<infra 路径>"`；没有 `infra` 仓库时设 `ssh_personal_document = "SSH hosts"`。
3. 个人 Git 提交签名设 `personal_email`、`ssh_personal_pubkey`、`personal_git_signing = true`；无值守远程主机另设 `automation_git_global = true`。
4. 系统偏好手动管理（先 `--check`，再 `--apply`；备份在 `~/.local/state/dotfiles/macos-defaults/`）：

```sh
bash scripts/manual/macos-defaults.sh --check
bash scripts/manual/macos-defaults.sh --apply
bash scripts/manual/macos-defaults.sh --restore /path/to/backup.json
```

5. 终端检查：`./scripts/verify-terminals`。

## Linux（Debian / Ubuntu）

1. 运行只读前置检查（`full` 额外检查 `vim`、`tmux`、`fzf >= 0.54.0` 和 Universal Ctags）：

```sh
./scripts/check-linux --profile core --apt
./scripts/check-linux --profile full
```

2. 建议先 `core` 再按需切 `full`（`chezmoi apply --override-data '{"profile":"full"}'`）。无桌面环境下的 `copypath` 在支持 OSC 52 的交互终端里自动可用。
3. apt 与 Linuxbrew 各自管理 `/usr` 和 `/home/linuxbrew/.linuxbrew`；`bat` 别名到 `batcat`，`fd` 别名到 `fdfind`。
