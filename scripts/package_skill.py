#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
package_skill.py —— skill 打包器（带排除规则）

与 skill-creator 自带的 package_skill.py 相比：
  - 排除 .git（否则包会 bloated 30MB 还带完整提交历史）
  - 排除 __pycache__ / *.pyc / *.bak / .DS_Store
  - 保留 assets 下的二进制（docx 模板、参考图）
  - 打包后自动校验：SKILL.md frontmatter 合法性 + 关键文件齐全

用法：
  python package_skill.py <skill目录> [输出目录]
"""

import sys
import zipfile
from pathlib import Path

EXCLUDE_DIRS = {
    ".git", "__pycache__", ".idea", ".vscode", "node_modules",
    ".pytest_cache", ".mypy_cache", ".ruff_cache",
}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".bak", ".log", ".tmp", ".swp"}
EXCLUDE_NAMES = {".DS_Store", "Thumbs.db"}


def should_skip(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    for part in rel.parts:
        if part in EXCLUDE_DIRS:
            return True
    if path.name in EXCLUDE_NAMES:
        return True
    if path.suffix.lower() in EXCLUDE_SUFFIX:
        return True
    return False


def validate(root: Path):
    problems = []
    skill_md = root / "SKILL.md"
    if not skill_md.exists():
        problems.append("缺 SKILL.md")
        return problems

    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---"):
        problems.append("SKILL.md 缺 frontmatter 起始 ---")
        return problems
    end = text.find("\n---", 3)
    if end == -1:
        problems.append("SKILL.md frontmatter 未闭合")
        return problems
    fm = text[3:end]

    import re
    m = re.search(r"^name:\s*(.+)$", fm, re.M)
    if not m:
        problems.append("frontmatter 缺 name")
    else:
        name = m.group(1).strip()
        if not re.match(r"^[a-z0-9-]+$", name):
            problems.append(f"name '{name}' 非 hyphen-case")
        if name.startswith("-") or name.endswith("-") or "--" in name:
            problems.append(f"name '{name}' 首尾或连续连字符非法")
    if "description:" not in fm:
        problems.append("frontmatter 缺 description")

    for required in ("references", "scripts", "assets"):
        if not (root / required).is_dir():
            problems.append(f"缺目录 {required}/")
    return problems


def main():
    if len(sys.argv) < 2:
        print("Usage: python package_skill.py <skill目录> [输出目录]")
        return 1

    skill_path = Path(sys.argv[1]).resolve()
    output_dir = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path.cwd()

    if not skill_path.is_dir():
        print(f"❌ 目录不存在：{skill_path}")
        return 1

    problems = validate(skill_path)
    if problems:
        print("❌ 校验未通过：")
        for p in problems:
            print(f"   - {p}")
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)
    zip_filename = output_dir / f"{skill_path.name}.zip"

    count = 0
    with zipfile.ZipFile(zip_filename, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(skill_path.rglob("*")):
            if not file_path.is_file():
                continue
            if should_skip(file_path, skill_path):
                continue
            arcname = file_path.relative_to(skill_path.parent)
            zf.write(file_path, arcname)
            count += 1

    size_mb = zip_filename.stat().st_size / 1024 / 1024
    print(f"✅ 打包完成：{zip_filename}")
    print(f"   文件数：{count}  |  体积：{size_mb:.2f} MB")

    # 回读校验
    with zipfile.ZipFile(zip_filename) as zf:
        names = zf.namelist()
        bad = zf.testzip()
        if bad:
            print(f"❌ 压缩包损坏：{bad}")
            return 1
        if any("/.git/" in n for n in names):
            print("❌ 包里混进了 .git")
            return 1
        need = [
            f"{skill_path.name}/SKILL.md",
            f"{skill_path.name}/README.md",
            f"{skill_path.name}/LICENSE",
            f"{skill_path.name}/install.ps1",
            f"{skill_path.name}/install.sh",
        ]
        missing = [n for n in need if n not in names]
        if missing:
            print("❌ 缺文件：" + ", ".join(missing))
            return 1
        refs = sum(1 for n in names if "/references/" in n)
        imgs = sum(1 for n in names if "/assets/" in n)
        tmpl = sum(1 for n in names if n.endswith(".docx"))
        print(f"   references：{refs}  |  assets：{imgs}  |  docx 模板：{tmpl}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
