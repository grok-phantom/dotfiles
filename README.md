# dotfiles

个人用户环境的 chezmoi source tree。`.chezmoiroot` 指向 `home/`。
机器服务、Docker 权限、防火墙、系统级代理等属于独立 infra；应用部署属于应用仓库。
这里不做服务器管理，也不自动修改登录 shell、用户组或持久权限。

## 文档导航

| 想了解什么 | 文档 |
| --- | --- |
| 配置、软件、插件与本机状态的职责边界 | [架构与维护](docs/architecture.md) |
| 仓库管理哪些功能、文件在哪里、哪些集成已退役 | [功能总览](docs/features.md) |
| 更新、软件维护、shell 和小工具怎么用 | [命令速查](docs/commands.md) |
| core/full、平台守卫、本机 data 和环境变量 | [本机配置参考](docs/configuration.md) |
| Ubuntu 26.04 x86_64 部署（兼容 24.04）、apt 与 Linux 验收 | [Linux 部署](docs/linux.md) |
| 首次使用、新 Mac 迁移、SSH、签名与代理 | [多 Mac 迁移](docs/multi-mac.md) |
| 代码目录、外置盘、仓库清单和克隆 | [Workspace](docs/workspace.md) |
| Orca 项目、worktree 与远程环境 | [Orca 使用](docs/orca.md) |
| Ghostty、快捷键和回退 | [终端](docs/terminals.md) |
| 本地测试、CI、缓存与运行时检查 | [测试说明](docs/testing.md) |
| 完整安装与系统偏好验收范围 | [macOS VM 验收计划](docs/macos-vm-acceptance.md) |
| 外部插件、字体和 Miniforge 的版本来源 | [依赖锁](locks/README.md) |
| Claude Code / Codex 共用的 skill 如何同步 | [Agent skills](docs/agent-skills.md) |
| 本地 MCP 服务（飞书、飞书项目等）的脚本和客户端登记 | [MCP 服务](docs/mcp.md) |
| 分支合并状态、worktree 和清理判断 | [分支维护](docs/branches.md) |

功能包括 Git 身份与签名、Zsh/历史/代理、Vim/Tmux/Yazi、终端与字体、
Python 工具配置、workspace、SSH、Claude/Codex 集成、
macOS 键盘和手动系统偏好。软件安装与配置应用各有独立入口，下面是日常维护流程。

## 更新入口

需要 Python 3.9+、Git、chezmoi（本次验证版本 v2.75.0）。默认只检查：

```sh
cd ~/.local/share/chezmoi
./scripts/dotfiles
./scripts/dotfiles fetch
git diff --stat HEAD..FETCH_HEAD
git diff HEAD..FETCH_HEAD
./scripts/dotfiles apply --pull
./scripts/dotfiles verify
```

`--pull` 与 `--dry-run` 不能混用：先 `fetch` 并用 `git diff HEAD..FETCH_HEAD` 审阅候选提交，再执行 `apply --pull`（快进后运行 `chezmoi apply --error-on-conflict` 与 `verify`）。若想先预览本机当前 `HEAD` 的目标差异，单独运行 `./scripts/dotfiles apply --dry-run` 或 `./scripts/dotfiles diff`。

| 阶段 | 实际行为 |
| --- | --- |
| `status`（默认） | 直接调用 `chezmoi status --exclude=scripts`，支持脏工作区查看 |
| `diff` | 直接调用 `chezmoi diff --exclude=scripts`，可能含本机私有配置，只在本机查看 |
| `fetch` | 要求 clean source，执行 `git fetch` 指定 remote/branch，不 merge、不 apply |
| `apply` | 可选 `--dry-run` / `-n` 预览，或 `--pull` 先要求 clean source 并 `git merge --ff-only FETCH_HEAD`，再执行 `chezmoi apply --exclude=scripts` 和 `verify` |
| `verify` | 调用 `chezmoi verify --exclude=scripts` 检查选中目标 |

配置更新不执行 `.chezmoiscripts`，也不调用包管理器安装/升级。
默认与原生 `chezmoi` 行为一致：尊重本机 `data.profile`（未设置回落为 `full`），并在 `full` 下管理锁定的 `.chezmoiexternal.toml`；
加 `--no-externals` 可跳过外部资源（离线/仅更新自有配置），加 `--profile core|full` 可临时覆盖。
也可使用 `make status`、`make diff`、`make apply`、`make verify`。
fetch 禁止交互认证，SSH 连接等待上限 15 秒，整体等待上限 120 秒；需要事先配置可用的凭据/agent。
`--config PATH` 默认指向 `$XDG_CONFIG_HOME/chezmoi/chezmoi.toml`（未设置时为 `~/.config/chezmoi/chezmoi.toml`）；
隔离验证可同时设置 `--repo`、`--target`、`--state`、`--cache`。
读取本地配置及执行模板仍需信任所选 source；不要在另一个更新进程或编辑器同时修改目标时 apply。

错误会显示失败阶段。默认不记录命令输出；需要排查时显式传 `--diagnostic-dir /path/to/new-dir`。
目录须新建且位于仓库外，权限 0700，日志 0600。配置/Git 命令只记录阶段、退出码与耗时，
不记录参数或渲染内容；软件入口会记录包管理器/安装器原始输出，可能含本机信息，
只在本机查看。日志不自动上传，不提交到 Git。

## Profile 和组件

| 选择 | 范围 |
| --- | --- |
| `core`（显式选择） | Git、基础 Zsh 配置、开发小工具、pip/uv 配置；不管理 OMZ/Vim/Tmux/Yazi/字体/桌面配置，不初始化 Conda |
| `full`（新初始化默认） | 保留原来的软件与完整用户环境选择；配置里启用 OMZ、Vim、Tmux、Yazi、终端、Conda 初始化及锁定外部资源 |
| `--no-externals` | 跳过 `.chezmoiexternal.toml.tmpl`（离线或仅更新自有配置） |

`scripts/dotfiles` 与原生 `chezmoi` 都尊重本机 `data.profile`（未设置回落为 `full`）；传 `--profile core|full` 可临时覆盖。
full 只选择功能，不复制身份、SSH 密钥、公司连接或其他机器的本地数据。
从 full 切回 core 会忽略对应目标，不卸载已有工具、不删除之前已生成的文件。
迁移步骤见 [多 Mac 迁移](docs/multi-mac.md)。

仅更新自有配置（跳过外部资源）或应用完整配置：

```sh
./scripts/dotfiles apply --no-externals
./scripts/dotfiles apply --dry-run
./scripts/dotfiles apply
./scripts/dotfiles verify
```

外部目录采用 `exact` 管理：归档之外的额外文件可能被删除，首次或升级锁后先用 `--dry-run` 预览。
自有 Vim 配置与 Zsh completion 位于 `~/.config/vim/`、`~/.config/zsh/completions/`，
不与 exact 外部目录重叠。Yazi 的 smart-enter 与 md-glow 由锁定归档提供，模板只在插件已安装或本次管理 externals 时启用对应条目。
ALE 从同一锁定 amix 归档单独提取到 `.vim/bundle/ale`。
Vim 的 `.vimrc` 和 Tmux 的 `.tmux.conf` 现在是可 diff 的目标；不再运行上游安装器或 `ln -sf`。
`~/.tmux.conf.local` 由仓库托管，加载上游模板后追加本地覆盖。

## 软件安装和升级：单独执行

软件命令默认只 plan；`plan`/`verify`/`audit` 允许在脏工作区只读执行，`install`/`upgrade`/`apply` 要求 clean source。
packages 和 Miniforge 只接受 full；`skills` 可在 `core` 与 `full` 下运行。
包清单来自 `packages.yaml`，不更新 dotfiles Git 分支，也不会接着应用配置。
包管理器操作针对当前主机，不是 `--target` 下的沙箱；软件入口对 package 组件拒绝其他 target。

```sh
./scripts/software packages --profile full
./scripts/software packages install --profile full --yes
./scripts/software packages upgrade --profile full --yes
./scripts/software packages verify --profile full
# Debian / Ubuntu / Pop!_OS / Raspbian：显式选择 apt
./scripts/software packages plan --profile full --manager apt
./scripts/software packages install --profile full --manager apt --yes
./scripts/software packages upgrade --profile full --manager apt --yes
```

Homebrew 必须预先安装且本机 `data.homebrew=true`；本仓库不再执行 `install/HEAD/install.sh`。
install 使用 `bundle --no-upgrade` 并关闭自动 update/cleanup；upgrade 才显式执行 `brew update`
和 `bundle --upgrade`。`--no-upgrade` 不保证依赖绝不升级：为安装缺失包，Homebrew 仍可能调整依赖。
包清单不是版本锁，也不能保证重建完全相同的系统；Brew plan 只列清单与操作类型。
默认运行不连接终端、不回显工具输出；需要管理员密码的 cask 会因此失败，此时加 `--interactive`
让 Homebrew install/upgrade 直接使用当前终端（输出显示在终端，不记录到 diagnostics）。
macOS casks 统一列在 `packages.yaml`，本机可用 `package_cask_exclude` 排除个别条目，
不会卸载现有应用。编辑器依赖与软件选择方法见 [多 Mac 迁移](docs/multi-mac.md)。
apt plan 使用当前本地索引做安装模拟，执行阶段才更新索引；需要本机 `data.sudo=true` 和可用的
非交互 `sudo -n`，或显式传 `--interactive` 在当前终端输入密码。apt 升级仅针对清单中的已安装包，不执行全系统 upgrade/full-upgrade。
操作非事务性：失败时停止后续步骤，但不声称撤销已经安装的包。

```sh
./scripts/software miniforge --profile full
./scripts/software miniforge apply --profile full --yes
# 更新已有安装前先导出环境并备份；显式允许对 base 运行锁定安装器 -u：
./scripts/software miniforge apply --profile full --yes --update-existing
./scripts/software miniforge verify --profile full
```

Miniforge 固定为 `locks/miniforge.json` 的版本，下载后必须通过锁定 SHA-256 才执行。
覆盖 macOS arm64/x86_64、Linux aarch64/x86_64；其他平台立即拒绝。
仅管理 `$HOME/opt/miniforge3`（或显式 `--target` 下的同路径）。成功后记录安装器哈希，重复运行不重装；
没有标记的旧安装需要 `--update-existing`。verify 检查标记和 conda 可运行，
不声称验证 base 中每个包。已有环境及 conda 环境内的包升级由用户另外规划；不执行 `conda init`。

## 首次使用、身份和迁移

先准备 Git、Python 3.9+、chezmoi；运行测试需 Python 3.11+。
新机先 `chezmoi init`，不加 `--apply`，再按目标平台完成预览与验收：

- [Ubuntu 26.04 x86_64](docs/linux.md)（兼容 24.04）：先 core，分别准备 apt 基线和 full 工具依赖。
- [Mac 迁移](docs/multi-mac.md)：软件、身份、签名、SSH 与本机服务分别准备。
- [本机配置](docs/configuration.md)：profile、功能开关、代理、关闭后的保留行为。
- [Workspace](docs/workspace.md)：代码目录布局、外置盘与仓库清单。

身份、凭据、主机清单、会话和代理数据留在本机，不复制另一台机器的配置。
`modify_` 目标只合并仓库拥有的字段，保留应用和用户的其他设置；
实际写入使用 `--error-on-conflict`，若遇到冲突先运行 `./scripts/dotfiles status` / `diff` 排查。

系统偏好通过 `scripts/manual/macos-defaults.sh` 手动管理。
登录 shell、Docker 组、系统服务、网络和持久权限由用户或 infra 单独管理。

## 升级锁与回退

外部锁位于 `home/.chezmoidata/external-lock.json`，每项记录上游 repo、完整 commit、URL、SHA-256。
这次归档哈希来自对固定 URL 的实际下载，Miniforge 哈希来自同版本官方 `.sha256` 发布文件。
锁定时间与方法见 [locks/README.md](locks/README.md)。更新时：核对上游变更，选择明确 commit/tag，
下载固定 URL 并独立计算/核对 SHA-256，更新锁，跑测试，在临时 home 预览，最后提交锁变更。
不再用 `master`、`latest` 或定期刷新隐式选版本；不提供无审查的“一键更新全部锁”。
固定归档若被上游重打包导致哈希变化，先停下来核对，不删除校验来绕过失败。

保留每次升级前的 source commit 和目标备份。撤销已提交变更优先用 `git revert` 产生新的向前提交，
手工保存 apply 后新增的本地更改，再重新 `apply` 和 `verify`。
`apply --pull` 只允许 fast-forward；若确需旧版测试，用独立 worktree 和临时 target。
chezmoi apply 不是全局事务；中途失败可能留下部分目标变化且 source 已 fast-forward，应检查状态后再重试。
包管理器和 Miniforge base 的回退依赖其自身机制/环境备份，不由 Git rollback 自动完成。

## 验证与边界

统一入口为 `./scripts/test all`（或 `make test`），自动选择已有 Python 3.11+；
可用 `PYTHON=/path/to/python3.13` 明确指定。入口隔离 HOME/XDG，并生成绑定提交、
平台和依赖版本的 JSON 报告，不安装软件。单元/mock、缓存集成和 CI 的区别见
[测试说明](docs/testing.md)；[macOS VM 验收计划](docs/macos-vm-acceptance.md) 已准备但尚未执行。
下面保留的是原始底层命令，推荐日常使用上述统一入口。

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
# 可选：使用事先下载且与锁一致的归档/字体缓存做完整离线集成验证
PYTHONDONTWRITEBYTECODE=1 python3 tests/check_cached_externals.py --cache /path/to/upstream-cache
bash -n scripts/manual/macos-defaults.sh
git diff --check
```

测试使用临时 Git source、target、chezmoi config/state/cache，以及 mock 网络/包管理器。
真实 chezmoi 负责模板渲染、计划和临时目标应用；没有向真实 home 应用，没有安装工具或修改系统设置。
macOS VM 可作为后续完整安装/系统偏好的隔离验证；Linux apt 和另一种 CPU 的实际运行也需对应环境。
这些尚不是已完成的生产验证，`--dry-run` 也不代表执行测试了全部脚本。

官方行为依据：

- [chezmoi update](https://www.chezmoi.io/reference/commands/update/)：默认 `pull --autostash --rebase`；`--apply=false` 仍拉取，因此本入口不用它。
- [chezmoi status](https://www.chezmoi.io/reference/commands/status/)：第一列是上次写入后目标的变化，第二列是将要应用的变化。
- [Global flags](https://www.chezmoi.io/reference/command-line-flags/global/)：dry-run 保护 destination；`refresh-externals=never` 仍会下载未缓存资源，不是离线保证。
- [External checksums](https://www.chezmoi.io/reference/special-files/chezmoiexternal-format/) 与 [Homebrew bundle](https://docs.brew.sh/Manpage#bundle-subcommand)。
- [Miniforge](https://github.com/conda-forge/miniforge)：固定版本支持范围和现有安装 `-u` 行为。

终端配置与 Ghostty 试用、验证和回退见 [terminals](docs/terminals.md)。
