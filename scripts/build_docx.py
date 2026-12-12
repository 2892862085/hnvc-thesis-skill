#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
把 24 张配图装配进毕业设计说明书（按图注定位，等比缩放，不动样式）。

用法:
    python build_docx.py <源docx> <图片目录> <输出docx> [--ensure-podium]

--ensure-podium:
    源文档若还没有「图2-11 / 图3-12 / 图3-13」三段及对应图片，
    先用 update_docx_podium.py 插入这些段落，再做全量换图。
    已经含这三段的文档不要重复加该参数，否则会重复插入。

注意：源文件若正被 Word/WPS/编辑器预览占用，写入会失败。
先关闭预览，或把输出指向另一个文件再人工覆盖。
"""
import argparse
import os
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
    ap.add_argument("src")
    ap.add_argument("imgdir")
    ap.add_argument("out")
    ap.add_argument("--ensure-podium", action="store_true")
    args = ap.parse_args()

    src = os.path.abspath(args.src)
    imgdir = os.path.abspath(args.imgdir)
    out = os.path.abspath(args.out)

    working = src
    tmp = None
    if args.ensure_podium:
        tmp = src + ".podium.tmp.docx"
        run("update_docx_podium.py", src, imgdir, tmp)
        working = tmp

    try:
        run("replace_existing.py", working, imgdir, out)
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)

    print("\nDONE -> %s" % out)


if __name__ == "__main__":
    main()
