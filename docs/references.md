# 引文核对与合同审查

2026-12-20 阅读以下 GitHub 项目的公开说明，借鉴工作步骤。LexForge 独立实现中文格式识别，没有打包第三方程序、数据库或提示词。

| 项目 | 如何应用 |
| --- | --- |
| [Free Law Project · eyecite](https://github.com/freelawproject/eyecite) | 将提取和归并分开。原项目面向美国法律引文，本工具单独处理中文常见格式。 |
| [China Law Search](https://github.com/tlgzs/china-law-search) | 分开处理条号、版本和时效。LexForge 只提供人工记录，不含法规库。 |
| [CN Law Hub](https://github.com/ZongziForu/cn-law-hub) | 保留原文来源和适用时间，便于复查。 |
| [Multi-Agent Contract Review](https://github.com/bcefghj/multi-agent-contract-review) | 先定位条款、识别风险，再复核依据、提出修改。工作台将顺序写入合同模板，未部署外部代理。 |
| [DB-GPT 合同审查](https://github.com/eosphoros-ai/DB-GPT/tree/main/assets/suites/legal-expert-suite/skills/contract-review) | 审查时保留委托立场并逐条定位。 |

## 使用边界

在面板内点击“引文清单”，试用虚构示例。相同格式的引文按行号合并，中文数字与阿拉伯数字不会自动等同。同一标题的不同年份版本需分批复核。最多输入 5 万字符，一次处理 100 个不同条目。清单默认待核对，手动改变状态后应填写核查来源和日期。关闭清单或编辑原文会清除核查记录。

本地提取不调用模型或数据库。工具也可能识别非法律文献，不处理所有简称、跨行引用或条号范围。复制前请检查案号及来源中的敏感信息。合同表单仅生成审查指令，仍须人工复核。
