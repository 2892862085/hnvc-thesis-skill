#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图3-1 知课平台系统架构图。

参考图（胡国球 图3-1）画法：
  * 顶部两个参与者（火柴人），向下直线箭头进入第一层
  * 自上而下分层矩形框，层间**竖直直线箭头**
  * 中部用一个大外框包住「控制器层 / 业务逻辑层 / 数据访问层」三层，
    左侧一个竖排文字窄框（横切关注点）用水平直线箭头指向各层
  * 底部数据库用**圆柱**表示，由一条水平母线 + 竖直箭头分叉引入
  * 纯黑白、无阴影
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mono as M

LW = 1.15
FS_ACTOR = 15
FS_BOX = 14
FS_SUB = 11
FS_LAYER = 13
FS_SIDE = 13

# ---------------------------------------------------------------------------
# 内容
# ---------------------------------------------------------------------------
ACTORS = ["学生 / 教师", "管理员"]

CLIENTS = [
    ("Web 前端", "Vue 3.5 + Vite 7"),
    ("微信小程序", "uni-app"),
    ("Android 客户端", "Java 原生"),
]

GATEWAY = ("统一接入", "HTTPS · 路由 · 限流 · 鉴权")

CORE_LAYERS = [
    ("Controller 控制层", "30 个控制器 · 305 个 RESTful 端点"),
    ("Service 业务逻辑层", "认证 · 课程 · 音频 · 转写 · 生成 · 笔记 · 复习 · 智能体"),
    ("Mapper 数据访问层", "MyBatis-Plus · XML 手写 SQL"),
]

SIDE = "日志 · 事务 · 缓存"

DATA = [
    ("MySQL", "业务主数据"),
    ("Redis", "分布式缓存"),
    ("RabbitMQ", "异步消息"),
    ("MinIO", "对象存储"),
]

# ---------------------------------------------------------------------------
# 版式
# ---------------------------------------------------------------------------
TOP = 14
ACT_W, ACT_H, ACT_NAME_H = 56, 88, 24
ACT_GAP = 150

BOX_H1 = 44          # 单行框
BOX_H2 = 62          # 双行框
BOX_PAD_X = 30
CLIENT_GAP = 30
GATEWAY_GAP = 34     # 客户端底 -> 网关顶
LAYER_GAP = 30       # 外框内三层之间的净距
SIDE_W = 42          # 竖排窄框宽
SIDE_GAP = 46        # 窄框右缘 -> 层框左缘
CORE_PAD_X = 34
CORE_PAD_Y = 30
CORE_GAP = 36        # 网关底 -> 外框顶
DATA_GAP = 44        # 外框底 -> 数据库母线
DATA_BOX_GAP = 30    # 母线 -> 圆柱顶
CYL_W, CYL_H = 150, 86
CYL_GAP = 40


def box_w(main, sub=""):
    w = M.tw(main, FS_BOX, True) + BOX_PAD_X * 2
    if sub:
        w = max(w, M.tw(sub, FS_SUB) + BOX_PAD_X * 2)
    return w


def layout():
    # ---- 客户端行 ----
    cw = [box_w(m, s) for m, s in CLIENTS]
    clients_w = sum(cw) + CLIENT_GAP * (len(CLIENTS) - 1)
    core_w = max(box_w(m, s) for m, s in CORE_LAYERS)
    inner_w = SIDE_W + SIDE_GAP + core_w
    # 网关框宽度覆盖全部客户端框，使三条竖直箭头都落在其顶边上
    gw = max(box_w(*GATEWAY), clients_w)
    data_w = len(DATA) * CYL_W + (len(DATA) - 1) * CYL_GAP

    width = max(clients_w, inner_w + CORE_PAD_X * 2, gw, data_w)

    geo = {"clients": [], "core": [], "data": []}

    # ---- 纵向 ----
    y = TOP
    act_y = y
    y += ACT_H + ACT_NAME_H + 26
    client_y = y
    y += BOX_H2 + GATEWAY_GAP
    gateway_y = y
    y += BOX_H2 + CORE_GAP
    core_top = y
    y += CORE_PAD_Y
    for i, (m, s) in enumerate(CORE_LAYERS):
        geo["core"].append({"main": m, "sub": s, "y": y, "h": BOX_H2,
                            "w": core_w, "x": (width - inner_w) / 2 + CORE_PAD_X + SIDE_W + SIDE_GAP})
        y += BOX_H2 + LAYER_GAP
    y = y - LAYER_GAP + CORE_PAD_Y
    core_bottom = y
    y += DATA_GAP
    bus_y = y
    y += DATA_BOX_GAP
    cyl_y = y
    y += CYL_H
    height = y

    # ---- 横向 ----
    cx0 = (width - clients_w) / 2
    for (m, s), w in zip(CLIENTS, cw):
        geo["clients"].append({"main": m, "sub": s, "x": cx0, "y": client_y,
                               "w": w, "h": BOX_H2})
        cx0 += w + CLIENT_GAP

    geo["gateway"] = {"main": GATEWAY[0], "sub": GATEWAY[1],
                      "x": (width - gw) / 2, "y": gateway_y, "w": gw, "h": BOX_H2}
    core_x = (width - inner_w) / 2 + CORE_PAD_X
    geo["core_box"] = {"x": (width - inner_w) / 2, "y": core_top,
                       "w": inner_w + CORE_PAD_X * 2, "h": core_bottom - core_top}
    geo["side"] = {"x": core_x, "y": core_top + CORE_PAD_Y,
                   "w": SIDE_W, "h": core_bottom - core_top - CORE_PAD_Y * 2,
                   "text": SIDE}

    dx0 = (width - data_w) / 2
    for m, s in DATA:
        geo["data"].append({"main": m, "sub": s, "x": dx0, "y": cyl_y,
                            "w": CYL_W, "h": CYL_H})
        dx0 += CYL_W + CYL_GAP

    geo["actors"] = []
    # 参与者与首尾客户端框中心对齐 -> 箭头为竖直直线
    for i, nm in enumerate(ACTORS):
        c = geo["clients"][0] if i == 0 else geo["clients"][-1]
        ax = c["x"] + c["w"] / 2 - ACT_W / 2
        geo["actors"].append({"name": nm, "x": ax, "y": act_y, "w": ACT_W, "h": ACT_H})

    return {"geo": geo, "width": width, "height": height,
            "client_y": client_y, "gateway_y": gateway_y,
            "core_top": core_top, "core_bottom": core_bottom,
            "bus_y": bus_y, "cyl_y": cyl_y}


def render(out_path):
    lay = layout()
    g = lay["geo"]
    cv = M.Canvas(lay["width"], lay["height"])
    W = lay["width"]

    # ---------- 连线 ----------
    # 参与者 -> 客户端（竖直直线）
    for i, a in enumerate(g["actors"]):
        c = g["clients"][0] if i == 0 else g["clients"][-1]
        cv.solid([(a["x"] + a["w"] / 2, a["y"] + a["h"] + ACT_NAME_H),
                  (c["x"] + c["w"] / 2, c["y"])], lw=LW, arrow="filled")

    # 客户端 -> 网关：三条竖直直线，箭头落在网关框顶边
    gx = g["gateway"]["x"] + g["gateway"]["w"] / 2
    for c in g["clients"]:
        cv.solid([(c["x"] + c["w"] / 2, c["y"] + c["h"]),
                  (c["x"] + c["w"] / 2, g["gateway"]["y"])], lw=LW, arrow="filled")

    # 网关 -> 外框
    cv.solid([(gx, g["gateway"]["y"] + g["gateway"]["h"]),
              (gx, lay["core_top"])], lw=LW, arrow="filled")

    # 外框内：层间竖直箭头
    core = g["core"]
    for i in range(len(core) - 1):
        cx = core[i]["x"] + core[i]["w"] / 2
        cv.solid([(cx, core[i]["y"] + core[i]["h"]),
                  (cx, core[i + 1]["y"])], lw=LW, arrow="filled")

    # 竖排窄框 -> 各层（水平直线箭头）
    side = g["side"]
    for c in core:
        cv.solid([(side["x"] + side["w"], c["y"] + c["h"] / 2),
                  (c["x"], c["y"] + c["h"] / 2)], lw=LW, arrow="filled")

    # 外框 -> 数据库母线 -> 圆柱
    cv.solid([(gx, lay["core_bottom"]), (gx, lay["bus_y"])], lw=LW)
    first = g["data"][0]
    last = g["data"][-1]
    cv.solid([(first["x"] + first["w"] / 2, lay["bus_y"]),
              (last["x"] + last["w"] / 2, lay["bus_y"])], lw=LW)
    for d in g["data"]:
        cv.solid([(d["x"] + d["w"] / 2, lay["bus_y"]),
                  (d["x"] + d["w"] / 2, d["y"])], lw=LW, arrow="filled")

    # ---------- 框 ----------
    for c in g["clients"]:
        cv.rect(c["x"], c["y"], c["w"], c["h"], lw=LW, fill=M.WHITE)
        cv.text(c["main"], c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 - 10,
                size=FS_BOX, bold=True)
        cv.text(c["sub"], c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 + 11, size=FS_SUB)

    gw = g["gateway"]
    cv.rect(gw["x"], gw["y"], gw["w"], gw["h"], lw=LW, fill=M.WHITE)
    cv.text(gw["main"], gw["x"] + gw["w"] / 2, gw["y"] + gw["h"] / 2 - 10,
            size=FS_BOX, bold=True)
    cv.text(gw["sub"], gw["x"] + gw["w"] / 2, gw["y"] + gw["h"] / 2 + 11, size=FS_SUB)

    cb = g["core_box"]
    cv.rect(cb["x"], cb["y"], cb["w"], cb["h"], lw=LW)

    for c in core:
        cv.rect(c["x"], c["y"], c["w"], c["h"], lw=LW, fill=M.WHITE)
        cv.text(c["main"], c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 - 10,
                size=FS_BOX, bold=True)
        cv.text(c["sub"], c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 + 11, size=FS_SUB)

    cv.rect(side["x"], side["y"], side["w"], side["h"], lw=LW, fill=M.WHITE)
    bh = cv.vtext_h(side["text"], size=FS_SIDE)
    cv.vtext(side["text"], side["x"] + side["w"] / 2,
             side["y"] + (side["h"] - bh) / 2, size=FS_SIDE)

    for d in g["data"]:
        cv.cylinder(d["x"], d["y"], d["w"], d["h"], d["main"], size=FS_BOX,
                    lw=LW, sub=d["sub"], sub_size=FS_SUB)

    for a in g["actors"]:
        cv.actor(a["x"], a["y"], a["w"], a["h"], a["name"], size=FS_ACTOR, lw=LW)

    return cv.save(out_path), lay


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "图3-1_知课平台系统架构图.png"
    size, lay = render(out)
    print("OK", out, size, f"逻辑 {lay['width']:.0f}x{lay['height']:.0f}")
