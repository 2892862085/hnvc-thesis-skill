#!/usr/bin/env python
"""StarUML API 客户端封装（直连 HTTP，与 MCP server 走同一套端点）。"""
import json
import os
import subprocess
import sys
import urllib.request

PORT = 58330
URL = f"http://127.0.0.1:{PORT}"
TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".staruml_token")


def get_token():
    with open(TOKEN_FILE, encoding="utf-8") as f:
        return f.read().strip()


def _post(slug, payload, timeout=60):
    req = urllib.request.Request(
        f"{URL}{slug}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {get_token()}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def script(code, timeout=60):
    """执行 StarUML 脚本，返回 (result, console_output)。"""
    d = _post("/execute_script", {"code": code}, timeout=timeout)
    if not d.get("success"):
        raise RuntimeError(f"API error: {d.get('error')} {d.get('details','')}")
    data = d["data"]
    if data.get("error"):
        raise RuntimeError(f"Script error: {data['error']}")
    return data.get("result"), data.get("output") or []


def generate(code, timeout=120):
    d = _post("/generate_diagram", {"code": code}, timeout=timeout)
    if not d.get("success"):
        raise RuntimeError(f"generate failed: {d.get('error')}")
    return d.get("data")


def diagrams():
    d = _post("/get_all_diagrams_info", {}, timeout=30)
    return d.get("data") or []


def image(diagram_id, timeout=120):
    """返回 (png_bytes, width, height)。"""
    import base64
    import struct
    d = _post("/get_diagram_image_by_id", {"diagramId": diagram_id}, timeout=timeout)
    if not d.get("success"):
        raise RuntimeError(f"image failed: {d.get('error')}")
    raw = base64.b64decode(d["data"])
    w, h = struct.unpack(">II", raw[16:24])
    return raw, w, h


if __name__ == "__main__":
    for label, code in [
        ("diagrams keys", "Object.keys(app.diagrams).join(',')"),
        ("project", "app.project ? app.project.name : 'NONE'"),
        ("version", "app.version"),
        ("preferences", "Object.keys(app.preferences).join(',')"),
        ("editorsHolder", "Object.keys(app.editorsHolder).join(',')"),
    ]:
        try:
            print(label, "=>", script(code)[0])
        except Exception as e:
            print(label, "=> FAIL", str(e)[:200])
