# 本机配置参考

本机数据通常在 `~/.config/chezmoi/chezmoi.toml` 的 `[data]`，XDG 配置目录可改变
路径。Ubuntu 部署见 [Linux 指南](linux.md)。初始化模板是 [home/.chezmoi.toml.tmpl](../home/.chezmoi.toml.tmpl)，
实际管理范围还由 [.chezmoiignore.tmpl](../home/.chezmoiignore.tmpl) 决定。
修改这些值前先备份本机配置；模板、渲染后的 diff 和计划都可能关联私有信息。

## 基础数据与软件选择

| 键 | 默认 / 来源 | 作用 |
| --- | --- | --- |
| `profile` | 初始化默认 full；已有选择保留 | 直接 chezmoi 与 `scripts/dotfiles` 的 core/full 范围；可用 `--profile` 临时覆盖 |
| `company` | 首次初始化询问，默认 false | workspace 公司目录，不决定 Git 身份 |
| `ephemeral` | 首次初始化询问，默认 false | 初始化时禁止 Homebrew，默认关闭 Claude 代理；外部字体跳过临时主机 |
| `sudo` | 首次初始化询问，默认 false | 未明确选择 Homebrew 且无 sudo 时初始化关闭它；apt 写操作要求 true；默认用 `sudo -n`，`--interactive` 可在终端输入密码 |
| `homebrew` | 初始化默认 true，保留显式值，ephemeral 仍强制关闭 | 允许软件入口使用已安装且当前用户可写的 Homebrew；显式 true 不要求 sudo，不安装 Homebrew 本身 |
| `git_name` / `email` | 首次询问，默认空 | 全局 Git 姓名和邮箱；空值不生成对应 user 项 |
| `hostname` | 当前主机名，保留已有值 | 本机模板数据，不应把渲染结果加入公共仓库 |
| `osid` | 初始化按 OS/发行版计算 | apt 判断支持的 Debian/Ubuntu/Pop!_OS/Raspbian 系统 |
| `package_cask_exclude` | 默认不排除 | 从 macOS casks 中排除包名；不卸载现有软件。排除 iterm2、ghostty、karabiner-elements 时也不再管理其配置 |
| `skills_kept` | 默认空 | 本机私有 skill 名列表，合并进 `skills.kept` 且不写入公开仓库；re-init 会保留 |

软件完整清单在 [packages.yaml](../home/.chezmoidata/packages.yaml)。`packages` 和
`external_lock` 由仓库 `.chezmoidata/` 提供，不需要复制到每台机器的 data。
`skip_externals` 是 `--no-externals` 使用的临时覆盖开关（默认为 false）。

## Git、SSH 与 Workspace

| 键 | 默认 / 开启条件 | 作用 |
| --- | --- | --- |
| `personal_email` | 未设置时不启用个人身份 include | 个人目录使用的 Git 邮箱 |
| `personal_git_dir` | `~/workspace/personal/` | Git `includeIf` 匹配的目录，应保留目录结尾 `/` |
| `personal_git_signing` | 默认关闭 | macOS 个人目录提交/tag 的 SSH 签名，需个人邮箱和公钥 |
| `git_hooks_path` | 未设置时不写 | 保留本机管理工具要求的 `core.hooksPath`，不安装 hooks |
| `ssh_managed` | 默认关闭 | 管理 `~/.ssh/config`、分类 include 和连接复用目录 |
| `ssh_1password_agent` | 默认关闭；macOS | 使用 1Password SSH agent；需已启用 SSH 管理和本机 App 的 agent |
| `ssh_personal_fleet` | 未设置时看 document | 本机私有 infra 仓库的绝对路径；调用其 `scripts/fleet ssh` 从 `fleet.json` 生成 personal.conf，不读 1Password、可无人值守；缺少 `fleet.json` 或 `scripts/fleet` 时跳过该文件 |
| `ssh_personal_document` / `ssh_personal_vault` | document 未设置时忽略 personal.conf；vault 可选 | 没有 infra 仓库的机器从 1Password 文档渲染个人主机清单 |
| `ssh_personal_pubkey` | 默认空 | 渲染公钥文件，供主机选钥及个人 Git 签名使用；不渲染私钥 |
| `workspace_root` | 未设置时忽略 `~/workspace` 目标 | 把 `~/workspace` 管为指向指定目录的符号链接 |
| `workspace_volume_uuid` | 可选 | workspace 命令检查 macOS 外置卷身份，避免写到错误卷 |

Zsh 在有效的 SSH agent 转发会话中维护 `~/.ssh/agent-forwarded.sock`，不受 `ssh_managed` 控制。
首次需要时创建 0700 的 `.ssh` 目录，不修改已有目录权限。

私钥、`work.conf`、`temp.conf`、`*.local.conf`、`known_hosts*`、Git 的
`~/.config/git/local.conf` 和 workspace 仓库清单留在本机。迁移与签名准备见
[多 Mac 迁移](multi-mac.md)，卷挂载与克隆见 [Workspace](workspace.md)。

## 代理与 AI 工具

| 键 | 默认 / 开启条件 | 作用 |
| --- | --- | --- |
| `proxy_host` | `127.0.0.1` | shell、Claude、GUI 和检查工具共用的代理地址 |
| `proxy_http_port` | macOS 6152；其他平台 7890 | HTTP / HTTPS 代理端口 |
| `proxy_socks_port` | macOS 6153；其他平台 7890 | SOCKS 代理端口 |
| `claude_proxy` | 非 ephemeral macOS 默认 true，其他默认 false | 合并 Claude 代理 env；macOS full 同时管理 GUI 代理 LaunchAgent |
| `automation_git` | 默认关闭 | Claude 子进程 Git 使用 gh HTTPS 凭据和本机 `~/.ssh/automation-signing` |
| `automation_git_global` | 默认关闭 | 把 `automation_git` 的做法用到这台机器上所有 git（终端、Codex 等）：写进 `~/.config/git/config` 末尾，个人目录也用本机签名钥；适合无人值守的远程开发主机 |
| `automation_signing_pubkey` | 默认空 | 为 `personal_email` 和 `email`（若不同）增加本地 Git allowed signer；不生成私钥 |

NO_PROXY 列表在 [proxy.json.tmpl](../home/.chezmoitemplates/proxy.json.tmpl) 中共享，
目前不是单独的 data 选项。`claude_proxy` 不控制 shell 的 proxyon/proxyoff。
GUI plist 只设置登录会话环境，首次需加载；修改已加载项后需重新加载并重启目标应用。
不要重复 bootstrap 已加载的 job 来代替重载。

Claude 代理开启，或 data 存在 `automation_git` 键时参与管理 `~/.claude/settings.json`。

## 运行时环境变量与本机文件

这些是命令启动时的参数，不需要写入 chezmoi data。

| 变量 / 文件 | 默认 / 用途 |
| --- | --- |
| `DOTFILES_PROXY_MODE` | off；仅影响交互 Zsh 的 brew/chezmoi 包装，on/proxy 启用代理，off/none/direct 直连 |
| `DOTFILES_CONDA_INIT` | source；hook 显式改用 `conda shell.zsh hook` |
| `SSH_PROXY_REMOTE_HTTP_PORT` / `SSH_PROXY_REMOTE_SOCKS_PORT` | 7890 / 7891；sshproxy 隧道与 proxyon-ssh 的远端端口 |
| `PROXY_CHECK_PROXY` / `PROXY_CHECK_TIMEOUT` | 覆盖检查代理 / 默认 8 秒；代理未覆盖时优先使用进程 HTTP(S) 代理变量，再用渲染默认值 |
| `SERVE_HERE_BIND` | 127.0.0.1；HTTP 文件服务监听地址 |
| `WORKSPACE_ROOT` / `WORKSPACE_VOLUME_UUID` / `WORKSPACE_COMPANY` | 覆盖命令的 workspace 根目录、卷校验值和公司目录选择；不改变 chezmoi 符号链接目标 |
| `~/.config/workspace/repos.tsv` | workspace clone 默认清单；使用自定义 XDG_CONFIG_HOME 时随之改变 |
| `SSHTMP_FILE` | 默认 `~/.ssh/config.d/temp.conf`；测试可用 `SSHTMP_TODAY` 固定日期 |
| `PYTHON` | 测试入口选择已有 Python 3.11+，不会安装解释器 |

## 关闭功能时的行为

开关通常改变的是管理范围，不是卸载动作。full → core、删除 SSH 的选择值，都不会自动移除旧文件或已加载的 LaunchAgent；需审查具体目标并
单独处理已有 job。禁用 GUI 代理还需清理登录会话里已设置的环境并重启应用。

`claude_proxy=false` 不会自动删除 Claude 已有代理 env。
`automation_git=false` 可清理模板识别为自有的 Git env（并在 `env` 清空时移除空对象），前提是 Claude 目标仍在托管范围内。

重新 init 会保留初始化模板中列明的现有开关和参数；新加入的自定义 data 必须
确认模板是否保留。始终检查新配置和目标 diff，再做 apply。
