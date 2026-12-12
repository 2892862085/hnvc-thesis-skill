#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
单色高分辨率渲染基础库（v2 · 参考胡国球说明书配图风格）。

风格约定（严格对齐参考图）：
  * 纯黑白：白底、黑线、黑字，无彩色、无阴影、无渐变、无图标
  * 线型语义严格区分：
      - 实线（solid）   ：关联、包含结构、调用、继承
      - 虚线（dashed）  ：include / extend / 依赖 / 返回消息 / 生命线
      - 直线（straight）：两点一线，绝不拐弯（放射线、时序消息）
      - 折线（ortho）   ：正交直角，水平竖直交替，拐角必须 90°
  * 端点：实心箭头（filled arrow）、开放箭头（open arrow，依赖/返回）、
          空心三角（泛化/实现）
  * 文字永远在线条之外：标签压在空白处，必要时用白底衬垫断开线条
"""
import math
import os

from PIL import Image, ImageDraw, ImageFont

SCALE = 4                    # 逻辑像素 -> 设备像素
MARGIN = 44                  # 画布外边距（逻辑像素）
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

FONT_SONG = r"C:\Windows\Fonts\simsun.ttc"      # 宋体（支持 «»）
FONT_HEI = r"C:\Windows\Fonts\simhei.ttf"       # 黑体（标题）

_fc = {}
_measure = ImageDraw.Draw(Image.new("RGB", (8, 8)))


def font(size, bold=False):
    """逻辑字号 -> 已按 SCALE 放大的字体对象。"""
    px = max(6, int(round(size * SCALE)))
    key = (px, bold)
    if key in _fc:
        return _fc[key]
    path = FONT_HEI if bold else FONT_SONG
    if not os.path.exists(path):
        path = FONT_HEI if os.path.exists(FONT_HEI) else FONT_SONG
    try:
        f = ImageFont.truetype(path, px)
    except Exception:
        f = ImageFont.load_default()
    _fc[key] = f
    return f


def tw(txt, size, bold=False):
    """文字宽度（逻辑单位）。"""
    if not txt:
        return 0.0
    b = _measure.textbbox((0, 0), txt, font=font(size, bold))
    return (b[2] - b[0]) / SCALE


def th(txt, size, bold=False):
    """文字高度（逻辑单位）。"""
    if not txt:
        return 0.0
    b = _measure.textbbox((0, 0), txt, font=font(size, bold))
    return (b[3] - b[1]) / SCALE


# ---------------------------------------------------------------------------
# 画布
# ---------------------------------------------------------------------------
class Canvas:
    """逻辑坐标画布。"""

    def __init__(self, width, height, margin=MARGIN):
        self.w = width
        self.h = height
        self.pad = margin
        self.img = Image.new(
            "RGB",
            (int((width + margin * 2) * SCALE), int((height + margin * 2) * SCALE)),
            WHITE,
        )
        self.dr = ImageDraw.Draw(self.img)

    # -- 坐标换算 --
    def P(self, x, y):
        return ((x + self.pad) * SCALE, (y + self.pad) * SCALE)

    def save(self, path):
        self.img.save(path)
        return self.img.size

    # -- 基础图元 --
    def rect(self, x, y, w, h, lw=1.0, fill=None, radius=0):
        x0, y0 = self.P(x, y)
        x1, y1 = self.P(x + w, y + h)
        width = max(1, int(round(lw * SCALE)))
        if radius > 0:
            self.dr.rounded_rectangle(
                [x0, y0, x1, y1], radius=radius * SCALE,
                outline=BLACK, width=width, fill=fill)
        else:
            self.dr.rectangle([x0, y0, x1, y1], outline=BLACK, width=width, fill=fill)

    def ellipse(self, x, y, w, h, lw=1.0, fill=None):
        x0, y0 = self.P(x, y)
        x1, y1 = self.P(x + w, y + h)
        self.dr.ellipse([x0, y0, x1, y1], outline=BLACK,
                        width=max(1, int(round(lw * SCALE))), fill=fill)

    def polygon(self, pts, lw=1.0, fill=None):
        p = [self.P(x, y) for x, y in pts]
        self.dr.polygon(p, outline=BLACK, fill=fill)
        if fill is None:
            self.dr.line(p + [p[0]], fill=BLACK,
                         width=max(1, int(round(lw * SCALE))), joint="curve")

    def text(self, txt, x, y, size=12, bold=False, anchor="cm", bg=None):
        """anchor: [l|c|r][t|m|b]"""
        if not txt:
            return
        f = font(size, bold)
        px, py = self.P(x, y)
        b = _measure.textbbox((0, 0), txt, font=f)
        w, h = b[2] - b[0], b[3] - b[1]
        if anchor[0] == "c":
            px -= w / 2
        elif anchor[0] == "r":
            px -= w
        if anchor[1] == "m":
            py -= h / 2
        elif anchor[1] == "b":
            py -= h
        if bg is not None:
            pad = 2.5 * SCALE
            self.dr.rectangle([px - pad, py - pad, px + w + pad, py + h + pad], fill=bg)
        self.dr.text((px, py), txt, font=f, fill=BLACK)

    def vtext(self, txt, x, y, size=12, bold=False, gap=1.5):
        """竖排文字：以 (x, y) 为顶边中点，逐字向下排。

        连续的 ASCII 字母/数字合并为一个横排单元（如 "AI"、"PDF"），避免被拆成多行。
        """
        f = font(size, bold)
        units = []
        buf = ""
        for ch in txt:
            if ord(ch) < 128 and ch != " ":
                buf += ch
            else:
                if buf:
                    units.append(buf)
                    buf = ""
                if ch != " ":
                    units.append(ch)
        if buf:
            units.append(buf)

        cy = y
        for u in units:
            b = _measure.textbbox((0, 0), u, font=f)
            w, h = b[2] - b[0], b[3] - b[1]
            px, py = self.P(x, cy)
            # 用 ascent/descent 做基线对齐，保证各行视觉等距
            asc, desc = f.getmetrics()
            self.dr.text((px - w / 2, py - b[1] + (size * SCALE - h) / 2 * 0.35),
                         u, font=f, fill=BLACK)
            # 统一行高：中文按字号步进，ASCII 单元按实际高度步进
            cy += (size * 1.02 if len(u) == 1 and ord(u) >= 128 else h / SCALE + 0.6) + gap

    def vtext_h(self, txt, size=12, bold=False, gap=1.5):
        """竖排文字块的逻辑高度（与 vtext 的步进规则一致）。"""
        f = font(size, bold)
        units, buf = [], ""
        for ch in txt:
            if ord(ch) < 128 and ch != " ":
                buf += ch
            else:
                if buf:
                    units.append(buf)
                    buf = ""
                if ch != " ":
                    units.append(ch)
        if buf:
            units.append(buf)
        total = 0.0
        for u in units:
            b = _measure.textbbox((0, 0), u, font=f)
            h = (b[3] - b[1]) / SCALE
            total += (size * 1.02 if len(u) == 1 and ord(u) >= 128 else h + 0.6) + gap
        return total - gap if units else 0.0

    # -- 线 --
    def _seg(self, p0, p1, lw, color=BLACK):
        self.dr.line([self.P(*p0), self.P(*p1)], fill=color,
                     width=max(1, int(round(lw * SCALE))))

    def solid(self, pts, lw=1.0, arrow=None, arrow_size=8.0):
        """实线折线/直线。pts 逻辑坐标列表。arrow: None|'filled'|'open'|'tri'|'diamond'"""
        for i in range(len(pts) - 1):
            self._seg(pts[i], pts[i + 1], lw)
        if arrow:
            self.arrow(pts[-2], pts[-1], arrow, arrow_size, lw)

    def dashed(self, pts, lw=1.0, dash=5.0, gap=3.6, arrow=None, arrow_size=8.0):
        """虚线（每段独立起算，保证拐角处虚线规整）。"""
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            seg = math.hypot(x1 - x0, y1 - y0)
            if seg <= 0:
                continue
            ux, uy = (x1 - x0) / seg, (y1 - y0) / seg
            pos = 0.0
            while pos < seg:
                end = min(pos + dash, seg)
                self._seg((x0 + ux * pos, y0 + uy * pos),
                          (x0 + ux * end, y0 + uy * end), lw)
                pos = end + gap
        if arrow:
            self.arrow(pts[-2], pts[-1], arrow, arrow_size, lw)

    def arrow(self, p_from, p_to, kind="filled", size=8.0, lw=1.0):
        """在 p_to 处画端点。kind: filled / open / tri / diamond"""
        x0, y0 = p_from
        x1, y1 = p_to
        ang = math.atan2(y1 - y0, x1 - x0)
        s = size
        k = s * 0.40
        bx, by = x1 - math.cos(ang) * s, y1 - math.sin(ang) * s
        left = (bx + math.cos(ang + math.pi / 4) * k, by + math.sin(ang + math.pi / 4) * k)
        right = (bx + math.cos(ang - math.pi / 4) * k, by + math.sin(ang - math.pi / 4) * k)
        tip = (x1, y1)

        if kind == "filled":
            self.dr.polygon([self.P(*tip), self.P(*left), self.P(*right)], fill=BLACK)
        elif kind == "open":
            self._seg(left, tip, lw)
            self._seg(right, tip, lw)
        elif kind == "tri":       # 空心三角（泛化/实现），尖端指向 p_to
            d = s * 1.25
            tx, ty = x1 - math.cos(ang) * d, y1 - math.sin(ang) * d
            l = (x1 + math.sin(ang) * d * 0.42, y1 - math.cos(ang) * d * 0.42)
            r = (x1 - math.sin(ang) * d * 0.42, y1 + math.cos(ang) * d * 0.42)
            p = [self.P(*l), self.P(*r), self.P((tx, ty))]
            self.dr.polygon(p, fill=WHITE, outline=BLACK)
            self.dr.line(p + [p[0]], fill=BLACK,
                         width=max(1, int(round(lw * SCALE))), joint="curve")
        elif kind == "diamond":  # 空心菱形（聚合/组合），尖端指向 p_to
            d = s * 0.95
            mid = (x1 - math.cos(ang) * d, y1 - math.sin(ang) * d)
            back = (x1 - math.cos(ang) * d * 2, y1 - math.sin(ang) * d * 2)
            l = (mid[0] + math.sin(ang) * d * 0.5, mid[1] - math.cos(ang) * d * 0.5)
            r = (mid[0] - math.sin(ang) * d * 0.5, mid[1] + math.cos(ang) * d * 0.5)
            p = [self.P(*tip), self.P(*l), self.P(*back), self.P(*r)]
            self.dr.polygon(p, fill=WHITE, outline=BLACK)
            self.dr.line(p + [p[0]], fill=BLACK,
                         width=max(1, int(round(lw * SCALE))), joint="curve")

    # -- 组合图元 --
    def actor(self, x, y, w, h, name, size=14, lw=1.0):
        """火柴人：(x, y) 为外框左上角，名称在下方。"""
        cx = x + w / 2
        head_r = w * 0.20
        head_cy = y + head_r + 2
        self.ellipse(cx - head_r, head_cy - head_r, head_r * 2, head_r * 2, lw=lw)
        body_top = head_cy + head_r
        body_bot = y + h * 0.60
        self._seg((cx, body_top), (cx, body_bot), lw)
        arm_y = body_top + (body_bot - body_top) * 0.38
        arm = w * 0.36
        self._seg((cx - arm, arm_y), (cx + arm, arm_y), lw)
        leg = (y + h - body_bot) * 0.92
        self._seg((cx, body_bot), (cx - leg * 0.55, body_bot + leg), lw)
        self._seg((cx, body_bot), (cx + leg * 0.55, body_bot + leg), lw)
        self.text(name, cx, y + h + 13, size=size, bold=True, anchor="cm")

    def cylinder(self, x, y, w, h, label, size=12, lw=1.0, sub=None, sub_size=10):
        """数据库圆柱：(x, y) 为外框左上角。

        画法：顶椭圆（完整轮廓） + 两侧竖线 + 底椭圆下半弧。
        """
        ry = h * 0.15
        width = max(1, int(round(lw * SCALE)))

        # 1) 主体白底（盖住后续线条）
        self.dr.rectangle([self.P(x, y + ry), self.P(x + w, y + h - ry)], fill=WHITE)
        # 2) 两侧竖线
        self._seg((x, y + ry), (x, y + h - ry), lw)
        self._seg((x + w, y + ry), (x + w, y + h - ry), lw)
        # 3) 底椭圆：先整块白底盖掉矩形底边，再画下半弧
        bx0, by0 = self.P(x, y + h - ry * 2)
        bx1, by1 = self.P(x + w, y + h)
        self.dr.ellipse([bx0, by0, bx1, by1], fill=WHITE)
        self.dr.arc([bx0, by0, bx1, by1], 0, 180, fill=BLACK, width=width)
        # 4) 顶椭圆：完整轮廓
        self.ellipse(x, y, w, ry * 2, lw=lw, fill=WHITE)

        if sub:
            self.text(label, x + w / 2, y + h / 2 - 7, size=size, bold=True, anchor="cm")
            self.text(sub, x + w / 2, y + h / 2 + 10, size=sub_size, anchor="cm")
        else:
            self.text(label, x + w / 2, y + h / 2 + 2, size=size, bold=True, anchor="cm")


# ---------------------------------------------------------------------------
# 几何辅助
# ---------------------------------------------------------------------------
def ellipse_edge(cx, cy, rx, ry, tx, ty):
    """从椭圆中心指向 (tx, ty) 的射线与椭圆边界的交点。"""
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    k = 1.0 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    return cx + dx * k, cy + dy * k


def rect_edge(cx, cy, hw, hh, tx, ty):
    """从矩形中心指向 (tx, ty) 的射线与矩形边界的交点。"""
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    sx = hw / abs(dx) if dx else float("inf")
    sy = hh / abs(dy) if dy else float("inf")
    k = min(sx, sy)
    return cx + dx * k, cy + dy * k
