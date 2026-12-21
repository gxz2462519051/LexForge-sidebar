![LexForge · Legal Workbench](docs/cover-en.png)

Windows beta · Exit the host and back up first. Open Setup.cmd with PowerShell 7 installed or use ./install.ps1 Codex -Check and -Upgrade separately. Settings are local per host. Screenshots may show the previous version. Desktop host verification pending.

**v0.5.0-beta.1**　·　[Install](#install)　·　[54 Chinese templates](docs/catalog.md)　·　[Gallery](#gallery)　·　[简体中文](README.md)

> **Read-only MCP tested** · WorkBuddy 5.13.1 (bundled CLI 2.185.0) and DeepSeek Harness 0.3.0-rc.4 (headless)
>
> Both runtimes returned 54 template entries, one complete sample template and 26 catalog entries on Windows using a local model stub. Desktop UI and live models were not tested. [Separate example and setup](examples/readonly-mcp/) · Not included in the v0.4.0 GUI release.

## Try a contract review

A sample clause gives the buyer ten days to inspect equipment but says nothing about acceptance criteria. Open **合同深度审查**, choose **乙方** (the buyer in this example) and **买卖合同**. Enter the fictional clause and ask for risk levels and replacement wording. Review the prompt before copying it or sending it through a supported host.

![Contract review options](docs/contract.png)

The [Chinese template library](docs/catalog.md) covers nine practice areas, including evidence organization, drafting and source verification. Templates structure the request. Check legal authority, calculations and deadlines independently.

## Install

Extract this beta and open PowerShell 7 in the project directory. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run `uv python install 3.12`. Choose one target below, then restart the host. Codex requires MCP Apps and a CLI with plugin support.

| Host | Command |
|---|---|
| Codex | `./install.ps1 Codex` |
| Antigravity | `./install.ps1 Antigravity` |

Back up before upgrading. Use -Upgrade for managed installations. User data is retained locally. Never share backups.

## Gallery

Screenshots use simulated hosts and public or fictional examples.

<details>
<summary>Compare host layouts</summary>

| Codex | Antigravity |
|:--:|:--:|
| ![Codex](docs/codex.png) | ![Antigravity](docs/antigravity.png) |

</details>

<details>
<summary>Configure the shortcuts</summary>

Select three shortcuts in 工作台设置. Each host stores shortcut IDs separately and tries to import previous browser preferences on first use.

| Quick review | Settings |
|:--:|:--:|
| ![Quick review](docs/quick.png) | ![Settings](docs/pins.png) |

![Inline form](docs/inline.png)

</details>

<details>
<summary>Check citations</summary>

The local worksheet groups citations by line. Verification is manual. Closing clears the worksheet.

| Worksheet | Verification |
|:--:|:--:|
| ![Worksheet](docs/feature.png) | ![Verification](docs/verify.png) |

</details>

<details>
<summary>Edit prompts and check before sending</summary>

| Create a prompt | Privacy check |
|:--:|:--:|
| ![Create a prompt](docs/custom.png) | ![Privacy check](docs/privacy.png) |

</details>

<details>
<summary>Desktop view</summary>

![LexForge](docs/preview.png)

</details>

## Privacy and limitations

Both hosts share local templates. Use redacted examples. Pattern checks can miss sensitive information and do not cover attachments or later host actions. See [security](SECURITY.md) and [dependencies](README.md#第三方组件).

[MIT](LICENSE) · [Changes](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

---

Companion project　[LexForge · Legal Plugin Market](https://github.com/gxz2462519051/LexForge-market)　Find legal skills and MCP servers.
