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

## 飞书（lark-mcp）

`lark-mcp` 启动固定版本的 `@larksuiteoapi/lark-mcp`，以登录用户本人的身份访问飞书；
`lark-token` 负责用户令牌的登录和刷新。两者都由 data `lark_op_item` 开启，见
[配置](configuration.md#mcp)。

| 预设 | 内容 |
| --- | --- |
| `readonly`（默认） | 读消息、搜索、文档、知识库、多维表格、日历、任务和评论 |
| `readwrite` | 另加写消息、文档、知识库、多维表格记录、日程、任务和评论；没有删除类工具 |

预设就是权限边界：令牌本身的 scope 往往比预设宽，客户端只能调用预设里的工具。
新客户端先用 `readonly`，确实需要写再换。

每台机器第一次使用：

```sh
lark-token login     # 打开输出的链接授权；远程主机经 ssh -L 3000:localhost:3000 <host> 打开
lark-token access    # 能打印令牌即可
```

令牌存在 `~/.local/state/lark/token.json`，**每台机器各自登录，不要复制**：飞书每次刷新都会轮换
refresh token，两台机器共用一份会互相顶掉。refresh token 约一周过期，所以要么经常使用，要么用定时任务
每天跑一次 `lark-token access`。

登记到客户端（命令都写绝对路径）：

| 客户端 | 登记方式 |
| --- | --- |
| Gemini 桌面 App | 设置自定义关联应用 → 本地 MCP，命令填 `/Users/<you>/bin/lark-mcp`；不勾 Allow full file access |
| Claude Code | `claude mcp add -s user lark -- ~/bin/lark-mcp` |
| Codex | `codex mcp add lark -- ~/bin/lark-mcp` |
| 其他 MCP 客户端 | command 为 `~/bin/lark-mcp`，需要写时 args 为 `["--preset", "readwrite"]` |

## 飞书项目（lark-project-mcp）

`lark-project-mcp` 启动飞书项目官方的 `@lark-project/mcp`，以令牌所属用户的身份访问飞书项目。
由 data `lark_project_op_ref` 开启，见[配置](configuration.md#mcp)。

- 用户令牌在飞书项目里生成后存进 1Password，脚本每次启动时读取；没有本地令牌文件，多台机器共用同一个令牌
  不会互相影响。令牌失效时在飞书项目里重新生成，更新 1Password 即可。
- 工具由官方服务器决定，没有本地白名单。写操作（建工作项、流转状态、改字段、评论）的约束要靠客户端
  或 agent 自己的规则。

| 客户端 | 登记方式 |
| --- | --- |
| Gemini 桌面 App | 本地 MCP，命令填 `/Users/<you>/bin/lark-project-mcp` |
| Claude Code | `claude mcp add -s user lark-project -- ~/bin/lark-project-mcp` |
| Codex | `codex mcp add lark-project -- ~/bin/lark-project-mcp` |
