# LexForge · Legal Workbench

Choose from 54 editable prompts across nine practice areas. Contract review supports role, risk and output options. The prompts request sources and distinguish assumptions from evidence. They cannot independently verify citations or calculate legal deadlines. Recent activity can be cleared locally.

The interface checks common sensitive text patterns by default. It cannot inspect attachments, enforce host policies or replace professional review. Use redacted examples only.

![LexForge Overview](docs/preview.png)

*Codex interface in a simulated host with public catalog entries or fictional examples. Click an image to enlarge.*

| **Set review options** | **Verification templates** |
|:--|:--|
| ![Set review options](docs/contract.png) | ![Verification templates](docs/verify.png) |

| **Create a reusable template** | **Check sensitive text** |
|:--|:--|
| ![Create a reusable template](docs/custom.png) | ![Check sensitive text](docs/privacy.png) |

Find and customize Chinese prompts in Codex or Antigravity. Both hosts share local templates. Optional Antigravity title rewriting reads local transcripts and can reveal topics in the sidebar.

Windows preview. Install uv and PowerShell 7. For Codex, install a CLI with plugin support. Run `uv python install 3.12`, then `./install.ps1 Codex` or `./install.ps1 Antigravity` from the repository root. Restart the host. Use ./install.ps1 Titles for the optional title hook.

Run `./uninstall.ps1` with the same target to disable and archive the installation. Local user data is retained. Never share configuration files or backups. See [README](README.md) for dependency credits. MIT applies to original code.


The local citation worksheet groups common Chinese article references and case numbers by line. Verification is manual. Closing clears the worksheet.

![New feature](docs/feature.png)
