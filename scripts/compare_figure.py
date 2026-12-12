#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
把生成的配图与模板参考图做结构化自比对：单色性 / 直线虚线 / 圆与椭圆闭合 / 尺寸比。

用法:
    python compare_figure.py <生成图> <参考图> [--json 输出.json] [--side 并排图.png]

参考图来自 assets/模板参考图/（按图注命名）。脚本只做"格式性"比对，
不比对图里写的具体业务名词——业务内容必须与用户项目对应，由人工核对。
"""
import argparse
import json
import os

import cv2
import numpy as np
from PIL import Image, ImageOps, ImageDraw


def load_gray(path, max_dim=1600):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    scale = min(1.0, max_dim / max(w, h))
    if scale < 1.0:
        im = im.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    arr = np.asarray(im)
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    return im.size, arr, gray


def check_monochrome(rgb):
    mx = rgb.max(axis=2).astype(int)
    mn = rgb.min(axis=2).astype(int)
    spread = mx - mn
    total = spread.size
    colored = int((spread > 18).sum())
    return {
        "colored_ratio": round(colored / total, 5),
        "pass": colored / total < 0.005,
        "note": "彩色/非灰阶像素占比应低于 0.5%",
    }


def _ink(gray):
    # 白底黑线：像素越暗越可能是线
    return (gray < 160).astype(np.uint8)


def check_lines(gray):
    ink = _ink(gray)
    h, w = ink.shape
    # 统计横向、纵向游程长度（连续黑像素）
    runs = []
    for row in ink:
        idx = np.flatnonzero(row)
        if idx.size < 8:
            continue
        breaks = np.where(np.diff(idx) > 1)[0]
        starts = np.r_[0, breaks + 1]
        ends = np.r_[breaks, idx.size - 1]
        runs.extend((idx[e] - idx[s] + 1) for s, e in zip(starts, ends) if e > s)
    for col in ink.T:
        idx = np.flatnonzero(col)
        if idx.size < 8:
            continue
        breaks = np.where(np.diff(idx) > 1)[0]
        starts = np.r_[0, breaks + 1]
        ends = np.r_[breaks, idx.size - 1]
        runs.extend((idx[e] - idx[s] + 1) for s, e in zip(starts, ends) if e > s)
    runs = np.array(sorted(runs))
    long_runs = int((runs >= 40).sum())
    short_runs = int((runs < 12).sum())
    return {
        "runs": len(runs),
        "long_runs_ge40": long_runs,
        "short_runs_lt12": short_runs,
        "max_run": int(runs.max()) if runs.size else 0,
        "note": "实线应产生长游程；虚线由大量短游程组成。短/长比例异常先查线型画反",
    }


def check_ellipses(gray):
    ink = _ink(gray)
    contours, _ = cv2.findContours(ink, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    circles = []
    for c in contours:
        if len(c) < 12:
            continue
        (cx, cy), r = cv2.minEnclosingCircle(c)
        if r < 6:
            continue
        area = cv2.contourArea(c)
        peri = cv2.arcLength(c, True)
        if peri <= 0:
            continue
        circ = 4 * np.pi * area / (peri * peri)   # 1=圆, ~0.6=椭圆/不规则
        solidity = area / (np.pi * r * r) if r > 0 else 0
        if 0.35 < solidity < 1.15:
            circles.append({
                "cx": round(float(cx), 1), "cy": round(float(cy), 1),
                "r": round(float(r), 1),
                "circularity": round(float(circ), 3),
                "solidity": round(float(solidity), 3),
            })
    closed = sum(1 for c in circles if c["circularity"] >= 0.45)
    return {
        "ellipse_like": len(circles),
        "closed_like": closed,
        "items": circles[:30],
        "note": "圆/椭圆（用例、ER 属性）应闭合；circularity 明显偏低多为断口或画成方框",
    }


def compare_size(size_a, size_b):
    ar = size_a[0] / size_a[1] if size_a[1] else 0
    br = size_b[0] / size_b[1] if size_b[1] else 0
    return {
        "gen": size_a, "ref": size_b,
        "gen_ratio": round(ar, 3), "ref_ratio": round(br, 3),
        "ratio_diff": round(abs(ar - br), 3),
        "pass": abs(ar - br) < 0.12,
        "note": "宽高比差异过大说明布局结构变了，重点查直线长度与椭圆分布",
    }


def side_by_side(a_path, b_path, out_path):
    a = Image.open(a_path).convert("RGB")
    b = Image.open(b_path).convert("RGB")
    target_h = 900
    def fit(im):
        w, h = im.size
        s = target_h / h
        return im.resize((int(w * s), target_h), Image.LANCZOS)
    a, b = fit(a), fit(b)
    canvas = Image.new("RGB", (a.width + b.width + 24, target_h + 40), "white")
    canvas.paste(a, (0, 40))
    canvas.paste(b, (a.width + 24, 40))
    dr = ImageDraw.Draw(canvas)
    dr.text((6, 12), "GENERATED", fill=(0, 0, 0))
    dr.text((a.width + 30, 12), "REFERENCE", fill=(0, 0, 0))
    dr.line([(a.width + 12, 0), (a.width + 12, target_h + 40)], fill=(120, 120, 120), width=1)
    canvas.save(out_path)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("generated")
    ap.add_argument("reference")
    ap.add_argument("--json")
    ap.add_argument("--side")
    args = ap.parse_args()

    size_a, rgb_a, gray_a = load_gray(args.generated)
    size_b, rgb_b, gray_b = load_gray(args.reference)
    report = {
        "generated": os.path.abspath(args.generated),
        "reference": os.path.abspath(args.reference),
        "monochrome_generated": check_monochrome(rgb_a),
        "monochrome_reference": check_monochrome(rgb_b),
        "lines_generated": check_lines(gray_a),
        "lines_reference": check_lines(gray_b),
        "ellipses_generated": check_ellipses(gray_a),
        "ellipses_reference": check_ellipses(gray_b),
        "size": compare_size(size_a, size_b),
    }
    # 宽高比只是提示：不同项目的图内容不同，宽高比本来就不该相同。
    # 硬判据只查格式底线：单色、有实线长游程、有闭合椭圆/圆。
    report["verdict"] = (
        report["monochrome_generated"]["pass"]
        and report["lines_generated"]["long_runs_ge40"] > 0
        and report["ellipses_generated"]["closed_like"] > 0
    )
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if not report["size"]["pass"]:
        print("\n[提示] 宽高比与参考图不同，仅作人工核对线索，不判定失败（项目内容不同属正常）")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            f.write(text)
    if args.side:
        side_by_side(args.generated, args.reference, args.side)
        print("\nside-by-side ->", args.side)
    print("\nVERDICT:", "PASS" if report["verdict"] else "NEEDS REVIEW")


if __name__ == "__main__":
    main()
