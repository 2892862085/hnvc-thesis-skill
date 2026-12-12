#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
把讲台子系统内容最小侵入地写入毕业设计说明书。

原则（格式不改变）：
  * 只做两类操作：①在现有单 run 段落内做文本替换（保留字体/字号/段落格式）；
                 ②在既有图注段后插入新段落，新段落**克隆**同类型的现有段落 XML
                   （正文段 / 图片段 / 图注段 / 标题段），因此样式与原文完全一致。
  * 不改动任何已有段落的样式、不重排、不动页眉页脚、目录域、表格结构。
  * 输入被 WPS/editor_sdk 锁定时，写到 out_path 临时文件。

用法: python update_docx_podium.py <源docx> <图片目录> <输出docx>
"""
import copy
import os
import re
import sys

from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph

W = qn

NEWFIGS = {
    "图2-11": ("图2-11_AI讲台模块用例图.png", 5.90),
    "图3-12": ("图3-12_课堂生成与回流时序图.png", 5.90),
    "图3-13": ("图3-13_讲台子系统类图.png", 5.90),
    "图3-1":  ("图3-1_知课平台系统架构图.png", 5.90),
    "图3-2":  ("图3-2_系统功能模块结构图.png", 5.90),
}


def para_text(p):
    return "".join(t.text or "" for t in p._p.iter(qn("w:t")))


def set_para_text(p, text):
    """保留首个 run 的 rPr，把整段文字写进第一个 w:t，其余 run 删除。"""
    runs = p.runs
    if not runs:
        p.add_run(text)
        return
    first = runs[0]
    first.text = text
    for r in runs[1:]:
        r._r.getparent().remove(r._r)


def find_para(doc, predicate):
    for i, p in enumerate(doc.paragraphs):
        if predicate(para_text(p)):
            return i, p
    raise RuntimeError("未找到锚点段落")


def clone_para_after(anchor_p, template_p, text=None):
    """克隆模板段落 XML 插到锚点之后；如给 text 则改写克隆段文字。"""
    newp = copy.deepcopy(template_p._p)
    # 去掉书签，避免重复 id
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for b in newp.findall(qn(tag)):
            newp.remove(b)
    anchor_p._p.addnext(newp)
    np = Paragraph(newp, anchor_p._parent)
    if text is not None:
        set_para_text(np, text)
    return np


def clone_image_para_after(anchor_p, template_img_p, img_path, width_cm):
    """克隆一个已有图片段落，替换其图片二进制与显示尺寸。"""
    newp = copy.deepcopy(template_img_p._p)
    for tag in ("w:bookmarkStart", "w:bookmarkEnd"):
        for b in newp.findall(qn(tag)):
            newp.remove(b)
    anchor_p._p.addnext(newp)
    np = Paragraph(newp, anchor_p._parent)

    # 用 python-docx 的 add_picture 机制建立新关系：先清空克隆段的 drawing，
    # 再在同名 run 上重新插图，最后把新 drawing 移回，保持段落 pPr 不变。
    # 简化：直接操作关系与 a:blip。
    from PIL import Image
    from docx.shared import Cm
    # 找到克隆段里唯一的 drawing run
    blip = next(newp.iter(qn("a:blip")))
    run = None
    for r in np.runs:
        if r._r.find(qn("w:drawing")) is not None:
            run = r
            break
    if run is None:
        raise RuntimeError("克隆图片段未找到 drawing run")
    # 删除旧 drawing
    old_drawing = run._r.find(qn("w:drawing"))
    run._r.remove(old_drawing)
    # 用 add_picture 生成新的 drawing（会建立 relationship）
    new_run = np.add_run()
    pic = new_run.add_picture(img_path, width=Cm(width_cm))
    new_drawing = new_run._r.find(qn("w:drawing"))
    new_run._r.remove(new_drawing)
    run._r.append(new_drawing)
    # 删除临时的空 run
    if len(new_run._r) == 0:
        new_run._r.getparent().remove(new_run._r)
    return np


def main(src, imgdir, out):
    doc = Document(src)

    # ---------- 1) 文本口径替换（单 run，安全） ----------
    repl = [
        ("305 个端点", "360 个端点"),
        ("305 个 RESTful 端点", "360 个 RESTful 端点"),
        ("30 个 Controller 类", "39 个 Controller 类"),
        ("共暴露 305 个 RESTful 端点", "共暴露 360 个 RESTful 端点"),
        ("扩展至 63 张表", "扩展至 70 张表"),
        ("作业与签到十个功能模块", "作业与签到、AI 讲台十一个功能模块"),
        ("作业与签到十个功能模块。", "作业与签到、AI 讲台十一个功能模块。"),
        ("签到、作业共 11 个业务模块", "签到、作业、讲台共 12 个业务模块"),
        ("三端调用点与后端端点的匹配率达到 94.4%（288/305）",
         "三端调用点与后端端点的匹配率达到 94.4%（288/305）；新增的讲台子系统沿用同一接口前缀 /api/v1/podium"),
        ("本节以用户认证、音频上传与复习调度三个核心场景为例",
         "本节以用户认证、音频上传、复习调度与课堂生成四个核心场景为例"),
    ]
    changed = 0
    for p in doc.paragraphs:
        t = para_text(p)
        nt = t
        for a, b in repl:
            if a in nt:
                nt = nt.replace(a, b)
        if nt != t and len(p.runs) == 1:
            set_para_text(p, nt)
            changed += 1
        elif nt != t:
            # 多 run 段落：逐 run 替换
            for r in p.runs:
                for a, b in repl:
                    if a in r.text:
                        r.text = r.text.replace(a, b)
            changed += 1
    print(f"文本替换段落数: {changed}")

    # ---------- 2) 准备模板段落 ----------
    # 正文段模板：普通首行缩进段（2.2 里的模块描述段）
    _, body_tpl = find_para(doc, lambda t: t.startswith("（1）用户认证模块。"))
    # 图注段模板
    _, cap_tpl = find_para(doc, lambda t: t.startswith("图2-1 用户认证模块用例图"))
    # 图片段模板（图2-1 前面的图片段）
    idx_cap, _ = find_para(doc, lambda t: t.startswith("图2-1 用户认证模块用例图"))
    img_tpl = doc.paragraphs[idx_cap - 1]
    # Heading3 模板
    _, h3_tpl = find_para(doc, lambda t: t.startswith("3.5.1 用户认证模块类图"))
    # Heading2 模板（4.2.x 是 Heading 3；5.x 才是 Heading 2）
    _, h2_tpl = find_para(doc, lambda t: t.startswith("4.2.1 数据看板"))       # Heading 3
    _, h2_real_tpl = find_para(doc, lambda t: t.startswith("5.6 退出系统测试"))  # Heading 2
    # Heading1 模板不用

    # ---------- 3) 图2-11：讲台模块用例图（2.2 末） ----------
    _, anchor = find_para(doc, lambda t: t.startswith("图2-10 作业与签到模块用例图"))
    body11 = ("（11）AI 讲台模块。讲台子系统把一堂课的内容生成与播放纳入平台：学生提交主题后，"
              "系统经讲台 BFF 调用两阶段生成流程产出大纲与多场景课堂，播放过程中的发言、白板与交互数据"
              "回流为复习卡片与自测题；教师负责课堂生成、素材管理与发布，管理员负责能力网关、配额与审计。"
              "三角色通过接口、服务、引擎与 Agent 工具四层收口实现细粒度权限控制。AI 讲台模块用例图如图 2-11 所示。")
    p1 = clone_para_after(anchor, body_tpl, body11)
    p2 = clone_image_para_after(p1, img_tpl,
                                os.path.join(imgdir, NEWFIGS["图2-11"][0]),
                                NEWFIGS["图2-11"][1])
    clone_para_after(p2, cap_tpl, "图2-11 AI讲台模块用例图")
    print("已插入 图2-11 三件套")

    # ---------- 4) 3.5.9 / 3.5.10 详细设计 ----------
    _, anchor = find_para(doc, lambda t: t.startswith("图3-11 提交复习时序图"))
    h1 = clone_para_after(anchor, h3_tpl, "3.5.9 课堂生成与回流时序图")
    t1 = clone_para_after(h1, body_tpl,
        "课堂生成的时序为：学生或教师填写主题并提交，Web 前端调用讲台 BFF 的 POST /api/v1/podium/lessons 接口；"
        "BFF 先向 MySQL 写入课堂桥表与生成任务并返回 runId，经额度校验后调用讲台引擎执行两阶段生成，"
        "引擎通过 SSE 逐条推送大纲与场景进度；确认大纲后完成场景生成并返回课堂标识。播放结束后，"
        "BFF 调用复习模块对讲稿做二次改写并生成闪卡与自测题，回流结果进入今日复习。若额度不足或越权，"
        "接口返回 40300 业务错误码及替代建议。课堂生成与回流时序图如图 3-12 所示。")
    i1 = clone_image_para_after(t1, img_tpl,
                                os.path.join(imgdir, NEWFIGS["图3-12"][0]),
                                NEWFIGS["图3-12"][1])
    clone_para_after(i1, cap_tpl, "图3-12 课堂生成与回流时序图")

    h2 = clone_para_after(doc.paragraphs[
        [i for i,p in enumerate(doc.paragraphs) if para_text(p)=="图3-12 课堂生成与回流时序图"][0]
    ], h3_tpl, "3.5.10 讲台子系统类图")
    t2 = clone_para_after(h2, body_tpl,
        "讲台子系统由课堂、生成任务、回流记录、讲台 BFF 服务与能力网关等核心类构成。课堂类持有课堂标识、"
        "属主、引擎课堂号与场景数量，一个课堂产生一条或多条生成任务并沉淀一条回流记录；"
        "BFF 服务负责提交生成、鉴权、回流与导出；能力网关以白名单方式登记逻辑能力名、最低角色与审计动作，"
        "只对受控能力开放调用，不提供任意路径代理。类之间的关系如图 3-13 所示。")
    i2 = clone_image_para_after(t2, img_tpl,
                                os.path.join(imgdir, NEWFIGS["图3-13"][0]),
                                NEWFIGS["图3-13"][1])
    clone_para_after(i2, cap_tpl, "图3-13 讲台子系统类图")
    print("已插入 3.5.9 / 3.5.10 及图3-12 / 图3-13")

    # ---------- 4b) 2.3 用例描述补讲台用例说明 ----------
    _, anchor = find_para(doc, lambda t: t.startswith("10.作业与签到功能用例说明") or t.startswith("10．作业与签到功能用例说明"))
    # 找到 表2-10 段落作为锚点（用例说明段在它前面）
    idx_t210, _ = find_para(doc, lambda t: t.strip() == "表2-10 作业与签到功能用例描述")
    anchor_t210 = doc.paragraphs[idx_t210]
    tcase = clone_para_after(anchor_t210, body_tpl,
        "11.AI讲台功能用例说明。该用例描述学生提交主题生成课堂并在播放后将内容沉淀为复习卡片的全过程："
        "前置条件为用户已登录且具备对应角色权限；活动步骤包括填写主题与场景类型、提交生成请求、"
        "确认大纲、观看课堂播放、触发回流；后置条件为生成课堂记录、回流笔记与复习卡片并写入审计日志。"
        "扩展点包括额度不足返回 40300、大纲暂挂延后生成、生成失败可凭幂等键重试，"
        "以及越权访问在接口、服务、引擎、工具四层中的任一层被拦截。该用例的八项要素与前表一致，不再另列。")
    print("已插入 2.3 讲台用例说明段")

    # ---------- 5) 4.2.5 讲台实现 ----------
    _, anchor = find_para(doc, lambda t: t.startswith("图4-44 运行审计与评测结果web端截图"))
    h = clone_para_after(anchor, h2_tpl, "4.2.5 AI 讲台管理实现")
    clone_para_after(h, body_tpl,
        "管理端提供 AI 讲台治理能力，包括能力网关配置、课堂配额设置、模型映射查看与审计日志查询。"
        "能力网关以矩阵形式展示各能力的名称、上游路由、最低角色与开关状态，管理员可逐个调用并查看原始返回；"
        "高危操作采用打字确认，所有写操作写入审计日志。课堂生成进度通过 SSE 实时推送，失败或过期任务"
        "可消耗一次额度重新提交；导出支持离线 HTML、PPTX、ZIP 与 MP4 四种形态，其中 MP4 需显式启用渲染服务。")

    # ---------- 6) 5.x 讲台测试 ----------
    _, anchor = find_para(doc, lambda t: t.startswith("表5-10 退出系统测试用例表"))
    h2b = clone_para_after(anchor, h2_real_tpl, "5.7 AI 讲台模块测试")
    clone_para_after(h2b, body_tpl,
        "讲台模块测试覆盖权限边界、生成状态机与回流质量三条主线。权限测试以三角色身份分别验证 38 条功能点，"
        "其中 12 条负向用例验证越权访问被拒绝，包括学生直连引擎读取他人课堂返回 403/404、"
        "学生通过 Agent 请求发布或改模型被拒绝并给出替代建议。生成测试验证大纲确认、场景推进、"
        "失败重试与额度扣减的一致性；回流测试抽查 20 张卡片的可用率不低于 70%、剔除率低于 20%。"
        "端到端在 mock 引擎下完成 18 步全通过，涵盖换票、提交生成、确认大纲、场景生成、播放遥测、"
        "回流沉淀与导出下载；真引擎下的跨子域免登录与 MP4 出片需在接入外部模型通道后复验。")

    doc.save(out)
    print(f"\n✓ 已保存 -> {out}")
    print("注意：新插入的图片已写入文档，图注编号 2-11 / 3-12 / 3-13 顺延。")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
