"""LexForge 只读兼容性试验。仅访问随包提供的公开目录。"""
import json
import sys
from pathlib import Path

DATA = json.loads(Path(__file__).with_name("public.json").read_text("utf8"))
TEMPLATES = {row["id"]: row for row in DATA["templates"]}
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def tool(name, description, **fields):
    return dict(name=name, description=description,
                inputSchema=dict(type="object", properties=fields,
                                 required=list(fields), additionalProperties=False),
                annotations=dict(readOnlyHint=True, openWorldHint=False))


TOOLS = [
    tool("list_templates", "列出 LexForge 公开法律模板及编号，不需要案件信息。"),
    tool("get_template", "按编号读取空白模板供人工查看。不会运行模板或读取文件。",
         id=dict(type="string", enum=list(TEMPLATES))),
    tool("list_catalog", "列出静态中文插件目录，不联网、不安装。"),
]


def handle(method, params):
    if method == "initialize":
        version = params.get("protocolVersion")
        return dict(protocolVersion=version if version in VERSIONS else VERSIONS[0],
                    serverInfo=dict(name="lexforge-readonly", version="0.1.0"),
                    capabilities=dict(tools={}))
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method != "tools/call":
        raise NotImplementedError
    name, args = params.get("name"), params.get("arguments", {})
    if not isinstance(args, dict):
        raise ValueError
    if name == "list_templates" and not args:
        rows = [dict(id=k, title=v["title"], group=v["sub"]) for k, v in TEMPLATES.items()]
    elif name == "list_catalog" and not args:
        rows = DATA["catalog"]
    elif name == "get_template" and set(args) == {"id"} and args["id"] in TEMPLATES:
        rows = TEMPLATES[args["id"]]
    else:
        raise ValueError
    return {"content": [{"type": "text", "text": json.dumps(rows, ensure_ascii=False)}]}


def reply(line):
    msg_id = None
    try:
        msg = json.loads(line)
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
            return {"id": None, "error": {"code": -32600, "message": "Invalid request"}}
        if "id" not in msg:
            return None
        msg_id = msg["id"]
        params = msg.get("params", {})
        if not isinstance(params, dict):
            raise ValueError
        return {"id": msg_id, "result": handle(msg["method"], params)}
    except json.JSONDecodeError:
        code, message = -32700, "Parse error"
    except NotImplementedError:
        code, message = -32601, "Method not found"
    except (ValueError, TypeError, RecursionError):
        code, message = -32602, "Invalid params"
    return {"id": msg_id, "error": dict(code=code, message=message)}


if __name__ == "__main__":
    for line in sys.stdin.buffer:
        result = reply(line)
        if result is not None:
            print(json.dumps(dict(jsonrpc="2.0", **result)), flush=True)
