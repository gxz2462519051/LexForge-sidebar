# 中文助手 · 中文侧栏工具

[English](README_EN.md) · Windows · MIT · 双平台预览版

在会话旁搜索常用指令，填写模板并发送。Antigravity 用户还可以单独启用中文标题守护。

| 工具 | Codex | Antigravity |
| --- | --- | --- |
| 快捷指令台 | 拼音搜索、收藏、自定义模板 | 侧栏面板、预设、自定义模板 |
| 中文标题守护 | 不提供 | 可选 Stop 钩子 |

打开快捷指令台，搜索“会议纪要”，填入虚构的会议要点，核对内容后发送。预览版附带八条通用模板，另可发现本机已安装的技能。两端共享本机 ~/.zh-assist/sidebar 下的指令库，请勿将此目录加入版本控制。

**隐私与权限**　指令台会读取本机技能和部分配置。发送的内容进入当前宿主会话。标题守护会在对话结束后读取本地对话内容，提取中文主题并修改符合条件的标题。新标题可能显示敏感词，屏幕共享前请检查。公开版关闭了标题日志。卸载不会撤销已经修改的标题。

## 安装

下载并解压仓库，在项目根目录使用 PowerShell 7。先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，Codex 端还需要支持 `codex plugin` 的 CLI。选择下方需要的目标，可以独立安装。

```powershell
uv python install 3.12
# Codex
./install.ps1 Codex
# Antigravity
./install.ps1 Antigravity
# 单独安装 Antigravity 标题守护（可选）
./install.ps1 Titles
```

重启宿主，在插件列表检查是否启用。Codex 需支持 MCP Apps，Antigravity 需支持本地插件。界面入口可能随宿主版本变化。若目录已存在，脚本将停止。不要强行覆盖旧版本。

## 卸载与更新

退出宿主，运行 `./uninstall.ps1 Codex` 或将参数替换为对应的安装目标。安装脚本创建的目录将转入 `~/.zh-assist/backups`，环境和用户数据保留在本机。更新时卸载旧版再安装新版。备份可能含私密信息，切勿分享。

## 开发

`antigravity/` 包含公共 Python 服务和 Antigravity 界面，`codex/` 包含 Codex 面板和适配代码。安装器为每端创建独立环境。运行 `uv run --no-project --python 3.12 tests/check.py` 检查源码、清单和模拟安装流程。

## 第三方组件

Antigravity 安装时从 npm 下载并校验 [MCP Apps SDK 2.2.0](https://www.npmjs.com/package/@modelcontextprotocol/ext-apps/v/2.2.0)（MIT）。Python 依赖由 uv.lock 固定。外部项目保留各自的许可。
拼音数据使用 pypinyin，详见[原始许可](codex/cn-quick-tray/pypinyin-LICENSE.txt)。

[安全报告](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [版本记录](CHANGELOG.md)
