#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
图3-3 系统 E-R 图（v5 · 仿参考图「花环式」布局）。

参考图画法（逐项对齐）：
  * **属性贴着实体围成一圈**：椭圆紧贴实体四周、彼此几乎相接，
    到实体的距离按方向自适应（横向远、纵向近），并分 3 档微微错落
  * **实体位置是星座式散布**：不排成网格，联系线是长短不一的斜直线
  * **联系菱形很小**，落在连线上的**非中点**位置（每个联系位置不同）
  * 基数 1 / n 标在连线靠实体一端
  * 纯黑白、无阴影

零穿框 / 零穿字保证：
  1. 每个实体先算出被联系线（本实体 + 路过此处的外线）占用的角度区间
  2. 属性只在剩余角度里选，半径 = 实体外沿 + 椭圆外沿 + 间隙 + 错落档位
  3. 每个候选必须通过硬校验：不压实体 / 菱形 / 基数标注 / 已有属性；
     不被任何已有连线穿过；自己的放射线不穿过任何其他图形
  4. 多种子重试，取第一个「零重叠、零穿字」的布局（固定种子，可复现）
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mono as M

LW = 1.15
FS_ENTITY = 15
FS_ATTR = 14
FS_REL = 13
FS_CARD = 12

ENT_W, ENT_H = 92, 40
ATTR_H = 29
ATTR_PAD_X = 11
REL_W, REL_H = 70, 38

RING_GAP = 6                     # 属性与实体之间的最小间隙
TIERS = [0, 12, 24]              # 错落档位（外扩量）
BLOCK_OWN = 21                   # 本实体联系线两侧屏蔽角度
BLOCK_FOREIGN = 13               # 路过此处的外线两侧额外屏蔽
FOREIGN_DIST = 178               # 外线距离实体中心小于此值才屏蔽
SAMPLES = 700                    # 每个属性的随机候选数
SEED = 20261209

# ---------------------------------------------------------------------------
# 实体位置：手工摆的「星座」（非网格），每个种子再加少量抖动
# ---------------------------------------------------------------------------
BASE_POS = {
    "用户": (109, 96),
    "课程": (416, 74),
    "音频": (719, 128),
    "课程成员": (217, 318),
    "转写任务": (504, 300),
    "转写分段": (747, 392),
    "笔记": (116, 578),
    "复习卡片": (401, 606),
    "复习计划": (683, 592),
}
POS_JITTER = 12

ENTITIES = {
    "用户": ["用户 ID", "用户名", "密码摘要", "角色"],
    "课程": ["课程 ID", "课程名称", "科目", "学期"],
    "音频": ["音频 ID", "文件名", "时长", "存储键"],
    "课程成员": ["成员 ID", "课程 ID", "学生 ID"],
    "转写任务": ["任务 ID", "音频 ID", "状态", "进度"],
    "转写分段": ["分段 ID", "任务 ID", "开始时间", "文本"],
    "笔记": ["笔记 ID", "标题", "摘要", "标签"],
    "复习卡片": ["卡片 ID", "笔记 ID", "正面问题", "背面答案"],
    "复习计划": ["计划 ID", "卡片 ID", "阶段", "应复习时间"],
}

# (实体A, 实体B, 联系名, 基数A, 基数B)
RELATIONS = [
    ("用户", "课程成员", "选课", "1", "n"),
    ("课程", "课程成员", "包含", "1", "n"),
    ("课程", "音频", "归属", "1", "n"),
    ("音频", "转写任务", "发起", "1", "n"),
    ("转写任务", "转写分段", "产生", "1", "n"),
    ("转写任务", "笔记", "汇总", "1", "1"),
    ("笔记", "复习卡片", "生成", "1", "n"),
    ("复习卡片", "复习计划", "排定", "1", "1"),
]


def attr_w(name):
    return max(70.0, M.tw(name, FS_ATTR) + ATTR_PAD_X * 2)


# ---------------------------------------------------------------------------
# 几何工具
# ---------------------------------------------------------------------------
def _box(item):
    return (item["x"], item["y"], item["x"] + item["w"], item["y"] + item["h"])


def _overlap(a, b, pad):
    return (abs(a["cx"] - b["cx"]) < (a["w"] + b["w"]) / 2 + pad and
            abs(a["cy"] - b["cy"]) < (a["h"] + b["h"]) / 2 + pad)


def _pt_in_ellipse(x, y, e, pad=2.0):
    rx, ry = e["w"] / 2 + pad, e["h"] / 2 + pad
    if rx <= 0 or ry <= 0:
        return False
    return ((x - e["cx"]) / rx) ** 2 + ((y - e["cy"]) / ry) ** 2 <= 1.0


def _pt_in_box(x, y, b, pad=2.0):
    return (b[0] - pad <= x <= b[2] + pad and b[1] - pad <= y <= b[3] + pad)


def _seg_hits_item(p0, p1, item, pad=2.5):
    is_ellipse = item.get("shape") == "ellipse"
    bx = _box(item)
    sx0, sx1 = min(p0[0], p1[0]), max(p0[0], p1[0])
    sy0, sy1 = min(p0[1], p1[1]), max(p0[1], p1[1])
    if sx1 < bx[0] - pad or sx0 > bx[2] + pad or \
       sy1 < bx[1] - pad or sy0 > bx[3] + pad:
        return False
    seg = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    n = max(10, int(seg / 4))
    for i in range(n + 1):
        t = i / n
        x = p0[0] + (p1[0] - p0[0]) * t
        y = p0[1] + (p1[1] - p0[1]) * t
        if is_ellipse:
            if _pt_in_ellipse(x, y, item, pad):
                return True
        else:
            if _pt_in_box(x, y, bx, pad):
                return True
    return False


def _ang_diff(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def _sup_rect(hw, hh, ux, uy):
    return abs(ux) * hw + abs(uy) * hh


def _sup_ell(rx, ry, ux, uy):
    return math.hypot(ux * rx, uy * ry)


def _seg_dist_to_point(p0, p1, px, py):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    ln = math.hypot(dx, dy)
    if ln < 1e-6:
        return math.hypot(px - p0[0], py - p0[1])
    t = ((px - p0[0]) * dx + (py - p0[1]) * dy) / (ln * ln)
    t = max(0.0, min(1.0, t))
    cx, cy = p0[0] + dx * t, p0[1] + dy * t
    return math.hypot(px - cx, py - cy)


def _blocked_angles(g, own_dirs, foreign_segs):
    """返回被占用的角度区间列表 [(a0, a1)]（度，允许 a1 > 360 表示跨 0 点）。"""
    spans = []
    for d in own_dirs:
        spans.append((d - BLOCK_OWN, d + BLOCK_OWN))
    for p0, p1 in foreign_segs:
        if _seg_dist_to_point(p0, p1, g["cx"], g["cy"]) > FOREIGN_DIST:
            continue
        a0 = math.degrees(math.atan2(p0[1] - g["cy"], p0[0] - g["cx"])) % 360
        a1 = math.degrees(math.atan2(p1[1] - g["cy"], p1[0] - g["cx"])) % 360
        lo, hi = min(a0, a1), max(a0, a1)
        if hi - lo > 180:                      # 跨 0 点
            lo, hi = hi, lo + 360
        spans.append((lo - BLOCK_FOREIGN, hi + BLOCK_FOREIGN))
    return spans


def _free_angles(spans):
    out = []
    for a in range(0, 360, 1):
        ok = True
        for lo, hi in spans:
            if lo <= a <= hi:
                ok = False
                break
            if lo - 360 <= a <= hi - 360 or lo + 360 <= a <= hi + 360:
                ok = False
                break
        if ok:
            out.append(a)
    return out


# ---------------------------------------------------------------------------
# 单次布局
# ---------------------------------------------------------------------------
def _build(seed):
    rng = random.Random(seed)
    ent = {}
    for name, (bx, by) in BASE_POS.items():
        cx = bx + rng.uniform(-POS_JITTER, POS_JITTER)
        cy = by + rng.uniform(-POS_JITTER, POS_JITTER)
        ent[name] = {"name": name, "cx": cx, "cy": cy,
                     "x": cx - ENT_W / 2, "y": cy - ENT_H / 2,
                     "w": ENT_W, "h": ENT_H, "attrs": ENTITIES[name],
                     "shape": "rect"}

    # ---- 联系菱形（落在连线的非中点位置）----
    rel_geo, rel_segs, labels = [], [], []
    own_dirs = {n: [] for n in ent}
    for a, b, rname, ca, cb in RELATIONS:
        ga, gb = ent[a], ent[b]
        t = rng.uniform(0.38, 0.62)
        dia = None
        for _ in range(60):
            mx = ga["cx"] + (gb["cx"] - ga["cx"]) * t
            my = ga["cy"] + (gb["cy"] - ga["cy"]) * t
            cand = {"name": rname, "a": a, "b": b, "ca": ca, "cb": cb,
                    "cx": mx, "cy": my,
                    "x": mx - REL_W / 2, "y": my - REL_H / 2,
                    "w": REL_W, "h": REL_H, "shape": "rect"}
            if not any(_overlap(cand, g, 24) for g in ent.values()):
                dia = cand
                break
            t = rng.uniform(0.34, 0.66)
        if dia is None:
            dia = cand
        rel_geo.append(dia)
        own_dirs[a].append(math.degrees(math.atan2(dia["cy"] - ga["cy"],
                                                   dia["cx"] - ga["cx"])) % 360)
        own_dirs[b].append(math.degrees(math.atan2(dia["cy"] - gb["cy"],
                                                   dia["cx"] - gb["cx"])) % 360)
        da = M.ellipse_edge(dia["cx"], dia["cy"], REL_W / 2, REL_H / 2,
                            ga["cx"], ga["cy"])
        db = M.ellipse_edge(dia["cx"], dia["cy"], REL_W / 2, REL_H / 2,
                            gb["cx"], gb["cy"])
        pa = M.rect_edge(ga["cx"], ga["cy"], ENT_W / 2, ENT_H / 2, dia["cx"], dia["cy"])
        pb = M.rect_edge(gb["cx"], gb["cy"], ENT_W / 2, ENT_H / 2, dia["cx"], dia["cy"])
        rel_segs.append((pa, da, None))
        rel_segs.append((db, pb, None))
        # 基数标注：靠近实体一端，垂直于连线偏移
        for (p_ent, p_dia, card) in ((pa, da, ca), (pb, db, cb)):
            dx, dy = p_dia[0] - p_ent[0], p_dia[1] - p_ent[1]
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            if ny > 0:
                nx, ny = -nx, -ny
            k = min(0.45, 34.0 / ln)
            lx = p_ent[0] + dx * k + nx * 14
            ly = p_ent[1] + dy * k + ny * 14
            lw = M.tw(card, FS_CARD) + 8
            labels.append({"name": card, "cx": lx, "cy": ly, "w": lw, "h": 16,
                           "x": lx - lw / 2, "y": ly - 8, "shape": "rect",
                           "is_label": True})

    solid_items = list(ent.values()) + rel_geo + labels
    all_lines = list(rel_segs)
    foreign_all = [(p0, p1) for p0, p1, _ in rel_segs]

    # ---- 属性：花环式逐个求解 ----
    placed = []
    failures = []
    for e_idx, (name, g) in enumerate(ent.items()):
        erng = random.Random(seed * 131 + e_idx * 7919 + sum(map(ord, name)))
        spans = _blocked_angles(g, own_dirs[name], foreign_all)
        free = _free_angles(spans)
        if not free:
            failures.append(f"实体「{name}」无空闲角度")
            continue
        attrs = list(g["attrs"])
        erng.shuffle(attrs)                       # 打乱放置顺序 → 更像手摆
        tiers = TIERS * ((len(attrs) // len(TIERS)) + 1)
        erng.shuffle(tiers)
        mine = []
        for idx, a_name in enumerate(attrs):
            w = attr_w(a_name)
            tier = tiers[idx]
            want_jit = erng.uniform(2, 11)
            best = None
            for _ in range(SAMPLES):
                ang = erng.choice(free) + erng.uniform(-0.5, 0.5)
                ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                base = (_sup_rect(ENT_W / 2, ENT_H / 2, ux, uy) +
                        _sup_ell(w / 2, ATTR_H / 2, ux, uy) + RING_GAP)
                rad = base + tier + erng.uniform(-3.5, 3.5)
                cx = g["cx"] + ux * rad
                cy = g["cy"] + uy * rad
                cand = {"name": a_name, "owner": name, "shape": "ellipse",
                        "cx": cx, "cy": cy, "w": w, "h": ATTR_H,
                        "x": cx - w / 2, "y": cy - ATTR_H / 2}
                if any(_overlap(cand, s, 5) for s in solid_items):
                    continue
                if any(_overlap(cand, p, 5) for p in placed):
                    continue
                if any(o is not cand and _seg_hits_item(p0, p1, cand)
                       for p0, p1, o in all_lines):
                    continue
                p0 = M.rect_edge(g["cx"], g["cy"], ENT_W / 2, ENT_H / 2, cx, cy)
                p1 = M.ellipse_edge(cx, cy, w / 2, ATTR_H / 2, g["cx"], g["cy"])
                if any(s is not g and _seg_hits_item(p0, p1, s)
                       for s in solid_items):
                    continue
                if any(_seg_hits_item(p0, p1, p) for p in placed):
                    continue
                # 该椭圆在当前半径上占用的角宽
                want = math.degrees(math.atan2(
                    _sup_ell(w / 2, ATTR_H / 2, -uy, ux), rad)) * 2 * 1.05 + want_jit
                if mine:
                    gap = min(_ang_diff(ang, m) for m in mine)
                    score = (-abs(gap - want) * 0.55
                             + 0.22 * min(gap, 46)
                             - abs(rad - base - tier) * 0.35
                             + erng.uniform(0, 6.0))
                else:
                    score = (-abs(rad - base - tier) * 0.35 + erng.uniform(0, 6.0))
                # 归属感：必须明显离自己的实体最近
                own_d = math.hypot(cx - g["cx"], cy - g["cy"])
                for g2 in ent.values():
                    if g2 is g:
                        continue
                    d2 = math.hypot(cx - g2["cx"], cy - g2["cy"])
                    if d2 < own_d + 55:
                        score -= (own_d + 55 - d2) * 0.9
                # 与其他实体的属性保持距离
                for p in placed:
                    dd = math.hypot(cx - p["cx"], cy - p["cy"])
                    if dd < 86:
                        score -= (86 - dd) * 0.7
                if best is None or score > best[0]:
                    best = (score, cand, ang, (p0, p1))
            if best is None:
                failures.append(f"实体「{name}」属性「{a_name}」找不到合法位置")
                continue
            _, cand, ang, seg = best
            placed.append(cand)
            all_lines.append((seg[0], seg[1], cand))
            mine.append(ang)

    for name, g in ent.items():
        g["attr_geo"] = [a for a in placed if a["owner"] == name]

    # ---- 全量校验 ----
    clashes = []
    for i, p in enumerate(placed):
        for name, g in ent.items():
            if _overlap(p, g, 4):
                clashes.append(f"属性「{p['name']}」压实体「{name}」")
        for r in rel_geo:
            if _overlap(p, r, 4):
                clashes.append(f"属性「{p['name']}」压联系「{r['name']}」")
        for lb in labels:
            if _overlap(p, lb, 3):
                clashes.append(f"属性「{p['name']}」压基数标注「{lb['name']}」")
        for q in placed[i + 1:]:
            if _overlap(p, q, 3):
                clashes.append(f"属性「{p['name']}」与「{q['name']}」重叠")
    for p0, p1, owner in all_lines:
        for p in placed:
            if p is owner:
                continue
            if _seg_hits_item(p0, p1, p, pad=1.0):
                clashes.append(f"连线穿过属性「{p['name']}」")
        for lb in labels:
            if _seg_hits_item(p0, p1, lb, pad=0.5):
                clashes.append(f"连线穿过基数标注「{lb['name']}」")

    # ---- 平移到原点 ----
    xs, ys = [], []
    for g in ent.values():
        xs += [g["x"], g["x"] + g["w"]]
        ys += [g["y"], g["y"] + g["h"]]
    for a in placed:
        xs += [a["x"], a["x"] + a["w"]]
        ys += [a["y"], a["y"] + a["h"]]
    for r in rel_geo:
        xs += [r["x"], r["x"] + r["w"]]
        ys += [r["y"], r["y"] + r["h"]]
    for lb in labels:
        xs += [lb["x"], lb["x"] + lb["w"]]
        ys += [lb["y"], lb["y"] + lb["h"]]
    minx, miny = min(xs), min(ys)
    maxx, maxy = max(xs), max(ys)
    for g in ent.values():
        for k in ("x", "cx"):
            g[k] -= minx
        for k in ("y", "cy"):
            g[k] -= miny
        for a in g["attr_geo"]:
            for k in ("x", "cx"):
                a[k] -= minx
            for k in ("y", "cy"):
                a[k] -= miny
    for r in rel_geo:
        for k in ("x", "cx"):
            r[k] -= minx
        for k in ("y", "cy"):
            r[k] -= miny
    for lb in labels:
        for k in ("x", "cx"):
            lb[k] -= minx
        for k in ("y", "cy"):
            lb[k] -= miny

    return {"ent": ent, "rels": rel_geo, "labels": labels,
            "width": maxx - minx, "height": maxy - miny,
            "clashes": clashes, "failures": failures,
            "attr_count": len(placed), "seed": seed}


def layout(max_try=80):
    """多种子重试：取所有「零重叠零穿字」布局里最紧凑的一个（保证字号最大）；
    全部失败时取冲突最少的。固定种子，结果可复现。"""
    cands, best = [], None
    for i in range(max_try):
        lay = _build(SEED + i * 977)
        bad = len(lay["failures"]) + len(lay["clashes"])
        if bad == 0:
            cands.append(lay)
        elif best is None or bad < len(best["failures"]) + len(best["clashes"]):
            best = lay
    if cands:
        return min(cands, key=lambda l: (round(l["width"]), round(l["height"])))
    return best


# ---------------------------------------------------------------------------
# 渲染
# ---------------------------------------------------------------------------
def render(out_path):
    lay = layout()
    cv = M.Canvas(lay["width"], lay["height"])
    ent = lay["ent"]

    # 1) 属性放射直线
    for name, g in ent.items():
        for a in g["attr_geo"]:
            p0 = M.rect_edge(g["cx"], g["cy"], g["w"] / 2, g["h"] / 2, a["cx"], a["cy"])
            p1 = M.ellipse_edge(a["cx"], a["cy"], a["w"] / 2, a["h"] / 2,
                                g["cx"], g["cy"])
            cv.solid([p0, p1], lw=LW)

    # 2) 实体—联系—实体 直线
    for r in lay["rels"]:
        ga, gb = ent[r["a"]], ent[r["b"]]
        da = M.ellipse_edge(r["cx"], r["cy"], r["w"] / 2, r["h"] / 2, ga["cx"], ga["cy"])
        db = M.ellipse_edge(r["cx"], r["cy"], r["w"] / 2, r["h"] / 2, gb["cx"], gb["cy"])
        pa = M.rect_edge(ga["cx"], ga["cy"], ga["w"] / 2, ga["h"] / 2, r["cx"], r["cy"])
        pb = M.rect_edge(gb["cx"], gb["cy"], gb["w"] / 2, gb["h"] / 2, r["cx"], r["cy"])
        cv.solid([pa, da], lw=LW)
        cv.solid([db, pb], lw=LW)

    # 3) 属性椭圆
    for name, g in ent.items():
        for a in g["attr_geo"]:
            cv.ellipse(a["x"], a["y"], a["w"], a["h"], lw=LW, fill=M.WHITE)
            cv.text(a["name"], a["cx"], a["cy"], size=FS_ATTR)

    # 4) 实体矩形
    for name, g in ent.items():
        cv.rect(g["x"], g["y"], g["w"], g["h"], lw=LW, fill=M.WHITE)
        cv.text(name, g["cx"], g["cy"], size=FS_ENTITY, bold=True)

    # 5) 联系菱形
    for r in lay["rels"]:
        pts = [(r["cx"], r["y"]), (r["x"] + r["w"], r["cy"]),
               (r["cx"], r["y"] + r["h"]), (r["x"], r["cy"])]
        cv.polygon(pts, lw=LW, fill=M.WHITE)
        cv.text(r["name"], r["cx"], r["cy"], size=FS_REL)

    # 6) 基数标注（白底，最后画）
    for lb in lay["labels"]:
        cv.text(lb["name"], lb["cx"], lb["cy"], size=FS_CARD, bg=M.WHITE)

    return cv.save(out_path), lay


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "图3-3_系统ER图.png"
    size, lay = render(out)
    pt = 15 * FS_ATTR / lay["width"] * 28.35
    print(f"OK {out} {size[0]}x{size[1]}  逻辑 {lay['width']:.0f}x{lay['height']:.0f}"
          f"  属性 {lay['attr_count']} 个  seed={lay['seed']}"
          f"  插入后属性字高≈{pt:.1f}pt")
    if lay["failures"]:
        print(f"⚠ 放置失败 {len(lay['failures'])} 处：")
        for c in lay["failures"][:20]:
            print("   ", c)
    if lay["clashes"]:
        print(f"⚠ 碰撞 {len(lay['clashes'])} 处：")
        for c in lay["clashes"][:20]:
            print("   ", c)
    if not lay["failures"] and not lay["clashes"]:
        print("✓ 零重叠、零穿字")
