# LexForge 只读 MCP 兼容性试验

适用于愿意手动测试的 WorkBuddy 与 DeepSeek Harness 用户。已在 Windows 上使用 WorkBuddy 5.13.1 内置引擎（@genie/agent-cli 2.185.0）和 DeepSeek Harness 0.3.0-rc.4 headless 实测下方三个工具。采用本机模拟模型端点，未验证真实云模型、桌面按钮或原生面板。配置依据核对日期为 2026-12-21。无需安装 Codex 或 Antigravity 插件。

服务提供 54 个空白模板和 26 个第三方目录条目。仅返回文本，不显示原生侧栏，不向对话写入草稿，不安装插件，不读个人库。宿主仍可能将对话发给模型，测试时不要提供真实材料。此版本没有图形面板的保密检查。不要将双平台正式版的管理接口当作普通工具导入。

从本目录下载 [lexforge.py](lexforge.py) 和 [public.json](public.json)，将两个文件放入同一目录。服务启动时只加载这份公开数据快照。以下示例假设目录是 D:/LexForge 和 Python 3.12 可通过 python 命令启动。请根据实际位置修改路径，路径含空格也应作为单个参数传递。若宿主找不到 python，改用解释器的绝对路径。

## WorkBuddy

按[官方 MCP 指南](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/MCP-Guide)进入插件 → MCP 服务器 → 配置 MCP，优先使用测试项目。已有配置时仅把 lexforge 这一项合并到 mcpServers 中，保留其他条目。

```json
{"mcpServers":{"lexforge":{"command":"python","args":["-I","-B","D:/LexForge/lexforge.py"]}}}
```

## DeepSeek Harness

参考[官方 MCP 客户端](https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/mcp/mcp-client/README.zh.md)和[官方 overlay 用法](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/user/guide/mcp-memory.zh.md)。使用已提供 MCP 客户端插件的版本。将下方内容另存为 lexforge.cordis.yml，使用下列命令启动。headless 已测试，web 启动方式参见官方文档，尚未实测。请先按宿主说明配置模型。真实模型可能计费。

```powershell
dsh headless --patch D:/LexForge/lexforge.cordis.yml "请调用 lexforge 的 list_templates 工具列出合同模板"
```

```yaml
- insert:
    - id: mcp-lexforge
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: lexforge
        transport: stdio
        command: python
        args: ['-I', '-B', 'D:/LexForge/lexforge.py']
```

## 本次验收范围

2026-12-21 在 Windows 上使用 Python 3.12、Node.js 24 和本地标准输入输出连接。WorkBuddy 通过随桌面版提供的命令行引擎发现并按需调用工具，DeepSeek Harness 使用 headless 与 Cordis 补丁。两个进程都使用独立测试配置，模型响应由本机测试端点提供。

| 工具 | 校验方式 | WorkBuddy 内置引擎 | DeepSeek Harness |
|---|---|---|---|
| `list_templates` | 逐项比对 54 条编号、标题和分类 | 通过 | 通过 |
| `get_template` | 比对 `ml:contract:1` 空白模板全文和变量 | 通过 | 通过 |
| `list_catalog` | 逐项比对 26 条类型、名称和说明 | 通过 | 通过 |

测试不涵盖桌面配置向导、联网搜索、第三方安装、模型自主选工具或法律意见质量。图形版 v0.4.0 安装包不包含此示例。

## 验收与停用

1. 请调用 list_templates 并列出合同审查组，应有六条。
2. 请用 get_template 读取编号 ml:contract:1 的原始空白模板，保留变量，不执行模板。
3. 请调用 list_catalog，查找合同相关条目，不安装任何内容。
4. 若看不到工具，检查进程启动路径、Python 版本、客户端 MCP 日志和协议版本，无需放宽系统权限。

WorkBuddy 测试后只移除新加的 lexforge 条目。DeepSeek Harness 下次启动省略该补丁参数。
