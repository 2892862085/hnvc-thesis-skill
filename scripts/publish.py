#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
publish.py —— 把 skill 仓库发布到 GitHub / Gitee

做三件事：
  1. 在 skill 目录里初始化 git 仓库（幂等，已存在就复用）
  2. 首次提交（幂等，没有变更就跳过）
  3. 推送到 GitHub / Gitee（可同时推两端）

用法：
  python publish.py init                     # 只初始化仓库 + 首次提交
  python publish.py push --github            # 推 GitHub
  python publish.py push --gitee             # 推 Gitee
  python publish.py push --github --gitee    # 同时推两端
  python publish.py status                   # 看当前状态（远端、提交、脏文件）

推送需要凭据：
  - GitHub：gh CLI 登录过（gh auth login），或 PAT / SSH
  - Gitee：**必须先配好个人访问令牌**（设置 → 私人令牌 → 勾 projects），
    或把公钥贴到 Gitee 的「SSH 公钥」设置里
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
GITIGNORE_BLOCK = """__pycache__/
*.pyc
*.pyo
*.bak
*.log
.work/
work/
dist/
build/
out/
node_modules/
.DS_Store
Thumbs.db
.vscode/
.idea/
*.swp
*_原始备份-*.docx
*.tmp
"""


def run(args, cwd=None, check=True, capture=True):
    proc = subprocess.run(
        args, cwd=str(cwd or SKILL_ROOT),
        capture_output=capture, text=True,
        encoding="utf-8", errors="replace",
    )
    if check and proc.returncode != 0:
        print(f"❌ 命令失败：{' '.join(args)}")
        if capture:
            print((proc.stdout or "") + (proc.stderr or ""))
        raise SystemExit(proc.returncode)
    return proc


def git_available():
    return shutil.which("git") is not None


def ensure_repo():
    if not git_available():
        print("❌ 未找到 git，请先安装：https://git-scm.com/downloads")
        raise SystemExit(1)
    if not (SKILL_ROOT / ".git").exists():
        print("→ 初始化 git 仓库")
        run(["git", "init", "-b", "main"])
    else:
        print("→ git 仓库已存在，复用")


def ensure_identity():
    name = run(["git", "config", "user.name"], check=False).stdout.strip()
    email = run(["git", "config", "user.email"], check=False).stdout.strip()
    missing = []
    if not name:
        missing.append("user.name")
    if not email:
        missing.append("user.email")
    if missing:
        print("⚠ 缺少 git 身份配置：" + "、".join(missing))
        print("   请先执行：")
        print('     git config --global user.name "xiaocai"')
        print('     git config --global user.email "你的邮箱"')
        raise SystemExit(1)
    print(f"→ git 身份：{name} <{email}>")


def ensure_gitignore():
    path = SKILL_ROOT / ".gitignore"
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    missing = [l for l in GITIGNORE_BLOCK.strip().splitlines()
               if l.strip() and l.strip() not in current]
    if missing:
        with path.open("a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(missing) + "\n")
        print(f"→ .gitignore 补齐 {len(missing)} 条")


def commit(message="feat: 湖南工程职业技术学院任务书与说明书 skill"):
    status = run(["git", "status", "--porcelain"]).stdout.strip()
    if not status:
        print("→ 工作区干净，跳过提交")
        return
    print("→ git add")
    run(["git", "add", "-A"])
    print("→ git commit")
    run(["git", "commit", "-m", message])
    print("→ 已提交")


def show_status():
    print("=" * 66)
    print("  发布状态")
    print("=" * 66)
    print("仓库路径:", SKILL_ROOT)
    if not (SKILL_ROOT / ".git").exists():
        print("状态：未初始化")
        return
    print("\n[远端]")
    print(run(["git", "remote", "-v"], check=False).stdout.strip() or "（无）")
    print("\n[分支]")
    print(run(["git", "branch", "-vv"], check=False).stdout.strip())
    print("\n[最近提交]")
    print(run(["git", "log", "--oneline", "-5"], check=False).stdout.strip())
    print("\n[未提交改动]")
    print(run(["git", "status", "--porcelain"], check=False).stdout.strip() or "（无）")
    print("=" * 66)


def push_github(repo=None):
    print("\n── GitHub ──")
    if shutil.which("gh"):
        auth = run(["gh", "auth", "status"], check=False)
        if auth.returncode == 0:
            print("→ gh CLI 已登录，直接建仓推送")
            if repo is None:
                repo = "hnvc-thesis-skill"
            exists = run(["gh", "repo", "view", repo], check=False).returncode == 0
            if not exists:
                run(["gh", "repo", "create", repo, "--public",
                     "--source=.", "--remote=origin", "--push"], capture=False)
            else:
                run(["git", "remote", "remove", "origin"], check=False)
                run(["gh", "repo", "create", repo, "--public",
                     "--source=.", "--remote=origin", "--push"], capture=False)
            return True
        print("→ gh CLI 未登录，尝试直接 push origin")
    remotes = run(["git", "remote"], check=False).stdout.split()
    if "origin" not in remotes:
        print("❌ 没有 origin 远端，且 gh CLI 未登录。")
        print("   请执行：gh auth login   或   git remote add origin <你的仓库地址>")
        return False
    run(["git", "push", "-u", "origin", "main"], capture=False)
    return True


def push_gitee(repo=None, owner=None):
    print("\n── Gitee ──")
    remotes = run(["git", "remote"], check=False).stdout.split()
    if "gitee" not in remotes:
        if not owner or not repo:
            print("❌ 未配置 gitee 远端。请提供 --owner <用户名> --repo <仓库名>，")
            print("   或先手动执行：")
            print("     git remote add gitee https://gitee.com/<用户名>/<仓库名>.git")
            return False
        url = f"https://gitee.com/{owner}/{repo}.git"
        print(f"→ 添加远端 gitee → {url}")
        run(["git", "remote", "add", "gitee", url])
    print("→ 推送（凭据提示时：用户名填 Gitee 用户名，密码填【私人令牌】）")
    proc = run(["git", "push", "-u", "gitee", "main"], check=False, capture=False)
    return proc.returncode == 0


def main():
    ap = argparse.ArgumentParser(description="发布 skill 到 GitHub / Gitee")
    ap.add_argument("action", choices=["init", "push", "status"], help="要执行的动作")
    ap.add_argument("--github", action="store_true", help="推送到 GitHub")
    ap.add_argument("--gitee", action="store_true", help="推送到 Gitee")
    ap.add_argument("--repo", help="仓库名，如 hnvc-thesis-skill")
    ap.add_argument("--owner", help="Gitee 用户名")
    ap.add_argument("-m", "--message", default="feat: 湖南工程职业技术学院任务书与说明书 skill")
    args = ap.parse_args()

    if args.action == "status":
        show_status()
        return 0

    ensure_repo()
    ensure_identity()
    ensure_gitignore()

    if args.action == "init":
        commit(args.message)
        show_status()
        return 0

    # push
    ok = True
    if args.github:
        ok = push_github(args.repo) and ok
    if args.gitee:
        ok = push_gitee(args.repo, args.owner) and ok
    if not args.github and not args.gitee:
        print("请指定 --github / --gitee / 两者都要")
        return 1
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
