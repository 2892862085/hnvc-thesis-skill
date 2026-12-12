#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
一键生成知课毕设全部 24 张单色配图（11 张用例图 + 13 张第 3 章图）。

用法:
    python build_all.py <输出目录> [--no-podium]

输出目录中的文件名与说明书图注一一对应，可直接交给 build_docx.py。
--no-podium 只生成基础 21 张，不生成讲台新增的图2-11/3-12/3-13，
也不会用更新版覆盖图3-1/图3-2。
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RENDERERS = os.path.join(HERE, "renderers")


def run(script, *args):
    cmd = [sys.executable, os.path.join(RENDERERS, script)] + [str(a) for a in args]
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=RENDERERS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", help="图片输出目录")
    ap.add_argument("--no-podium", action="store_true",
                    help="只出基础 21 张图")
    args = ap.parse_args()

    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    run("fig_usecase.py", out)
    run("fig_arch.py", os.path.join(out, "图3-1_知课平台系统架构图.png"))
    run("fig_func.py", os.path.join(out, "图3-2_系统功能模块结构图.png"))
    run("fig_er.py", os.path.join(out, "图3-3_系统ER图.png"))
    run("fig_class.py", out)
    run("fig_seq.py", out)

    if not args.no_podium:
        pod = os.path.join(out, ".podium")
        run("fig_update_podium.py", pod)
        for name in os.listdir(pod):
            if name.lower().endswith(".png"):
                shutil.copy2(os.path.join(pod, name), os.path.join(out, name))

    pngs = [n for n in os.listdir(out) if n.lower().endswith(".png")]
    print("\nDONE: %d PNG -> %s" % (len(pngs), out))
    if len(pngs) != 24:
        print("WARNING: 期望 24 张 PNG，实际 %d 张，请检查渲染日志" % len(pngs))


if __name__ == "__main__":
    main()
