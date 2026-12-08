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

验证：`op-automation op whoami` 应显示 `SERVICE_ACCOUNT`。

## 飞书和飞书项目

不再在各机器上部署本地包装脚本：飞书和飞书项目都由一台常驻 Linux 服务器（下文写作 `<server>`）上的 `lark-cli-mcp` 提供（源码和说明在 infra 仓库
`hosts/<server>/lark/`，README 的「飞书 CLI MCP」一节）。凭据、令牌续期和登录都只在这台服务器上，客户端用 SSH 按会话启动：

```sh
/usr/bin/ssh -T -o BatchMode=yes -o ConnectTimeout=10 <server> /usr/local/libexec/lark-cli-mcp --backend lark
/usr/bin/ssh -T -o BatchMode=yes -o ConnectTimeout=10 <server> /usr/local/libexec/lark-cli-mcp --backend project
```

两个后端分开登记（`lark`：飞书文档、知识库、消息、邮件、日历、任务等，经官方 `lark-cli`；`project`：转发飞书项目官方远程 MCP）。
服务器本机的客户端（如 Orca 的 Work bot）直接用 `/usr/local/libexec/lark-cli-mcp --backend …`，不经 SSH。

| 客户端 | 登记方式 |
| --- | --- |
| Gemini 桌面 App | 本地 MCP，命令填 `/usr/bin/ssh`，参数为上面 `ssh` 之后的部分 |
| Claude Code | `claude mcp add -s user feishu -- /usr/bin/ssh -T -o BatchMode=yes <server> /usr/local/libexec/lark-cli-mcp --backend lark` |
| Codex | `codex mcp add feishu -- /usr/bin/ssh -T -o BatchMode=yes <server> /usr/local/libexec/lark-cli-mcp --backend lark` |

2026-12 以前的 `~/bin/lark-mcp`、`lark-token`、`lark-project-mcp` 已删除，`chezmoi apply` 会经 `.chezmoiremove` 清掉它们；
本机 chezmoi 配置里的 `lark_op_item`、`lark_op_command`、`lark_project_op_ref` 不再使用，可以删掉。
