# 架构与维护

本仓库管理用户环境。配置、软件安装和本机运行状态分别维护。

| 范围 | 入口或位置 | 职责 |
| --- | --- | --- |
| 配置正本 | `home/` | chezmoi 目标、模板、用户命令；保留平台与 profile 守卫 |
| 配置更新 | `scripts/dotfiles` | 原生 `chezmoi` 的薄封装（`status` / `diff` / `fetch` / `apply` / `verify`） |
| 软件维护 | `scripts/software` | packages、Miniforge、skills；默认 plan，写入须显式执行 |
| 共用实现 | `scripts/dotfiles_lib/` | 子进程与诊断、平台检查、skills 管理 |
| Linux 部署检查 | `scripts/check-linux` | Ubuntu 26.04（兼容 24.04）x86_64 的前置工具、full 版本要求与只读 apt 模拟 |
| 手动操作 | `scripts/manual/` | macOS 系统偏好脚本 |
| 本机状态 | 目标机器 | 身份、凭据、主机清单、会话、日志、索引和插件注册表 |

配置 apply 不调用包管理器、插件安装器或重启服务。
外部归档和 Miniforge 各保留适合其安装器的锁格式。
Homebrew/apt 清单只选择软件，不保证相同版本。

## 共享配置的所有权

`modify_` 模板（目前仅 `~/.claude/settings.json`）只修改明确归仓库管理的字段，
保留其他字段。无变化时保留原文；发生变化时以带换行符的格式化 JSON 写回，
并在 `env` 清空时移除空对象。如果已有手工 `GIT_CONFIG_*` 条目，`automation_git=true`
会直接报错而非覆盖。

## 本机选择与恢复

保留 core/full 两档；其余功能由本机开关逐项启用。
开关定义、初始化保留和关闭行为见[本机配置](configuration.md)。
软件安装失败会保留已完成的步骤，不声称事务回滚。
发现本地文件差异或冲突时先用 `chezmoi diff` 检查，不自动覆盖。

## 维护入口的验证

提交前运行 `./scripts/test all`。新增维护行为应使用临时目录和替身命令验证失败路径。
修改模板需验证已有配置保留、重复应用和关闭行为。
Linux 路径与 macOS 专用目标使用隔离渲染回归；Ubuntu CI 再执行 apt 依赖模拟。
