#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
install.py —— 知课毕设 skill 一键安装器

把本 skill 装进本机各个 Agent 的技能目录，并可选写入 StarUML MCP 配置。

支持的 Agent（目录经本机实测 + skills CLI agent 注册表交叉验证）：

  workbuddy   WorkBuddy                        ~/.workbuddy/skills
  doubao      豆包桌面版                      %LOCALAPPDATA%/Doubao/User Data/Default/.doubao/agent_mode/workspace/.user_skills
  dsh         DeepSeek Harness (Hermes)       ~/.dsh/skills
  qoder       Qoder 国际版                    ~/.qoder/skills
  qoder-cn    Qoder 国内版                    ~/.qoder-cn/skills
  trae        Trae 国际版                     ~/.trae/skills
  trae-cn     Trae 国内版                     ~/.trae-cn/skills
  codebuddy   CodeBuddy                       ~/.codebuddy/skills
  claude-code Claude Code                     ~/.claude/skills
  agents      通用目录(Codex/Cursor 等)       ~/.agents/skills

用法：
  python install.py                          # 交互式：列出检测到的 Agent，逐个询问
  python install.py --all                    # 装到所有已检测到的 Agent
  python install.py --agent workbuddy,qoder  # 装到指定 Agent
  python install.py --all --with-mcp         # 同时写入 StarUML MCP 配置
  python install.py --list                   # 只列出检测情况，不安装
  python install.py --all --dry-run          # 演练，只打印将要做什么
  python install.py --all --uninstall        # 卸载
  python install.py --all --from-zip <路径>   # 从 zip 安装（离线场景）

Windows 一句话安装（PowerShell）：
  irm https://raw.githubusercontent.com/<owner>/<repo>/main/install.ps1 | iex

macOS / Linux 一句话安装：
  curl -fsSL https://raw.githubusercontent.com/<owner>/<repo>/main/install.sh | bash
"""

import argparse
import json
import os
import shutil
import sys
import zipfile
from pathlib import Path

SKILL_NAME = "湖南工程职业技术学院任务书和说明书skill作者xiaocai"
SKILL_SLUG = "hnvc-thesis-skill"

AGENTS = {
    "workbuddy": {
        "label": "WorkBuddy",
        "skills": "~/.workbuddy/skills",
        "mcp": "~/.workbuddy/mcp.json",
        "mcp_readonly": False,
        "detect": ["~/.workbuddy"],
    },
    "doubao": {
        "label": "豆包桌面版",
        "skills": "~/AppData/Local/Doubao/User Data/Default/.doubao/agent_mode/workspace/.user_skills",
        "mcp": None,  # 走平台内 MCP 管理界面
        "mcp_readonly": True,
        "detect": [
            "~/AppData/Local/Doubao/User Data/Default/.doubao/agent_mode/workspace",
            "~/Library/Application Support/Doubao/.doubao/agent_mode/workspace",
            "~/Library/Application Support/DoubaoWork/.doubaowork/agent_mode/workspace",
        ],
    },
    "dsh": {
        "label": "DeepSeek Harness (Hermes)",
        "skills": "~/.dsh/skills",
        "mcp": "~/.dsh/mcp.json",
        "mcp_readonly": False,
        "detect": ["~/.dsh", "~/.hermes"],
    },
    "qoder": {
        "label": "Qoder 国际版",
        "skills": "~/.qoder/skills",
        "mcp": "~/.qoder/mcp.json",
        "mcp_readonly": False,
        "detect": ["~/.qoder"],
    },
    "qoder-cn": {
        "label": "Qoder 国内版",
        "skills": "~/.qoder-cn/skills",
        "mcp": "~/.qoder-cn/mcp.json",
        "mcp_readonly": False,
        "detect": ["~/.qoder-cn"],
    },
    "trae": {
        "label": "Trae 国际版",
        "skills": "~/.trae/skills",
        "mcp": "~/.trae/mcp.json",
        "mcp_readonly": False,
        "detect": ["~/.trae"],
    },
    "trae-cn": {
        "label": "Trae 国内版",
        "skills": "~/.trae-cn/skills",
        "mcp": "~/.trae-cn/mcp.json",
        "mcp_readonly": False,
        "detect": ["~/.trae-cn"],
    },
    "codebuddy": {
        "label": "CodeBuddy",
        "skills": "~/.codebuddy/skills",
        "mcp": "~/.codebuddy/mcp.json",
        "mcp_readonly": False,
        "detect": ["~/.codebuddy"],
    },
    "claude-code": {
        "label": "Claude Code",
        "skills": "~/.claude/skills",
        "mcp": "~/.claude.json",
        "mcp_readonly": False,
        "detect": ["~/.claude"],
    },
    "agents": {
        "label": "通用目录（Codex / Cursor / Gemini 等共用）",
        "skills": "~/.agents/skills",
        "mcp": "~/.agents/mcp.json",
        "mcp_readonly": False,
        "detect": ["~/.agents", "~/.codex", "~/.cursor"],
    },
}

MCP_SERVER_KEY = "staruml-mcp-server"
MCP_ARGS = ["-y", "staruml-mcp-server@latest", "--api-port=58330"]


def expand(p):
    return os.path.expandvars(os.path.expanduser(p))


def detect_agent(key):
    spec = AGENTS[key]
    hits = [expand(d) for d in spec["detect"] if os.path.isdir(expand(d))]
    skills_dir = expand(spec["skills"])
    return {
        "key": key,
        "label": spec["label"],
        "skills_dir": skills_dir,
        "skills_exists": os.path.isdir(skills_dir),
        "detected": bool(hits),
        "evidence": hits,
    }


def skill_source_dir():
    """定位 skill 源目录（本脚本所在 skill 根）。"""
    return Path(__file__).resolve().parent.parent


def copy_skill(src_root, dest_dir, dry_run=False):
    """把 skill 目录复制到目标位置，返回结果字典。"""
    dest = Path(dest_dir) / SKILL_NAME
    existed = dest.exists()
    if existed and not dry_run:
        backup = dest.with_name(dest.name + ".bak")
        if backup.exists():
            shutil.rmtree(backup)
        shutil.copytree(dest, backup)

    if dry_run:
        return {"ok": True, "dry_run": True, "dest": str(dest), "existed": existed}

    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(src_root, dest, ignore=shutil.ignore_patterns(
        "__pycache__", "*.pyc", ".git", ".DS_Store", "*.bak",
    ))
    return {"ok": True, "dest": str(dest), "existed": existed,
            "backup": str(dest.with_name(dest.name + ".bak")) if existed else None}


def uninstall(dest_dir):
    dest = Path(dest_dir) / SKILL_NAME
    if not dest.exists():
        return {"ok": False, "detail": "未安装"}
    shutil.rmtree(dest)
    return {"ok": True, "detail": f"已移除 {dest}"}


def write_mcp(agent_key, dry_run=False):
    spec = AGENTS.get(agent_key)
    if not spec:
        return {"ok": False, "detail": f"未知 Agent：{agent_key}"}
    if spec["mcp_readonly"] or not spec["mcp"]:
        return {"ok": False, "detail": f"{spec['label']} 请在平台内 MCP 管理界面手动添加 stdio 服务"}
    path = expand(spec["mcp"])
    data = {}
    if os.path.exists(path):
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "detail": f"{path} 解析失败，未改动：{exc}"}
    servers = data.setdefault("mcpServers", {})
    existed = MCP_SERVER_KEY in servers
    servers[MCP_SERVER_KEY] = {
        "command": "npx",
        "args": MCP_ARGS,
        "disabled": False,
    }
    if dry_run:
        return {"ok": True, "dry_run": True, "detail": f"将写入 {path}"}
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "detail": f"{'已更新' if existed else '已写入'} {path}"}


def extract_zip(zip_path, workdir):
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        zf.extractall(workdir)
    # 找到含 SKILL.md 的那一层
    for candidate in workdir.rglob("SKILL.md"):
        return candidate.parent
    return None


def print_detect(rows):
    print("=" * 70)
    print("  检测到的 Agent")
    print("=" * 70)
    for r in rows:
        mark = "✔" if r["detected"] else "✘"
        state = "已装" if r["skills_exists"] else "目录待建"
        print(f"  [{mark}] {r['label']:<34} {state}")
        print(f"       技能目录：{r['skills_dir']}")
    print("=" * 70)


def main():
    ap = argparse.ArgumentParser(description="知课毕设 skill 一键安装器")
    ap.add_argument("--agent", help="逗号分隔的 Agent 键；不填则交互式询问")
    ap.add_argument("--all", action="store_true", help="装到所有已检测到的 Agent")
    ap.add_argument("--with-mcp", action="store_true", help="同时写入 StarUML MCP 配置")
    ap.add_argument("--list", action="store_true", help="只列出检测情况")
    ap.add_argument("--dry-run", action="store_true", help="演练，不实际改动")
    ap.add_argument("--uninstall", action="store_true", help="卸载")
    ap.add_argument("--from-zip", help="从本地 zip 安装（离线）")
    args = ap.parse_args()

    rows = [detect_agent(k) for k in AGENTS]

    if args.list:
        print_detect(rows)
        return 0

    # 选目标
    if args.all:
        targets = [r for r in rows if r["detected"]]
        if not targets:
            print("⚠ 未检测到任何已安装的 Agent。可用 --agent <键> 强制指定。")
            print_detect(rows)
            return 1
    elif args.agent:
        keys = [k.strip() for k in args.agent.split(",") if k.strip()]
        bad = [k for k in keys if k not in AGENTS]
        if bad:
            print(f"❌ 未知 Agent：{', '.join(bad)}")
            print(f"   可用：{', '.join(AGENTS.keys())}")
            return 1
        targets = [detect_agent(k) for k in keys]
    else:
        print_detect(rows)
        avail = [r for r in rows if r["detected"]]
        if not avail:
            print("⚠ 未检测到已安装的 Agent，请用 --agent <键> 指定。")
            return 1
        print("\n要装到哪些 Agent？（输入序号，逗号分隔；回车=全部检测到的）")
        for i, r in enumerate(avail, 1):
            print(f"  {i}. {r['label']}")
        raw = input("> ").strip()
        if not raw:
            targets = avail
        else:
            idxs = []
            for part in raw.split(","):
                part = part.strip()
                if part.isdigit() and 1 <= int(part) <= len(avail):
                    idxs.append(int(part) - 1)
            targets = [avail[i] for i in idxs] or avail

    # 定位源目录
    if args.from_zip:
        src_root = extract_zip(args.from_zip, Path(os.environ.get("TEMP", "/tmp")) / "hnvc-skill-unzip")
        if not src_root:
            print(f"❌ zip 里没找到 SKILL.md：{args.from_zip}")
            return 1
    else:
        src_root = skill_source_dir()
        if not (src_root / "SKILL.md").exists():
            print(f"❌ 源目录不完整，缺 SKILL.md：{src_root}")
            return 1

    print(f"\n源目录：{src_root}")
    print(f"目标技能名：{SKILL_NAME}\n")

    all_ok = True
    for r in targets:
        label = r["label"]
        print(f"── {label} ──")
        if args.uninstall:
            res = uninstall(r["skills_dir"])
            print(f"  {'✅' if res['ok'] else 'ℹ'} {res['detail']}")
            all_ok = all_ok and res["ok"]
        else:
            res = copy_skill(src_root, r["skills_dir"], args.dry_run)
            if res.get("dry_run"):
                print(f"  [演练] 将安装到 {res['dest']}"
                      f"{'（已存在，会先备份）' if res['existed'] else ''}")
            else:
                print(f"  ✅ 已安装 → {res['dest']}")
                if res.get("backup"):
                    print(f"     旧版本备份：{res['backup']}")
        if args.with_mcp and not args.uninstall:
            m = write_mcp(r["key"], args.dry_run)
            print(f"  {'✅' if m['ok'] else '⚠'} MCP：{m['detail']}")
        print()

    print("=" * 70)
    if args.uninstall:
        print("卸载完成。")
    else:
        print("安装完成。重启对应 Agent（或新开一个对话）即可加载。")
        print("使用前请先跑一次环境体检：")
        print("  python scripts/preflight.py")
    print("=" * 70)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
