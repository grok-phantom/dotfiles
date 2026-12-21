# 配置与功能参考

`.chezmoiroot` 把 `home/` 映射到 `$HOME`。本机配置在 `~/.config/chezmoi/chezmoi.toml` 的 `[data]` 中（模板见 [home/.chezmoi.toml.tmpl](../home/.chezmoi.toml.tmpl)，忽略规则见 [home/.chezmoiignore.tmpl](../home/.chezmoiignore.tmpl)）。

## Profile

| 档位 | 范围 |
| --- | --- |
| `core` | Git、基础 Zsh、`pip`/`uv`、`~/bin` 小工具（`workspace`、`sshtmp`、`op-automation`、`jsonfmt`、`port-listen`、`serve-here`、`proxy-check`） |
| `full`（默认） | 加上 OMZ + Powerlevel10k、Vim、Tmux、Yazi、Conda 初始化、macOS 桌面终端（Ghostty / iTerm2 / Karabiner / GUI 代理）及 20 项 SHA-256 锁定外部资源 |

临时覆盖：`chezmoi apply --override-data '{"profile":"core"}'`；跳过外部资源加 `--override-data '{"skip_externals":true}' --refresh-externals=never`。从 `full` 切回 `core` 只忽略可选目标，不删除已有文件或卸载软件。

## 本机 `[data]` 键

| 键 | 默认 / 说明 |
| --- | --- |
| `profile` | `full`（`core` 或 `full`） |
| `git_name` / `email` | 全局 Git 姓名与邮箱，空值不写入 |
| `personal_email` / `personal_git_dir` | 通过 `includeIf` 给个人目录（默认 `~/workspace/personal/`）切邮箱 |
| `personal_git_signing` | macOS 个人目录 SSH 提交签名（需 `personal_email` + `ssh_personal_pubkey`） |
| `git_hooks_path` | 保留本机工具要求的 `core.hooksPath` |
| `company` / `ephemeral` / `sudo` / `homebrew` | 机器角色与能力标签（`ephemeral` 默认关闭 `claude_proxy`、跳过外部字体） |
| `hostname` / `osid` | 主机名与 OS/发行版标识 |
| `proxy_host` / `proxy_http_port` / `proxy_socks_port` | 默认 `127.0.0.1`；macOS `6152`/`6153`，Linux `7890`/`7890` |
| `claude_proxy` | 非 `ephemeral` macOS 默认 `true`，其他默认 `false` |
| `automation_git` / `automation_git_global` | Claude 子进程 / 整台无值守主机改走 `gh` HTTPS 凭据 + 本地签名钥 |
| `ssh_managed` / `ssh_1password_agent` | 开启托管 `~/.ssh/config`（分类 include）与 macOS 1Password agent |
| `ssh_personal_fleet` | 本机 `infra` 仓库绝对路径；直接调 `scripts/fleet ssh` 生成 `personal.conf` |
| `ssh_personal_document` / `ssh_personal_vault` | 无 `infra` 仓库时从 1Password 文档渲染 `personal.conf` |
| `ssh_personal_pubkey` / `automation_signing_pubkey` | 公钥（用于选钥和 `allowed_signers`） |
| `workspace_root` / `workspace_volume_uuid` | 把 `~/workspace` 管为外置盘软链并可选校验卷 UUID |
| `package_cask_exclude` | 排除个别 macOS cask（排除 `iterm2`/`ghostty`/`karabiner-elements` 时同时忽略其配置） |
| `skills_kept` | 本机私有 skill 名列表，合并进 `skills.kept` 且不入公开仓库 |

## Shell、代理与小工具

- Zsh：启用 `SHARE_HISTORY`；按已安装情况加载 `zoxide`、`atuin`、VS Code/iTerm2 集成。`cat`→`bat`/`batcat`，`ls`/`ll`→`eza`，`fd`→`fdfind`，`y`/`yy`/`r`/`ranger`→Yazi（退出切换目录）。
- 临时会话：`cct [name] [args...]`、`cxt [name] [args...]` 在 `~/workspace/scratch/<name>` 启动 Claude / Codex。
- 代理（`home/private_dot_config/zsh/conf.d/40-proxy.zsh.tmpl`）：`proxyon` / `proxyoff`、`withproxy cmd`、`noproxy cmd`、`sshproxy` / `sshproxy-tunnel`、`proxyon-ssh`（不劫持 `brew` 或 `chezmoi`）。
- `~/bin`：`jsonfmt`、`port-listen`、`serve-here`、`proxy-check`（均支持 `--help`）。

## Vim、Tmux、Yazi 与终端

- Vim：自有配置 `~/.config/vim/my_configs.vim`；`F6` ALEFix、`F8` Tagbar、`<leader>c`/`cc` OSCYank；fzf 路径运行时按 `exepath('fzf')` 解析（已移除 `jedi-vim`）。
- Tmux：`~/.tmux.conf` 指向锁定 `gpakosz/.tmux`，`~/.tmux.conf.local` 由仓库托管。
- Yazi：ranger 风格按键（`h`/`l`、`gg`/`G`、`yy`/`dd`/`p`、`r`、`v`、`.`、`/`、`:`、`t`、`gt`/`gT`），`smart-enter` 与 `md-glow` 在插件存在或管理 externals 时启用。
- Ghostty & iTerm2（仅 macOS `full`）：`MesloLGS NF` 11、`Gruvbox Dark`、Shift+Enter 发送 Ctrl+J、OSC 52 写剪贴板免弹窗、长命令完成通知、`Cmd+Shift+,` 重载；iTerm2 提供独立 GUID 的 `wizplus` Dynamic Profile。

## Git 与 SSH

- Git 默认 `main`、pull rebase、push 自动建 upstream、fetch prune，本机扩展写 `~/.config/git/local.conf`。
- `ssh_managed=true` 后 `~/.ssh/config` 按顺序 include：`git.conf`、`hosts.conf`、`personal.conf`、`work.conf`、`temp.conf`、`*.local.conf`。
- 临时主机用 `sshtmp add|list|extend|rm|prune` 管理 `~/.ssh/config.d/temp.conf`（过期自动清理）。

## Workspace

统一代码布局 `<owner>/<category>/<repo>`：

```text
~/workspace/
├── personal/{projects,oss,learning,archive,worktrees}/
├── company/{projects,oss,learning,archive,worktrees}/
└── scratch/
```

命令：`workspace init`（建骨架）、`workspace doctor`（检查布局/无 origin/未推送提交）、`workspace list`（输出 TSV 清单）、`workspace clone [file]`（默认读 `~/.config/workspace/repos.tsv`）。
