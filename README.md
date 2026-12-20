# LexForge · 法律工作台

[English](README_EN.md) · Windows · Codex / Antigravity · MIT · v0.3.0 预览版

从合同条款到证据目录，选择一项任务，填写脱敏材料，检查完整指令，再交给当前会话。

![LexForge 法律工作台与常用指令](docs/preview.png)

*Codex 面板在模拟宿主中运行，使用公开目录或虚构示例。点击图片可查看大图。*

| **填写合同审查表单** | **查看核验模板** |
|:--|:--|
| ![填写合同审查表单](docs/contract.png) | ![查看核验模板](docs/verify.png) |

| **创建带变量的自定义指令** | **发送前检查敏感文本** |
|:--|:--|
| ![创建带变量的自定义指令](docs/custom.png) | ![发送前检查敏感文本](docs/privacy.png) |

### 本版新增 · 本地引文核对

点击“引文清单”，粘贴脱敏文本或试用虚构示例。核对原文后填写来源、版本或裁判日期，以及核查日期。可生成不含周边段落的清单，关闭即清空。只识别常见格式，简称、跨行引用和条号范围请手动检查。机器不判定效力或真实性。

![功能示例](docs/feature.png)

[参考项目与实现范围](docs/references.md)

### 从一个虚构合同开始

1. 搜索“合同深度审查”，选择乙方、买卖合同和审慎立场。
2. 输入“设备交付后，买方应在十日内验收。合同未约定验收标准。”
3. 选择风险分级、核对依据、替换措辞或谈判建议，检查生成的指令，确认后发送。

| 工作场景 | 模板示例 |
| --- | --- |
| 合同审查、法律文书、证据管理 | 付款与验收、答辩状、证据矛盾排查 |
| 法律检索、学术研究、法律核验 | 类案检索方案、脚注校对、事实依据矩阵 |
| 企业尽调、法律计算、隐私保护 | 股权沿革、逾期利息试算、最小披露清单 |

每类 6 项，共 54 个模板。核验提示要求模型把材料记载、推断和未核实结论分开，并提供原文位置及核查日期。模板不会自动查询权威数据库或执行确定性计算。请独立核对引文、金额和期限。

**数据边界**　保密模式默认开启，对发送、填入宿主和复制的文本进行格式检查。自定义模板会保存在本机，避免填入真实案情。两端共享 `~/.zh-assist/sidebar`。新近使用记录只保存指令标识和时间，不写入正文。清空记录不会删除宿主会话、备份和剪贴板。

**可选组件**　Antigravity 中文标题守护会在对话结束后读取本地对话并修改标题。即使关闭标题日志，新标题也可能暴露主题。敏感案件建议不安装。卸载不会恢复旧标题。

**使用前请脱敏**　规则仅识别部分手机号、证件号、长账号、邮箱、密钥和案号格式，可能漏报或误报。无法检查附件、全部姓名或企业名称，也无法限制宿主模型后续联网。输出仅供辅助，使用者须复核并遵守保密义务。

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


从旧版升级前请先备份。沿用旧版的内部标识和数据目录以兼容已有配置。使用原安装包的卸载脚本停用旧版后，再运行本版安装脚本。
