#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图3-1 / 图3-2 / 图2-11 / 图3-12 / 图3-13 —— 讲台子系统相关配图。

沿用 v2 单色高分辨率管线（mono.py），线型语义与原图完全一致：
  * 架构图：竖直直线箭头 + 圆柱数据库 + 竖排横切关注点窄框
  * 功能图：正交直角实线 + 实心箭头 + 竖排文字窄框（单排）
  * 用例图：放射直线（assoc）+ 虚线直线（include）+ 实心/开放箭头
  * 时序图：同步与返回均实线实心箭头 + 生命线虚线 + 组合片段
  * 类图：关联实线/依赖虚线 + 多重性框外 + 正交路由

零穿字原则：端点取框边界、标签铺白底、同列等宽、依赖单调。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mono as M
import fig_arch as FA
import fig_func as FF
import fig_usecase as FU
import fig_seq as FS
import fig_class as FC

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, ".work", "newfigs")
os.makedirs(OUT, exist_ok=True)

LW = 1.15


# ---------------------------------------------------------------------------
# 图3-1 系统架构图（在原图基础上加入讲台子系统分支）
# ---------------------------------------------------------------------------
def fig_arch(out):
    FA.CLIENTS = [
        ("Web 前端", "Vue 3.5 + Vite 7"),
        ("微信小程序", "uni-app"),
        ("Android 客户端", "Java 原生"),
    ]
    FA.GATEWAY = ("统一接入", "HTTPS · 路由 · 限流 · 鉴权")
    FA.CORE_LAYERS = [
        ("Controller 控制层", "39 个控制器 · 360 个 RESTful 端点"),
        ("Service 业务逻辑层", "认证·课程·音频·转写·生成·笔记·复习·智能体·讲台"),
        ("Mapper 数据访问层", "MyBatis-Plus · XML 手写 SQL"),
    ]
    FA.SIDE = "日志 · 事务 · 缓存"
    FA.DATA = [
        ("MySQL", "业务主数据"),
        ("Redis", "分布式缓存"),
        ("RabbitMQ", "异步消息"),
        ("MinIO", "对象存储"),
        ("PostgreSQL", "讲台课堂数据"),
    ]
    lay = FA.layout()
    g = lay["geo"]
    cv = M.Canvas(lay["width"], lay["height"])
    W = lay["width"]

    # 连线（复用原逻辑，扩充数据库母线）
    for i, a in enumerate(g["actors"]):
        c = g["clients"][0] if i == 0 else g["clients"][-1]
        cv.solid([(a["x"] + a["w"] / 2, a["y"] + a["h"] + FA.ACT_NAME_H),
                  (c["x"] + c["w"] / 2, c["y"])], lw=LW, arrow="filled")
    gx = g["gateway"]["x"] + g["gateway"]["w"] / 2
    for c in g["clients"]:
        cv.solid([(c["x"] + c["w"] / 2, c["y"] + c["h"]),
                  (c["x"] + c["w"] / 2, g["gateway"]["y"])], lw=LW, arrow="filled")
    cv.solid([(gx, g["gateway"]["y"] + g["gateway"]["h"]),
              (gx, lay["core_top"])], lw=LW, arrow="filled")
    core = g["core"]
    for i in range(len(core) - 1):
        cx = core[i]["x"] + core[i]["w"] / 2
        cv.solid([(cx, core[i]["y"] + core[i]["h"]),
                  (cx, core[i + 1]["y"])], lw=LW, arrow="filled")
    side = g["side"]
    for c in core:
        cv.solid([(side["x"] + side["w"], c["y"] + c["h"] / 2),
                  (c["x"], c["y"] + c["h"] / 2)], lw=LW, arrow="filled")
    cv.solid([(gx, lay["core_bottom"]), (gx, lay["bus_y"])], lw=LW)
    first, last = g["data"][0], g["data"][-1]
    cv.solid([(first["x"] + first["w"] / 2, lay["bus_y"]),
              (last["x"] + last["w"] / 2, lay["bus_y"])], lw=LW)
    for d in g["data"]:
        cv.solid([(d["x"] + d["w"] / 2, lay["bus_y"]),
                  (d["x"] + d["w"] / 2, d["y"])], lw=LW, arrow="filled")

    # 框与文字
    for c in g["clients"]:
        cv.rect(c["x"], c["y"], c["w"], c["h"], lw=LW, fill=M.WHITE)
        cv.text(c["main"], c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 - 10,
                size=FA.FS_BOX, bold=True)
        cv.text(c["sub"], c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 + 11, size=FA.FS_SUB)
    gw = g["gateway"]
    cv.rect(gw["x"], gw["y"], gw["w"], gw["h"], lw=LW, fill=M.WHITE)
    cv.text(gw["main"], gw["x"] + gw["w"] / 2, gw["y"] + gw["h"] / 2 - 10,
            size=FA.FS_BOX, bold=True)
    cv.text(gw["sub"], gw["x"] + gw["w"] / 2, gw["y"] + gw["h"] / 2 + 11, size=FA.FS_SUB)
    cv.rect(g["core_box"]["x"], g["core_box"]["y"],
            g["core_box"]["w"], g["core_box"]["h"], lw=LW)
    for c in core:
        cv.rect(c["x"], c["y"], c["w"], c["h"], lw=LW, fill=M.WHITE)
        cv.text(c["main"], c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 - 10,
                size=FA.FS_BOX, bold=True)
        cv.text(c["sub"], c["x"] + c["w"] / 2, c["y"] + c["h"] / 2 + 11, size=FA.FS_SUB)
    cv.rect(side["x"], side["y"], side["w"], side["h"], lw=LW, fill=M.WHITE)
    bh = cv.vtext_h(side["text"], size=FA.FS_SIDE)
    cv.vtext(side["text"], side["x"] + side["w"] / 2,
             side["y"] + (side["h"] - bh) / 2, size=FA.FS_SIDE)
    for d in g["data"]:
        cv.cylinder(d["x"], d["y"], d["w"], d["h"], d["main"], size=FA.FS_BOX,
                    lw=LW, sub=d["sub"], sub_size=FA.FS_SUB)
    for a in g["actors"]:
        cv.actor(a["x"], a["y"], a["w"], a["h"], a["name"], size=FA.FS_ACTOR, lw=LW)
    size = cv.save(out)
    return size, lay


# ---------------------------------------------------------------------------
# 图3-2 功能模块结构图（加入讲台相关条目）
# ---------------------------------------------------------------------------
def fig_func(out):
    FF.BRANCHES = [
        {
            "name": "前台用户模块",
            "roles": [
                {"name": "学生",
                 "items": ["选课", "课程表", "音频采集", "语音转写", "AI 生成",
                           "笔记管理", "复习计划", "作业作答", "签到打卡",
                           "智能体问答", "AI 讲台", "个人中心"]},
                {"name": "教师",
                 "items": ["课程管理", "班级管理", "发布作业", "批改作业",
                           "发起签到", "成绩管理", "课表管理", "学情统计",
                           "课堂生成", "课堂发布", "个人中心"]},
            ],
        },
        {
            "name": "后台用户模块",
            "roles": [
                {"name": "系统管理员",
                 "items": ["用户管理", "角色授权", "课程审核", "内容审核",
                           "AI 模型配置", "用量统计", "智能体治理", "运行审计",
                           "讲台治理", "系统设置"]},
            ],
        },
    ]
    size, lay = FF.render(out)
    pt = 15 * FF.FS_ITEM / lay["width"] * 28.35
    return size, lay, pt


# ---------------------------------------------------------------------------
# 图2-11 讲台模块用例图
# ---------------------------------------------------------------------------
def fig_usecase_podium(out):
    groups = [
        FU.grp("学生",
               ["浏览课堂列表", "提交课堂生成", "播放课堂", "与 AI 同学互动",
                "回流为复习卡片", "申请导出 HTML"],
               ["确认生成大纲", "校验每日配额"],
               [("学生", "浏览课堂列表", "assoc"), ("学生", "提交课堂生成", "assoc"),
                ("学生", "播放课堂", "assoc"), ("学生", "与 AI 同学互动", "assoc"),
                ("学生", "回流为复习卡片", "assoc"), ("学生", "申请导出 HTML", "assoc"),
                ("提交课堂生成", "确认生成大纲", "include"),
                ("提交课堂生成", "校验每日配额", "include")]),
        FU.grp("教师",
               ["生成并发布课堂", "管理素材", "导出 PPTX", "查看播放遥测"],
               ["校验课程归属"],
               [("教师", "生成并发布课堂", "assoc"), ("教师", "管理素材", "assoc"),
                ("教师", "导出 PPTX", "assoc"), ("教师", "查看播放遥测", "assoc"),
                ("生成并发布课堂", "校验课程归属", "include")]),
        FU.grp("管理员",
               ["配置能力网关", "设置课堂配额", "查看审计日志"],
               ["打字确认高危操作"],
               [("管理员", "配置能力网关", "assoc"), ("管理员", "设置课堂配额", "assoc"),
                ("管理员", "查看审计日志", "assoc"),
                ("设置课堂配额", "打字确认高危操作", "include")]),
    ]
    size, lay, bad = FU.render(groups, out, "图2-11")
    return size, lay, bad


# ---------------------------------------------------------------------------
# 图3-12 课堂生成与回流时序图
# ---------------------------------------------------------------------------
def fig_seq_podium(out):
    P = ["学生/教师", "Web 前端", "讲台 BFF", "讲台引擎", "MySQL", "复习模块"]
    MSGS = [
        ("sync", "学生/教师", "Web 前端", "填写主题并提交生成"),
        ("sync", "Web 前端", "讲台 BFF", "POST /api/v1/podium/lessons"),
        ("sync", "讲台 BFF", "MySQL", "写入课堂桥表与生成任务"),
        ("ret", "MySQL", "讲台 BFF", "返回 runId 与幂等键"),
        ("alt", "额度校验通过"),
        ("sync", "讲台 BFF", "讲台引擎", "经 BFF 提交两阶段生成"),
        ("ret", "讲台引擎", "Web 前端", "SSE 推送大纲与各场景进度"),
        ("sync", "Web 前端", "讲台 BFF", "确认大纲并提交场景校验"),
        ("ret", "讲台引擎", "讲台 BFF", "生成完成并返回课堂标识"),
        ("else", "额度不足或越权"),
        ("ret", "讲台 BFF", "Web 前端", "返回 40300 与替代建议"),
        ("end",),
        ("sync", "Web 前端", "讲台 BFF", "播放结束请求课堂沉淀"),
        ("sync", "讲台 BFF", "复习模块", "二次改写并生成闪卡与自测"),
        ("ret", "复习模块", "学生/教师", "回流结果进入今日复习"),
    ]
    return FS.render(P, MSGS, out)


# ---------------------------------------------------------------------------
# 图3-13 讲台子系统类图
# ---------------------------------------------------------------------------
def fig_class_podium(out):
    # 布局原则：左列「课堂→生成任务」为一条不带任何遮挡的竖直关联线；
    # 右列「BFF→回流记录」同样竖直无遮挡；跨列关系全部走两列之间的空白通道。
    lesson = FC.place(FC.cls("课堂", ["+lesson_id: int", "+owner_user_id: int",
                                      "+classroom_id: String", "+title: String",
                                      "+scene_count: int"],
                             ["+发布()", "+导出()"]), 0, 0)
    run = FC.place(FC.cls("生成任务", ["+run_id: int", "+lesson_id: int",
                                       "+idempotency_key: String", "+status: String",
                                       "+progress_pct: int"],
                          ["+确认大纲()", "+取消()"]), 0, 0)
    reflect = FC.place(FC.cls("回流记录", ["+reflection_id: int", "+lesson_id: int",
                                           "+note_id: int", "+card_count: int",
                                           "+quiz_count: int"], []), 0, 0)
    bff = FC.place(FC.cls("讲台 BFF 服务", [], ["+提交生成()", "+鉴权()",
                                              "+回流()", "+导出()"]), 0, 0)
    gw = FC.place(FC.cls("能力网关", [], ["+白名单校验()", "+角色闸门()",
                                          "+审计()"]), 0, 0)

    col_gap = 210
    left_w = max(lesson["w"], run["w"])
    right_w = max(bff["w"], reflect["w"], gw["w"])
    x_left, x_right = 0, left_w + col_gap

    # 左列：课堂（上）、生成任务（下）—— 竖线中间无阻挡
    lesson["x"], lesson["y"] = (left_w - lesson["w"]) / 2, 0
    run["x"], run["y"] = (left_w - run["w"]) / 2, lesson["h"] + 190
    # 右列：BFF（上）、回流记录（中）、能力网关（下）—— 竖线中间无阻挡
    bff["x"], bff["y"] = x_right + (right_w - bff["w"]) / 2, 0
    reflect["x"], reflect["y"] = x_right + (right_w - reflect["w"]) / 2, bff["h"] + 150
    gw["x"], gw["y"] = x_right + (right_w - gw["w"]) / 2, reflect["y"] + reflect["h"] + 150
    for c in (lesson, run, reflect, bff, gw):
        c["cx"], c["cy"] = c["x"] + c["w"] / 2, c["y"] + c["h"] / 2

    mid_x = (lesson["x"] + lesson["w"] + bff["x"]) / 2
    # 提交：BFF 左缘 -> 课堂右缘（上通道）
    submit_y = bff["y"] + bff["h"] * 0.42
    # 沉淀：课堂右缘 -> 回流左缘（下通道，与提交错开高度）
    reflect_y = lesson["y"] + lesson["h"] * 0.62
    rels = [
        {"label": "产生", "kind": "assoc", "mult": ("1", "*"),
         "pts": FC.straight(FC.edge_pt(lesson, "B"), FC.edge_pt(run, "T"))},
        {"label": "沉淀", "kind": "assoc", "mult": ("1", "1"),
         "pts": FC.via_h(FC.edge_pt(lesson, "R", -lesson["h"] * 0.24),
                         FC.edge_pt(reflect, "L"), mid_x)},
        {"label": "提交", "kind": "dep",
         "pts": FC.via_h(FC.edge_pt(bff, "L"), FC.edge_pt(lesson, "R", lesson["h"] * 0.10),
                         mid_x + 46)},
        {"label": "管理", "kind": "dep",
         "pts": FC.straight(FC.edge_pt(bff, "B"), FC.edge_pt(reflect, "T"))},
        {"label": "受限访问", "kind": "dep",
         "pts": FC.straight(FC.edge_pt(gw, "R"), (gw["x"] + gw["w"] + 60, gw["cy"]))},
    ]
    return FC.render([lesson, run, reflect, bff, gw], rels, out)


if __name__ == "__main__":
    print("== 图3-1 架构图 ==")
    fig_arch(os.path.join(OUT, "图3-1_知课平台系统架构图.png"))
    print("== 图3-2 功能结构图 ==")
    fig_func(os.path.join(OUT, "图3-2_系统功能模块结构图.png"))
    print("== 图2-11 讲台用例图 ==")
    fig_usecase_podium(os.path.join(OUT, "图2-11_AI讲台模块用例图.png"))
    print("== 图3-12 讲台时序图 ==")
    fig_seq_podium(os.path.join(OUT, "图3-12_课堂生成与回流时序图.png"))
    print("== 图3-13 讲台类图 ==")
    fig_class_podium(os.path.join(OUT, "图3-13_讲台子系统类图.png"))
    print("DONE ->", OUT)
