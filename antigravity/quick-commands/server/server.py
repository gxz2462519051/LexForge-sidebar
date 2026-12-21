"""Antigravity LexForge · 法律工作台（MCP App）后端服务。

提供：
1. 左侧边栏全屏入口（global）与右侧辅助面板入口（aux_pane）的「LexForge · 法律工作台」交互 UI；
2. 按实质用处组织的预设指令模板 + 自动发现并全量中文汉化的本机/插件/内置技能；
3. 完整可视化自定义管理：自由增删改与排序分类、隐藏/恢复任意指令、一键隐藏开发文档、任意指令改归属分类、JSON 导入导出备份；
4. 线程安全的本地持久化与 Windows 原生原子写入、mtime 热加载；
5. Windows 原生 Unicode 剪贴板写入（绕开隔离 iframe 限制，中文零乱码）；
6. 左侧边栏全屏视图中支持直接通过 ConversationService 发起新对话执行指令。
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent

APP_URI = "ui://quick-commands/app.html"

SERVER_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SERVER_DIR.parent
UI_DIR = SERVER_DIR / "ui"
PRESETS_PATH = SERVER_DIR / "presets.json"
SKILL_I18N_PATH = SERVER_DIR / "skill_i18n.json"

USER_SKILLS_DIR = Path.home() / ".gemini" / "config" / "skills"
USER_PLUGINS_DIR = Path.home() / ".gemini" / "config" / "plugins"
BUILTIN_SKILLS_DIR = Path.home() / ".gemini" / "antigravity" / "builtin" / "skills"

DEFAULT_CATEGORIES: list[dict[str, str]] = [
  {
    "id": "contract",
    "label": "合同审查",
    "short": "合同",
    "color": "legal",
    "icon": "§"
  },
  {
    "id": "law",
    "label": "法律检索",
    "short": "检索",
    "color": "teal",
    "icon": "¶"
  },
  {
    "id": "write",
    "label": "法律文书",
    "short": "文书",
    "color": "legal",
    "icon": "✎"
  },
  {
    "id": "evidence",
    "label": "证据管理",
    "short": "证据",
    "color": "teal",
    "icon": "▤"
  },
  {
    "id": "diligence",
    "label": "企业尽调",
    "short": "尽调",
    "color": "legal",
    "icon": "◈"
  },
  {
    "id": "cite",
    "label": "学术研究",
    "short": "研究",
    "color": "teal",
    "icon": "✦"
  },
  {
    "id": "calc",
    "label": "法律计算",
    "short": "计算",
    "color": "legal",
    "icon": "∑"
  },
  {
    "id": "verify",
    "label": "法律核验",
    "short": "核验",
    "color": "teal",
    "icon": "✓"
  },
  {
    "id": "privacy",
    "label": "隐私保护",
    "short": "保密",
    "color": "legal",
    "icon": "◇"
  }
]

VALID_COLORS = ("ai", "legal", "write", "teal", "workflow", "muted")

TAB_ALIASES = {
    "legal": "contract",
    "text": "write",
    "slash": "workflow",
    "skills": "all",
    "custom": "all",
}

_DATA_DIR: Path = PLUGIN_ROOT / "data"
_state_lock = threading.RLock()
_html_cache: dict[str, Any] = {"mtime": 0.0, "tpl": ""}
_skills_cache: dict[str, Any] = {"ts": 0.0, "i18n_mtime": 0.0, "items": None}
_presets_cache: dict[str, Any] = {"mtime": 0.0, "items": None}
_skill_i18n_cache: dict[str, Any] = {"mtime": 0.0, "data": {}}
_store_cache: dict[str, Any] = {"path": "", "mtime": 0.0, "data": None}

mcp = MCPServer("quick-commands")


# ---------------------------------------------------------------------------
# 数据持久化（收藏、自定义指令、分类定制、隐藏项、归属覆写、最近使用）
# ---------------------------------------------------------------------------


def _default_categories() -> list[dict[str, str]]:
    return [dict(c) for c in DEFAULT_CATEGORIES]


def _sanitize_categories(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list) or not raw:
        return _default_categories()
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        cid = re.sub(r"[^a-zA-Z0-9_-]", "", str(item.get("id") or "").strip()).lower()
        if not cid or cid in ("all", "favorites") or cid in seen:
            continue
        label = str(item.get("label") or "").strip()[:16]
        if not label:
            continue
        short = (str(item.get("short") or "").strip() or label)[:8]
        icon = (str(item.get("icon") or "📁").strip() or "📁")[:4]
        color = str(item.get("color") or "muted").strip()
        if color not in VALID_COLORS:
            color = "muted"
        seen.add(cid)
        out.append({"id": cid, "label": label, "short": short, "icon": icon, "color": color})
    return out or _default_categories()


def _clone_store(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "favorites": list(data.get("favorites") or []),
        "custom": [dict(x) for x in (data.get("custom") or [])],
        "recent": [dict(x) for x in (data.get("recent") or [])],
        "categories": [dict(c) for c in (data.get("categories") or _default_categories())],
        "hidden": list(data.get("hidden") or []),
        "group_overrides": dict(data.get("group_overrides") or {}),
        "hide_dev": bool(data.get("hide_dev", False)),
        "store_rev": str(data.get("store_rev") or ""),
    }


def _store_path() -> Path:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    return _DATA_DIR / "user_store.json"


def _default_store() -> dict[str, Any]:
    return {
        "favorites": ["slash:grill-me", "legal:contract-review", "legal:citation-check"],
        "custom": [],
        "recent": [],
        "categories": _default_categories(),
        "hidden": [],
        "group_overrides": {},
        "hide_dev": False,
        "store_rev": "init",
    }


def _migrate_legacy_categories(cats: list[dict[str, str]]) -> list[dict[str, str]]:
    """若本地存储仍是旧版单一 legal 分类，自动平滑升级为拆分后的三大法律功能栏。"""
    ids = [c["id"] for c in cats]
    if "legal" in ids and "contract" not in ids and "law" not in ids:
        out: list[dict[str, str]] = []
        for c in cats:
            if c["id"] == "legal":
                out.extend(
                    [
                        {"id": "contract", "label": "合同与文书", "short": "合同文书", "icon": "📑", "color": "legal"},
                        {"id": "law", "label": "法条与类案", "short": "法条类案", "icon": "📕", "color": "legal"},
                        {"id": "cite", "label": "核验与引注", "short": "核验引注", "icon": "🔎", "color": "write"},
                    ]
                )
            else:
                out.append(c)
        return out
    return cats


def _load_store() -> dict[str, Any]:
    with _state_lock:
        path = _store_path()
        if not path.exists():
            return _default_store()
        try:
            mt = path.stat().st_mtime
            p_str = str(path)
            if _store_cache["data"] is not None and _store_cache["path"] == p_str and _store_cache["mtime"] == mt:
                return _clone_store(_store_cache["data"])
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return _default_store()
            parsed = {
                "favorites": [str(x) for x in (raw.get("favorites") or []) if x],
                "custom": [x for x in (raw.get("custom") or []) if isinstance(x, dict)],
                "recent": [x for x in (raw.get("recent") or []) if isinstance(x, dict)],
                "categories": _migrate_legacy_categories(_sanitize_categories(raw.get("categories"))),
                "hidden": [str(x) for x in (raw.get("hidden") or []) if x],
                "group_overrides": {
                    str(k): TAB_ALIASES.get(str(v), str(v))
                    for k, v in (raw.get("group_overrides") or {}).items()
                    if isinstance(raw.get("group_overrides"), dict) and k and v
                },
                "hide_dev": bool(raw.get("hide_dev", False)),
                "store_rev": str(raw.get("store_rev") or f"{mt:.6f}"),
            }
            _store_cache["path"] = p_str
            _store_cache["mtime"] = mt
            _store_cache["data"] = _clone_store(parsed)
            return parsed
        except Exception:
            return _default_store()


def _save_store(store: dict[str, Any]) -> None:
    # 两端对同一份指令库串行落盘，拒绝过期快照。
    import msvcrt
    path = _store_path()
    with _state_lock, path.with_suffix(".lock").open("a+b") as fp:
        fp.seek(0)
        msvcrt.locking(fp.fileno(), msvcrt.LK_LOCK, 1)
        try:
            current = "init"
            if path.exists():
                current = str(json.loads(path.read_text("utf-8-sig")).get("store_rev") or f"{path.stat().st_mtime:.6f}")
            if current != store.get("store_rev"):
                raise RuntimeError("指令库刚刚更新，请刷新后重试")
            _write_shared_store(store)
        finally:
            fp.seek(0)
            msvcrt.locking(fp.fileno(), msvcrt.LK_UNLCK, 1)


def _write_shared_store(store: dict[str, Any]) -> None:
    with _state_lock:
        path = _store_path()
        store["categories"] = _sanitize_categories(store.get("categories"))
        store["store_rev"] = f"{time.time():.6f}"
        tmp = path.with_suffix(f".{uuid.uuid4().hex[:6]}.tmp")
        content = json.dumps(store, ensure_ascii=False, indent=2) + "\n"
        tmp.write_text(content, encoding="utf-8")
        # Windows 下偶发被杀毒/索引器短时占用，做短重试保证原子落盘
        last_err: Exception | None = None
        for _ in range(5):
            try:
                tmp.replace(path)
                last_err = None
                break
            except PermissionError as exc:
                last_err = exc
                time.sleep(0.04)
        if last_err is not None:
            try:
                tmp.unlink(missing_ok=True)
            except Exception:
                pass
            raise last_err
        _store_cache["path"] = str(path)
        _store_cache["mtime"] = path.stat().st_mtime
        _store_cache["data"] = _clone_store(store)


# ---------------------------------------------------------------------------
# 技能与预设加载
# ---------------------------------------------------------------------------


def _parse_frontmatter(md_text: str) -> dict[str, str]:
    """轻量解析 SKILL.md 顶部的 YAML frontmatter（无需额外 PyYAML 依赖）。"""
    m = re.match(r"^\s*---\s*\r?\n([\s\S]*?)\r?\n---\s*(?:\r?\n|$)", md_text)
    if not m:
        return {}
    block = m.group(1)
    result: dict[str, str] = {}
    lines = block.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        km = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if not km:
            i += 1
            continue
        key = km.group(1).strip()
        val = km.group(2).strip()
        if val in (">", ">-", "|", "|-"):
            buf = []
            i += 1
            while i < len(lines) and (lines[i].startswith(" ") or lines[i].startswith("\t") or lines[i].strip() == ""):
                buf.append(lines[i].strip())
                i += 1
            result[key] = " ".join(p for p in buf if p).strip()
            continue
        if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            val = val[1:-1]
        result[key] = val
        i += 1
    return result


def _load_skill_i18n() -> dict[str, dict[str, Any]]:
    """加载本机与内置技能的中文汉化映射表（带 mtime 热加载）。"""
    if not SKILL_I18N_PATH.exists():
        return {}
    try:
        mt = SKILL_I18N_PATH.stat().st_mtime
        if _skill_i18n_cache["mtime"] == mt and _skill_i18n_cache["data"]:
            return _skill_i18n_cache["data"]
        data = json.loads(SKILL_I18N_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            _skill_i18n_cache["mtime"] = mt
            _skill_i18n_cache["data"] = data
            return data
    except Exception:
        pass
    return _skill_i18n_cache.get("data") or {}


def _infer_skill_group(name: str, desc: str) -> str:
    """为尚未登记到 skill_i18n.json 的新技能自动推断实质功能分组。"""
    text = f"{name} {desc}".lower()
    if any(k in text for k in ("workbuddy", "codebuddy", "external ai", "外部ai", "gemini-api-cli", "mumo")):
        return "ai"
    if any(k in text for k in ("citation", "fact-check", "footnote", "引注", "脚注", "核查", "核验")):
        return "cite"
    if any(k in text for k in ("pkulaw", "legal-research", "statute", "law-search", "法条", "法规", "类案", "裁判", "计算器", "罪名", "赔偿标准")):
        return "law"
    if any(k in text for k in ("legal", "law", "contract", "evidence", "drafting", "intake", "法律", "合同", "证据", "案情", "起诉", "律师函")):
        return "contract"
    if any(k in text for k in ("search", "tavily", "weixin", "zhihu", "bili", "xhs", "browser", "检索", "调研", "尽调", "公众号")):
        return "search"
    if any(k in text for k in ("write", "draft", "polish", "summary", "ui", "chart", "docling", "写作", "润色", "起草", "图表", "纪要")):
        return "write"
    if any(k in text for k in ("plan", "boost", "goal", "swarm", "workflow", "schedule", "automation", "协作", "定时", "规划", "编排")):
        return "workflow"
    return "system"


def _localize_source_label(label: str) -> str:
    """将英文插件来源名称转为易读中文。"""
    repl = {
        "插件·Tavily": "插件·Tavily 检索",
        "插件·Gemini API": "插件·Gemini 接口",
        "插件·北大法宝 MCP": "插件·北大法宝",
        "插件·微信公众号搜索 MCP（免Key）": "插件·多源中文检索",
    }
    return repl.get(label, label)


def _scan_local_skills(force: bool = False) -> list[dict[str, Any]]:
    """自动发现本机用户技能、已装插件技能与内置可用技能（带 20 秒热缓存与全量中文汉化）。"""
    with _state_lock:
        now = time.monotonic()
        i18n_map = _load_skill_i18n()
        i18n_mtime = _skill_i18n_cache.get("mtime", 0.0)
        if (
            not force
            and _skills_cache["items"] is not None
            and _skills_cache.get("i18n_mtime") == i18n_mtime
            and (now - _skills_cache["ts"]) < 20.0
        ):
            return [dict(x) for x in _skills_cache["items"]]

        default_ids = {c["id"] for c in DEFAULT_CATEGORIES}
        discovered: list[dict[str, Any]] = []
        seen_names: set[str] = set()

        def _add_skill_file(skill_md: Path, source_label: str, is_builtin: bool) -> None:
            try:
                text = skill_md.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                return
            fm = _parse_frontmatter(text)
            if str(fm.get("disable-slash-command", "")).lower() == "true":
                return
            name = (fm.get("name") or skill_md.parent.name).strip()
            if not name or name in seen_names:
                return
            if name in {"swarm_monitor", "swarm_pane", "swarm_narrator", "native_swarm"}:
                return
            seen_names.add(name)
            src_zh = _localize_source_label(source_label)
            zh = i18n_map.get(name) or {}
            raw_desc = (fm.get("description") or "").strip()
            title = (zh.get("title") or f"/{name}").strip()
            desc = (zh.get("description") or raw_desc[:220] or f"调用技能 /{name}").strip()
            icon = (zh.get("icon") or ("⚡" if not is_builtin else "🧰")).strip()
            group = zh.get("group") if zh.get("group") in default_ids else _infer_skill_group(name, raw_desc)
            sub = str(zh.get("sub") or ("开发与配置文档" if zh.get("is_dev") else "")).strip()
            is_dev = bool(zh.get("is_dev", False))
            tags = list(zh.get("tags") or ["内置技能" if is_builtin else "已装技能", src_zh])
            if src_zh not in tags:
                tags.append(src_zh)
            discovered.append(
                {
                    "id": f"skill:{name}",
                    "group": group,
                    "sub": sub,
                    "icon": icon,
                    "title": title,
                    "slash": f"/{name}",
                    "badge": "开发文档" if is_dev else src_zh,
                    "tags": tags[:4],
                    "description": desc,
                    "template": f"/{name} {{{{补充需求|}}}}",
                    "needs_input": True,
                    "is_skill": True,
                    "is_dev": is_dev,
                    "skill_source": src_zh,
                    "is_builtin_skill": is_builtin,
                }
            )

        if USER_SKILLS_DIR.exists():
            for sm in sorted(USER_SKILLS_DIR.glob("*/SKILL.md")):
                _add_skill_file(sm, "个人技能", False)

        if USER_PLUGINS_DIR.exists():
            for plugin_dir in sorted(USER_PLUGINS_DIR.iterdir(), key=lambda p: p.name.lower()):
                if not plugin_dir.is_dir():
                    continue
                s_root = plugin_dir / "skills"
                if not s_root.exists():
                    continue
                p_label = plugin_dir.name
                pj = plugin_dir / "plugin.json"
                if pj.exists():
                    try:
                        pm = json.loads(pj.read_text(encoding="utf-8"))
                        p_label = pm.get("displayName") or pm.get("name") or p_label
                    except Exception:
                        pass
                for sm in sorted(s_root.rglob("SKILL.md")):
                    if any(part in {".venv", "node_modules", "__pycache__"} for part in sm.parts):
                        continue
                    _add_skill_file(sm, f"插件·{p_label}", False)

        if BUILTIN_SKILLS_DIR.exists():
            for sm in sorted(BUILTIN_SKILLS_DIR.glob("*/SKILL.md")):
                _add_skill_file(sm, "系统内置", True)

        _skills_cache["ts"] = time.monotonic()
        _skills_cache["i18n_mtime"] = i18n_mtime
        _skills_cache["items"] = discovered
        return [dict(x) for x in discovered]


def _load_presets() -> list[dict[str, Any]]:
    if not PRESETS_PATH.exists():
        return []
    try:
        mt = PRESETS_PATH.stat().st_mtime
        if _presets_cache["items"] is not None and _presets_cache["mtime"] == mt:
            return [dict(x) for x in _presets_cache["items"]]
        items = json.loads(PRESETS_PATH.read_text(encoding="utf-8"))
        _presets_cache["mtime"] = mt
        _presets_cache["items"] = items
        return [dict(x) for x in items]
    except Exception:
        return []


def _can_create_conversation() -> bool:
    return bool(os.environ.get("ANTIGRAVITY_LS_ADDRESS") and os.environ.get("ANTIGRAVITY_CSRF_TOKEN"))


def _search_keys(items):
    table = _spellings()
    for item in items:
        words = [table.get(c, c.lower()) for c in item["title"] if c.isalnum()]
        item["keys"] = " ".join(("".join(words), "".join(w[:1] for w in words)))
    return items


from functools import lru_cache


@lru_cache(maxsize=1)
def _spellings():
    return json.loads((SERVER_DIR / "pinyin.json").read_text("utf8"))


def _build_full_payload(force_skills: bool = False) -> dict[str, Any]:
    store = _load_store()
    presets = _search_keys(_load_presets())
    skills = _search_keys([dict(x) for x in _scan_local_skills(force=force_skills)])
    customs = _search_keys([dict(x) for x in store.get("custom") or []])
    return {
        "ok": True,
        "presets": presets,
        "skills": skills,
        "custom": customs,
        "favorites": store.get("favorites") or [],
        "recent": store.get("recent") or [],
        "categories": store.get("categories") or _default_categories(),
        "hidden": store.get("hidden") or [],
        "group_overrides": store.get("group_overrides") or {},
        "hide_dev": bool(store.get("hide_dev", False)),
        "store_rev": store.get("store_rev") or "",
        "can_create_conversation": _can_create_conversation(),
        "data_dir": str(_DATA_DIR),
    }


# ---------------------------------------------------------------------------
# Windows 原生 Unicode 剪贴板写入（无弹窗、无乱码、绕开 iframe 限制）
# ---------------------------------------------------------------------------


def _set_windows_clipboard_text(text: str) -> None:
    if sys.platform != "win32":
        raise RuntimeError("当前仅支持 Windows 原生剪贴板写入")

    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    user32.OpenClipboard.argtypes = [ctypes.c_void_p]
    user32.OpenClipboard.restype = ctypes.c_int
    user32.EmptyClipboard.argtypes = []
    user32.EmptyClipboard.restype = ctypes.c_int
    user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    user32.SetClipboardData.restype = ctypes.c_void_p
    user32.CloseClipboard.argtypes = []
    user32.CloseClipboard.restype = ctypes.c_int

    kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.restype = ctypes.c_int
    kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
    kernel32.GlobalFree.restype = ctypes.c_void_p

    raw = (text + "\0").encode("utf-16-le")
    opened = False
    for _ in range(5):
        if user32.OpenClipboard(None):
            opened = True
            break
        time.sleep(0.04)
    if not opened:
        raise RuntimeError("无法打开系统剪贴板，请稍后重试")

    hglobal = None
    try:
        user32.EmptyClipboard()
        hglobal = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(raw))
        if not hglobal:
            raise RuntimeError("分配剪贴板内存失败")
        ptr = kernel32.GlobalLock(hglobal)
        if not ptr:
            raise RuntimeError("锁定剪贴板内存失败")
        try:
            ctypes.memmove(ptr, raw, len(raw))
        finally:
            kernel32.GlobalUnlock(hglobal)
        if not user32.SetClipboardData(CF_UNICODETEXT, hglobal):
            raise RuntimeError("写入剪贴板数据失败")
        hglobal = None
    finally:
        if hglobal:
            kernel32.GlobalFree(hglobal)
        user32.CloseClipboard()


# ---------------------------------------------------------------------------
# UI 资源拼装（内联离线 @modelcontextprotocol/ext-apps SDK）
# ---------------------------------------------------------------------------


def _build_base_html_template() -> str:
    index_path = UI_DIR / "index.html"
    sdk_path = UI_DIR / "app-with-deps.js"
    mtime = max(
        index_path.stat().st_mtime if index_path.exists() else 0.0,
        sdk_path.stat().st_mtime if sdk_path.exists() else 0.0,
    )
    if _html_cache["tpl"] and _html_cache["mtime"] == mtime:
        return _html_cache["tpl"]

    html = index_path.read_text(encoding="utf-8")
    sdk_js = sdk_path.read_text(encoding="utf-8")

    export_match = re.search(r"export\s*\{([^}]+)\}\s*;?\s*$", sdk_js)
    if not export_match:
        raise RuntimeError("无法解析 app-with-deps.js 导出声明")

    pairs = []
    for item in export_match.group(1).split(","):
        item = item.strip()
        if not item:
            continue
        if " as " in item:
            local_name, exported_name = [p.strip() for p in item.split(" as ", 1)]
            pairs.append(f"{exported_name}:{local_name}")
        else:
            pairs.append(f"{item}:{item}")

    sdk_inline = (
        sdk_js[: export_match.start()]
        + "\nconst __MCP_APPS_SDK__ = {"
        + ",".join(pairs)
        + "};\n"
    )
    sdk_inline = sdk_inline.replace("</script>", "<\\/script>")

    tpl = html.replace("/*__MCP_APPS_SDK__*/", sdk_inline, 1)
    _html_cache["mtime"] = mtime
    _html_cache["tpl"] = tpl
    return tpl


def _build_app_html() -> str:
    tpl = _build_base_html_template()
    boot = json.dumps(_build_full_payload(force_skills=False), ensure_ascii=False).replace("</", "<\\/")
    return tpl.replace("/*__BOOTSTRAP_JSON__*/", boot, 1)


@mcp.resource(
    APP_URI,
    name="quick_commands_app",
    title="LexForge · 法律工作台界面",
    description="Antigravity 按实质功能分类的全中文快捷指令与外部 AI 调度中心",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def get_ui() -> str:
    return _build_app_html()


# ---------------------------------------------------------------------------
# MCP 工具集
# ---------------------------------------------------------------------------


@mcp.tool(
    name="open_command_dock",
    title="LexForge · 法律工作台",
    description="打开「LexForge · 法律工作台」面板，可视化搜索、收藏、隐藏、自定义分类并一键调用高频中文指令。",
    meta={
        "ui": {"resourceUri": APP_URI},
        "com.google.antigravity/ui": {
            "entrypoints": [
                {"type": "global", "title": "LexForge · 法律工作台"},
                {"type": "aux_pane", "title": "LexForge · 法律工作台"},
            ]
        },
    },
)
async def open_command_dock(tab: str = "all", query: str = "") -> CallToolResult:
    payload = _build_full_payload()
    norm_tab = TAB_ALIASES.get((tab or "all").strip(), (tab or "all").strip())
    valid_tabs = {"all", "favorites"} | {c["id"] for c in payload["categories"]}
    payload["initial_tab"] = norm_tab if norm_tab in valid_tabs else "all"
    payload["initial_query"] = query or ""
    total = len(payload["presets"]) + len(payload["skills"]) + len(payload["custom"])
    summary = f"已打开「LexForge · 法律工作台」，共聚合 {total} 条中文指令（含 {len(payload['categories'])} 个实质功能分类，已启用可视化管理）。"
    return CallToolResult(
        content=[TextContent(type="text", text=summary)],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_load_state",
    title="刷新指令台数据",
    description="重新扫描本机技能目录并读取收藏、分类定制与隐藏配置。",
    meta={"ui": {"visibility": ["app", "model"]}},
)
async def cmd_load_state(force: bool = True) -> CallToolResult:
    payload = _build_full_payload(force_skills=force)
    return CallToolResult(
        content=[TextContent(type="text", text="已刷新LexForge · 法律工作台数据。")],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_save_custom",
    title="新增或编辑自定义指令",
    description="将自定义快捷指令持久化保存到本地数据目录。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_save_custom(
    title: str,
    template: str,
    description: str = "",
    group: str = "write",
    icon: str = "⭐",
    slash: str = "",
    tags: list[str] | None = None,
    cmd_id: str = "",
) -> CallToolResult:
    title_clean = (title or "").strip()
    tpl_clean = (template or "").strip()
    if not title_clean or not tpl_clean:
        err = "请填写指令标题和指令正文模板。"
        return CallToolResult(
            content=[TextContent(type="text", text=err)],
            structured_content={"ok": False, "error": err},
            is_error=True,
        )

    store = _load_store()
    valid_group_ids = [c["id"] for c in store["categories"]]
    fallback_group = valid_group_ids[0] if valid_group_ids else "write"
    group_norm = TAB_ALIASES.get(group, group)
    final_group = group_norm if group_norm in valid_group_ids else fallback_group

    customs: list[dict[str, Any]] = store["custom"]
    target_id = (cmd_id or "").strip() or f"custom:{uuid.uuid4().hex[:10]}"
    now_str = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M")

    item = {
        "id": target_id,
        "group": final_group,
        "icon": (icon or "⭐").strip()[:4],
        "title": title_clean,
        "slash": (slash or "").strip(),
        "badge": "自定义",
        "tags": [str(t).strip() for t in (tags or []) if str(t).strip()][:5] or ["自定义"],
        "description": (description or "").strip() or tpl_clean[:100],
        "template": tpl_clean,
        "needs_input": "{{" in tpl_clean,
        "is_custom": True,
        "updated_at": now_str,
    }

    replaced = False
    for idx, existing in enumerate(customs):
        if existing.get("id") == target_id:
            customs[idx] = item
            replaced = True
            break
    if not replaced:
        customs.insert(0, item)

    _save_store(store)
    payload = _build_full_payload()
    payload["saved_id"] = target_id
    return CallToolResult(
        content=[TextContent(type="text", text=f"已保存自定义指令「{title_clean}」")],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_delete_custom",
    title="删除自定义指令",
    description="从个人自定义指令库删除一条指令。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_delete_custom(cmd_id: str) -> CallToolResult:
    cid = (cmd_id or "").strip()
    store = _load_store()
    store["custom"] = [c for c in store["custom"] if c.get("id") != cid]
    store["favorites"] = [f for f in store["favorites"] if f != cid]
    store["hidden"] = [h for h in store["hidden"] if h != cid]
    store["recent"] = [r for r in store["recent"] if r.get("id") != cid]
    store["group_overrides"].pop(cid, None)
    _save_store(store)
    payload = _build_full_payload()
    return CallToolResult(
        content=[TextContent(type="text", text=f"已删除自定义指令 {cid}")],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_toggle_favorite",
    title="切换收藏置顶",
    description="收藏或取消收藏指定指令。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_toggle_favorite(cmd_id: str) -> CallToolResult:
    cid = (cmd_id or "").strip()
    store = _load_store()
    favs: list[str] = store["favorites"]
    if cid in favs:
        favs.remove(cid)
        is_fav = False
    else:
        favs.insert(0, cid)
        is_fav = True
    _save_store(store)
    return CallToolResult(
        content=[TextContent(type="text", text="已更新收藏状态")],
        structured_content={"ok": True, "favorites": favs, "is_favorite": is_fav, "store_rev": store["store_rev"]},
    )


@mcp.tool(
    name="cmd_toggle_hide",
    title="隐藏或恢复指令",
    description="一键隐藏不常用的指令，或从隐藏列表恢复单条/全部指令。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_toggle_hide(cmd_id: str, hide: bool | None = None) -> CallToolResult:
    cid = (cmd_id or "").strip()
    store = _load_store()
    hidden: list[str] = list(store.get("hidden") or [])
    if cid == "__ALL_RESTORE__":
        store["hidden"] = []
        _save_store(store)
        payload = _build_full_payload()
        return CallToolResult(
            content=[TextContent(type="text", text="已恢复全部隐藏指令")],
            structured_content=payload,
        )
    currently_hidden = cid in hidden
    should_hide = (not currently_hidden) if hide is None else bool(hide)
    if should_hide and not currently_hidden:
        hidden.insert(0, cid)
    elif not should_hide and currently_hidden:
        hidden.remove(cid)
    store["hidden"] = hidden
    _save_store(store)
    payload = _build_full_payload()
    return CallToolResult(
        content=[TextContent(type="text", text="已更新指令显示状态")],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_set_hide_dev",
    title="切换一键隐藏开发文档",
    description="开启或关闭一键隐藏所有纯开发/SDK 文档类技能。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_set_hide_dev(hide_dev: bool) -> CallToolResult:
    store = _load_store()
    store["hide_dev"] = bool(hide_dev)
    _save_store(store)
    payload = _build_full_payload()
    return CallToolResult(
        content=[TextContent(type="text", text="已更新开发文档显示开关")],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_move_item_group",
    title="修改任意指令所属分类",
    description="将任意内置、技能或自定义指令移动到指定功能分类。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_move_item_group(cmd_id: str, target_group: str) -> CallToolResult:
    cid = (cmd_id or "").strip()
    tg = (target_group or "").strip()
    store = _load_store()
    valid_ids = {c["id"] for c in store["categories"]}
    if tg not in valid_ids:
        err = f"目标分类不存在：{tg}"
        return CallToolResult(
            content=[TextContent(type="text", text=err)],
            structured_content={"ok": False, "error": err},
            is_error=True,
        )
    updated_custom = False
    for c in store["custom"]:
        if c.get("id") == cid:
            c["group"] = tg
            updated_custom = True
            break
    if not updated_custom:
        store["group_overrides"][cid] = tg
    _save_store(store)
    payload = _build_full_payload()
    return CallToolResult(
        content=[TextContent(type="text", text="已移动指令分类")],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_save_categories",
    title="保存自定义分类列表与排序",
    description="新增、重命名、调顺序或删除功能分类（自动迁移已删分类下的指令，不丢失数据）。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_save_categories(categories: list[dict[str, Any]]) -> CallToolResult:
    cleaned = _sanitize_categories(categories)
    store = _load_store()
    valid_ids = {c["id"] for c in cleaned}
    fallback = cleaned[0]["id"]
    for c in store["custom"]:
        if c.get("group") not in valid_ids:
            c["group"] = fallback
    store["group_overrides"] = {
        k: (v if v in valid_ids else fallback) for k, v in store["group_overrides"].items()
    }
    store["categories"] = cleaned
    _save_store(store)
    payload = _build_full_payload()
    return CallToolResult(
        content=[TextContent(type="text", text="已保存分类配置")],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_reset_categories",
    title="恢复默认功能分类",
    description="将顶栏分类恢复为默认的 6 大实质功能分类，保留个人指令与收藏。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_reset_categories() -> CallToolResult:
    store = _load_store()
    store["categories"] = _default_categories()
    valid_ids = {c["id"] for c in store["categories"]}
    fallback = store["categories"][0]["id"]
    for c in store["custom"]:
        if c.get("group") not in valid_ids:
            c["group"] = fallback
    store["group_overrides"] = {k: v for k, v in store["group_overrides"].items() if v in valid_ids}
    _save_store(store)
    payload = _build_full_payload()
    return CallToolResult(
        content=[TextContent(type="text", text="已恢复默认功能分类")],
        structured_content=payload,
    )


@mcp.tool(
    name="cmd_export_backup",
    title="导出个人配置备份",
    description="导出个人自定义指令、分类定制、收藏与隐藏列表为 JSON 文本。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_export_backup() -> CallToolResult:
    store = _load_store()
    export_obj = {
        "schema": "quick-commands-backup-v2",
        "exported_at": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S"),
        "categories": store["categories"],
        "favorites": store["favorites"],
        "hidden": store["hidden"],
        "hide_dev": store["hide_dev"],
        "group_overrides": store["group_overrides"],
        "custom": store["custom"],
    }
    txt = json.dumps(export_obj, ensure_ascii=False, indent=2)
    return CallToolResult(
        content=[TextContent(type="text", text="已生成配置备份 JSON")],
        structured_content={"ok": True, "backup_json": txt},
    )


@mcp.tool(
    name="cmd_import_backup",
    title="导入个人配置备份",
    description="从备份 JSON 合并或覆盖恢复个人指令、分类、收藏与隐藏设置。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_import_backup(backup_json: str, mode: str = "merge") -> CallToolResult:
    try:
        parsed = json.loads((backup_json or "").strip())
        if not isinstance(parsed, dict):
            raise ValueError("备份内容必须是 JSON 对象")
    except Exception as exc:
        err = f"JSON 格式有误：{exc}"
        return CallToolResult(
            content=[TextContent(type="text", text=err)],
            structured_content={"ok": False, "error": err},
            is_error=True,
        )

    store = _load_store()
    if mode == "replace":
        if "categories" in parsed:
            store["categories"] = _sanitize_categories(parsed.get("categories"))
        if isinstance(parsed.get("favorites"), list):
            store["favorites"] = [str(x) for x in parsed["favorites"] if x]
        if isinstance(parsed.get("hidden"), list):
            store["hidden"] = [str(x) for x in parsed["hidden"] if x]
        if "hide_dev" in parsed:
            store["hide_dev"] = bool(parsed.get("hide_dev"))
        if isinstance(parsed.get("group_overrides"), dict):
            store["group_overrides"] = {str(k): str(v) for k, v in parsed["group_overrides"].items() if k and v}
        if isinstance(parsed.get("custom"), list):
            store["custom"] = [x for x in parsed["custom"] if isinstance(x, dict) and x.get("title") and x.get("template")]
    else:
        # 合并模式：按 ID 合并自定义指令与分类，去重合并收藏和隐藏项
        if isinstance(parsed.get("categories"), list):
            existing_ids = {c["id"] for c in store["categories"]}
            for c in _sanitize_categories(parsed["categories"]):
                if c["id"] not in existing_ids:
                    store["categories"].append(c)
                    existing_ids.add(c["id"])
        if isinstance(parsed.get("favorites"), list):
            fav_set = set(store["favorites"])
            for fid in parsed["favorites"]:
                s = str(fid)
                if s and s not in fav_set:
                    store["favorites"].append(s)
                    fav_set.add(s)
        if isinstance(parsed.get("hidden"), list):
            hid_set = set(store["hidden"])
            for hid in parsed["hidden"]:
                s = str(hid)
                if s and s not in hid_set:
                    store["hidden"].append(s)
                    hid_set.add(s)
        if isinstance(parsed.get("group_overrides"), dict):
            for k, v in parsed["group_overrides"].items():
                if k and v:
                    store["group_overrides"][str(k)] = str(v)
        if isinstance(parsed.get("custom"), list):
            by_id = {c.get("id"): idx for idx, c in enumerate(store["custom"])}
            for item in parsed["custom"]:
                if not isinstance(item, dict) or not item.get("title") or not item.get("template"):
                    continue
                item = dict(item)
                item["is_custom"] = True
                cid = str(item.get("id") or f"custom:{uuid.uuid4().hex[:10]}")
                item["id"] = cid
                if cid in by_id:
                    store["custom"][by_id[cid]] = item
                else:
                    store["custom"].insert(0, item)
                    by_id[cid] = 0

    _save_store(store)
    payload = _build_full_payload()
    return CallToolResult(
        content=[TextContent(type="text", text="已成功导入快捷指令配置")],
        structured_content=payload,
    )


@mcp.tool(name="cmd_clear_recent", title="清空最近使用", meta={"ui":{"visibility":["app"]}})
async def cmd_clear_recent(cmd_id: str = "") -> CallToolResult:
    store = _load_store()
    store["recent"] = [r for r in store["recent"] if r.get("id") != cmd_id] if cmd_id else []
    _save_store(store)
    return CallToolResult(content=[TextContent(type="text",text="最近使用已更新")],
        structured_content={"ok":True,"recent":store["recent"],"store_rev":store["store_rev"]})


@mcp.tool(
    name="cmd_record_usage",
    title="记录最近使用",
    description="记录最近调用过的指令，便于顶部快速再次点击。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_record_usage(cmd_id: str, title: str = "", preview: str = "") -> CallToolResult:
    cid = (cmd_id or "").strip()
    store = _load_store()
    recent: list[dict[str, Any]] = [r for r in store["recent"] if r.get("id") != cid]
    recent.insert(
        0,
        {
            "id": cid,
            "title": "",
            "preview": "",
            "used_at": datetime.now(timezone.utc).astimezone().strftime("%m-%d %H:%M"),
        },
    )
    store["recent"] = recent[:12]
    _save_store(store)
    return CallToolResult(
        content=[TextContent(type="text", text="已记录使用历史")],
        structured_content={"ok": True, "recent": store["recent"], "store_rev": store["store_rev"]},
    )


@mcp.tool(
    name="cmd_copy_clipboard",
    title="复制指令到系统剪贴板",
    description="通过原生系统 API 将完整指令写入剪贴板，绕过 iframe 剪贴板权限限制。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_copy_clipboard(text: str) -> CallToolResult:
    try:
        _set_windows_clipboard_text(text or "")
        return CallToolResult(
            content=[TextContent(type="text", text="已写入系统剪贴板")],
            structured_content={"ok": True},
        )
    except Exception as exc:
        err = f"写入系统剪贴板失败：{exc}"
        return CallToolResult(
            content=[TextContent(type="text", text=err)],
            structured_content={"ok": False, "error": err},
            is_error=True,
        )


@mcp.tool(
    name="cmd_start_conversation",
    title="用此指令新建并启动对话",
    description="在左侧边栏全屏视图中，通过本地 ConversationService 创建一条新对话并立即发送指令执行。",
    meta={"ui": {"visibility": ["app"]}},
)
async def cmd_start_conversation(prompt: str, title: str = "") -> CallToolResult:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN")
    if not addr or not csrf:
        err = "当前视图未获取到本地对话服务凭证，请点击「复制指令」或从右侧辅助面板「+ → LexForge · 法律工作台」一键直发当前对话。"
        return CallToolResult(
            content=[TextContent(type="text", text=err)],
            structured_content={"ok": False, "error": err},
            is_error=True,
        )

    body: dict[str, Any] = {
        "prompt": [{"text": (prompt or "").strip()}],
        "tags": ["quick-commands"],
    }
    if (title or "").strip():
        body["title"] = title.strip()[:60]

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"http://{addr}/product.v1.ConversationService/CreateConversation",
                headers={
                    "Content-Type": "application/json",
                    "Connect-Protocol-Version": "1",
                    "x-antigravity-csrf-token": csrf,
                },
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        err = f"创建新对话失败：{exc}"
        return CallToolResult(
            content=[TextContent(type="text", text=err)],
            structured_content={"ok": False, "error": err},
            is_error=True,
        )

    conv_id = (data.get("conversation") or {}).get("id") or ""
    return CallToolResult(
        content=[TextContent(type="text", text=f"已创建并启动新对话：{conv_id}")],
        structured_content={"ok": True, "conversation_id": conv_id},
    )


def _warmup_background() -> None:
    try:
        _load_presets()
        _scan_local_skills(force=True)
        _build_base_html_template()
    except Exception:
        pass


@mcp.tool(name="lex_preferences", title="界面偏好", meta={"ui":{"visibility":["app"]}})
async def lex_preferences(payload: str = "") -> CallToolResult:
    from lexprefs import preferences
    result = preferences('Antigravity', payload)
    return CallToolResult(content=[TextContent(type='text',text=result.get('error','完成'))],
                          structured_content=result)


def main() -> None:
    global _DATA_DIR
    parser = argparse.ArgumentParser(description="Antigravity LexForge · 法律工作台 MCP Server")
    parser.add_argument("--data-dir", default=str(PLUGIN_ROOT / "data"))
    parsed, _ = parser.parse_known_args()
    _DATA_DIR = Path(parsed.data_dir)
    _DATA_DIR.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=_warmup_background, daemon=True).start()
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
