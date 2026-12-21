![LexForge · 法律工作台](docs/cover.png)

法律工作台支持常用排序、显示密度、最近记录管理和原位填参。搜索框用 ↑ ↓ 选择，Enter 预览，Ctrl+D 收藏或取消，Esc 清空搜索。

Windows 测试版，请先退出宿主并备份。安装下方依赖后双击 Setup.cmd，默认只检查。命令行使用 ./install.ps1 Codex -Check 检查，换成 -Upgrade 升级受管副本。可替换为 Antigravity。失败时尝试恢复，旧环境和暂存目录保留在本机。界面偏好按宿主分别存于 ~/.zh-assist/settings，备份和日志请勿分享。部分配图沿用旧版，真实宿主待验收。

**v0.5.0-beta.1**　·　[安装指南](#安装)　·　[54 个法律模板](docs/catalog.md)　·　[界面预览](#界面预览)　·　[English](README_EN.md)

> **只读 MCP 实测通过**　WorkBuddy 5.13.1 内置引擎 · DeepSeek Harness 0.3.0-rc.4 headless
>
> 两端均已核对 54 条模板索引、1 份合同模板全文和 26 条工具目录。测试使用本机模拟模型，未验证桌面界面或真实模型。[查看独立接入示例与测试记录](examples/readonly-mcp/)，v0.4.0 图形版安装包不含此组件。

## 从一条验收条款开始

> 设备交付后，买方应在十日内验收。

如果你代表买方，验收标准在哪里？设备不合格时，买方如何通知、要求整改？用 **合同深度审查** 把这些问题写进指令，再交给当前会话。

1. 在侧栏搜索「合同深度审查」，将审查立场设为乙方。本例假设乙方是买方。
2. 选「买卖合同」，填入上方虚构条款，重点填写「验收标准、异议期限、整改责任」。
3. 勾选「风险分级」和「替换措辞」，预览完整指令。你可以先复制，或在宿主支持时确认发送。

![填写审查立场、合同类型和输出栏目](docs/contract.png)

## 其他常用任务

| 手头的工作 | 可以先打开 | 人工复核重点 |
|---|---|---|
| 对方发来一版修订稿 | [合同版本对比](docs/catalog.md#合同审查) | 条号、附件和交叉引用有无遗漏 |
| 准备庭前材料 | [证据目录](docs/catalog.md#证据管理) | 每份证据对应的事实和证明目的 |
| 检查意见书的依据 | [法条逐字核验](docs/catalog.md#法律核验) | 条文原文、适用版本与核查日期 |

九类任务各有六个模板。模板用于组织指令，不能自动确认法条效力、案例真实性、金额或期限。

## 安装

解压本测试包后在项目根目录打开 PowerShell 7。先安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，运行 `uv python install 3.12`。按使用的宿主选择一行执行。

| 宿主 | 安装命令 | 需要的功能 |
|---|---|---|
| Codex | `./install.ps1 Codex` | 支持 MCP Apps 和 `codex plugin` 的 CLI |
| Antigravity | `./install.ps1 Antigravity` | 支持本地插件 |

安装后重启宿主，在插件列表检查是否启用。


## 界面预览

以下截图使用模拟宿主和公开或虚构示例。展开查看对应操作。

<details>
<summary>对比 Codex 与 Antigravity 侧栏</summary>

| Codex | Antigravity |
|:--:|:--:|
| ![Codex](docs/codex.png) | ![Antigravity](docs/antigravity.png) |

</details>

<details>
<summary>配置三个快捷入口</summary>

窄栏保留双行指令、常用、我的、技能和分类。搜索时收起快捷入口和最近使用。点击指令标题或最近记录先预览，填参后可复制，发送和挂载取决于宿主能力。Codex 另有「仅参考」入口。

在底部打开「工作台设置」，为左、中、右三个位置分别选择指令或恢复默认。默认入口按当前会话生成审查、检索或起草指令。首次载入尝试迁移当前宿主可读取的旧入口 ID。偏好服务不可用时会显示提示，本次修改仅在当前面板生效。

| 快速审查 | 工作台设置 |
|:--:|:--:|
| ![快速审查](docs/quick.png) | ![工作台设置](docs/pins.png) |

![原位填参](docs/inline.png)

</details>

<details>
<summary>核对引文与法条</summary>

点击“引文清单”，粘贴脱敏文本或试用虚构示例。核对原文后填写来源、版本或裁判日期，以及核查日期。可生成不含周边段落的清单，关闭即清空。只识别常见格式，简称、跨行引用和条号范围请手动检查。机器不判定效力或真实性。

| 引文清单 | 核验模板 |
|:--:|:--:|
| ![引文清单](docs/feature.png) | ![核验模板](docs/verify.png) |

</details>

<details>
<summary>自定义指令与发送前检查</summary>

| 创建指令 | 保密提示 |
|:--:|:--:|
| ![创建指令](docs/custom.png) | ![保密提示](docs/privacy.png) |

</details>

<details>
<summary>查看宽屏界面</summary>

![LexForge](docs/preview.png)

</details>

## 隐私与使用边界

**数据边界**　保密模式默认开启，对发送、填入宿主和复制的文本进行格式检查。自定义模板会保存在本机，避免填入真实案情。两端共享 `~/.zh-assist/sidebar`。新近使用记录只保存指令标识和时间，不写入正文。清空记录不会删除宿主会话、备份和剪贴板。

**使用前请脱敏**　规则仅识别部分手机号、证件号、长账号、邮箱、密钥和案号格式，可能漏报或误报。无法检查附件、全部姓名或企业名称，也无法限制宿主模型后续联网。输出仅供辅助，使用者须复核并遵守保密义务。

## 卸载与更新

退出宿主，运行 `./uninstall.ps1 Codex` 或将参数替换为对应的安装目标。安装脚本创建的目录将转入 `~/.zh-assist/backups`，环境和用户数据保留在本机。更新时使用 -Upgrade。备份可能含私密信息，切勿分享。

## 开发

`antigravity/` 包含公共 Python 服务和 Antigravity 界面，`codex/` 包含 Codex 面板和适配代码。安装器为每端创建独立环境。运行 `uv run --no-project --python 3.12 tests/check.py` 检查源码、清单和模拟安装流程。

## 第三方组件

Antigravity 安装时从 npm 下载并校验 [MCP Apps SDK 2.2.0](https://www.npmjs.com/package/@modelcontextprotocol/ext-apps/v/2.2.0)（MIT）。Python 依赖由 uv.lock 固定。外部项目保留各自的许可。
拼音数据使用 pypinyin，详见[原始许可](codex/cn-quick-tray/pypinyin-LICENSE.txt)。

[安全报告](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [版本记录](CHANGELOG.md) · [参考项目](docs/references.md) · [MIT](LICENSE)

---

配套项目　[LexForge · 中文法律插件市场](https://github.com/gxz2462519051/LexForge-market)　查找法律技能与 MCP 服务。
