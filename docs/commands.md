# 命令速查

仓库入口从 source 根目录运行；`~/bin` 命令要先应用对应配置，再通过 PATH 使用。
开关与平台条件见[本机配置参考](configuration.md)，首次部署见 [Mac 迁移](multi-mac.md)或 [Ubuntu 部署](linux.md)。

## 配置更新

需要 Python 3.9+、Git 和 chezmoi。`scripts/dotfiles` 是对原生 `chezmoi` 的薄封装，
默认与直接运行 `chezmoi` 行为一致（尊重本机 `data.profile`，在 `full` 下管理锁定外部资源）。

| 命令 | 行为 |
| --- | --- |
| `./scripts/dotfiles` / `status` | 运行 `chezmoi status --exclude=scripts`，脏工作区也可只读查看 |
| `./scripts/dotfiles diff` | 运行 `chezmoi diff --exclude=scripts`，可能含本机私有值 |
| `./scripts/dotfiles fetch` | 要求 clean source，从 origin/main fetch，不合并、不应用 |
| `./scripts/dotfiles apply [--dry-run] [--pull]` | `--dry-run`/`-n` 仅预览；`--pull` 先要求 clean source 并 fast-forward `FETCH_HEAD`；实际写入后运行 `verify` |
| `./scripts/dotfiles verify` | 运行 `chezmoi verify --exclude=scripts` |

| 参数 | 默认 / 用途 |
| --- | --- |
| `--profile core\|full` | 默认不覆盖，沿用本机 `chezmoi.toml` |
| `--no-externals` | 跳过 `.chezmoiexternal.toml.tmpl` 并传 `--refresh-externals=never`（离线/仅自有配置） |
| `-n` / `--dry-run` | 仅 apply 预览，不写入目标 |
| `--pull` | apply 前先 `git merge --ff-only FETCH_HEAD` |
| `--remote` / `--branch` | origin / main；选择 fetch 来源 |
| `--repo` / `--target` | 当前脚本所在仓库 / 当前用户 home |
| `--config` | `$XDG_CONFIG_HOME/chezmoi/chezmoi.toml`，XDG 未设置时在 `~/.config/` |
| `--state` / `--cache` | 可选的隔离 chezmoi 状态文件与缓存目录 |
| `--diagnostic-dir` | 仓库外尚不存在的私有诊断目录 |

`Makefile` 也提供 `make status`、`make diff`、`make apply`、`make verify` 和 `make test`。
回退方法见 [README](../README.md#升级锁与回退)。不会执行 `.chezmoiscripts`。

## 软件维护

packages 和 Miniforge 只接受 full；`skills` 可在 `core` 和 `full` 下运行。
`plan`、`verify`、`audit` 允许在脏工作区只读执行；`install`、`upgrade`、`apply` 要求 clean source。
package 操作针对真实主机，`--target` 不是包管理器沙箱。

| 命令 | 行为 |
| --- | --- |
| `./scripts/software packages plan` | 列出 Homebrew 清单和动作，不锁定包版本 |
| `./scripts/software packages install --yes` | 安装缺失包，不主动升级已安装清单项；依赖仍可能变化 |
| `./scripts/software packages upgrade --yes` | 更新 Homebrew 索引并升级清单项 |
| `./scripts/software packages verify` | 检查所选包是否安装 |
| `./scripts/software packages plan --manager apt` | 支持的 Debian 系统用当前本地索引模拟安装 |
| `./scripts/software packages install --manager apt --yes` | 需要本机 sudo 开关；加 `--interactive` 可输入 sudo 密码，否则需 `sudo -n`；upgrade 同理 |
| `./scripts/software miniforge plan` | 显示固定版本和安装/更新状态 |
| `./scripts/software miniforge apply --yes` | 下载、核验 SHA-256 后安装；已有匹配标记时跳过重装 |
| `./scripts/software miniforge apply --yes --update-existing` | 明确允许更新已有 base；先自行备份环境 |
| `./scripts/software miniforge verify` | 检查安装器标记和 conda 可执行程序 |
| `./scripts/software skills plan` | 按 `skills.yaml` 列出要清理和安装的 skill，不改动 |
| `./scripts/software skills install --yes` | 清理 retired/codex_only（移进备份目录），用官方安装器装齐上游 skill 并校验 |
| `./scripts/software skills upgrade --yes` | 用官方安装器更新上游 skill |
| `./scripts/software skills verify` / `audit` | 校验是否符合清单；audit 另列清单外的 skill，见 [Agent skills](agent-skills.md) |

`--manager` 默认 brew；需要终端密码交互的 Homebrew cask 或 apt 操作可加 `--interactive`。
软件入口也支持 `--repo`、`--target`、`--config`、`--profile` 和 `--diagnostic-dir`；
软件诊断可能包含安装器原始输出。不会安装 Homebrew 本身、卸载未选包、运行 cleanup
或执行全系统 apt upgrade。软件选择见[配置参考](configuration.md#基础数据与软件选择)。

## Shell 日常操作

| 命令 / 设置 | 行为与依赖 |
| --- | --- |
| `cat` | 有 bat 时用 bat，否则尝试 batcat；原始行为用 `command cat` |
| `ls` / `ll` | 有 eza 时映射到 eza / `eza -lah` |
| `fd` | 检测到 fdfind 时为其建立别名 |
| `copypath [file_or_directory]` | 复制当前目录或指定文件、目录的绝对路径，不带末尾换行；full profile 的 Oh My Zsh 插件，macOS 使用 `pbcopy`，Linux 优先使用 Oh My Zsh 检测到的剪贴板后端 |
| `z` | zoxide 存在时启用的目录跳转 |
| Ctrl+R / ↑ | atuin 存在时由其初始化历史搜索；完整按键受 atuin/vi 模式影响 |
| `y` / `yy` / `r` / `ranger` | 启动 Yazi，退出时让当前 shell 切换到所选目录 |
| `cct [name] [claude args...]` | 在 `~/workspace/scratch/<name>` 启动 Claude；省略名称用时间戳，名称不可含 `/` 或以 `.` 开头 |
| `cxt [name] [codex args...]` | 在 `~/workspace/scratch/<name>` 启动 Codex；省略名称用时间戳，名称不可含 `/` 或以 `.` 开头 |
| `SHARE_HISTORY` | 两个 profile 都开启，让 shell 会话共享历史 |

例如 `cct notes --resume` 在固定的 scratch 目录继续 Claude 会话。

Linux 上没有剪贴板后端时，`copypath` 可通过交互 shell 的控制终端发送
OSC 52。此路径需要终端类型的 terminfo 提供 `Ms`，且客户端允许 OSC 52 写入。
`cxt notes resume` 在固定的 scratch 目录选择并继续 Codex 会话。
Conda、OMZ 和 Powerlevel10k 只在 full 初始化；其余工具按是否已安装初始化。

## 代理与 SSH 隧道

| 命令 | 作用域 |
| --- | --- |
| `proxyon` / `proxyoff` | 设置 / 清除当前 shell 大小写 HTTP(S)、ALL_PROXY、NO_PROXY 变量 |
| `withproxy command ...` | 仅此命令使用配置的代理和 NO_PROXY |
| `noproxy command ...` | 仅此命令移除 HTTP(S)/ALL_PROXY 变量；保留 NO_PROXY |
| `sshproxy [ssh options] user@host [command]` | SSH 连接，同时把本机代理反向转发到远端 |
| `sshproxy-tunnel [ssh options] user@host` | 同上，但 `ssh -N` 只保持隧道 |
| `proxyon-ssh` | 在远端 shell 中使用已转发的 loopback 端口；不负责建立隧道 |
| `proxy-check [url]` | 用 curl 比较直连和代理访问，默认访问 GitHub API，退出码取代理检查结果 |

`SSH_PROXY_REMOTE_HTTP_PORT` / `SSH_PROXY_REMOTE_SOCKS_PORT` 默认 7890 / 7891，
建立隧道和远端启用时应保持一致。`proxyon-ssh` 同时设置 `no_proxy` / `NO_PROXY`。
Zsh 中的 brew/chezmoi 包装默认直连，`DOTFILES_PROXY_MODE=on` 切到代理；
Python 更新入口使用进程环境，不经过这些 shell 函数。

## 开发小工具

| 命令 | 行为 |
| --- | --- |
| `jsonfmt [file ...]` | 从文件或 stdin 格式化 JSON 到 stdout；优先 jq，回退到 Python，不原地覆盖文件 |
| `port-listen port [port ...]` | 查询 TCP LISTEN 进程；使用 lsof，缺失时回退 ss |
| `serve-here [port] [directory]` | Python HTTP 文件服务，默认当前目录、8000 端口、127.0.0.1；也可只传目录 |

`SERVE_HERE_BIND` 可改变监听地址；服务会暴露指定目录中的文件。
`PROXY_CHECK_PROXY` / `PROXY_CHECK_TIMEOUT` 分别覆盖 proxy-check 的代理和超时
（默认 8 秒）。以上四个小工具都支持 `--help`。

## Workspace 与临时 SSH 主机

| 命令 | 行为 |
| --- | --- |
| `workspace init` | 创建代码目录骨架，保留已有内容 |
| `workspace doctor` | 检查目录布局、缺少 origin、没有远端引用覆盖的提交；提示未提交更改 |
| `workspace list` | 输出仓库相对路径和 origin，TAB 分隔 |
| `workspace clone [file]` | 从本机清单克隆缺失仓库；默认读 `~/.config/workspace/repos.tsv` |
| `sshtmp add lab user@192.0.2.5:2222 --days 3` | 添加或替换临时主机；另支持 `--jump`、`--identity` |
| `sshtmp list` | 显示临时主机，并写回清理后的清单 |
| `sshtmp extend lab --days 7` | 从今天起续期；add/extend 默认 7 天 |
| `sshtmp rm lab` / `sshtmp prune` | 删除指定临时主机 / 到期主机 |

`sshtmp` 专管 `~/.ssh/config.d/temp.conf`，不要混入手写主机块；
`SSHTMP_FILE` 可改变文件位置。`ssh_managed=true` 时主配置会 include 此文件，
否则需要自行 include。workspace 目录与外置盘规则见[专页](workspace.md)。

## 编辑器与文件管理

| 程序 | 自有配置提供的操作 |
| --- | --- |
| Vim | F6 调用 ALEFix；F8 切换 Tagbar；`<leader>c` / `<leader>cc` 通过 OSCYank 复制选区/整行 |
| Yazi | `h` 上级，`l` smart-enter，`gg` / `G` 首尾，Ctrl+D/U 半页，`yy` 复制、`dd` 剪切、`p` 粘贴，`r` 重命名 |
| Yazi | `v` 选择，`.` 隐藏文件，`/` 搜索，`:` shell，`t` 新标签，`gt` / `gT` 切换标签 |
| Ghostty | Shift+Enter 发送 Ctrl+J；其余 Cmd 快捷键见[终端说明](terminals.md) |

这些按键基于安装好的 full 外部资源；语言工具还需对应项目环境。

## 验证与手动系统偏好

| 命令 | 验证范围 |
| --- | --- |
| `./scripts/test all` / `make test` | unit + static |
| `./scripts/test unit` / `./scripts/test static` | 单独选中套件 |
| `./scripts/check-linux --profile core --apt` | 在 Ubuntu 26.04 / 24.04 x86_64 检查基础工具并模拟 apt 清单；full 另查 fzf/Vim/Ctags |
| `./scripts/test cached-externals --cache /path/to/cache` | 已下载锁定资源的校验与临时目标应用 |
| `./scripts/test runtime --cache /path/to/cache` | 在上述基础上检查 Zsh/Vim/Tmux |
| `./scripts/verify-terminals` | iTerm2 JSON；macOS 上检查已安装 Ghostty 的配置、字体、主题和搜索能力 |
| `bash -n scripts/manual/macos-defaults.sh` | 只检查 Bash 入口；Python 实现也需运行 static 检查 |
| `bash scripts/manual/macos-defaults.sh --check` | 只读比较当前值、类型与期望值，不备份、不重启进程 |
| `bash scripts/manual/macos-defaults.sh --apply` | 有差异时先备份，再写入并回读验证，重启相关桌面进程 |
| `bash scripts/manual/macos-defaults.sh --restore /path/to/backup.json` | 先备份当前值，再恢复旧备份并回读验证 |

偏好入口要求 macOS 和已有 Python 3.9+（可用 `PYTHON` 指定）。执行前查看
[24 项偏好清单](../scripts/manual/macos_defaults.py)，先运行 `--check`；预览成功返回 0，
有差异也不算错误。`--apply` / `--restore` 只有回读一致才返回 0，失败返回非零。
无差异时不写入、不生成备份，也不重启进程。

每次变更前会打印 `Backup:` 路径，默认位于
`~/.local/state/dotfiles/macos-defaults/<时间与随机后缀>/backup.json`；设置了
`XDG_STATE_HOME` 时使用对应状态目录。备份目录权限为 700，文件为 600，必须留在仓库之外。
备份只包含托管键的原值、类型和存在状态；恢复时原先不存在的键会删除，其他键保持当前值。
恢复操作也会生成一份新备份，方便撤销恢复。

读取或备份失败会在写入前停止；原值不是字符串、布尔、整数或有限浮点数时也会停止。
写入失败（含 Safari 权限错误）或回读不一致会明确报错，可能已有部分偏好变更，
可用打印的备份路径手动恢复。脚本不自动回滚、不要求额外授予权限；
回读验证 defaults 中的值，界面是否采用这些键仍需实际验收。

测试入口支持 `--report-dir`（新目录）和 `PYTHON`（已有 Python 3.11+）。
测试、缓存集成、GUI 和 VM 验收的区别见[测试说明](testing.md)。
