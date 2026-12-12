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


def _gitee_api(path, token, method="GET", payload=None):
    """调用 Gitee v5 API，返回解析后的 JSON。"""
    import json as _json
    import urllib.error
    import urllib.request

    url = f"https://gitee.com/api/v5{path}"
    if token:
        url += ("&" if "?" in path else "?") + f"access_token={token}"
    data = _json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={"Content-Type": "application/json", "User-Agent": "hnvc-skill-publish"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        return {"__http_error__": exc.code, "message": body[:300]}
    try:
        return _json.loads(body)
    except Exception:  # noqa: BLE001
        return {"message": body[:300]}


def gitee_create_repo(repo, token, owner=None):
    """用令牌通过 API 自行建仓。返回 (ok, login, message)。"""
    if not token:
        return False, None, "缺少令牌（--token 或环境变量 GITEE_TOKEN）"

    who = _gitee_api("/user", token)
    login = who.get("login") if isinstance(who, dict) else None
    if not login:
        return False, None, f"令牌无效或无权访问：{who}"
    if owner and owner != login:
        print(f"⚠️  令牌属于 {login}，与指定 owner={owner} 不符；以令牌账号为准")

    exists = _gitee_api(f"/repos/{login}/{repo}", token)
    if isinstance(exists, dict) and exists.get("full_name"):
        print(f"→ 仓库已存在：{exists['full_name']}（跳过创建）")
        return True, login, "already-exists"

    res = _gitee_api(
        "/user/repos", token, method="POST",
        payload={
            "name": repo, "path": repo, "private": False, "auto_init": False,
            "description": "湖南工程职业技术学院毕业设计任务书与说明书生成 skill（作者 xiaocai）。",
        },
    )
    if isinstance(res, dict) and res.get("full_name"):
        print(f"→ 建仓成功：{res['full_name']}（private={res.get('private')}）")
        return True, login, "created"
    return False, login, str(res)[:300]


def gitee_set_public(repo, token, login=None, branch="main"):
    """把仓库改为公开。注意：空仓库不允许直接改公开，必须先推送内容。"""
    login = login or (_gitee_api("/user", token) or {}).get("login")
    if not login:
        return False
    res = _gitee_api(
        f"/repos/{login}/{repo}", token, method="PATCH",
        payload={
            "name": repo, "private": False, "public": True,
            "default_branch": branch,
        },
    )
    if isinstance(res, dict) and res.get("full_name"):
        print(f"→ 已设为公开：private={res.get('private')} default_branch={res.get('default_branch')}")
        return True
    return False


def push_gitee(repo=None, owner=None, token=None):
    print("\n── Gitee ──")
    login = owner
    if token:
        ok, login, msg = gitee_create_repo(repo, token, owner)
        if not ok:
            print(f"❌ 建仓失败：{msg}")
            return False
        owner = login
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
    else:
        want = f"https://gitee.com/{owner}/{repo}.git" if owner and repo else None
        cur = run(["git", "remote", "get-url", "gitee"], check=False).stdout.strip()
        if want and cur != want:
            print(f"→ 更新远端地址 → {want}")
            run(["git", "remote", "set-url", "gitee", want])

    if token and owner:
        # 令牌走临时 URL，不落进 .git/config
        tmp = f"https://{owner}:{token}@gitee.com/{owner}/{repo}.git"
        print("→ 推送（令牌临时注入 URL，不写入 .git/config）")
        proc = run(["git", "push", tmp, "main"], check=False, capture=False)
        ok = proc.returncode == 0
    else:
        print("→ 推送（凭据提示时：用户名填 Gitee 用户名，密码填【私人令牌】）")
        proc = run(["git", "push", "-u", "gitee", "main"], check=False, capture=False)
        ok = proc.returncode == 0

    if ok and token:
        # 空仓库不允许直接改公开，推送后再改
        gitee_set_public(repo, token, owner)
    return ok


def main():
    ap = argparse.ArgumentParser(description="发布 skill 到 GitHub / Gitee")
    ap.add_argument("action", choices=["init", "push", "status"], help="要执行的动作")
    ap.add_argument("--github", action="store_true", help="推送到 GitHub")
    ap.add_argument("--gitee", action="store_true", help="推送到 Gitee")
    ap.add_argument("--repo", help="仓库名，如 hnvc-thesis-skill")
    ap.add_argument("--owner", help="Gitee 用户名（给了令牌就以令牌所属账号为准）")
    ap.add_argument("--token", help="Gitee 私人令牌；不给则读环境变量 GITEE_TOKEN")
    ap.add_argument("-m", "--message", default="feat: 湖南工程职业技术学院任务书与说明书 skill")
    args = ap.parse_args()

    token = args.token or os.environ.get("GITEE_TOKEN") or None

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
        ok = push_gitee(args.repo, args.owner, token) and ok
    if not args.github and not args.gitee:
        print("请指定 --github / --gitee / 两者都要")
        return 1
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
