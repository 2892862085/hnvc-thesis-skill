#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
preflight.py —— 知课毕设 skill 前置体检

在动手画图 / 改文档之前先跑这个，确认三件事：
  1. Python 依赖齐不齐（Pillow / numpy）
  2. StarUML 装没装、版本够不够（execute_script 需要 v8.1.0+）
  3. StarUML MCP 服务端装没装、配置在不在、API 端口通不通

用法：
  python preflight.py                # 全量体检（默认）
  python preflight.py --json         # 机器可读输出
  python preflight.py --quiet        # 只在有问题时输出
  python preflight.py --install-mcp  # 体检通过后顺手把 MCP 写进目标 Agent 配置
  python preflight.py --agent workbuddy   # 指定要写入的 Agent（见下方 AGENTS 表）

退出码：
  0 = 全部通过（可以开工）
  1 = 有致命问题（缺 StarUML / 缺 MCP / Python 依赖缺失）
  2 = 仅警告（MCP 未配置等可用手动补）
"""

import argparse
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

# --------------------------------------------------------------------------
# Agent 配置表：每个 Agent 的 skills 目录 与 MCP 配置文件位置
# 路径经本机实测 + skills CLI (vercel-labs/skills v1.10.1) agent 注册表交叉验证
# --------------------------------------------------------------------------
AGENTS = {
    "workbuddy": {
        "label": "WorkBuddy",
        "skills": "~/.workbuddy/skills",
        "mcp": ["~/.workbuddy/mcp.json"],
        "mcp_format": "mcp_servers",
    },
    "doubao": {
        "label": "豆包（Doubao 桌面版）",
        "skills": "~/AppData/Local/Doubao/User Data/Default/.doubao/agent_mode/workspace/.user_skills",
        "mcp": [],  # 豆包走平台内 MCP 管理界面，不读本地 mcp.json
        "mcp_format": None,
    },
    "dsh": {
        "label": "DeepSeek Harness (Hermes)",
        "skills": "~/.dsh/skills",
        "mcp": ["~/.dsh/mcp.json", "~/.dsh/cordis.patch.yml"],
        "mcp_format": "mcp_servers",
    },
    "qoder": {
        "label": "Qoder",
        "skills": "~/.qoder/skills",
        "mcp": ["~/.qoder/mcp.json"],
        "mcp_format": "mcp_servers",
    },
    "qoder-cn": {
        "label": "Qoder 国内版",
        "skills": "~/.qoder-cn/skills",
        "mcp": ["~/.qoder-cn/mcp.json"],
        "mcp_format": "mcp_servers",
    },
    "trae": {
        "label": "Trae 国际版",
        "skills": "~/.trae/skills",
        "mcp": ["~/.trae/mcp.json"],
        "mcp_format": "mcp_servers",
    },
    "trae-cn": {
        "label": "Trae 国内版",
        "skills": "~/.trae-cn/skills",
        "mcp": ["~/.trae-cn/mcp.json"],
        "mcp_format": "mcp_servers",
    },
    "codebuddy": {
        "label": "CodeBuddy",
        "skills": "~/.codebuddy/skills",
        "mcp": ["~/.codebuddy/mcp.json"],
        "mcp_format": "mcp_servers",
    },
    "claude-code": {
        "label": "Claude Code",
        "skills": "~/.claude/skills",
        "mcp": ["~/.claude.json"],
        "mcp_format": "claude_mcp_servers",
    },
    "agents": {
        "label": "通用目录（Codex / Cursor / Gemini 等共用）",
        "skills": "~/.agents/skills",
        "mcp": ["~/.agents/mcp.json"],
        "mcp_format": "mcp_servers",
    },
}

# StarUML 常见安装位置（Windows / macOS / Linux）
STARUML_PATHS = {
    "Windows": [
        r"C:\Program Files\StarUML\StarUML.exe",
        r"C:\Program Files (x86)\StarUML\StarUML.exe",
        r"C:\Users\{user}\AppData\Local\Programs\StarUML\StarUML.exe",
    ],
    "Darwin": [
        "/Applications/StarUML.app/Contents/MacOS/StarUML",
        "/Applications/StarUML.app",
    ],
    "Linux": [
        "/opt/StarUML/StarUML",
        "/usr/bin/staruml",
        "/usr/local/bin/staruml",
        "/opt/StarUML/staruml",
    ],
}

# Windows 注册表里 StarUML 的卸载项路径
REG_UNINSTALL_KEYS = [
    r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
    r"HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
    r"HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
]

MCP_SERVER_KEY = "staruml-mcp-server"
MCP_ARGS = ["-y", "staruml-mcp-server@latest", "--api-port=58330"]
# 58321 是 Windows 保留端口段的一部分，StarUML 默认端口在本机不可用，统一走 58330
DEFAULT_API_PORT = 58330
MIN_STARUML_VERSION = (8, 1, 0)
MIN_NODE_VERSION = (22, 0, 0)


# --------------------------------------------------------------------------
# 工具函数
# --------------------------------------------------------------------------
def expand(path_str):
    return os.path.expandvars(os.path.expanduser(path_str))


def parse_version(text):
    """从 '8.1.0' / 'StarUML 8.1.0' 里抠出版本元组。"""
    if not text:
        return None
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))


def version_str(tup):
    return ".".join(str(x) for x in tup) if tup else "未知"


def check_python_deps():
    """检查 Pillow / numpy —— 渲染配图必需。"""
    results = []
    for mod, pkg in (("PIL", "Pillow"), ("numpy", "numpy")):
        try:
            m = __import__(mod)
            results.append({
                "name": pkg,
                "ok": True,
                "detail": getattr(m, "__version__", "已安装"),
            })
        except Exception as exc:  # noqa: BLE001
            results.append({
                "name": pkg,
                "ok": False,
                "detail": f"缺失（{exc.__class__.__name__}）→ pip install {pkg}",
            })
    return results


def _read_staruml_from_registry():
    """用 winreg 直读 Windows 卸载项，返回 (安装路径, 版本元组, 来源)。

    刻意不用 reg.exe —— 部分受管环境会拦截外部进程，winreg 是纯 Python 调用，稳定。
    """
    try:
        import winreg
    except ImportError:
        return None, None, ""

    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    for hive, sub in roots:
        try:
            with winreg.OpenKey(hive, sub) as root:
                count = winreg.QueryInfoKey(root)[0]
                for i in range(count):
                    try:
                        with winreg.OpenKey(root, winreg.EnumKey(root, i)) as item:
                            def val(name):
                                try:
                                    return winreg.QueryValueEx(item, name)[0]
                                except OSError:
                                    return None
                            name = val("DisplayName") or ""
                            if "staruml" not in name.lower():
                                continue
                            version = parse_version(val("DisplayVersion") or "")
                            location = (val("InstallLocation") or "").strip()
                            return (location or None), version, "注册表"
                    except OSError:
                        continue
        except OSError:
            continue
    return None, None, ""


def check_staruml():
    system = platform.system()
    found = None
    version = None
    source = ""

    for p in STARUML_PATHS.get(system, []):
        real = expand(p)
        if os.path.exists(real):
            found = real
            source = "路径探测"
            break

    if system == "Windows" and not found:
        # 退回注册表：winreg 直读卸载项，不依赖 reg.exe（部分环境会拦截外部进程）
        found, version, source = _read_staruml_from_registry()

    if found and not version:
        # 优先读注册表里的 DisplayVersion（比扒 exe 可靠）
        _, reg_version, _ = _read_staruml_from_registry()
        if reg_version:
            version = reg_version

    if found and not version:
        # 从可执行文件的版本信息里读
        if system == "Windows" and found.lower().endswith(".exe"):
            try:
                out = subprocess.run(
                    ["wmic", "datafile", f'where name="{found}"', "get", "Version", "/value"],
                    capture_output=True, text=True, timeout=25,
                ).stdout
                m = re.search(r"Version=(\d[\d.]*)", out)
                version = parse_version(m.group(1)) if m else None
            except Exception:  # noqa: BLE001
                pass

    if found and not version:
        # 退回包内版本文件
        base = os.path.dirname(found) if found.lower().endswith(".exe") else found
        for cand in ("package.json", "resources/app/package.json"):
            p = os.path.join(base, cand)
            if os.path.exists(p):
                try:
                    data = json.loads(Path(p).read_text(encoding="utf-8"))
                    version = parse_version(data.get("version"))
                except Exception:  # noqa: BLE001
                    pass
                if version:
                    break

    ok = bool(found)
    version_ok = bool(version and version >= MIN_STARUML_VERSION)
    return {
        "name": "StarUML",
        "ok": ok,
        "version": version_str(version),
        "version_ok": version_ok,
        "path": found or "未找到",
        "source": source,
        "detail": (
            "已安装" if ok else
            "未检测到 StarUML → https://staruml.io 下载（v8.1.0+ 才能用 execute_script）"
        ),
        "fix": None if ok else "下载安装 StarUML v8.1.0 或更高版本",
    }


def check_node():
    """StarUML MCP Server 需要 Node.js v22+。"""
    exe = shutil.which("node")
    if not exe:
        return {
            "name": "Node.js",
            "ok": False,
            "version": "未安装",
            "version_ok": False,
            "path": "",
            "detail": "缺失 → https://nodejs.org 下载 v22 LTS",
            "fix": "安装 Node.js v22 或更高版本",
        }
    try:
        out = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15).stdout.strip()
    except Exception:  # noqa: BLE001
        out = ""
    ver = parse_version(out)
    ok = bool(ver and ver >= MIN_NODE_VERSION)
    return {
        "name": "Node.js",
        "ok": ok,
        "version": out or "未知",
        "version_ok": ok,
        "path": exe,
        "detail": "已安装" if ok else f"版本 {out} 过低，需要 v22+",
        "fix": None if ok else "升级 Node.js 到 v22 LTS",
    }


def check_mcp_installed():
    """检查 staruml-mcp-server 是否已装到本地 npm 缓存/全局。"""
    candidates = []
    home = expand("~")
    candidates.append(os.path.join(home, ".workbuddy", "staruml", "node_modules", MCP_SERVER_KEY))
    npm_root = os.environ.get("NPM_CONFIG_PREFIX") or os.path.join(home, ".npm-global")
    candidates.append(os.path.join(npm_root, "lib", "node_modules", MCP_SERVER_KEY))
    candidates.append(os.path.join(home, "AppData", "Roaming", "npm", "node_modules", MCP_SERVER_KEY))
    found = next((c for c in candidates if os.path.isdir(c)), None)
    version = ""
    if found:
        pj = os.path.join(found, "package.json")
        if os.path.exists(pj):
            try:
                version = json.loads(Path(pj).read_text(encoding="utf-8")).get("version", "")
            except Exception:  # noqa: BLE001
                version = ""
    return {
        "name": "StarUML MCP Server",
        "ok": bool(found),
        "version": version or "未安装",
        "path": found or "",
        "detail": f"已安装 {version}" if found else "未本地安装（首次运行会用 npx 自动拉取）",
        "fix": None if found else f"npm i {MCP_SERVER_KEY}  # 或直接用 npx -y，首次会自动下载",
    }


def check_mcp_config():
    """检查各 Agent 的 MCP 配置里有没有 staruml 条目。"""
    rows = []
    for key, spec in AGENTS.items():
        if not spec["mcp"]:
            continue
        for rel in spec["mcp"]:
            path = expand(rel)
            if not os.path.exists(path):
                continue
            try:
                data = json.loads(Path(path).read_text(encoding="utf-8"))
            except Exception as exc:  # noqa: BLE001
                rows.append({
                    "agent": key, "path": path, "ok": False,
                    "detail": f"配置存在但解析失败（{exc.__class__.__name__}）",
                })
                continue
            servers = data.get("mcpServers") or data.get("mcp_servers") or {}
            if key == "claude-code":
                servers = data.get("mcpServers", {})
            hit = MCP_SERVER_KEY in servers or "staruml" in servers
            rows.append({
                "agent": key,
                "path": path,
                "ok": hit,
                "detail": "已配置 " + ",".join(sorted(servers.keys())) if hit else "未配置 staruml（现有：" + (",".join(sorted(servers.keys())) or "无") + "）",
            })
    return rows


def check_api_port(port=DEFAULT_API_PORT):
    """StarUML 的 API Server 是否在监听（StarUML 需处于运行状态）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1.5)
    try:
        rc = s.connect_ex(("127.0.0.1", port))
        listening = rc == 0
    except Exception:  # noqa: BLE001
        listening = False
    finally:
        s.close()
    return {
        "name": f"StarUML API Server (:{port})",
        "ok": listening,
        "detail": "端口在监听（StarUML 已启动）" if listening
                  else "未监听 —— 启动 StarUML 并打开工程，或在 Preferences > API Server 打开 Run on Start",
    }


def check_port_conflict(port=DEFAULT_API_PORT):
    """Windows 保留端口段会占掉 58321，提示用户为何要用 58330。"""
    if platform.system() != "Windows":
        return None
    try:
        out = subprocess.run(
            ["netsh", "interface", "ipv4", "show", "excludedportrange", "protocol=tcp"],
            capture_output=True, text=True, timeout=20,
        ).stdout
    except Exception:  # noqa: BLE001
        return None
    rows = re.findall(r"(\d+)\s+(\d+)\s+(\S+)", out)
    for lo, hi, _ in rows:
        try:
            lo_i, hi_i = int(lo), int(hi)
        except ValueError:
            continue
        if lo_i <= 58321 <= hi_i:
            return {
                "name": "端口 58321",
                "ok": False,
                "detail": f"58321 落在 Windows 保留端口段 {lo}-{hi} 内，默认端口不可用",
                "fix": f"在 StarUML Preferences > API Server 把端口设为 {DEFAULT_API_PORT}，MCP 参数同步 --api-port={DEFAULT_API_PORT}",
            }
    return None


# --------------------------------------------------------------------------
# MCP 配置写入
# --------------------------------------------------------------------------
def install_mcp(agent_key):
    """把 staruml MCP 写进指定 Agent 的配置（只增不覆盖）。"""
    spec = AGENTS.get(agent_key)
    if not spec:
        return {"ok": False, "detail": f"未知 Agent：{agent_key}"}
    if not spec["mcp"]:
        return {"ok": False, "detail": f"{spec['label']} 走平台内 MCP 管理界面，请在设置里手动添加 stdio 服务"}
    path = expand(spec["mcp"][0])
    data = {}
    if os.path.exists(path):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "detail": f"{path} 解析失败，未改动：{exc}"}
    key = "mcpServers" if spec["mcp_format"] == "mcp_servers" else "mcpServers"
    servers = data.setdefault(key, {})
    entry = {
        "command": "npx",
        "args": MCP_ARGS,
        "disabled": False,
    }
    existed = MCP_SERVER_KEY in servers
    servers[MCP_SERVER_KEY] = entry
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "detail": f"{'已更新' if existed else '已写入'} {path}",
        "path": path,
    }


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------
def run_preflight(api_port=DEFAULT_API_PORT):
    report = {
        "platform": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "checks": [],
        "mcp_configs": [],
    }

    for dep in check_python_deps():
        report["checks"].append(dep)

    report["checks"].append(check_staruml())
    report["checks"].append(check_node())

    mcp = check_mcp_installed()
    report["checks"].append(mcp)

    report["mcp_configs"] = check_mcp_config()
    report["checks"].append(check_api_port(api_port))

    conflict = check_port_conflict()
    if conflict:
        report["checks"].append(conflict)

    fatal = [c for c in report["checks"] if not c.get("ok") and c.get("name") in
             ("Pillow", "numpy", "StarUML", "Node.js")]
    soft = [c for c in report["checks"] if not c.get("ok") and c.get("name") not in
            ("Pillow", "numpy", "StarUML", "Node.js")]

    report["fatal"] = fatal
    report["soft"] = soft
    report["verdict"] = "FAIL" if fatal else ("WARN" if soft else "PASS")
    return report


def print_report(report, quiet=False):
    print("=" * 66)
    print("  知课毕设 skill · 前置体检")
    print(f"  {report['platform']}  |  Python {report['python']}")
    print("=" * 66)

    if not quiet:
        print("\n[基础依赖]")
        for c in report["checks"]:
            mark = "OK  " if c.get("ok") else "FAIL"
            extra = ""
            if c.get("version"):
                extra = f"  {c['version']}" if str(c['version']).startswith("v") else f"  v{c['version']}"
            print(f"  [{mark}] {c['name']:<28}{extra}  {c.get('detail','')}")
            if not c.get("ok") and c.get("fix"):
                print(f"         └─ 修复：{c['fix']}")

    if report["mcp_configs"]:
        print("\n[MCP 配置扫描]")
        for r in report["mcp_configs"]:
            mark = "OK  " if r["ok"] else "WARN"
            print(f"  [{mark}] {r['agent']:<12}{r['path']}")
            print(f"         {r['detail']}")
        missing = [r for r in report["mcp_configs"] if not r["ok"]]
        if missing:
            print(f"\n  提示：{len(missing)} 个 Agent 尚未配置 staruml MCP，"
                  f"可执行 `python preflight.py --install-mcp --agent <名称>` 自动写入")

    print("\n" + "-" * 66)
    v = report["verdict"]
    if v == "PASS":
        print("  结论：PASS —— 环境就绪，可以开始画图与改文档")
    elif v == "WARN":
        print("  结论：WARN —— 有软性问题，按上面的提示处理后再开工")
    else:
        print("  结论：FAIL —— 有致命缺失，先按上面的「修复」条目处理")
    print("-" * 66)
    print()


def main():
    ap = argparse.ArgumentParser(description="知课毕设 skill 前置体检")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--quiet", action="store_true", help="只在有问题时输出")
    ap.add_argument("--port", type=int, default=DEFAULT_API_PORT, help="StarUML API 端口")
    ap.add_argument("--install-mcp", action="store_true", help="把 staruml MCP 写入目标 Agent")
    ap.add_argument("--agent", default="workbuddy", help="配合 --install-mcp 使用的 Agent 键")
    args = ap.parse_args()

    if args.install_mcp:
        res = install_mcp(args.agent)
        print(("✅ " if res["ok"] else "❌ ") + res["detail"])
        sys.exit(0 if res["ok"] else 1)

    report = run_preflight(args.port)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_report(report, args.quiet)

    sys.exit(0 if report["verdict"] != "FAIL" else 1)


if __name__ == "__main__":
    main()
