#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图3-2 系统功能模块结构图（v2 · 单排条目布局）。

严格按用户提供的参考截图样式绘制：
  * 顶层一个系统名横框
  * 第二层「前台用户模块 / 后台用户模块」横框
  * 第三层角色横框（学生 / 教师 / 系统管理员）
  * 第四层竖排文字窄框（功能条目），每个角色一排，由一条水平母线 + 竖直箭头引入
  * 连线全部为正交直角实线 + 实心箭头；母线为水平直线，分叉为竖直直线

每个角色的全部条目排在同一行，条目框高度随字数自适应、顶端对齐
（与参考图一致）。整图逻辑宽度尽量压缩，保证插入 Word（15cm 版心）后字号可读。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mono as M

# ---------------------------------------------------------------------------
# 内容
# ---------------------------------------------------------------------------
ROOT = "知课平台"

BRANCHES = [
    {
        "name": "前台用户模块",
        "roles": [
            {"name": "学生",
             "items": ["选课", "课程表", "音频采集", "语音转写", "AI 生成",
                       "笔记管理", "复习计划", "作业作答", "签到打卡",
                       "智能体问答", "个人中心"]},
            {"name": "教师",
             "items": ["课程管理", "班级管理", "发布作业", "批改作业",
                       "发起签到", "成绩管理", "课表管理", "学情统计",
                       "个人中心"]},
        ],
    },
    {
        "name": "后台用户模块",
        "roles": [
            {"name": "系统管理员",
             "items": ["用户管理", "角色授权", "课程审核", "内容审核",
                       "AI 模型配置", "用量统计", "智能体治理", "运行审计",
                       "系统设置"]},
        ],
    },
]

# ---------------------------------------------------------------------------
# 版式常量（逻辑像素）
# ---------------------------------------------------------------------------
FS_ROOT = 19
FS_BRANCH = 16
FS_ROLE = 16
FS_ITEM = 15

ROOT_W, ROOT_H = 210, 50
BRANCH_W, BRANCH_H = 180, 44
ROLE_W, ROLE_H = 120, 42

ITEM_W = 22            # 竖排窄框宽（字宽 15 + 左右留白）
ITEM_PAD_V = 10        # 窄框上下内边距
ITEM_GAP = 6           # 同排窄框间距

GAP_ROOT_BUS = 32
GAP_BUS_BRANCH = 26
GAP_BRANCH_BUS = 28
GAP_BUS_ROLE = 26
GAP_ROLE_BUS = 28      # 角色框底 -> 母线
GAP_BUS_ITEM = 22      # 母线 -> 条目顶

GAP_BRANCH_GAP = 40
GAP_ROLE_GAP = 36


def layout():
    cv = M.Canvas(10, 10)
    for b in BRANCHES:
        for r in b["roles"]:
            r["row_w"] = len(r["items"]) * ITEM_W + (len(r["items"]) - 1) * ITEM_GAP
            r["item_h"] = [cv.vtext_h(t, size=FS_ITEM) + ITEM_PAD_V * 2
                           for t in r["items"]]
            r["block_w"] = r["row_w"]
            r["span_w"] = max(r["block_w"], ROLE_W)
        b["span_w"] = sum(r["span_w"] for r in b["roles"]) + \
            GAP_ROLE_GAP * (len(b["roles"]) - 1)

    # ---- 纵向 ----
    y = 0
    root = {"y": y, "h": ROOT_H, "w": ROOT_W, "name": ROOT}
    bus1_y = y + ROOT_H + GAP_ROOT_BUS
    branch_y = bus1_y + GAP_BUS_BRANCH
    bus2_y = branch_y + BRANCH_H + GAP_BRANCH_BUS
    role_y = bus2_y + GAP_BUS_ROLE
    bus3_y = role_y + ROLE_H + GAP_ROLE_BUS
    item_y = bus3_y + GAP_BUS_ITEM

    max_item_h = max(h for b in BRANCHES for r in b["roles"] for h in r["item_h"])
    height = item_y + max_item_h

    # ---- 横向 ----
    x = 0
    for b in BRANCHES:
        b["cx"] = x + b["span_w"] / 2
        b["y"] = branch_y
        b["h"] = BRANCH_H
        b["w"] = BRANCH_W
        b["box_x"] = b["cx"] - BRANCH_W / 2
        rx = x
        for r in b["roles"]:
            r["cx"] = rx + r["span_w"] / 2
            r["y"] = role_y
            r["h"] = ROLE_H
            r["w"] = ROLE_W
            r["box_x"] = r["cx"] - ROLE_W / 2
            # 条目块左缘（整体在 span 内居中）
            ix = rx + (r["span_w"] - r["block_w"]) / 2
            items = []
            for t, ih in zip(r["items"], r["item_h"]):
                items.append({"text": t, "x": ix, "y": item_y,
                              "w": ITEM_W, "h": ih})
                ix += ITEM_W + ITEM_GAP
            r["rows_geo"] = [{"bus_y": bus3_y, "items": items}]
            rx += r["span_w"] + GAP_ROLE_GAP
        x += b["span_w"] + GAP_BRANCH_GAP

    total_w = x - GAP_BRANCH_GAP
    root["cx"] = total_w / 2
    root["box_x"] = root["cx"] - ROOT_W / 2

    return {"root": root, "branches": BRANCHES,
            "bus1_y": bus1_y, "bus2_y": bus2_y, "bus3_y": bus3_y,
            "width": total_w, "height": height}


def render(out_path):
    lay = layout()
    cv = M.Canvas(lay["width"], lay["height"])
    root = lay["root"]
    LW = 1.15

    # ---------- 连线 ----------
    cv.solid([(root["cx"], root["y"] + root["h"]), (root["cx"], lay["bus1_y"])], lw=LW)
    b0, b1 = BRANCHES[0], BRANCHES[-1]
    cv.solid([(b0["cx"], lay["bus1_y"]), (b1["cx"], lay["bus1_y"])], lw=LW)
    for b in BRANCHES:
        cv.solid([(b["cx"], lay["bus1_y"]), (b["cx"], b["y"])], lw=LW, arrow="filled")

    for b in BRANCHES:
        cv.solid([(b["cx"], b["y"] + b["h"]), (b["cx"], lay["bus2_y"])], lw=LW)
        rs = b["roles"]
        cv.solid([(rs[0]["cx"], lay["bus2_y"]), (rs[-1]["cx"], lay["bus2_y"])], lw=LW)
        for r in rs:
            cv.solid([(r["cx"], lay["bus2_y"]), (r["cx"], r["y"])], lw=LW, arrow="filled")

    # 角色 -> 水平母线 -> 各条目竖直箭头
    for b in BRANCHES:
        for r in b["roles"]:
            for rg in r["rows_geo"]:
                items = rg["items"]
                first_cx = items[0]["x"] + ITEM_W / 2
                last_cx = items[-1]["x"] + ITEM_W / 2
                # 角色框底中心 -> 母线（竖直直线）
                cv.solid([(r["cx"], r["y"] + r["h"]), (r["cx"], rg["bus_y"])], lw=LW)
                # 母线：覆盖首末条目中心（角色中心必然落在其间）
                cv.solid([(min(first_cx, r["cx"]), rg["bus_y"]),
                          (max(last_cx, r["cx"]), rg["bus_y"])], lw=LW)
                for it in items:
                    cx = it["x"] + ITEM_W / 2
                    cv.solid([(cx, rg["bus_y"]), (cx, it["y"])], lw=LW, arrow="filled")

    # ---------- 框与文字 ----------
    cv.rect(root["box_x"], root["y"], root["w"], root["h"], lw=LW, fill=M.WHITE)
    cv.text(root["name"], root["cx"], root["y"] + root["h"] / 2,
            size=FS_ROOT, bold=True)

    for b in BRANCHES:
        cv.rect(b["box_x"], b["y"], b["w"], b["h"], lw=LW, fill=M.WHITE)
        cv.text(b["name"], b["cx"], b["y"] + b["h"] / 2, size=FS_BRANCH, bold=True)
        for r in b["roles"]:
            cv.rect(r["box_x"], r["y"], r["w"], r["h"], lw=LW, fill=M.WHITE)
            cv.text(r["name"], r["cx"], r["y"] + r["h"] / 2, size=FS_ROLE, bold=True)
            for rg in r["rows_geo"]:
                for it in rg["items"]:
                    cv.rect(it["x"], it["y"], it["w"], it["h"], lw=LW, fill=M.WHITE)
                    bh = cv.vtext_h(it["text"], size=FS_ITEM)
                    cv.vtext(it["text"], it["x"] + it["w"] / 2,
                             it["y"] + (it["h"] - bh) / 2, size=FS_ITEM)

    return cv.save(out_path), lay


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "图3-2_系统功能模块结构图.png"
    size, lay = render(out)
    # 论文内字号估算：15cm 版心宽
    pt = 15 * FS_ITEM / lay["width"] * 28.35
    print(f"OK {out} {size[0]}x{size[1]}  逻辑 {lay['width']:.0f}x{lay['height']:.0f}"
          f"  插入后竖排字高≈{pt:.1f}pt")
