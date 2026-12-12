#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图2-1 ~ 图2-10 用例图渲染器（v4 · 放射直线 + 单调依赖 + 零交叉）。

参考图（胡国球 图2-x）画法：
  * 参与者（火柴人）在左，名称在图形下方
  * 关联线：从参与者身体右侧发出的**放射直线**，实线 + 实心箭头
  * include / extend：**虚线直线** + 开放箭头，标签 «xxx» 压在虚线上方空白处
  * 无系统边界框、无阴影、纯黑白

零穿框 / 零交叉保证：
  1. 左列、右列椭圆各自**统一宽度**（左右边界同时对齐）
  2. 放射线：参与者右侧 -> 目标椭圆**最左端点**。线全程位于
     「参与者右缘 ~ 左列左边界」之间的空白带，不可能穿过任何椭圆
  3. 跨列依赖：源椭圆**最右端点** -> 目标椭圆**最左端点**，全程位于两列之间的空白带
  4. 同列依赖：源椭圆**底端点** -> 目标椭圆**顶端点**（竖直虚线），要求目标在源下方
  5. 右列用例的纵向位置**对齐其来源用例**，使虚线接近水平
  6. spec 中左右列顺序按依赖单调排列；render 时自动校验并报告交叉
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mono as M

# ---------------------------------------------------------------------------
# 版式常量（逻辑像素）
# ---------------------------------------------------------------------------
FS_ACTOR = 16
FS_CASE = 15
FS_STEREO = 13

ACT_W, ACT_H = 58, 92
ACT_NAME_H = 26

UC_H = 50
UC_PAD_X = 28
UC_GAP_Y = 26
UC_COL_GAP = 138
ACT_TO_UC = 112
GROUP_GAP = 62
TOP = 18
LW = 1.15


# ---------------------------------------------------------------------------
# 规格
#   grp(actor, left_cases, right_cases, rels)
#     left_cases  : 参与者直接关联的用例（顺序即纵向顺序）
#     right_cases : 只被 include/extend 指向的用例（顺序即纵向顺序）
#     rels        : [(from, to, type)]  type ∈ assoc / include / extend
#   约定：left 顺序与 right 顺序对依赖而言单调（同序），避免虚线交叉
# ---------------------------------------------------------------------------
def grp(actor, left, right, rels):
    return {"actor": actor, "left": left, "right": right, "rels": rels}


SPECS = {
    "图2-1_用户认证模块用例图.png": [
        grp("学生",
            ["注册账号", "找回密码", "登录系统", "修改密码", "第三方授权登录", "退出登录"],
            ["验证码校验", "人机验证", "令牌刷新"],
            [("学生", "注册账号", "assoc"), ("学生", "找回密码", "assoc"),
             ("学生", "登录系统", "assoc"), ("学生", "修改密码", "assoc"),
             ("学生", "第三方授权登录", "assoc"), ("学生", "退出登录", "assoc"),
             ("注册账号", "验证码校验", "include"),
             ("找回密码", "验证码校验", "include"),
             ("登录系统", "人机验证", "include"),
             ("登录系统", "令牌刷新", "include")]),
    ],
    "图2-2_课程管理模块用例图.png": [
        grp("学生",
            ["浏览课程列表", "查看课程详情", "加入课程", "退课"],
            ["校验课程号"],
            [("学生", "浏览课程列表", "assoc"), ("学生", "查看课程详情", "assoc"),
             ("学生", "加入课程", "assoc"), ("学生", "退课", "assoc"),
             ("加入课程", "校验课程号", "include")]),
        grp("教师",
            ["新建课程", "编辑课程", "归档课程", "查看选课名单", "发布课程公告"],
            ["维护课程资料"],
            [("教师", "新建课程", "assoc"), ("教师", "编辑课程", "assoc"),
             ("教师", "归档课程", "assoc"), ("教师", "查看选课名单", "assoc"),
             ("教师", "发布课程公告", "assoc"),
             ("编辑课程", "维护课程资料", "include")]),
    ],
    "图2-3_音频采集与上传模块用例图.png": [
        grp("学生",
            ["录制音频", "选择文件上传", "查看上传进度", "管理音频列表",
             "播放音频", "下载音频", "删除音频"],
            ["申请上传凭证", "分片直传"],
            [("学生", "录制音频", "assoc"), ("学生", "选择文件上传", "assoc"),
             ("学生", "查看上传进度", "assoc"), ("学生", "管理音频列表", "assoc"),
             ("学生", "播放音频", "assoc"), ("学生", "下载音频", "assoc"),
             ("学生", "删除音频", "assoc"),
             ("选择文件上传", "申请上传凭证", "include"),
             ("申请上传凭证", "分片直传", "include")]),
    ],
    "图2-4_语音转写模块用例图.png": [
        grp("学生",
            ["提交转写任务", "查看转写进度", "查看转写结果", "校对转写文本",
             "导出转写文本", "重新转写"],
            ["订阅进度推送", "任务失败重试"],
            [("学生", "提交转写任务", "assoc"), ("学生", "查看转写进度", "assoc"),
             ("学生", "查看转写结果", "assoc"), ("学生", "校对转写文本", "assoc"),
             ("学生", "导出转写文本", "assoc"), ("学生", "重新转写", "assoc"),
             ("查看转写进度", "订阅进度推送", "include"),
             ("重新转写", "任务失败重试", "extend")]),
    ],
    "图2-5_AI结构化生成模块用例图.png": [
        grp("学生",
            ["发起 AI 生成", "生成重点摘要", "生成复习卡片", "生成思维导图",
             "生成模拟测验", "编辑生成内容", "查看生成进度"],
            ["记录 token 用量", "校验模型配额"],
            [("学生", "发起 AI 生成", "assoc"), ("学生", "生成重点摘要", "assoc"),
             ("学生", "生成复习卡片", "assoc"), ("学生", "生成思维导图", "assoc"),
             ("学生", "生成模拟测验", "assoc"), ("学生", "编辑生成内容", "assoc"),
             ("学生", "查看生成进度", "assoc"),
             ("发起 AI 生成", "记录 token 用量", "include"),
             ("发起 AI 生成", "校验模型配额", "include")]),
    ],
    "图2-6_笔记管理模块用例图.png": [
        grp("学生",
            ["浏览笔记列表", "查看笔记详情", "编辑标题", "管理标签",
             "全文检索", "导出 PDF", "按课程归档", "段落重新生成"],
            ["建立全文索引"],
            [("学生", "浏览笔记列表", "assoc"), ("学生", "查看笔记详情", "assoc"),
             ("学生", "编辑标题", "assoc"), ("学生", "管理标签", "assoc"),
             ("学生", "全文检索", "assoc"), ("学生", "导出 PDF", "assoc"),
             ("学生", "按课程归档", "assoc"), ("学生", "段落重新生成", "assoc"),
             ("全文检索", "建立全文索引", "include")]),
    ],
    "图2-7_复习计划模块用例图.png": [
        grp("学生",
            ["查看今日待复习", "开始卡片复习", "翻转卡片自测", "提交四档反馈",
             "查看复习统计", "查看连续打卡"],
            ["调整下次复习时间", "计算掌握度"],
            [("学生", "查看今日待复习", "assoc"), ("学生", "开始卡片复习", "assoc"),
             ("学生", "翻转卡片自测", "assoc"), ("学生", "提交四档反馈", "assoc"),
             ("学生", "查看复习统计", "assoc"), ("学生", "查看连续打卡", "assoc"),
             ("提交四档反馈", "调整下次复习时间", "include"),
             ("调整下次复习时间", "计算掌握度", "include")]),
    ],
    "图2-8_管理后台模块用例图.png": [
        grp("管理员",
            ["查看数据看板", "管理用户", "调整角色与状态", "审核课程内容",
             "配置 AI 模型", "查看用量与费用", "调整运行开关", "查看操作日志"],
            ["校验操作权限"],
            [("管理员", "查看数据看板", "assoc"), ("管理员", "管理用户", "assoc"),
             ("管理员", "调整角色与状态", "assoc"), ("管理员", "审核课程内容", "assoc"),
             ("管理员", "配置 AI 模型", "assoc"), ("管理员", "查看用量与费用", "assoc"),
             ("管理员", "调整运行开关", "assoc"), ("管理员", "查看操作日志", "assoc"),
             ("调整角色与状态", "校验操作权限", "include")]),
    ],
    "图2-9_知课智能体模块用例图.png": [
        grp("学生",
            ["发起智能体对话", "调用学习工具", "上传资料", "查看工具调用记录"],
            ["检索知识库"],
            [("学生", "发起智能体对话", "assoc"), ("学生", "调用学习工具", "assoc"),
             ("学生", "上传资料", "assoc"), ("学生", "查看工具调用记录", "assoc"),
             ("发起智能体对话", "检索知识库", "include")]),
        grp("管理员",
            ["编辑提示词", "配置工具白名单", "查看评测结果"],
            ["查看调用审计"],
            [("管理员", "编辑提示词", "assoc"), ("管理员", "配置工具白名单", "assoc"),
             ("管理员", "查看评测结果", "assoc"),
             ("配置工具白名单", "查看调用审计", "include")]),
    ],
    "图2-10_作业与签到模块用例图.png": [
        grp("学生",
            ["查看作业列表", "在线作答", "查看批改结果", "课堂签到"],
            ["防作弊检测"],
            [("学生", "查看作业列表", "assoc"), ("学生", "在线作答", "assoc"),
             ("学生", "查看批改结果", "assoc"), ("学生", "课堂签到", "assoc"),
             ("在线作答", "防作弊检测", "include")]),
        grp("教师",
            ["发布作业", "批改作业", "发起签到", "查看签到统计", "请假审批"],
            ["统计出勤率"],
            [("教师", "发布作业", "assoc"), ("教师", "批改作业", "assoc"),
             ("教师", "发起签到", "assoc"), ("教师", "查看签到统计", "assoc"),
             ("教师", "请假审批", "assoc"),
             ("发起签到", "统计出勤率", "include")]),
    ],
}


# ---------------------------------------------------------------------------
# 交叉校验
# ---------------------------------------------------------------------------
def _cross(p, q):
    """线段 p=(x0,y0,x1,y1) 与 q 是否真相交（不含端点接触）。"""
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    a1, a2 = (p[0], p[1]), (p[2], p[3])
    b1, b2 = (q[0], q[1]), (q[2], q[3])
    d1, d2 = orient(a1, a2, b1), orient(a1, a2, b2)
    d3, d4 = orient(b1, b2, a1), orient(b1, b2, a2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


# ---------------------------------------------------------------------------
# 布局
# ---------------------------------------------------------------------------
def layout_group(g, y0):
    left, right, rels = g["left"], g["right"], g["rels"]
    assoc = [b for a, b, t in rels if t == "assoc"]
    deps = [(a, b, t) for a, b, t in rels if t in ("include", "extend")]

    def uw(names):
        return max((M.tw(n, FS_CASE) for n in names), default=0) + UC_PAD_X * 2

    lw_ = max(126.0, uw(left))
    rw_ = max(126.0, uw(right)) if right else 0.0
    col1_x = ACT_TO_UC
    col2_x = col1_x + lw_ + UC_COL_GAP

    geo = {}
    for n in left:
        geo[n] = {"name": n, "w": lw_, "h": UC_H, "col": 1}
    for n in right:
        geo[n] = {"name": n, "w": rw_, "h": UC_H, "col": 2}

    # ---- 左列：按声明顺序竖排 ----
    y = y0
    for n in left:
        geo[n]["x"], geo[n]["y"] = col1_x, y
        geo[n]["cx"], geo[n]["cy"] = col1_x + lw_ / 2, y + UC_H / 2
        y += UC_H + UC_GAP_Y
    left_bottom = y - UC_GAP_Y

    # ---- 右列：按声明顺序，对齐其首个来源的中心 y（不重叠）----
    first_src = {}
    for a, b, t in deps:
        if b in right and b not in first_src:
            first_src[b] = a
    yy = y0
    for n in right:
        s = first_src.get(n)
        ideal = geo[s]["cy"] if (s in geo and "cy" in geo[s]) else yy + UC_H / 2
        top = max(ideal - UC_H / 2, yy)
        geo[n]["x"], geo[n]["y"] = col2_x, top
        geo[n]["cx"], geo[n]["cy"] = col2_x + rw_ / 2, top + UC_H / 2
        yy = top + UC_H + UC_GAP_Y
    right_bottom = yy - UC_GAP_Y if right else y0

    bottom = max(left_bottom, right_bottom, y0 + UC_H)

    # ---- 参与者：垂直居中于本组左列 ----
    act_h = ACT_H + ACT_NAME_H
    act_y = max(y0, (y0 + left_bottom) / 2 - act_h / 2)
    actor = {"name": g["actor"], "x": 0, "y": act_y, "w": ACT_W, "h": ACT_H,
             "cx": ACT_W / 2, "cy": act_y + ACT_H * 0.46}

    # ---- 放射直线 ----
    assoc_edges = [{"to": b,
                    "p0": (actor["x"] + ACT_W * 0.88, actor["cy"]),
                    "p1": (geo[b]["x"], geo[b]["cy"])}
                   for b in assoc if b in geo]

    # ---- 依赖虚线 ----
    dep_edges = []
    for a, b, t in deps:
        if a not in geo or b not in geo:
            continue
        ga, gb = geo[a], geo[b]
        if ga["col"] == 1 and gb["col"] == 2:
            dep_edges.append({"from": a, "to": b, "type": t, "kind": "cross",
                              "p0": (ga["x"] + ga["w"], ga["cy"]),
                              "p1": (gb["x"], gb["cy"])})
        else:
            # 同列：竖直虚线，源底 -> 目标顶
            dep_edges.append({"from": a, "to": b, "type": t, "kind": "vert",
                              "p0": (ga["cx"], ga["y"] + ga["h"]),
                              "p1": (gb["cx"], gb["y"])})

    width = (col2_x + rw_) if right else (col1_x + lw_)
    return {"actor": actor, "geo": geo, "assoc": assoc_edges, "dep": dep_edges,
            "width": width, "top": y0, "bottom": bottom}


def build(groups):
    y = TOP
    out = []
    for g in groups:
        lay = layout_group(g, y)
        out.append(lay)
        y = lay["bottom"] + GROUP_GAP
    return {"groups": out, "width": max(l["width"] for l in out),
            "height": out[-1]["bottom"] - TOP}


def check_crossings(lay, name=""):
    """校验同组内依赖虚线是否交叉，返回交叉对列表。"""
    bad = []
    for gi, g in enumerate(lay["groups"]):
        segs = [(e["from"], e["to"],
                 (e["p0"][0], e["p0"][1], e["p1"][0], e["p1"][1])) for e in g["dep"]]
        for i in range(len(segs)):
            for j in range(i + 1, len(segs)):
                a, b = segs[i], segs[j]
                # 共享端点不算交叉
                if len({a[0], a[1]} & {b[0], b[1]}) > 0:
                    continue
                if _cross(a[2], b[2]):
                    bad.append((name, gi, f"{a[0]}→{a[1]}", f"{b[0]}→{b[1]}"))
    return bad


# ---------------------------------------------------------------------------
# 渲染
# ---------------------------------------------------------------------------
def render(groups, out_path, name=""):
    lay = build(groups)
    cv = M.Canvas(lay["width"], lay["height"])

    for g in lay["groups"]:
        for e in g["assoc"]:
            cv.solid([e["p0"], e["p1"]], lw=LW, arrow="filled", arrow_size=8.5)

    for g in lay["groups"]:
        for e in g["dep"]:
            cv.dashed([e["p0"], e["p1"]], lw=LW, dash=5.2, gap=3.6,
                      arrow="open", arrow_size=8.5)

    for g in lay["groups"]:
        for e in g["dep"]:
            (x0, y0), (x1, y1) = e["p0"], e["p1"]
            txt = f"«{e['type']}»"
            if e["kind"] == "vert":
                cv.text(txt, x0 + 34, (y0 + y1) / 2, size=FS_STEREO,
                        anchor="cm", bg=M.WHITE)
            else:
                cv.text(txt, (x0 + x1) / 2, (y0 + y1) / 2 - 12, size=FS_STEREO,
                        anchor="cm", bg=M.WHITE)

    for g in lay["groups"]:
        a = g["actor"]
        cv.actor(a["x"], a["y"], a["w"], a["h"], a["name"], size=FS_ACTOR, lw=LW)

    for g in lay["groups"]:
        for n, gg in g["geo"].items():
            cv.ellipse(gg["x"], gg["y"], gg["w"], gg["h"], lw=LW, fill=M.WHITE)
            cv.text(n, gg["cx"], gg["cy"], size=FS_CASE)

    size = cv.save(out_path)
    return size, lay, check_crossings(lay, name)


def render_all(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    all_bad = []
    for name, groups in SPECS.items():
        path = os.path.join(out_dir, name)
        size, lay, bad = render(groups, path, name)
        all_bad += bad
        flag = "" if not bad else f"  ⚠ 交叉 {len(bad)}"
        print(f"OK {name}  {size[0]}x{size[1]}  逻辑 {lay['width']:.0f}x{lay['height']:.0f}{flag}")
    if all_bad:
        print("\n=== 依赖虚线交叉 ===")
        for b in all_bad:
            print("  ", b)
    else:
        print("\n✓ 全部用例图依赖虚线零交叉")
    return all_bad


if __name__ == "__main__":
    render_all(sys.argv[1] if len(sys.argv) > 1 else ".")
