"""Antigravity 左侧边栏中文标题自动守护脚本（零第三方依赖，仅用 Python 标准库）。

支持三种运行模式：
1. `--hook`（默认由 hooks.json 的 Stop 生命周期钩子调用）：
   读取 stdin JSON 后立刻拉起独立后台守护进程并尽快输出 `{}` 退出，完全不阻塞对话。
2. `--worker --conv-id <id> [--transcript <path>]`（由 --hook 自动派生的后台任务）：
   短暂等待 Antigravity 后台摘要器写入默认标题后，若检测标题缺少中文，则自动从对话中提取简洁中文主题并通过
   ConversationService/UpdateConversation 修正为中文标题。
3. `--batch`（手动或经技能调用）：
   扫描首批未归档对话，将仍为纯英文的侧边栏标题一键转为中文。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

CJK_RE = re.compile(r"[\u4e00-\u9fff]")

# 对话中无信息量的寒暄/空泛开头，遇到时继续往后查找真实主题
GENERIC_INPUTS = {
    "你好",
    "您好",
    "在吗",
    "嗨",
    "哈喽",
    "测试",
    "开始",
    "继续",
    "好的",
    "任务指令",
    "你能帮我做什么",
    "你可以做什么",
    "你是谁",
}

LEADING_FILLER_RE = re.compile(
    r"^(?:"
    r"(?:小助手|助手)?(?:你好|您好)[，,！!。\s]*"
    r"|(?:任务指令|核心指令|需求说明)[：:\s]*"
    r"|(?:请|麻烦|能不能|可以|我想|我需要|我要|现在|目前|帮我|请帮我|麻烦帮我|请你帮我|请帮忙|你帮我|你能不能|你怎样才能|你怎么才能|你这个反重力[，,\s]*|反重力[，,\s]*)+"
    r")+",
    re.I,
)

SELF_INTRO_RE = re.compile(r"^我是(?:一名|一个)?[\u4e00-\u9fffA-Za-z0-9]{1,12}$")


def _log_path() -> Path:
    base = Path(os.environ.get("PLUGIN_DATA") or (Path(__file__).resolve().parent.parent / "data"))
    base.mkdir(parents=True, exist_ok=True)
    return base / "title_guard.log"


def _append_log(msg: str) -> None:
    # 公开版不记录标题、会话标识或异常正文。
    return

def has_chinese(text: str, min_chars: int = 2) -> bool:
    return len(CJK_RE.findall(text or "")) >= min_chars


def _conv_api(method: str, body: dict[str, Any]) -> dict[str, Any] | None:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not re.fullmatch(r"(?:localhost|127\.0\.0\.1|\[::1\]):[0-9]{1,5}", addr) or not csrf:
        return None
    url = f"http://{addr}/product.v1.ConversationService/{method}"
    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _clean_user_text(raw: str) -> tuple[str, list[str]]:
    """剥离系统标签、@[Quote] 与路径包装，返回 (纯文本, 提及的中文文件名列表)。"""
    text = raw or ""
    m = re.search(r"<USER_REQUEST>\s*([\s\S]*?)\s*</USER_REQUEST>", text)
    if m:
        text = m.group(1)
    text = re.sub(r"<ADDITIONAL_METADATA>[\s\S]*$", "", text)
    text = re.sub(r"<[^>]+>", " ", text)

    mentioned_stems: list[str] = []

    def _replace_mention(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if inner.lower() == "quote":
            return ""
        # 跳过纯游戏/协议短链接
        if inner.startswith("/"):
            return ""
        p = Path(inner.replace("\\", "/"))
        stem = p.stem or p.name
        if stem and has_chinese(stem, 1):
            mentioned_stems.append(stem[:20])
        return ""

    text = re.sub(r"@\[([^\]]+)\]", _replace_mention, text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[#*`>_~]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text, mentioned_stems


def _trim_title(text: str, max_len: int = 22) -> str:
    s = re.sub(r"\s+", " ", (text or "")).strip(" ：:，,。！？!?;；·-_—/\\()（）[]【】")
    if len(s) <= max_len:
        return s
    # 尽量在自然分隔处截断
    cut = s[:max_len]
    for sep in ("，", ",", "、", "：", ":", " ", "的", "与", "和"):
        idx = cut.rfind(sep)
        if idx >= 8:
            return cut[:idx].strip(" ：:，,。！？!?;；·-_—")
    return cut.strip(" ：:，,。！？!?;；·-_—")


def _extract_candidate_from_user(raw: str) -> str:
    clean, stems = _clean_user_text(raw)
    stripped = LEADING_FILLER_RE.sub("", clean).strip(" ：:，,。！？!?;；")
    # 按句号/换行/问号/逗号切出最核心的首句
    clauses = [c.strip() for c in re.split(r"[。！？!?；;\n]+", stripped) if c.strip()]
    first_clause = clauses[0] if clauses else stripped
    sub_clauses = [c.strip() for c in re.split(r"[，,]+", first_clause) if c.strip()]

    core = ""
    for sc in sub_clauses:
        sc_clean = LEADING_FILLER_RE.sub("", sc).strip()
        if not sc_clean or sc_clean in GENERIC_INPUTS or SELF_INTRO_RE.match(sc_clean):
            continue
        if len(sc_clean) >= 4 and has_chinese(sc_clean, 2):
            core = sc_clean
            break
    if not core and first_clause and first_clause not in GENERIC_INPUTS and has_chinese(first_clause, 2):
        core = first_clause

    if stems:
        stem = stems[0]
        if core and stem not in core:
            # 合并文件名与核心动作（如 "刑事诉讼法通义" + "转为可读的pdf"）
            short_stem = _trim_title(stem, 14)
            short_act = _trim_title(core, 10)
            combined = f"{short_stem}：{short_act}" if len(short_stem) + len(short_act) + 1 <= 24 else _trim_title(f"{short_stem} {short_act}", 22)
            return combined
        return _trim_title(stem, 22)

    if core:
        return _trim_title(core, 22)
    return ""


def _extract_heading_from_assistant(raw: str) -> str:
    """当首条用户输入过短（如 '你好' 或 '# 任务指令'）时，从模型首轮中文标题提取主题。"""
    for line in (raw or "").splitlines():
        s = line.strip()
        m = re.match(r"^#{1,3}\s+(.+)$", s)
        if not m:
            continue
        h = re.sub(r"[*`\[\]()]", "", m.group(1)).strip()
        h = re.sub(r"^[一二三四五六七八九十\d]+[、.．\s]+", "", h).strip()
        if has_chinese(h, 3) and len(h) >= 4:
            return _trim_title(h, 22)
    return ""


def build_chinese_title(conv_id: str, summary: str = "", transcript_path: str = "", last_user_input: str = "") -> str:
    """从对话摘要、用户输入与 transcript.jsonl 中提取最简洁准确的中文标题。"""
    # 1. 优先尝试 summary（通常是首条用户输入）
    if summary:
        cand = _extract_candidate_from_user(summary)
        if cand and has_chinese(cand, 2):
            return cand

    # 2. 尝试读取 transcript.jsonl 的前若干轮 USER_INPUT 与首轮 PLANNER_RESPONSE
    tpath = Path(transcript_path) if transcript_path else (
        Path.home() / ".gemini" / "antigravity" / "brain" / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
    )
    if tpath.exists():
        assistant_fallback = ""
        try:
            with tpath.open("r", encoding="utf-8", errors="ignore") as f:
                user_checked = 0
                for idx, line in enumerate(f):
                    if idx > 120:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    stype = obj.get("type")
                    content = str(obj.get("content") or "")
                    if stype == "USER_INPUT":
                        user_checked += 1
                        cand = _extract_candidate_from_user(content)
                        if cand and has_chinese(cand, 2):
                            return cand
                        if user_checked >= 4:
                            break
                    elif stype == "PLANNER_RESPONSE" and not assistant_fallback:
                        assistant_fallback = _extract_heading_from_assistant(content)
            if assistant_fallback:
                return assistant_fallback
        except Exception:
            pass

    # 3. 兜底使用 hook 传入的 lastUserInput
    if last_user_input:
        cand = _extract_candidate_from_user(last_user_input)
        if cand and has_chinese(cand, 2):
            return cand

    return ""


def ensure_single_conversation(conv_id: str, transcript_path: str = "", last_user_input: str = "", wait_for_auto_title: bool = False) -> bool:
    """检查单条对话标题；若缺失中文则自动更新为简洁中文。返回是否执行了更新。"""
    if not conv_id:
        return False

    delays = (3.5, 8.0) if wait_for_auto_title else (0.0,)
    for attempt, delay in enumerate(delays):
        if delay > 0:
            time.sleep(delay)
        try:
            conv = _conv_api("GetConversation", {"conversationId": conv_id})
        except Exception as exc:
            _append_log(f"GetConversation error ({conv_id[:8]}): {exc}")
            return False
        if not conv:
            return False

        ann_title = str((conv.get("annotations") or {}).get("title") or "").strip()
        summary = str((conv.get("state") or {}).get("summary") or "").strip()

        # 已有中文标题：绝不覆盖用户或已正确的中文标题
        if has_chinese(ann_title, 2):
            return False

        # 首轮刚结束时，如果后台摘要器还没生成标题且还有重试机会，再等一轮看是否自动生成中文
        if not ann_title and attempt < len(delays) - 1:
            continue

        new_title = build_chinese_title(
            conv_id=conv_id,
            summary=summary,
            transcript_path=transcript_path,
            last_user_input=last_user_input,
        )
        if not new_title or not has_chinese(new_title, 2):
            return False

        try:
            _conv_api("UpdateConversation", {"conversationId": conv_id, "annotations": {"title": new_title}})
            _append_log(f"Renamed {conv_id[:8]}: {ann_title!r} -> {new_title!r}")
            return True
        except Exception as exc:
            _append_log(f"UpdateConversation error ({conv_id[:8]}): {exc}")
            return False

    return False


def run_hook_mode() -> None:
    """Stop Hook 入口：快速读 stdin -> 后台派生守护进程 -> 立即输出 `{}` 放行。"""
    raw_in = sys.stdin.read()
    try:
        payload = json.loads(raw_in) if raw_in.strip() else {}
    except Exception:
        payload = {}

    conv_id = str(payload.get("conversationId") or os.environ.get("ANTIGRAVITY_CONVERSATION_ID") or "").strip()
    term_reason = str(payload.get("terminationReason") or "")
    transcript_path = str(payload.get("transcriptPath") or "")
    last_user_input = str(payload.get("lastUserInput") or "")

    # 仅在正常结束且具备 ConversationService 凭证时派生后台任务
    has_ls = bool(os.environ.get("ANTIGRAVITY_LS_ADDRESS") and os.environ.get("ANTIGRAVITY_CSRF_TOKEN"))
    if conv_id and has_ls and term_reason in ("", "NO_TOOL_CALL"):
        cmd = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--worker",
            "--pipe",
        ]
        kwargs: dict[str, Any] = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "close_fds": True,
        }
        if sys.platform == "win32":
            kwargs["creationflags"] = (
                getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            )
        try:
            proc = subprocess.Popen(cmd, **kwargs)
            with proc.stdin as pipe:
                pipe.write(json.dumps([conv_id, transcript_path, last_user_input[:500]]).encode("utf8"))
        except Exception as exc:
            _append_log(f"Spawn worker failed: {exc}")
    elif conv_id and not has_ls:
        _append_log(f"Hook fired for {conv_id[:8]} without LS env vars (keys={sorted(k for k in os.environ if 'ANTIGRAVITY' in k)})")

    # 严格输出符合 StopHookResult protojson 规范的空对象，允许正常结束回合
    sys.stdout.write("{}\n")
    sys.stdout.flush()


def run_batch_mode(include_archived: bool = False) -> None:
    res = _conv_api("ListConversations", {"pageSize": 100, "includeArchived": include_archived})
    if not res:
        print("无法连接 ConversationService（缺少 ANTIGRAVITY_LS_ADDRESS 或 ANTIGRAVITY_CSRF_TOKEN）。", file=sys.stderr)
        sys.exit(1)
    convs = res.get("conversations") or []
    changed = 0
    for c in convs:
        cid = c.get("id") or ""
        ann_title = str((c.get("annotations") or {}).get("title") or "").strip()
        if has_chinese(ann_title, 2):
            continue
        if ensure_single_conversation(cid, wait_for_auto_title=False):
            changed += 1
    print(f"扫描 {len(convs)} 条对话，已自动将 {changed} 条英文标题更新为中文。")


def main() -> None:
    parser = argparse.ArgumentParser(description="Antigravity 左侧边栏中文标题自动守护")
    parser.add_argument("--hook", action="store_true")
    parser.add_argument("--pipe", action="store_true")
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--batch", action="store_true")
    parser.add_argument("--include-archived", action="store_true")
    parser.add_argument("--conv-id", default="")
    parser.add_argument("--transcript", default="")
    parser.add_argument("--last-input", default="")
    args = parser.parse_args()

    if args.hook:
        run_hook_mode()
    elif args.worker:
        if args.pipe:
            args.conv_id, args.transcript, args.last_input = json.loads(sys.stdin.buffer.read())
        ensure_single_conversation(
            conv_id=args.conv_id,
            transcript_path=args.transcript,
            last_user_input=args.last_input,
            wait_for_auto_title=True,
        )
    elif args.batch:
        run_batch_mode(include_archived=args.include_archived)
    else:
        run_batch_mode(include_archived=False)


if __name__ == "__main__":
    main()
