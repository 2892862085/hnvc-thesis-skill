#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
把 v2 目录下的配图插入说明书 docx，替换「【问题图片在此插入图片】」占位段落。

要点：
  1. 逐个占位段落定位（按文档顺序与图注配对），绝不误插
  2. 图片按**真实像素宽高比**换算显示尺寸（EMU），等比缩放，绝不拉伸
  3. 显示宽度按 Word 正文可用宽度上限自适应（同时限制最大高度，避免超一页）
  4. 段落保持居中，图片前后各留一个空行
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
PIC = "{http://schemas.openxmlformats.org/drawingml/2006/picture}"
RELNS = "{http://schemas.openxmlformats.org/package/2006/relationships}"

EMU_PER_CM = 360000
EMU_PER_PX = 9525

PLACEHOLDER = "【问题图片在此插入图片】"

# 图注关键词 -> 图片文件名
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
    "图3-1": "图3-1_知课平台系统架构图.png",
    "图3-2": "图3-2_系统功能模块结构图.png",
    "图3-3": "图3-3_系统ER图.png",
}

# 版面约束（厘米）
MAX_W_CM = 15.0        # 正文可用宽度上限
MAX_H_CM = 20.0        # 单图最大高度（避免超出一页）


def text_of(p):
    return "".join(x.text or "" for x in p.iter(W + "t")).strip()


def find_targets(doc):
    """返回 [(占位段落, 图注编号)]，按文档顺序。"""
    body = doc.find(W + "body")
    paras = list(body.iter(W + "p"))
    out = []
    for i, p in enumerate(paras):
        if PLACEHOLDER not in text_of(p):
            continue
        # 往后找最近的图注
        cap = None
        for j in range(i + 1, min(i + 6, len(paras))):
            t = text_of(paras[j])
            m = re.match(r"^图\s*(\d+-\d+)", t)
            if m:
                cap = f"图{m.group(1)}"
                break
        if cap is None:
            raise RuntimeError(f"第 {i} 段占位符后找不到图注")
        out.append((p, cap))
    return out


def build_run(img_rel_id, name, w_emu, h_emu, doc_pr_id):
    """构造一个包含图片的 w:r 元素。"""
    r = etree.SubElement(etree.Element(W + "p"), W + "r")  # 占位，稍后 detach
    r = etree.Element(W + "r")
    drawing = etree.SubElement(r, W + "drawing")
    inline = etree.SubElement(drawing, WP + "inline",
                              nsmap={"wp": WP[1:-1], "a": A[1:-1], "pic": PIC[1:-1]})
    inline.set("distT", "0")
    inline.set("distB", "0")
    inline.set("distL", "0")
    inline.set("distR", "0")

    ext = etree.SubElement(inline, WP + "extent")
    ext.set("cx", str(int(w_emu)))
    ext.set("cy", str(int(h_emu)))
    eff = etree.SubElement(inline, WP + "effectExtent")
    for k in ("l", "t", "r", "b"):
        eff.set(k, "0")
    dpr = etree.SubElement(inline, WP + "docPr")
    dpr.set("id", str(doc_pr_id))
    dpr.set("name", name)
    etree.SubElement(inline, WP + "cNvGraphicFramePr")
    graphic = etree.SubElement(inline, A + "graphic")
    gdata = etree.SubElement(graphic, A + "graphicData")
    gdata.set("uri", "http://schemas.openxmlformats.org/drawingml/2006/picture")

    pic = etree.SubElement(gdata, PIC + "pic")
    nv = etree.SubElement(pic, PIC + "nvPicPr")
    cnv = etree.SubElement(nv, PIC + "cNvPr")
    cnv.set("id", str(doc_pr_id))
    cnv.set("name", name)
    etree.SubElement(nv, PIC + "cNvPicPr")
    blipfill = etree.SubElement(pic, PIC + "blipFill")
    blip = etree.SubElement(blipfill, A + "blip")
    blip.set(R + "embed", img_rel_id)
    stretch = etree.SubElement(blipfill, A + "stretch")
    etree.SubElement(stretch, A + "fillRect")
    sppr = etree.SubElement(pic, PIC + "spPr")
    xfrm = etree.SubElement(sppr, A + "xfrm")
    off = etree.SubElement(xfrm, A + "off")
    off.set("x", "0")
    off.set("y", "0")
    e2 = etree.SubElement(xfrm, A + "ext")
    e2.set("cx", str(int(w_emu)))
    e2.set("cy", str(int(h_emu)))
    geom = etree.SubElement(sppr, A + "prstGeom")
    geom.set("prst", "rect")
    etree.SubElement(geom, A + "avLst")
    return r


def main(docx_path, img_dir):
    tmp = docx_path + ".tmp"
    shutil.copyfile(docx_path, tmp)

    zin = zipfile.ZipFile(tmp)
    names = zin.namelist()
    data = {n: zin.read(n) for n in names}
    zin.close()

    doc = etree.fromstring(data["word/document.xml"])
    rels = etree.fromstring(data["word/_rels/document.xml.rels"])

    targets = find_targets(doc)
    print(f"发现 {len(targets)} 处占位符")

    # 已存在的图片关系 id 最大值
    used_rids = [r.get("Id") for r in rels]
    next_rid = 1
    while f"rId{next_rid}" in used_rids:
        next_rid += 1

    media_idx = 1
    while f"word/media/image{media_idx}.png" in data:
        media_idx += 1

    report = []
    for k, (para, cap) in enumerate(targets, 1):
        fname = CAPTION_MAP.get(cap)
        if not fname:
            raise RuntimeError(f"{cap} 未配置图片文件")
        fpath = os.path.join(img_dir, fname)
        if not os.path.exists(fpath):
            raise RuntimeError(f"图片不存在: {fpath}")

        with Image.open(fpath) as im:
            pw, ph = im.size

        # ---- 等比换算显示尺寸 ----
        w_cm = MAX_W_CM
        h_cm = w_cm * ph / pw
        if h_cm > MAX_H_CM:
            h_cm = MAX_H_CM
            w_cm = h_cm * pw / ph
        w_emu = int(w_cm * EMU_PER_CM)
        h_emu = int(h_cm * EMU_PER_CM)

        # ---- 写入 media 与关系 ----
        mname = f"word/media/image{media_idx}.png"
        data[mname] = open(fpath, "rb").read()
        rid = f"rId{next_rid}"
        rel = etree.SubElement(rels, RELNS + "Relationship")
        rel.set("Id", rid)
        rel.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/"
                        "relationships/image")
        rel.set("Target", f"media/image{media_idx}.png")
        media_idx += 1
        next_rid += 1
        while f"rId{next_rid}" in [r.get("Id") for r in rels]:
            next_rid += 1

        # ---- 用图片段落替换占位段落 ----
        newp = etree.Element(W + "p")
        pPr = etree.SubElement(newp, W + "pPr")
        jc = etree.SubElement(pPr, W + "jc")
        jc.set(W + "val", "center")
        sp = etree.SubElement(pPr, W + "spacing")
        sp.set(W + "before", "120")
        sp.set(W + "after", "120")
        newp.append(build_run(rid, os.path.splitext(fname)[0], w_emu, h_emu, 1000 + k))

        para.getparent().replace(para, newp)
        report.append((cap, fname, pw, ph, round(w_cm, 2), round(h_cm, 2)))
        print(f"  [{k}/{len(targets)}] {cap}  {pw}x{ph}px -> {w_cm:.2f}x{h_cm:.2f}cm")

    data["word/document.xml"] = etree.tostring(
        doc, xml_declaration=True, encoding="UTF-8", standalone=True)
    data["word/_rels/document.xml.rels"] = etree.tostring(
        rels, xml_declaration=True, encoding="UTF-8", standalone=True)

    # ---- 写回（保持原压缩顺序，并把新 media 追加到末尾）----
    with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in names:
            zo.writestr(n, data[n])
        for n in data:
            if n not in names:
                zo.writestr(n, data[n])

    os.remove(tmp)
    print(f"\n✓ 已写入 {docx_path}")
    return report


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
