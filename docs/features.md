# 功能总览

本页说明仓库自有配置和工具的完整范围；源码中的选项、锁文件和忽略规则是最终依据。

`.chezmoiroot` 把 `home/` 映射到用户 home；`scripts/`、`docs/`、`tests/` 和
`locks/` 留在 source 仓库。`private_` 控制目标权限，不表示文件内容不会公开；
秘密只在本机 data、环境或密码管理器中保存。

## 功能与入口

| 功能 | 当前提供的行为 | 主要源码 / 使用说明 |
| --- | --- | --- |
| 配置更新 | status → fetch → plan → apply → verify；计划绑定提交、渲染结果和目标状态；只允许向前更新 | [scripts/dotfiles](../scripts/dotfiles)、[README](../README.md#更新入口) |
| 软件维护 | Homebrew / apt 清单安装、升级、检查；独立的 Miniforge 安装与校验 | [scripts/software](../scripts/software)、[软件清单](../home/.chezmoidata/packages.yaml) |
| 外部资源 | 固定 commit 和 SHA-256 的插件、主题、字体；显式选择 externals 才下载 | [外部声明](../home/.chezmoiexternal.toml.tmpl)、[依赖锁](../locks/README.md) |
| Shell | Zsh、共享命令历史、命令提示、vi 模式、目录跳转、可选历史搜索、代理函数 | [Zsh 入口](../home/dot_zshrc.tmpl)、[shell 模块](../home/private_dot_config/zsh/conf.d)、[命令速查](commands.md#shell-日常操作) |
| Git | 全局身份、个人目录邮箱、可选 SSH 签名、本机 include、自动跟踪与 prune | [Git 配置](../home/private_dot_config/git)、[多 Mac 迁移](multi-mac.md#1password) |
| Vim | amix/Pathogen、Gruvbox、补全、搜索、标签、诊断、格式化与远程复制 | [Vim 入口](../home/dot_vimrc)、[自有配置](../home/private_dot_config/vim/my_configs.vim.tmpl) |
| Tmux / Yazi | 锁定的 Tmux 配置；Yazi 的 ranger 风格按键、退出后切换目录，安装 externals 后右栏用 Glow 渲染 Markdown（仅 config 时保留内置预览） | [Tmux 链接](../home/symlink_dot_tmux.conf)、[Yazi 按键](../home/private_dot_config/yazi/keymap.toml)、[Yazi 预览](../home/private_dot_config/yazi/yazi.toml.tmpl) |
| 桌面终端 | iTerm2 Dynamic Profile、Ghostty、MesloLGS NF 字体、远程终端支持 | [终端说明](terminals.md) |
| Python 工具配置 | pip/uv 的默认镜像、Conda 的 conda-forge/strict 配置与关闭 base 自动激活 | [pip](../home/private_dot_config/pip/pip.conf)、[uv](../home/private_dot_config/uv/uv.toml)、[Conda](../home/dot_condarc) |
| Workspace | 统一代码布局、外置盘符号链接与卷校验、目录检查、仓库清单与克隆 | [workspace](../home/bin/executable_workspace.tmpl)、[使用说明](workspace.md) |
| SSH | 可选托管、主机分类、1Password agent、公钥、连接复用、转发 agent、临时主机到期管理 | [SSH 模板](../home/private_dot_ssh/private_config.tmpl)、[sshtmp](../home/bin/executable_sshtmp)、[迁移说明](multi-mac.md#ssh-配置) |
| 远程主机 | SSH 内签名、转发 agent、无人值守 Git | [远程开发说明](multi-mac.md#远程开发主机) |
| Claude / Codex | Claude 代理、无人值守 Git、旧 hooks 清理；按目标合并已有应用设置 | [Claude 模板](../home/private_dot_claude/modify_private_settings.json)、[Codex hooks](../home/dot_codex/modify_private_hooks.json)、[notify 迁移](../home/dot_codex/modify_private_config.toml) |
| Agent skills | Claude Code 与 Codex 共用的通用 skill：自写和本地改编的提交在仓库里，与上游一致的列出官方安装命令；另含 Matt Pocock 的 Codex 插件源 | [skill 正本](../home/dot_agents/skills)、[说明](agent-skills.md) |
| MCP 服务 | 按机器开启的本地 MCP 包装脚本：固定版本、补全 PATH、经 1Password 服务账号（`op-automation`）读密钥；飞书 MCP 带只读、读写两档用户身份预设和给无人值守 agent 的 `full`（默认应用身份），另有飞书项目官方 MCP | [lark-mcp](../home/bin/executable_lark-mcp.tmpl)、[lark-token](../home/bin/executable_lark-token.tmpl)、[lark-project-mcp](../home/bin/executable_lark-project-mcp.tmpl)、[op-automation](../home/bin/executable_op-automation)、[op-automation-store](../home/bin/executable_op-automation-store)、[说明](mcp.md) |
| macOS 偏好 | Karabiner 指定键盘映射；独立手动系统偏好脚本 | [Karabiner](../home/private_dot_config/private_karabiner/private_karabiner.json)、[macOS 脚本](../scripts/manual/macos-defaults.sh) |
| 开发小工具 | JSON 格式化、TCP 监听检查、HTTP 文件服务、直连/代理比较 | [命令速查](commands.md#开发小工具) |
| 验证与维护 | 本地隔离测试、缓存集成、运行时检查、终端检查、CI、秘密扫描、Dependabot | [测试说明](testing.md)、[分支维护](branches.md) |

## 平台与 profile

配置入口支持 macOS / Linux 的 arm64/aarch64/x86_64，具体组合由入口检查。
Ubuntu 24.04 x86_64 的安装顺序和 fzf 版本要求见 [Linux 部署](linux.md)。
CLI 默认 full，直接 chezmoi 使用本机 `data.profile`，未设置也回落到 full。

| 范围 | core | full |
| --- | --- | --- |
| Git、基础 Zsh、Readline vi 模式、pip/uv、`~/bin` 工具 | 管理 | 管理 |
| OMZ、Powerlevel10k、Vim、Tmux、Yazi、Conda 配置和初始化 | 跳过 | 管理；程序需另外安装 |
| 锁定插件与字体 | 跳过 | 还需选择 `--component externals`；ephemeral 跳过字体 |
| 仓库内的 agent skills | 管理 | 管理 |
| iTerm2、Ghostty、Karabiner、LaunchAgents | 跳过 | 仅 macOS |
| SSH、Claude、Codex 配置 | 由各自本机开关决定 | 由各自本机开关决定 |
| `scripts/software` | 拒绝执行 | 显式 plan / install / upgrade / apply / verify |

Linux 跳过 macOS 1Password 签名助手；其余工具仍按能力使用。
Orca 由应用自身安装和更新，使用入口见 [Orca](orca.md)。
从 full 切换到 core 只忽略可选目标，保留既有文件与软件。所有开关见[配置参考](configuration.md)。

## Shell、编辑器与终端

Zsh 登录时探测 Homebrew；交互启动时发现 `~/bin`、Go/Cargo/本地工具路径并去重。
两个 profile 都启用 `SHARE_HISTORY`。存在 zoxide、atuin 时才初始化，atuin 在
zsh-vi-mode 的延迟初始化后绑定按键。VS Code / iTerm2 的 shell integration
按当前终端和本机文件是否存在加载。

full 使用 OMZ + Powerlevel10k，关闭 OMZ 自动更新。启用 Git、eza、extract、
copypath、vi 模式、语法高亮、自动建议、command-not-found、aliases、history、tmux 插件；
Docker/rsync 按渲染时工具是否存在加入，Linux 加 systemd。Conda 优先加载
`conda.sh`，缺失时回退到 hook；`DOTFILES_CONDA_INIT=hook` 可显式选择 hook。

Vim 的自有设置在 `~/.config/vim/my_configs.vim`，加载 amix 后再加载 Pathogen
和 Gruvbox。外部锁包含 ALE、Gruvbox、jedi-vim 及 Jedi/Parso/递归类型依赖、
webapi-vim、SuperTab、vim-oscyank、fzf.vim、Tagbar。Python 的 flake8/black、
C/C++ 的 clang-tidy/clang-format 由项目环境提供；Tagbar 依赖 Ctags，Jedi 依赖
带 Python 支持的 Vim。快捷键见[命令速查](commands.md#编辑器与文件管理)。

Tmux 使用锁定的 `gpakosz/.tmux`，`~/.tmux.conf` 是托管链接，
`~/.tmux.conf.local` 也由仓库托管：先加载上游模板，再追加本地覆盖
（例如用 Claude Code 的标题给窗口命名）。Yazi 的 smart-enter 和 md-glow 同样来自锁定归档。
外部目录有 `exact` 管理，额外文件可能被删除；自有配置放在外部目录之外。

macOS full 管理 iTerm2 的 `wizplus` Dynamic Profile 和 Ghostty 配置，不自动切换
默认终端。Ghostty 支持 OSC 52 写剪贴板、长命令完成通知、Shift+Enter 换行，
并显式启用 SSH 环境/terminfo 集成。快捷键、效果检查和回退见[终端说明](terminals.md)。

## Git、SSH 与远程开发

Git 提供 `main` 默认分支、pull rebase、push 自动建立 upstream、fetch prune、
UTF-8 路径显示、公共 ignore 和 `~/.config/git/local.conf` 本机扩展。
`personal_email` 通过 `includeIf` 为个人代码目录选择邮箱；可在 macOS 选择
1Password SSH 签名，SSH 会话改走转发 agent。

`ssh_managed` 开启后按 personal/work/temp/local 分类 include 主机配置，默认关闭
agent 转发并启用连接复用。转发应在特定主机块中按需设置；`.zprofile` 在带终端的 SSH
登录时维护稳定的 agent socket 链接供长寿命 tmux 会话使用（一次性的远程命令不改它）。临时主机由 `sshtmp`
管理，单独使用 `known_hosts.temp`；清单中的到期项在后续命令运行时清理。

Mac 之间经 Tailscale 互通（`tailscale-app`，无人值守主机用命令行版）；个人 SSH 主机可由本机 infra 仓库的
`fleet.json` 直接生成（`ssh_personal_fleet`），不必读 1Password。
`automation_git_global` 让无人值守的远程主机上所有 git 都不等 1Password 批准。

## 代理与 AI 工具

代理地址来自同一份 `proxy.json.tmpl`，供 shell 函数、Claude Code、GUI
LaunchAgent 使用。三种入口分别作用于当前 shell、Claude 子进程、
GUI 登录会话；改变 shell 环境不会同步清理另两处。模板的 NO_PROXY 包含 loopback
和 Apple 服务域名；应用是否采用环境变量，需在应用内验证。

Claude 的 `settings.json` 采用 modify template，合并代理 env、automation_git，
并清理退役 hooks，保留不相关设置。`automation_git` 让 Claude 启动的 Git 使用
GitHub HTTPS + gh 凭据，并指定本机签名钥；不创建密钥、不完成 gh 登录。
`cct` 和 `cxt` 分别为临时 Claude、Codex 会话创建 `~/workspace/scratch/<name>`。

Roost 生命周期 hooks 已退役。旧开关为 true 或 false 时都只移除仓库曾写入的命令，
并拆除旧 Codex notify 包装，保留 Computer Use 和其他应用的 hooks。
未设置 `roost_hooks` 时忽略 Codex；清理顺序见[配置参考](configuration.md#关闭功能时的行为)。

日常 agent 工作使用 [Orca](orca.md)，远程连接使用 Tailscale。

## macOS、软件和验证边界

Karabiner 只为配置中匹配的键盘把右 Option 映射为右 Command；不重映射 Caps Lock。
在 Ghostty 中 Cmd+V 照常粘贴文本；剪贴板只有图片时，Karabiner 再补发 Ctrl+Option+V，
让 Codex 粘贴图片。补发经过 System Events，首次使用需授予 Karabiner 辅助功能和自动化权限。
系统偏好脚本提供 `--check` 预览、`--apply` 应用、`--restore` 恢复：
设置 Safari 搜索、触控板轻点、关闭三指轻点查询、
自动切换浅色/深色、Dock 图标大小 31、固定 Spaces 顺序、取消平铺窗口间距、
按键重复、Finder 列表视图/路径栏/状态栏/扩展名和菜单栏项目，并重启相关桌面进程。
应用和恢复都会先保存托管键的原值，再写入并回读；只恢复托管键，其他设置不受影响。
无差异时不写入或重启，失败会保留备份并返回非零。需要已有 Python 3.9+，
命令与备份位置见[操作说明](commands.md#验证与手动系统偏好)。
它不由配置更新或软件安装入口执行；菜单栏使用 macOS 26 的键名，
不同 macOS 版本对这些 defaults 键的支持需要实际验收。

软件清单覆盖开发 CLI、编辑器/终端、文档媒体工具和 macOS 桌面应用。
完整包名以 [packages.yaml](../home/.chezmoidata/packages.yaml) 为准；被列入清单
不代表该应用的用户设置由仓库托管，例如 VS Code 配置与 Settings Sync 仍由用户管理。
Homebrew/apt 的安装与升级分开，版本不锁定；Miniforge 安装器固定版本和哈希，
只管理 base 安装，不负责项目环境升级。
Claude Code 不在清单中，用官方安装命令（`curl -fsSL https://claude.ai/install.sh | bash`）
安装到 `~/.local/bin` 并自行更新。

`scripts/test all` 运行 unit + static；cached-externals、runtime、终端检查、
VM 验收是其他独立范围。CI 在 Linux/macOS 运行离线套件，另有 Gitleaks 秘密扫描
和每月 GitHub Actions Dependabot 更新；详情见[测试说明](testing.md)。
