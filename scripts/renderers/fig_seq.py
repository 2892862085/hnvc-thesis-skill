#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
时序图渲染（v2 · 对齐胡国球说明书时序图风格）。

风格约定：
  * 顶部对象框：白底黑框，名称加粗居中
  * 生命线：竖直虚线，被激活条（白底黑框）覆盖处自然断开 —— 与参考图一致
  * 同步消息：实线 + 实心箭头
  * 返回消息：实线 + 实心箭头（参考图中返回消息同样为实线实心箭头）
  * 自调用消息：右侧回环，箭头指回自身激活条
  * 组合片段（alt / loop）：矩形框 + 左上角标签，else 分支用虚线分隔
  * 消息文字一律在线上方；优先放在不跨生命线的位置，兜底用白底衬垫断开生命线
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mono as M  # noqa: E402

LW = 1.0
FS_PART = 13
FS_MSG = 12
FS_TAG = 11

PART_H = 30
PART_PAD = 12
COL_GAP = 44
ROW = 33
SELF_EXTRA = 8
ACT_W = 10
SELF_W = 20
TOP_GAP = 26
BOT_PAD = 26
FRAME_L = 100          # 组合片段框左边距第一条生命线的距离（容纳标签）
FRAME_R = 44
ALT_TOP = 56           # 框顶在首条消息之上（须高于上一条消息的文字顶）
ELSE_UP = 22           # else 分隔线在下一条消息之上
END_BOT = 10           # 框底在末条消息之下（须低于下一条消息的文字顶）
ARROW = 8.0


def layout(participants, msgs):
    pw = max(M.tw(p, FS_PART, True) for p in participants) + PART_PAD * 2
    col = pw + COL_GAP
    total_w = FRAME_L + col * len(participants) - COL_GAP
    px = {p: FRAME_L + i * col + pw / 2 for i, p in enumerate(participants)}

    y = PART_H + TOP_GAP
    items = []
    frames = []
    stack = []
    for m in msgs:
        k = m[0]
        if k in ("sync", "ret"):
            items.append({"t": "msg", "y": y, "m": m})
            y += ROW
        elif k == "self":
            items.append({"t": "self", "y": y, "m": m})
            y += ROW + SELF_EXTRA
        elif k in ("alt", "loop"):
            stack.append({"kind": k, "tag": m[1], "top": y - ALT_TOP, "elses": []})
        elif k == "else":
            stack[-1]["elses"].append({"y": y - ELSE_UP, "tag": m[1]})
        elif k == "end":
            f = stack.pop()
            f["bottom"] = y - ROW + END_BOT
            frames.append(f)

    total_h = y - ROW + BOT_PAD

    # 激活区间：参与者参与的每条消息连续成一条激活条
    act = {p: [] for p in participants}
    for it in items:
        m = it["m"]
        if it["t"] == "msg":
            act[m[1]].append(it["y"])
            act[m[2]].append(it["y"])
        else:
            act[m[1]].append(it["y"])
            act[m[1]].append(it["y"] + ROW * 0.5)
    spans = {}
    for p, ys in act.items():
        if ys:
            spans[p] = (min(ys) - 8, max(ys) + 8)

    return {"pw": pw, "col": col, "px": px, "w": total_w, "h": total_h,
            "items": items, "frames": frames, "spans": spans}


def msg_text_x(x0, x1, text, lifelines, pad=10.0):
    """消息文字中心 x。

    优先取两生命线中点；若会跨生命线，则从中点向两侧扫描最近的可用位置；
    实在避不开（消息跨度不足以容纳文字）时退回中点，由白底衬垫断开生命线。
    """
    w = M.tw(text, FS_MSG)
    lo, hi = min(x0, x1), max(x0, x1)
    mid = (x0 + x1) / 2

    def crosses(cx):
        for lx in lifelines:
            if cx - w / 2 - pad < lx < cx + w / 2 + pad:
                return True
        return False

    if not crosses(mid):
        return mid
    step = 3.0
    max_shift = max(0.0, (hi - lo) / 2 - w / 2 - 8)
    n = int(max_shift / step)
    for i in range(1, n + 1):
        for cx in (mid + i * step, mid - i * step):
            if not crosses(cx):
                return cx
    return mid


def render(participants, msgs, out):
    lay = layout(participants, msgs)
    px, pw = lay["px"], lay["pw"]
    W, H = lay["w"], lay["h"]
    lifelines = sorted(px.values())

    cv = M.Canvas(W, H)

    # 1) 顶部对象框 + 生命线
    for p, x in px.items():
        cv.rect(x - pw / 2, 0, pw, PART_H, lw=LW, fill=M.WHITE)
        cv.text(p, x, PART_H / 2, size=FS_PART, bold=True, anchor="cm")
        cv.dashed([(x, PART_H), (x, H - 10)], lw=LW)

    # 2) 激活条（白底覆盖生命线 -> 生命线在此断开）
    for p, (a, b) in lay["spans"].items():
        cv.rect(px[p] - ACT_W / 2, a, ACT_W, b - a, lw=LW, fill=M.WHITE)

    # 3) 组合片段框（空心矩形）+ 标签（标签白底可盖住生命线/激活条，保证不穿字）
    frame_left = FRAME_L - 44
    frame_right = max(lifelines) + FRAME_R
    for f in lay["frames"]:
        top, bot = f["top"], f["bottom"]
        cv.rect(frame_left, top, frame_right - frame_left, bot - top, lw=LW)
        cv.text(f"{f['kind']} {f['tag']}", frame_left + 6, top + 4,
                size=FS_TAG, anchor="lt", bg=M.WHITE)
        for e in f["elses"]:
            cv.dashed([(frame_left, e["y"]), (frame_right, e["y"])], lw=LW)
            cv.text(f"else {e['tag']}", frame_left + 6, e["y"] + 4,
                    size=FS_TAG, anchor="lt", bg=M.WHITE)

    # 4) 消息
    for it in lay["items"]:
        y = it["y"]
        m = it["m"]
        if it["t"] == "msg":
            _, src, dst, text = m
            xs, xd = px[src], px[dst]
            right = xd > xs
            x0 = xs + (ACT_W / 2 if right else -ACT_W / 2)
            x1 = xd - (ACT_W / 2 if right else -ACT_W / 2)
            cv.solid([(x0, y), (x1, y)], lw=LW, arrow="filled", arrow_size=ARROW)
            tx = msg_text_x(x0, x1, text, lifelines)
            cv.text(text, tx, y - 5, size=FS_MSG, anchor="cb", bg=M.WHITE)
        else:
            _, who, text = m
            x = px[who] + ACT_W / 2
            dy = ROW * 0.5
            cv.solid([(x, y), (x + SELF_W, y), (x + SELF_W, y + dy), (x, y + dy)],
                     lw=LW, arrow="filled", arrow_size=ARROW)
            tx = msg_text_x(x, x + SELF_W, text, lifelines)
            cv.text(text, tx, y - 5, size=FS_MSG, anchor="cb", bg=M.WHITE)

    size = cv.save(out)
    return size, (W, H)


# ===========================================================================
# 图3-5 用户登录时序图
# ===========================================================================
def fig_login(out):
    P = ["学生", "前端", "认证服务", "数据库"]
    MSGS = [
        ("sync", "学生", "前端", "输入账号密码提交登录"),
        ("sync", "前端", "认证服务", "POST /api/auth/login"),
        ("sync", "认证服务", "数据库", "按用户名查询用户记录"),
        ("ret", "数据库", "认证服务", "返回用户记录"),
        ("self", "认证服务", "校验密码哈希与账号状态"),
        ("alt", "校验通过"),
        ("ret", "认证服务", "前端", "返回访问令牌与用户信息"),
        ("ret", "前端", "学生", "跳转首页并缓存令牌"),
        ("else", "校验失败"),
        ("ret", "认证服务", "前端", "返回错误码与提示信息"),
        ("ret", "前端", "学生", "提示登录失败并保留表单"),
        ("end",),
    ]
    return render(P, MSGS, out)


# ===========================================================================
# 图3-6 用户注册时序图
# ===========================================================================
def fig_register(out):
    P = ["学生", "前端", "认证服务", "邮件服务", "数据库"]
    MSGS = [
        ("sync", "学生", "前端", "填写注册表单并提交"),
        ("sync", "前端", "认证服务", "POST /api/auth/register"),
        ("sync", "认证服务", "数据库", "校验用户名与邮箱是否已存在"),
        ("ret", "数据库", "认证服务", "返回查询结果"),
        ("alt", "账号可用"),
        ("sync", "认证服务", "邮件服务", "发送邮箱验证码"),
        ("ret", "邮件服务", "学生", "收到验证码邮件"),
        ("sync", "学生", "前端", "输入验证码确认注册"),
        ("sync", "前端", "认证服务", "POST /api/auth/verify"),
        ("sync", "认证服务", "数据库", "写入用户记录并签发令牌"),
        ("ret", "数据库", "认证服务", "写入成功"),
        ("ret", "认证服务", "前端", "返回令牌与用户信息"),
        ("ret", "前端", "学生", "注册成功并进入首页"),
        ("else", "账号已存在"),
        ("ret", "认证服务", "前端", "返回账号已占用提示"),
        ("ret", "前端", "学生", "提示更换用户名或邮箱"),
        ("end",),
    ]
    return render(P, MSGS, out)


# ===========================================================================
# 图3-8 音频上传时序图
# ===========================================================================
def fig_audio(out):
    P = ["学生", "前端", "音频服务", "对象存储", "转写服务", "数据库"]
    MSGS = [
        ("sync", "学生", "前端", "选择录音文件并点击上传"),
        ("sync", "前端", "音频服务", "POST /api/audio/init"),
        ("sync", "音频服务", "数据库", "创建音频记录"),
        ("ret", "数据库", "音频服务", "返回 audio_id"),
        ("ret", "音频服务", "前端", "返回分片上传地址与分片数"),
        ("loop", "每个分片"),
        ("sync", "前端", "对象存储", "PUT 分片数据"),
        ("ret", "对象存储", "前端", "返回分片 ETag"),
        ("sync", "前端", "音频服务", "POST /api/audio/chunk"),
        ("end",),
        ("sync", "前端", "音频服务", "POST /api/audio/merge"),
        ("sync", "音频服务", "对象存储", "合并分片为完整文件"),
        ("ret", "对象存储", "音频服务", "返回文件地址"),
        ("sync", "音频服务", "转写服务", "提交转写任务"),
        ("ret", "转写服务", "音频服务", "异步回调转写结果"),
        ("sync", "音频服务", "数据库", "更新转写文本与状态"),
        ("ret", "音频服务", "前端", "轮询返回转写完成"),
        ("ret", "前端", "学生", "展示转写文本"),
    ]
    return render(P, MSGS, out)


# ===========================================================================
# 图3-9 语音转写时序图
# ===========================================================================
def fig_asr(out):
    P = ["学生", "前端", "语音服务", "音频存储", "大模型", "数据库"]
    MSGS = [
        ("sync", "学生", "前端", "打开转写详情并点击生成笔记"),
        ("sync", "前端", "语音服务", "POST /api/asr/structure"),
        ("sync", "语音服务", "音频存储", "下载音频文件"),
        ("ret", "音频存储", "语音服务", "返回音频流"),
        ("self", "语音服务", "切分与说话人分离"),
        ("sync", "语音服务", "大模型", "提交文本与结构化提示词"),
        ("ret", "大模型", "语音服务", "返回摘要要点与行动项"),
        ("sync", "语音服务", "数据库", "保存结构化笔记"),
        ("ret", "数据库", "语音服务", "保存成功"),
        ("ret", "语音服务", "前端", "返回笔记内容与标签"),
        ("ret", "前端", "学生", "展示结构化笔记并支持编辑"),
    ]
    return render(P, MSGS, out)


# ===========================================================================
# 图3-11 提交复习时序图
# ===========================================================================
def fig_review(out):
    P = ["学生", "前端", "复习服务", "间隔算法", "数据库"]
    MSGS = [
        ("sync", "学生", "前端", "打开今日复习并开始答题"),
        ("sync", "前端", "复习服务", "GET /api/review/tasks"),
        ("sync", "复习服务", "数据库", "查询待复习任务"),
        ("ret", "数据库", "复习服务", "返回任务与卡片内容"),
        ("ret", "复习服务", "前端", "返回复习卡片"),
        ("ret", "前端", "学生", "展示卡片正面问题"),
        ("sync", "学生", "前端", "翻转卡片并提交反馈等级"),
        ("sync", "前端", "复习服务", "POST /api/review/feedback"),
        ("sync", "复习服务", "间隔算法", "计算下次复习间隔"),
        ("ret", "间隔算法", "复习服务", "返回下次复习时间"),
        ("sync", "复习服务", "数据库", "更新任务状态与下次复习时间"),
        ("sync", "复习服务", "数据库", "写入复习记录"),
        ("ret", "复习服务", "前端", "返回复习结算结果"),
        ("ret", "前端", "学生", "展示本次复习统计"),
    ]
    return render(P, MSGS, out)


FIGS = {
    "图3-5_用户登录时序图.png": fig_login,
    "图3-6_用户注册时序图.png": fig_register,
    "图3-8_音频上传时序图.png": fig_audio,
    "图3-9_语音转写时序图.png": fig_asr,
    "图3-11_提交复习时序图.png": fig_review,
}


if __name__ == "__main__":
    outdir = sys.argv[1] if len(sys.argv) > 1 else "."
    for name, fn in FIGS.items():
        size, (W, H) = fn(os.path.join(outdir, name))
        print(f"OK {name}  {size[0]}x{size[1]}  逻辑 {W:.0f}x{H:.0f}")
