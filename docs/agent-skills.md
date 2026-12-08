# Agent skills

Claude Code 和 Codex 共用一份 skill：正本在 `~/.agents/skills/<name>`（Codex 直接读取），
`~/.claude/skills/<name>` 是指向正本的相对软链接。

每台机器装哪些 skill，由 [`home/.chezmoidata/skills.yaml`](../home/.chezmoidata/skills.yaml)
这一份清单决定。原则：**能用上游原版就用上游原版，只有自写或改到面目全非的才放进仓库**；
各 skill 之间的分工写在 agent 的全局规则里，不靠改 skill 本身的描述。

## 清单的几类

| 类别 | 来源 | 谁来更新 |
| --- | --- | --- |
| `local` | [`home/dot_agents/skills/`](../home/dot_agents/skills)，随 chezmoi apply 同步 | 改仓库 |
| `upstream` | 官方安装器 `npx skills`，记录在 `~/.agents/.skill-lock.json` | `skills upgrade` |
| `external` | Orca、Codex `skill-installer` 等工具自带 | 各自的工具 |
| `kept` | 手动装、找不到上游的，以及不宜进公开仓库的个人 skill；只在原机器上，不同步 | 手动 |
| `codex_only` | 只给 Codex；Claude Code 自带同类 skill，所以不链接进 `~/.claude/skills`。可以同时是 `local`（如 code-simplify） | 随来源 |
| `retired` | 已弃用；`skills install` 把残留移进备份目录 | — |

`upstream` 的条目可以用 `requires: <命令>` 限定只在装了该命令的机器上安装（如 `asc`、`lark-cli`），
用 `os: darwin|linux` 限定平台。不写主机名：清单在公开仓库里，只写 skill 名和上游仓库名。

## 命令

```sh
./scripts/software skills plan            # 看 install 会清理什么、安装什么，不改动
./scripts/software skills install --yes   # 清理 retired/codex_only，装齐 upstream，再校验
./scripts/software skills upgrade --yes   # 用官方安装器更新所有 upstream skill
./scripts/software skills verify          # 有缺失、残留或断链时返回非零
./scripts/software skills audit           # verify 的内容，加上清单外的 skill 和描述相近的 skill
```

`install` 不直接删除任何目录：retired 的副本、以及会挡住上游安装的旧副本（例如原先由仓库管理的版本），
都移到 `~/.local/state/dotfiles/skills-backup/<时间>/`；软链接直接解除。安装器版本固定在清单的
`cli` 字段，升级它也走普通的代码审查。

`audit` 的三类输出：

- **问题**（同 verify）：清单要求的 skill 缺失或没链接给 Claude、retired 仍在、codex_only 被链接给 Claude、断开的软链接。
- **unmanaged**：装了但清单里没有的 skill，通常是手动装的或旧同步留下的。要么写进清单，要么加进 `retired`。
- **similar**：描述最相近的几对 skill（TF-IDF 余弦，阈值 0.25），只是提示，需要人判断是否定位重复。
  同一上游家族（`lark-*`、`asc-*` 等）内部不比较。Claude Code 和 Codex 的内置 skill 不是文件，比不到，
  评审时另外对照它们自带的 `simplify`、`code-review` 等。

## 仓库里的 skill

| Skill | 来历 |
| --- | --- |
| ppt-style-director、product-architecture-coach | 自写 |
| architecture-critic | 由 anthropics/claude-plugins-official 的 agent 改成 skill（Apache-2.0）；上游是 Claude 插件 agent，Codex 用不了 |
| code-simplify | 参考 anthropics/claude-plugins-official 的 code-simplifier 重写（Apache-2.0）；只给 Codex，Claude Code 用自带的 `simplify` |
| systematic-debugging | 从 obra/superpowers 精简重写（MIT） |

这几个都按自写维护，不再跟踪上游；`SOURCE.json` 只保留出处和许可证。

改动流程：在 `~/.agents/skills` 改好并审阅后，用 `chezmoi re-add` 写回 source，再正常提交、plan/apply。
新增 skill：放进 `home/dot_agents/skills/<name>`，添加内容为 `../../.agents/skills/<name>` 的
`home/private_dot_claude/skills/symlink_<name>`（只给 Codex 的不加），再把名字加进清单的 `local`。
只放可公开再分发、不含个人路径的 skill。

## 手动用官方安装器时

`skills install` 已经按清单处理参数。手动运行 `npx skills add` 时注意：始终加 `-a codex claude-code`，
只装给这两个 agent，否则 CLI 会沿用上次选过的 agent 列表，给 Cursor、Gemini 等各建一份 `~/.<agent>/skills`；
`-a` 会吞掉后面所有不以 `-` 开头的参数，所以仓库名要写在它前面。装完记得把它写进清单，否则 audit 会报 unmanaged。

## 不在这里管理

- Claude.ai 账号同步的 skill（在 `~/.claude/skills/synced/`）。
- 带个人路径或工作内容的 skill：留在本机，名字写进清单的 `kept`，内容不进仓库。

## Matt Pocock 插件（Codex）

[`home/dot_agents/skill-sources/mattpocock/`](../home/dot_agents/skill-sources/mattpocock) 是
mattpocock/skills 1.3.1 的本地改编版（MIT，见其 SOURCE.json），作为 Codex 本地 marketplace
`dotfiles-local` 提供插件 `mattpocock-skills`。chezmoi 只同步插件源文件；在 Codex 里注册
marketplace、安装插件仍用 Codex 自己的命令，这样配置和插件缓存才能保持一致。
它还没有并入上面的清单。

每台使用该插件的主机分别注册，前提是该平台的 Codex CLI 提供相应命令。apply 只同步源码：

```sh
codex plugin marketplace list            # 找出 source 指向 ~/.agents/skill-sources/mattpocock 的旧名称
codex plugin remove mattpocock-skills@<旧名称>
codex plugin marketplace remove <旧名称>
codex plugin marketplace add ~/.agents/skill-sources/mattpocock
codex plugin add mattpocock-skills@dotfiles-local
```

从没注册过的 Mac 只需要最后两行。插件源有更新时，重新运行 `codex plugin add mattpocock-skills@dotfiles-local` 刷新缓存。
