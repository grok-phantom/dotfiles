# MCP 服务

本地 MCP（客户端用一条命令启动、走 stdio 的服务器）和 skill 一样属于每台机器的 agent 环境，
由这个仓库统一维护启动脚本，各客户端只引用脚本路径。和 skill 的分工见 [Agent skills](agent-skills.md)：
skill 教 agent 怎么做，MCP 给没有 shell 的客户端（如 Gemini 桌面 App）提供能力，并用工具白名单
做硬性的权限边界。

约定：

- 每个 MCP 一个 `~/bin/<name>-mcp` 之类的包装脚本，负责固定版本、补全 PATH（GUI App 启动的进程
  PATH 很短）、从 1Password 读取密钥，再 `exec` 真正的服务器。stdout 只留给 MCP 协议，提示一律写 stderr。
- 密钥只用 `op://` 引用，写在本机 chezmoi data 里，不进仓库。
- 按机器开启：data 里没有对应键时，脚本不会被部署。
- 客户端里的登记（GUI 表单、`claude mcp add`、`codex mcp add`、`~/.gemini/settings.json`）各机自己做，
  命令写包装脚本的绝对路径。

## 1Password 服务账号

`op` 默认经 1Password 桌面 App 授权：每次读取都可能弹窗，而 GUI App（如 Gemini）拉起的进程、定时任务和
SSH 会话根本连不上桌面 App，报 `1Password CLI couldn't connect to the 1Password desktop app`。所以 MCP
包装脚本读密钥时用 `op-automation op`：它以服务账号身份运行命令，不经过桌面 App。服务账号只应能读专门给
自动化用的 vault，MCP 需要的凭据放在那里。

`op-automation` 按顺序找令牌：已设置的 `OP_SERVICE_ACCOUNT_TOKEN`；`~/.config/op/service-account.cred`
（systemd-creds 加密，`systemd-creds --user` 要 systemd 256 起，Ubuntu 24.04 自带的 255 不行）；
`~/.config/op/service-account-token`（明文文件，必须 0600：macOS，以及 systemd 256 之前的 Linux，
如 Ubuntu 24.04）。

准备或轮换都用 `op-automation-store`，在终端里运行（它用你自己的 `op` 登录读服务账号条目）：

```sh
op-automation-store 'op://<vault>/<service account item>/credential'          # 自动选：支持 --user 用 .cred，否则用 0600 文件
op-automation-store --file 'op://<vault>/<service account item>/credential'   # 指定明文文件（macOS、Ubuntu 24.04）
op-automation-store --cred 'op://<vault>/<service account item>/credential'   # 指定加密凭据（systemd 256+）
```

它先建好 0700 的 `~/.config/op`，在同一目录建私有临时文件；`op read` 成功且非空（`--cred` 还要加密成功、
输出非空）后才 `mv` 原子替换，新文件 0600。任何一步失败都退出，旧文件的内容和权限不变，临时文件删除。
不要用 `> 文件` 直接重定向 `op read`：shell 会先截断旧文件，读取失败就只剩空文件。

再把 data `lark_op_command` 设为 `op-automation op`，`chezmoi apply`。验证：
`op-automation op whoami` 应显示 `SERVICE_ACCOUNT`。

## 飞书（lark-mcp）

`lark-mcp` 启动固定版本的 `@larksuiteoapi/lark-mcp`，`readonly` 和 `readwrite` 以登录用户本人的身份访问飞书
（`--token-mode user_access_token`，不会退回应用身份），`full` 见下表；`lark-token` 负责用户令牌的登录和刷新。
两者都由 data `lark_op_item` 开启，见[配置](configuration.md#mcp)。

| 预设 | 内容 |
| --- | --- |
| `readonly`（默认） | 读群和群成员、搜索消息和云文档，读文档、知识库、多维表格、日历、任务和评论 |
| `readwrite` | `readonly` 的全部工具，另加新建和编辑文档（编辑可删改文档里的块和表格行列）、导入 Markdown、新建知识库节点、新建多维表格和表格、新增和更新记录、新建和修改日程、新建和修改任务（含添加成员和提醒）、评论文档和任务。不能分享或改协作者权限，也没有删除文件、记录、日程或任务的工具 |
| `full` | 给受信任的无人值守 agent。沿用上游的预设组合（`preset.default` 等）加文档、知识库、多维表格、日历、任务的读写，包括读和发消息、建群、给文档加协作者。用上游的 `auto` 身份模式，**多数工具默认以应用身份执行**，见下文 [`full` 的调用身份](#full-的调用身份)。没有删除文件、记录、日程、任务或协作者的独立工具，但和 `readwrite` 一样，编辑可删改文档里的块和表格行列。登录要求同 `readonly` |

- 预设就是权限边界：`lark-mcp` 只接受 `--preset`，其他参数一律拒绝，客户端配置改不了工具白名单。
- lark-mcp 0.5.1 把读消息（`im.v1.message.list/get`）和发消息工具只标为应用身份，用户身份模式下会被丢弃，`readonly` 和 `readwrite` 都没有；要读消息只能用 `full`。
- App Secret 和用户令牌通过环境变量交给上游，不出现在命令行参数里。

### `full` 的调用身份

`auto` 模式下，上游每次调用都按参数 `useUAT` 选身份，省略即为 `false`，也就是应用身份；用户令牌只在
`useUAT: true` 时使用。`full` 去重后 45 个工具（lark-mcp 0.5.1）分三类：

- **双身份工具（36 个）省略 `useUAT` 时以应用身份执行**，包括文档、知识库、多维表格、日历、任务的写入，以及
  给文档加协作者（`drive.v1.permissionMember.create`，可授予 `full_access`）。这时能做什么取决于飞书应用的 scope、
  机器人所在的群和资源本身的权限，不受用户令牌只读 scope 和用户本人可见范围的限制。要以用户身份调用，须显式
  传 `useUAT: true`，能否写入取决于用户令牌实际授予的 scope：`full` 只要求 `readonly` 的授权，只这样登录时写入类
  工具带 `useUAT: true` 会因授权不足报错；之前用 `readwrite` 登录过的机器，令牌带写入 scope，同样的调用会以用户
  身份写成。上游不会在报错后改用应用身份重试。
- **仅用户工具（4 个）必须传 `useUAT: true`**：`docx.builtin.search`、`wiki.v1.node.search`、
  `search.v2.message.create`、`task.v2.task.list`。省略时上游按应用身份调用，不把用户令牌交给处理器，调用会失败
  （如 `docx.builtin.search` 返回“当前未配置 userAccessToken”），哪怕 `lark-mcp` 已经导出了有效的用户令牌。
- **仅应用工具（5 个）的参数里没有 `useUAT`**，总以应用身份执行：`im.v1.message.list`、`im.v1.message.get`、
  `im.v1.message.create`、`im.v1.chat.create`、`contact.v3.user.batchGetId`。

给无人值守 agent 的提示词或配置里写明这条规则。客户端看到的工具名把点换成下划线（上游默认的 snake 命名，如
`docx_builtin_search`）。调用示例（参数结构以客户端里列出的工具描述为准）：

```jsonc
// 仅用户工具：必须带 useUAT
{"name": "docx_builtin_search", "arguments": {"data": {"search_key": "周报"}, "useUAT": true}}
// 双身份工具：以用户身份读；省略 useUAT 就是以应用身份读
{"name": "docx_v1_document_rawContent", "arguments": {"path": {"document_id": "<document_id>"}, "useUAT": true}}
// 仅应用工具：没有 useUAT
{"name": "im_v1_message_list", "arguments": {"params": {"container_id_type": "chat", "container_id": "<chat_id>"}}}
```

现有预设都没有服务端强制的混合身份：`readonly` 和 `readwrite` 固定用户身份，但没有读、发消息的工具；`full`
有消息工具，但其余工具用哪个身份只看每次调用是否带 `useUAT: true`。在 `full` 里约定支持用户身份的工具都带
`useUAT: true`，只是客户端约定，不是身份隔离保证：漏传或被改动的调用仍会以应用身份执行。

每台机器第一次使用：

```sh
lark-token login                     # 打开输出的链接授权 readonly；远程主机经 ssh -L 3000:localhost:3000 <host> 打开
lark-token login --preset readwrite  # 需要写时改用这条；readwrite 的授权同时满足 readonly
lark-token access >/dev/null         # 成功即可，stderr 会显示令牌有效期
```

登录只申请所选预设需要的 scope（列表在 `lark-token` 里，按工具在飞书开放平台文档中的权限要求取最窄的一项），
飞书应用要先在开发者后台开通这些权限。从 `readonly` 换到 `readwrite` 时，`lark-mcp --preset readwrite`
会因授权不足拒绝启动并提示，重新跑一次 `lark-token login --preset readwrite` 即可。

令牌存在 `~/.local/state/lark/token.json`，**每台机器各自登录，不要复制**：飞书每次刷新都会轮换
refresh token，两台机器共用一份会互相顶掉。同一台机器上的多个客户端同时启动时，`lark-token` 用文件锁
串行刷新并在锁内重读，不会重复消耗同一个 refresh token。

有效期和恢复：

- 以下只针对用户身份的调用；`full` 里以应用身份执行的调用不使用用户令牌，不受它过期影响。
- access token 约 2 小时。上游拿到的是固定令牌，运行中不会刷新，所以 `lark-mcp` 启动时保证至少还剩 1 小时，
  不够就先刷新。长驻客户端（如 Gemini 桌面 App）超过有效期后，调用会返回
  `user_access_token is invalid or expired`；在客户端里重启或重连这个 MCP 服务器即可（Claude Code 用
  `/mcp` 重连，Codex 开新会话，Gemini App 重启），启动时会自动刷新，不需要重新登录。
- refresh token 约一周过期，过期后只能重新 `lark-token login`。不常用的机器可以每天跑一次
  `lark-token refresh`：它只刷新，不在 stdout 输出令牌，适合定时任务，自带 Homebrew 的 PATH。

登记到客户端（命令都写绝对路径，客户端直接执行，不展开 `~`）：

| 客户端 | 登记方式 |
| --- | --- |
| Gemini 桌面 App | 设置自定义关联应用 → 本地 MCP，命令填 `/Users/<you>/bin/lark-mcp`；不勾 Allow full file access |
| Claude Code | `claude mcp add -s user lark -- "$HOME/bin/lark-mcp"` |
| Codex | `codex mcp add lark -- "$HOME/bin/lark-mcp"` |
| 其他 MCP 客户端 | command 为 `/Users/<you>/bin/lark-mcp`（Linux 为 `/home/<you>/bin/lark-mcp`），需要写时 args 为 `["--preset", "readwrite"]`，无人值守 agent 为 `["--preset", "full"]` |

## 飞书项目（lark-project-mcp）

`lark-project-mcp` 启动飞书项目官方的 `@lark-project/mcp`，以令牌所属用户的身份访问飞书项目。
由 data `lark_project_op_ref` 开启，见[配置](configuration.md#mcp)。

- 用户令牌在飞书项目里生成后存进 1Password，脚本每次启动时读取；没有本地令牌文件，多台机器共用同一个令牌
  不会互相影响。令牌失效时在飞书项目里重新生成，更新 1Password 即可。
- 包装脚本不接受任何参数：上游的 `--debug` 会把带令牌的请求头写进权限 0644 的日志。
  上游进入 stdio 后会在 stderr 打一条 `[ERROR] MCP Server running on stdio`，那是正常启动，不是错误。
- 工具由官方服务器决定，没有本地白名单。写操作（建工作项、流转状态、改字段、评论）的约束要靠客户端
  或 agent 自己的规则。

| 客户端 | 登记方式 |
| --- | --- |
| Gemini 桌面 App | 本地 MCP，命令填 `/Users/<you>/bin/lark-project-mcp` |
| Claude Code | `claude mcp add -s user lark-project -- "$HOME/bin/lark-project-mcp"` |
| Codex | `codex mcp add lark-project -- "$HOME/bin/lark-project-mcp"` |
