#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
按图注定位文档中**已存在**的图片，替换其二进制内容，并按新图真实像素比
重新计算显示尺寸（EMU），保证等比不拉伸。

用于全部 24 张绘图（图2-1~2-11、图3-1~3-13）的重绘换图。
按图注定位前一张图片，替换二进制与显示尺寸；不触碰图注文字与段落样式。
"""
import os
import re
import shutil
import sys
import zipfile

from lxml import etree
from PIL import Image

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"

EMU_PER_CM = 360000
MAX_W_CM = 15.0
MAX_H_CM = 20.0

CAPTION_MAP = {
    "图2-1": "图2-1_用户认证模块用例图.png",
    "图2-2": "图2-2_课程管理模块用例图.png",
    "图2-3": "图2-3_音频采集与上传模块用例图.png",
    "图2-4": "图2-4_语音转写模块用例图.png",
    "图2-5": "图2-5_AI结构化生成模块用例图.png",
    "图2-6": "图2-6_笔记管理模块用例图.png",
    "图2-7": "图2-7_复习计划模块用例图.png",
    "图2-8": "图2-8_管理后台模块用例图.png",
    "图2-9": "图2-9_知课智能体模块用例图.png",
    "图2-10": "图2-10_作业与签到模块用例图.png",
    "图2-11": "图2-11_AI讲台模块用例图.png",
    "图3-1": "图3-1_知课平台系统架构图.png",
    "图3-2": "图3-2_系统功能模块结构图.png",
    "图3-3": "图3-3_系统ER图.png",
    "图3-4": "图3-4_用户认证模块类图.png",
    "图3-5": "图3-5_用户登录时序图.png",
    "图3-6": "图3-6_用户注册时序图.png",
    "图3-7": "图3-7_音频上传模块类图.png",
    "图3-8": "图3-8_音频上传时序图.png",
    "图3-9": "图3-9_语音转写时序图.png",
    "图3-10": "图3-10_复习调度模块类图.png",
    "图3-11": "图3-11_提交复习时序图.png",
    "图3-12": "图3-12_课堂生成与回流时序图.png",
    "图3-13": "图3-13_讲台子系统类图.png",
}


def text_of(p):
    return "".join(x.text or "" for x in p.iter(W + "t")).strip()


def main(docx_path, img_dir, out_path=None):
    out_path = out_path or docx_path
    tmp = docx_path + ".tmp"
    shutil.copyfile(docx_path, tmp)

    zin = zipfile.ZipFile(tmp)
    names = zin.namelist()
    data = {n: zin.read(n) for n in names}
    zin.close()

    doc = etree.fromstring(data["word/document.xml"])
    rels = etree.fromstring(data["word/_rels/document.xml.rels"])
    rid2target = {r.get("Id"): r.get("Target") for r in rels}

    body = doc.find(W + "body")
    paras = list(body.iter(W + "p"))

    report = []
    for i, p in enumerate(paras):
        t = text_of(p)
        m = re.match(r"^图\s*(\d+-\d+)", t)
        if not m:
            continue
        cap = f"图{m.group(1)}"
        fname = CAPTION_MAP.get(cap)
        if not fname:
            continue

        # 往前找最近的图片段落
        pic_para = None
        for j in range(i - 1, max(-1, i - 5), -1):
            if list(paras[j].iter(A + "blip")):
                pic_para = paras[j]
                break
        if pic_para is None:
            raise RuntimeError(f"{cap} 前找不到图片段落")

        blip = next(pic_para.iter(A + "blip"))
        rid = blip.get(R + "embed")
        target = rid2target.get(rid)
        if not target:
            raise RuntimeError(f"{cap} 的 rId {rid} 无对应关系")
        mname = "word/" + target.replace("\\", "/")

        fpath = os.path.join(img_dir, fname)
        if not os.path.exists(fpath):
            raise RuntimeError(f"图片不存在: {fpath}")
        with Image.open(fpath) as im:
            pw, ph = im.size

        w_cm = MAX_W_CM
        h_cm = w_cm * ph / pw
        if h_cm > MAX_H_CM:
            h_cm = MAX_H_CM
            w_cm = h_cm * pw / ph
        w_emu = int(w_cm * EMU_PER_CM)
        h_emu = int(h_cm * EMU_PER_CM)

        # 替换二进制
        data[mname] = open(fpath, "rb").read()

        # 修正显示尺寸（wp:extent 与 a:ext 都要改，否则 Word 里会拉伸）
        n_ext = 0
        for ext in pic_para.iter(WP + "extent"):
            ext.set("cx", str(w_emu))
            ext.set("cy", str(h_emu))
            n_ext += 1
        for ext in pic_para.iter(A + "ext"):
            ext.set("cx", str(w_emu))
            ext.set("cy", str(h_emu))
            n_ext += 1
        if n_ext == 0:
            raise RuntimeError(f"{cap} 未找到 extent 元素")

        report.append((cap, mname, pw, ph, round(w_cm, 2), round(h_cm, 2)))
        print(f"  {cap:8s} {mname:24s} {pw}x{ph}px -> {w_cm:.2f}x{h_cm:.2f}cm")

    data["word/document.xml"] = etree.tostring(
        doc, xml_declaration=True, encoding="UTF-8", standalone=True)

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in names:
            zo.writestr(n, data[n])
    os.remove(tmp)

    print(f"\n✓ 已替换 {len(report)} 张图 -> {out_path}")
    return report


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
