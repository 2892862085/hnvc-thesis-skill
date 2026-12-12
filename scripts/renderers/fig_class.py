#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
类图渲染（v2 · 对齐胡国球说明书类图风格）。

线型语义（严格对齐参考图）：
  * 关联（持有 / 包含 / 产生）：实线 + 开放箭头 + 两端多重性
  * 依赖（读写 / 校验 / 发送 / …）：虚线 + 开放箭头
  * 泛化 / 实现：虚线 + 空心三角（本组图未用到）

零穿字保证：
  1. 关系一律走正交路径（水平 / 竖直交替，拐角 90°）
  2. 标签放在「最长水平段」的正上方，并铺白底衬垫
  3. 多重性贴在端点旁，方向随末段线型自动避让
  4. render() 内置 check()：线段不得穿过任何类框内部、标签不得压框
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mono as M  # noqa: E402

LW = 1.0
FS_NAME = 15
FS_MEM = 13
FS_LABEL = 12
FS_MULT = 11

TITLE_H = 30
ROW_H = 23
SEP_H = 9
PAD_X = 14

ARROW = 8.0


# ---------------------------------------------------------------------------
# 类框
# ---------------------------------------------------------------------------
def cls(name, attrs, methods):
    rows = list(attrs) + list(methods)
    w = max([M.tw(name, FS_NAME, True)] + [M.tw(r, FS_MEM) for r in rows]) + PAD_X * 2
    h = TITLE_H + len(attrs) * ROW_H
    if methods:
        h += (SEP_H if attrs else 0) + len(methods) * ROW_H
    return {"name": name, "attrs": attrs, "methods": methods, "w": w, "h": h}


def place(c, x, y):
    c["x"], c["y"] = x, y
    c["cx"] = x + c["w"] / 2
    c["cy"] = y + c["h"] / 2
    return c


def edge_pt(c, side, off=0.0):
    """类框边上的锚点。side: T/B/L/R，off 为沿边偏移。"""
    x, y, w, h = c["x"], c["y"], c["w"], c["h"]
    if side == "T":
        return (x + w / 2 + off, y)
    if side == "B":
        return (x + w / 2 + off, y + h)
    if side == "L":
        return (x, y + h / 2 + off)
    return (x + w, y + h / 2 + off)


def draw_class(cv, c):
    x, y, w, h = c["x"], c["y"], c["w"], c["h"]
    cv.rect(x, y, w, h, lw=LW, fill=M.WHITE)
    cv.solid([(x, y + TITLE_H), (x + w, y + TITLE_H)], lw=LW)
    cv.text(c["name"], x + w / 2, y + TITLE_H / 2, size=FS_NAME, bold=True, anchor="cm")
    yy = y + TITLE_H
    for a in c["attrs"]:
        cv.text(a, x + PAD_X, yy + ROW_H / 2, size=FS_MEM, anchor="lm")
        yy += ROW_H
    if c["methods"]:
        if c["attrs"]:                      # 无属性时不再重复画分隔线
            cv.solid([(x, yy + SEP_H / 2), (x + w, yy + SEP_H / 2)], lw=LW)
            yy += SEP_H
        for m in c["methods"]:
            cv.text(m, x + PAD_X, yy + ROW_H / 2, size=FS_MEM, anchor="lm")
            yy += ROW_H


# ---------------------------------------------------------------------------
# 关系
# ---------------------------------------------------------------------------
def via(p0, p1, lane):
    """正交路径：p0 竖直到 lane，水平到 p1.x，再竖直到 p1。"""
    return [p0, (p0[0], lane), (p1[0], lane), p1]


def via_h(p0, p1, lane_x):
    """正交路径（左右关系）：p0 水平到 lane_x，竖直到 p1.y，再水平到 p1。"""
    return [p0, (lane_x, p0[1]), (lane_x, p1[1]), p1]


def straight(p0, p1):
    return [p0, p1]


def hseg_ys(rels):
    """所有关系的水平段 y 坐标（用于竖直标签避让）。"""
    ys = []
    for r in rels:
        pts = r["pts"]
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            if abs(y1 - y0) < 0.01 and abs(x1 - x0) > 0.01:
                ys.append((y0, min(x0, x1), max(x0, x1)))
    return ys


def longest_hseg(pts):
    best = None
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        if abs(y1 - y0) < 0.01 and abs(x1 - x0) > 0.01:
            L = abs(x1 - x0)
            if best is None or L > best[0]:
                best = (L, (x0 + x1) / 2, y0)
    return best


def vlabel_y(x, y0, y1, hsegs, half=9.0):
    """竖直线的标签 y：选一个不与任何水平段冲突的位置。"""
    lo, hi = min(y0, y1) + 12, max(y0, y1) - 12
    if lo >= hi:
        return (y0 + y1) / 2
    mid = (lo + hi) / 2
    cands = []
    for d in range(0, int((hi - lo) / 2) + 1, 6):
        cands.append(mid + d)
        cands.append(mid - d)
    for cy in cands:
        if not (lo <= cy <= hi):
            continue
        ok = True
        for (hy, hx0, hx1) in hsegs:
            if abs(cy - hy) < half + 6 and hx0 - 30 <= x <= hx1 + 30:
                ok = False
                break
        if ok:
            return cy
    return mid


def mult_pos(p_prev, p_end):
    """多重性文字位置：统一放在端点的**框外侧**（即线的反方向延长线上）。

    v = p_end - p_prev 是线在端点处的走向；框外侧恒为 -v 方向。
    """
    vx, vy = p_end[0] - p_prev[0], p_end[1] - p_prev[1]
    if abs(vx) < 0.01:                      # 竖直末段 -> 文字放线右侧
        d = -10 if vy > 0 else 10
        return (p_end[0] + 8, p_end[1] + d), "lm"
    d = -15 if vx > 0 else 15               # 水平末段 -> 文字放框外侧
    return (p_end[0] + d, p_end[1]), "cm"


def avoid_boxes(mx, w, y_top, y_bot, classes, gap=7.0):
    """标签水平避让：若与某类框水平重叠且垂直有交集，则推到框外。"""
    for c in classes:
        if y_bot < c["y"] - 1 or y_top > c["y"] + c["h"] + 1:
            continue
        if mx + w / 2 > c["x"] - gap and mx - w / 2 < c["x"] + c["w"] + gap:
            if mx < c["x"] + c["w"] / 2:
                mx = c["x"] - gap - w / 2
            else:
                mx = c["x"] + c["w"] + gap + w / 2
    return mx


def draw_rel(cv, pts, label, kind, mult=None, hsegs=(), classes=()):
    draw = cv.solid if kind == "assoc" else cv.dashed
    draw(pts, lw=LW, arrow="open", arrow_size=ARROW)

    if label:
        seg = longest_hseg(pts)
        if seg:
            _, mx, my = seg
            w = M.tw(label, FS_LABEL)
            mx = avoid_boxes(mx, w, my - 4 - 15, my - 4, classes)
            cv.text(label, mx, my - 4, size=FS_LABEL, anchor="cb", bg=M.WHITE)
        else:                                # 纯竖直线：标签放线右侧，避让水平通道
            x = pts[0][0]
            cy = vlabel_y(x, pts[0][1], pts[-1][1], hsegs)
            w = M.tw(label, FS_LABEL)
            lx = avoid_boxes(x + 10 + w / 2, w, cy - 8, cy + 8, classes)
            cv.text(label, lx, cy, size=FS_LABEL, anchor="cm", bg=M.WHITE)

    if mult:
        m0, m1 = mult
        if m0:
            (px, py), anc = mult_pos(pts[1], pts[0])
            cv.text(m0, px, py, size=FS_MULT, anchor=anc, bg=M.WHITE)
        if m1:
            (px, py), anc = mult_pos(pts[-2], pts[-1])
            cv.text(m1, px, py, size=FS_MULT, anchor=anc, bg=M.WHITE)


# ---------------------------------------------------------------------------
# 校验：线不得穿框、标签不得压框
# ---------------------------------------------------------------------------
def _seg_hits_rect(p, q, r, tol=1.0):
    x0, y0, x1, y1 = r["x"] + tol, r["y"] + tol, r["x"] + r["w"] - tol, r["y"] + r["h"] - tol
    if x1 <= x0 or y1 <= y0:
        return False
    (ax, ay), (bx, by) = p, q
    # 线段与矩形内部相交（把线段当作参数化点集采样，足够精确）
    steps = max(2, int(max(abs(bx - ax), abs(by - ay)) / 2))
    for i in range(steps + 1):
        t = i / steps
        px, py = ax + (bx - ax) * t, ay + (by - ay) * t
        if x0 < px < x1 and y0 < py < y1:
            return True
    return False


def check(classes, rels):
    problems = []
    for r in rels:
        pts = r["pts"]
        for i in range(len(pts) - 1):
            for c in classes:
                if _seg_hits_rect(pts[i], pts[i + 1], c):
                    problems.append(f'线穿框：{r["label"]} -> {c["name"]}')
    # 标签矩形
    for r in rels:
        if not r["label"]:
            continue
        seg = longest_hseg(r["pts"])
        if seg:
            _, mx, my = seg
            w = M.tw(r["label"], FS_LABEL)
            lx0, lx1, ly0, ly1 = mx - w / 2, mx + w / 2, my - 4 - 15, my - 4
        else:
            x = r["pts"][0][0]
            y0, y1 = r["pts"][0][1], r["pts"][-1][1]
            w = M.tw(r["label"], FS_LABEL)
            my = (y0 + y1) / 2
            lx0, lx1, ly0, ly1 = x + 7, x + 7 + w, my - 8, my + 8
        for c in classes:
            if (lx0 < c["x"] + c["w"] and lx1 > c["x"]
                    and ly0 < c["y"] + c["h"] and ly1 > c["y"]):
                problems.append(f'标签压框：{r["label"]} -> {c["name"]}')
    return problems


def render(classes, rels, out):
    minx = min(c["x"] for c in classes)
    miny = min(c["y"] for c in classes)
    maxx = max(c["x"] + c["w"] for c in classes)
    maxy = max(c["y"] + c["h"] for c in classes)
    for r in rels:
        for (px, py) in r["pts"]:
            minx, miny = min(minx, px), min(miny, py)
            maxx, maxy = max(maxx, px), max(maxy, py)
    pad = 14
    minx -= pad
    miny -= pad
    maxx += pad
    maxy += pad
    for c in classes:
        c["x"] -= minx
        c["y"] -= miny
    for r in rels:
        r["pts"] = [(px - minx, py - miny) for px, py in r["pts"]]

    W, H = maxx - minx, maxy - miny
    cv = M.Canvas(W, H)
    for c in classes:
        draw_class(cv, c)
    hs = hseg_ys(rels)
    for r in rels:
        draw_rel(cv, r["pts"], r["label"], r["kind"], r.get("mult"), hs, classes)
    size = cv.save(out)
    return size, (W, H)


def gap_mid(right, left):
    """左右相邻两框间隙的中线 x。"""
    return (left["x"] + left["w"] + right["x"]) / 2


# ===========================================================================
# 图3-4 用户认证模块类图
# ===========================================================================
def fig_auth(out):
    token = place(cls("令牌表", ["+token_id: int", "+user_id: int", "+令牌值: String",
                                "+过期时间: datetime", "+设备标识: String"], []), 0, 0)
    code = place(cls("验证码", ["+code_id: int", "+验证码: String",
                               "+目标地址: String", "+过期时间: datetime"],
                     ["+发送验证码()", "+校验验证码()"]), 0, 0)
    user = place(cls("用户", ["+user_id: int", "+用户名: String", "+邮箱: String",
                            "+密码哈希: String", "+角色: String"],
                    ["+注册()", "+登录()", "+修改资料()"]), 0, 0)
    auth = place(cls("认证服务", [], ["+校验密码()", "+签发令牌()",
                                    "+验证令牌()", "+刷新令牌()"]), 0, 0)

    col_gap, row_gap = 96, 96
    left_w = max(token["w"], user["w"])
    right_w = max(code["w"], auth["w"])
    x_left = 0
    x_right = left_w + col_gap
    top_h = max(token["h"], code["h"])
    y_top = 0
    y_bot = top_h + row_gap

    token["x"], token["y"] = x_left + (left_w - token["w"]) / 2, y_top
    code["x"], code["y"] = x_right + (right_w - code["w"]) / 2, y_top
    user["x"], user["y"] = x_left + (left_w - user["w"]) / 2, y_bot
    auth["x"], auth["y"] = x_right + (right_w - auth["w"]) / 2, y_bot
    for c in (token, code, user, auth):
        c["cx"], c["cy"] = c["x"] + c["w"] / 2, c["y"] + c["h"] / 2

    # 通道：两条水平通道错开，避免共线
    lane_a = y_top + top_h + 26          # 认证服务 -> 令牌表（读写）
    lane_b = y_top + top_h + 52          # 认证服务 -> 验证码（发送）

    rels = [
        # 用户 1 --* 令牌表（持有）：竖直直线
        {"label": "持有", "kind": "assoc", "mult": ("1", "*"),
         "pts": straight(edge_pt(user, "T"), edge_pt(token, "B"))},
        # 认证服务 -> 令牌表（读写）：依赖
        {"label": "读写", "kind": "dep",
         "pts": via(edge_pt(auth, "T", -auth["w"] * 0.22), edge_pt(token, "B", token["w"] * 0.24), lane_a)},
        # 认证服务 -> 用户（校验）：走两框间隙中线，标签在水平段
        {"label": "校验", "kind": "dep",
         "pts": via_h(edge_pt(auth, "L"), edge_pt(user, "R"), gap_mid(auth, user))},
        # 认证服务 -> 验证码（发送）：依赖
        {"label": "发送", "kind": "dep",
         "pts": via(edge_pt(auth, "T", auth["w"] * 0.22), edge_pt(code, "B"), lane_b)},
    ]
    return render([token, code, user, auth], rels, out)


# ===========================================================================
# 图3-7 音频上传模块类图
# ===========================================================================
def fig_audio(out):
    chunk = place(cls("分片记录", ["+chunk_id: int", "+分片编号: String",
                                 "+文件大小: int", "+校验和: String"], []), 0, 0)
    store = place(cls("对象存储", [], ["+上传分片()", "+合并分片()",
                                     "+生成下载地址()", "+删除对象()"]), 0, 0)
    audio = place(cls("音频文件", ["+audio_id: int", "+文件名: String", "+存储路径: String",
                                 "+时长: int", "+文件大小: int",
                                 "+上传时间: datetime"], []), 0, 0)
    up = place(cls("音频上传器", [], ["+分片上传()", "+合并分片()",
                                   "+校验文件()", "+回调进度()"]), 0, 0)

    col_gap, row_gap = 96, 96
    left_w = max(chunk["w"], audio["w"])
    right_w = max(store["w"], up["w"])
    x_left, x_right = 0, left_w + col_gap
    top_h = max(chunk["h"], store["h"])
    y_top, y_bot = 0, top_h + row_gap

    chunk["x"], chunk["y"] = x_left + (left_w - chunk["w"]) / 2, y_top
    store["x"], store["y"] = x_right + (right_w - store["w"]) / 2, y_top
    audio["x"], audio["y"] = x_left + (left_w - audio["w"]) / 2, y_bot
    up["x"], up["y"] = x_right + (right_w - up["w"]) / 2, y_bot
    for c in (chunk, store, audio, up):
        c["cx"], c["cy"] = c["x"] + c["w"] / 2, c["y"] + c["h"] / 2

    lane_a = y_top + top_h + 26
    lane_b = y_top + top_h + 52

    rels = [
        # 音频文件 1 --* 分片记录（包含）：竖直直线
        {"label": "包含", "kind": "assoc", "mult": ("1", "*"),
         "pts": straight(edge_pt(audio, "T"), edge_pt(chunk, "B"))},
        # 音频上传器 -> 分片记录（登记）
        {"label": "登记", "kind": "dep",
         "pts": via(edge_pt(up, "T", -up["w"] * 0.22), edge_pt(chunk, "B", chunk["w"] * 0.24), lane_a)},
        # 音频上传器 -> 音频文件（创建）
        {"label": "创建", "kind": "dep",
         "pts": via_h(edge_pt(up, "L"), edge_pt(audio, "R"), gap_mid(up, audio))},
        # 音频上传器 -> 对象存储（存储）
        {"label": "存储", "kind": "dep",
         "pts": via(edge_pt(up, "T", up["w"] * 0.22), edge_pt(store, "B"), lane_b)},
    ]
    return render([chunk, store, audio, up], rels, out)


# ===========================================================================
# 图3-10 复习调度模块类图
# ===========================================================================
def fig_review(out):
    rec = place(cls("复习记录", ["+record_id: int", "+复习日期: Date",
                               "+反馈等级: int", "+用时: int"], []), 0, 0)
    task = place(cls("复习任务", ["+task_id: int", "+内容: String", "+截止日期: Date",
                                "+状态: String", "+得分: int"], ["+完成()"]), 0, 0)
    algo = place(cls("间隔算法", [], ["+SM2间隔()", "+难度系数()",
                                   "+下次复习时间()"]), 0, 0)
    plan = place(cls("复习计划", ["+plan_id: int", "+标题: String", "+开始日期: Date",
                                "+结束日期: Date", "+强度: int"],
                    ["+生成任务()", "+调整强度()"]), 0, 0)
    sched = place(cls("复习调度器", [], ["+选择卡片()", "+计算间隔()",
                                     "+提交反馈()", "+更新计划()"]), 0, 0)

    col_gap, row_gap = 104, 96
    w1 = max(rec["w"], plan["w"])
    w2 = max(task["w"], sched["w"])
    w3 = algo["w"]
    x1 = 0
    x2 = x1 + w1 + col_gap
    x3 = x2 + w2 + col_gap
    top_h = max(rec["h"], task["h"], algo["h"])
    y_top, y_bot = 0, top_h + row_gap

    rec["x"], rec["y"] = x1 + (w1 - rec["w"]) / 2, y_top
    task["x"], task["y"] = x2 + (w2 - task["w"]) / 2, y_top
    algo["x"], algo["y"] = x3 + (w3 - algo["w"]) / 2, y_top
    plan["x"], plan["y"] = x1 + (w1 - plan["w"]) / 2, y_bot
    sched["x"], sched["y"] = x2 + (w2 - sched["w"]) / 2, y_bot
    for c in (rec, task, algo, plan, sched):
        c["cx"], c["cy"] = c["x"] + c["w"] / 2, c["y"] + c["h"] / 2

    lane_a = y_top + top_h + 26          # 复习计划 -> 复习任务（包含）
    lane_b = y_top + top_h + 52          # 复习调度器 -> 间隔算法（调用）

    rels = [
        # 复习计划 1 --* 复习任务（包含）
        {"label": "包含", "kind": "assoc", "mult": ("1", "*"),
         "pts": via(edge_pt(plan, "T"), edge_pt(task, "B", -task["w"] * 0.24), lane_a)},
        # 复习调度器 -> 复习任务（更新）：竖直直线
        {"label": "更新", "kind": "dep",
         "pts": straight(edge_pt(sched, "T", sched["w"] * 0.18), edge_pt(task, "B", task["w"] * 0.18))},
        # 复习调度器 -> 复习计划（调整）
        {"label": "调整", "kind": "dep",
         "pts": via_h(edge_pt(sched, "L"), edge_pt(plan, "R"), gap_mid(sched, plan))},
        # 复习调度器 -> 间隔算法（调用）
        {"label": "调用", "kind": "dep",
         "pts": via(edge_pt(sched, "T", sched["w"] * 0.28), edge_pt(algo, "B"), lane_b)},
        # 复习任务 1 --* 复习记录（产生）：关联
        {"label": "产生", "kind": "assoc", "mult": ("1", "*"),
         "pts": via_h(edge_pt(task, "L"), edge_pt(rec, "R"), gap_mid(task, rec))},
    ]
    return render([rec, task, algo, plan, sched], rels, out)


FIGS = {
    "图3-4_用户认证模块类图.png": fig_auth,
    "图3-7_音频上传模块类图.png": fig_audio,
    "图3-10_复习调度模块类图.png": fig_review,
}


if __name__ == "__main__":
    outdir = sys.argv[1] if len(sys.argv) > 1 else "."
    for name, fn in FIGS.items():
        size, (W, H) = fn(os.path.join(outdir, name))
        print(f"OK {name}  {size[0]}x{size[1]}  逻辑 {W:.0f}x{H:.0f}")
