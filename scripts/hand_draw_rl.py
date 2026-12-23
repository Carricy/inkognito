import re
import numpy as np
from reportlab.lib.colors import Color

INK_COLOR = Color(0.14, 0.15, 0.18)


def compact_mixed_spaces(text):
    text = str(text)
    text = re.sub(r'(?<![A-Za-z])(KM|SB|FR|FU|M|X|Y|T|K|D)\s+(?=\d)',r'\1',text)
    text = re.sub(r'(?<=\d)\s+(ms|s|V|A|W|Hz|Ω)(?![A-Za-z])',r'\1',text)
    text = re.sub(r'(?<=[一-鿿])\s+(?=[a-zA-Z0-9])','',text)
    text = re.sub(r'(?<=[a-zA-Z0-9])\s+(?=[一-鿿])','',text)
    return re.sub(r'^([表图]\d+)\s*(?=[一-鿿A-Za-z])',r'\1 ',text)

def signed(rng,a,b):
    return float(rng.choice([-1,1])*rng.uniform(a,b))

def sample_overshoot(rng) -> float:
    """按 40% 轻微出头 / 45% 刚好相接 / 15% 略短未封死 采样端点偏移（pt）。"""
    r = float(rng.random())
    if r < 0.40:
        return float(rng.uniform(0.3, 1.1))
    if r < 0.85:
        return float(rng.uniform(-0.08, 0.12))
    return float(rng.uniform(-0.4, -0.2))


def draw_hand_stroke(c, p1, p2, width=1.0, color=INK_COLOR,
                     bow=0.9, jitter=0.22, overshoot=1.0,
                     ruler_mode=False, rng=None):
    """在 ReportLab 画布上绘制带笔压粗细变化、微弯和抖动的有机笔画。
    overshoot 支持:
      - float: 在 [-0.2, overshoot] 内随机采样
      - tuple(os1, os2): 显式指定起止点出头长度
      - None: 调用 sample_overshoot 按 40/45/15 概率分布采样
    """
    rng = rng or np.random.default_rng()
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    length = float(np.hypot(dx, dy))
    if length < 0.2:
        return

    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux

    if ruler_mode:
        bow *= 0.45
        jitter *= 0.55

    if overshoot is None:
        os1, os2 = sample_overshoot(rng), sample_overshoot(rng)
    elif isinstance(overshoot, (tuple, list)):
        os1, os2 = float(overshoot[0]), float(overshoot[1])
    else:
        os1 = float(rng.uniform(-0.2, overshoot))
        os2 = float(rng.uniform(-0.2, overshoot))

    sx, sy = x1 - ux * os1, y1 - uy * os1
    ex, ey = x2 + ux * os2, y2 + uy * os2

    n = max(6, int(length / 3.0))
    t = np.linspace(0.0, 1.0, n)

    eff_bow = bow * min(1.8, max(0.35, length / 120.0))
    curve = eff_bow * (
        np.sin(np.pi * t) * rng.uniform(-1, 1)
        + 0.28 * np.sin(2 * np.pi * t) * rng.uniform(-1, 1)
    )
    raw_noise = rng.normal(0.0, jitter, n)
    smooth_noise = np.convolve(raw_noise, [0.2, 0.6, 0.2], mode="same")
    offset = curve + smooth_noise

    cx = sx + (ex - sx) * t + nx * offset
    cy = sy + (ey - sy) * t + ny * offset

    pressure = 1.0 + rng.uniform(-0.08, 0.08) * np.sin(np.pi * t + rng.uniform(0, np.pi))
    pressure += np.convolve(rng.normal(0, 0.04, n), [0.25, 0.5, 0.25], mode="same")
    taper = np.where(t > 0.88, 1.0 - 0.35 * ((t - 0.88) / 0.12), 1.0)
    hw = np.clip(width * 0.5 * pressure * taper, 0.12, width)

    lx, ly = cx + nx * hw, cy + ny * hw
    rx, ry = cx - nx * hw, cy - ny * hw

    c.saveState()
    c.setFillColor(color)
    p = c.beginPath()
    p.moveTo(float(lx[0]), float(ly[0]))
    for i in range(1, n):
        p.lineTo(float(lx[i]), float(ly[i]))
    for i in range(n - 1, -1, -1):
        p.lineTo(float(rx[i]), float(ry[i]))
    p.close()
    c.drawPath(p, stroke=0, fill=1)
    c.circle(float(cx[0]), float(cy[0]), float(hw[0]), stroke=0, fill=1)
    c.circle(float(cx[-1]), float(cy[-1]), float(hw[-1]), stroke=0, fill=1)
    c.restoreState()


def draw_hand_dashed_line(c, p1, p2, width=0.6, alpha=0.58,
                          dash_len=5.5, gap_len=3.5, color=INK_COLOR, rng=None):
    """在 ReportLab 画布上绘制手绘虚线，用于时序图竖向参考线。"""
    rng = rng or np.random.default_rng()
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    length = float(np.hypot(dx, dy))
    if length < 0.5:
        return

    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    dash_color = Color(color.red, color.green, color.blue, alpha=alpha)

    pos = 0.0
    while pos < length:
        d = float(dash_len * rng.uniform(0.75, 1.25))
        end = min(length, pos + d)
        if end - pos >= 1.2:
            off1 = float(rng.uniform(-0.35, 0.35))
            off2 = float(rng.uniform(-0.35, 0.35))
            s = (x1 + ux * pos + nx * off1, y1 + uy * pos + ny * off1)
            e = (x1 + ux * end + nx * off2, y1 + uy * end + ny * off2)
            draw_hand_stroke(
                c, s, e, width=width * rng.uniform(0.88, 1.12),
                color=dash_color, bow=0.2, jitter=0.12,
                overshoot=0.25, rng=rng,
            )
        pos = end + float(gap_len * rng.uniform(0.75, 1.3))


def draw_hand_alnum(c, text, x, y, font_name="Caveat", font_size=12.0,
                    color=INK_COLOR, size_scale=0.93, stroke_w=0.2,
                    tight_alnum=True, rng=None) -> float:
    """逐字符绘制英数字：填充+描边微增粗对齐中文重量，并施加微错切/缩放/基线抖动。
    返回实际绘制的总宽度（pt）。
    """
    rng = rng or np.random.default_rng()
    eff_size = font_size * size_scale
    cur_x = float(x)
    text = compact_mixed_spaces(text)

    for idx, ch in enumerate(text):
        adv = float(c.stringWidth(ch, font_name, eff_size))
        if ch == " ":
            cur_x += adv
            continue

        sx = float(rng.uniform(0.95, 1.05))
        sy = float(rng.uniform(0.95, 1.05))
        kx = float(rng.uniform(-0.05, 0.05))
        dy = float(rng.uniform(-0.6, 0.6))

        c.saveState()
        c.translate(cur_x, y + dy)
        c.transform(sx, 0, kx, sy, 0, 0)
        c.setFillColor(color)
        c.setStrokeColor(color)
        c.setLineWidth(stroke_w)
        c.setLineJoin(1)
        c.setLineCap(1)
        t_obj = c.beginText(0, 0)
        t_obj.setFont(font_name, eff_size)
        t_obj.setTextRenderMode(2)  # 填充 + 描边
        t_obj.textOut(ch)
        c.drawText(t_obj)
        c.restoreState()

        cur_x += adv * sx
        if tight_alnum and idx + 1 < len(text) and ch.isalpha() and text[idx + 1].isdigit():
            cur_x -= float(rng.uniform(0.5, 1.0))

    return cur_x - float(x)


def draw_hand_delta(c, x, y, size, width=0.95, is_subscript=False,
                    color=INK_COLOR, rng=None) -> float:
    """三笔画手绘 Δ；is_subscript=True 时在传入字号基础上缩至 0.65~0.7 倍，
    线宽降为主线宽的 0.7~0.75 倍，并加 ±5° 随机倾角。返回占用宽度。
    """
    rng = rng or np.random.default_rng()
    eff_size = size * float(rng.uniform(0.65, 0.70)) if is_subscript else size
    eff_w = width * float(rng.uniform(0.70, 0.75)) if is_subscript else width
    w, h = eff_size * 0.62, eff_size * 0.68
    angle = signed(rng,2,5) if is_subscript else float(rng.uniform(-2.0, 2.0))

    top = (rng.uniform(-0.25, 0.25), h * 0.5 + rng.uniform(-0.25, 0.25))
    bl = (-w * 0.5 + rng.uniform(-0.2, 0.2), -h * 0.5 + rng.uniform(-0.2, 0.2))
    br = (w * 0.5 + rng.uniform(-0.2, 0.2), -h * 0.5 + rng.uniform(-0.2, 0.2))

    c.saveState()
    c.translate(x + w * 0.5, y + h * 0.5)
    c.rotate(angle)
    draw_hand_stroke(c, top, bl, width=eff_w, color=color, bow=0.3, jitter=0.16, overshoot=0.35, rng=rng)
    draw_hand_stroke(c, top, br, width=eff_w, color=color, bow=0.3, jitter=0.16, overshoot=0.35, rng=rng)
    draw_hand_stroke(c, bl, br, width=eff_w, color=color, bow=0.3, jitter=0.16, overshoot=0.4, rng=rng)
    c.restoreState()
    return w


def draw_hand_z_bar(c, x, y, char_w, char_h, width=0.85, color=INK_COLOR, rng=None):
    """在公式大写 Z 中心叠加一笔极短横杠，避免与数字 2 混淆。"""
    rng = rng or np.random.default_rng()
    ym = y + char_h * float(rng.uniform(0.46, 0.54))
    tilt = float(rng.uniform(-0.4, 0.4))
    p1 = (x + char_w * 0.16, ym - tilt * 0.5)
    p2 = (x + char_w * 0.84, ym + tilt * 0.5)
    draw_hand_stroke(
        c, p1, p2, width=width * 0.85, color=color,
        bow=0.2, jitter=0.12, overshoot=0.25, rng=rng,
    )


def draw_hand_table(c, x, y_top, col_widths, row_heights, cells,
                    draw_text_fn=None, width=0.95, ruler_mode=True,
                    color=INK_COLOR, rng=None):
    """整行整列画表：含独立端点漂移、行列微波动、40/45/15 出头分布及单元格文字错切缩放。"""
    rng = rng or np.random.default_rng()
    xs = [float(x)]
    for w in col_widths:
        xs.append(xs[-1] + float(w) + float(rng.uniform(-1.5, 1.5)))
    ys = [float(y_top)]
    for h in row_heights:
        ys.append(ys[-1] - (float(h) + float(rng.uniform(-1.5, 1.5))))

    for yi in ys:
        dy1, dy2 = signed(rng,.8,1.5), signed(rng,.8,1.5)
        draw_hand_stroke(
            c, (xs[0], yi + dy1), (xs[-1], yi + dy2),
            width=width * rng.uniform(0.92, 1.08), color=color,
            overshoot=None, ruler_mode=ruler_mode, rng=rng,
        )
    for xj in xs:
        dx1, dx2 = signed(rng,.8,1.5), signed(rng,.8,1.5)
        draw_hand_stroke(
            c, (xj + dx1, ys[0]), (xj + dx2, ys[-1]),
            width=width * rng.uniform(0.92, 1.08), color=color,
            overshoot=None, ruler_mode=ruler_mode, rng=rng,
        )

    for r, row in enumerate(cells):
        for col, text in enumerate(row):
            if not text:
                continue
            clean = compact_mixed_spaces(str(text))
            cx = (xs[col] + xs[col + 1]) * 0.5 + float(rng.uniform(-1.6, 1.6))
            cy = (ys[r] + ys[r + 1]) * 0.5 + float(rng.uniform(-1.0, 1.0))
            angle = float(rng.uniform(-1.0, 1.0))
            sx = float(rng.uniform(0.95, 1.05))
            sy = float(rng.uniform(0.95, 1.05))
            kx = float(rng.uniform(-0.05, 0.05))
            c.saveState()
            c.translate(cx, cy)
            c.rotate(angle)
            c.transform(sx, 0, kx, sy, 0, 0)
            if draw_text_fn:
                draw_text_fn(c, clean)  # 需以 (0, 0) 为中心绘制
            else:
                raise ValueError("必须提供手写回调")
            c.restoreState()


def draw_hand_timing_diagram(c, x, y_top, width, events, channels,
                             row_gap=44.0, pulse_h=24.0, line_width=0.95,
                             draw_label_fn=None, alnum_font="Caveat",
                             alnum_size=12.0, color=INK_COLOR, rng=None):
    """绘制手绘接触器动作时序图。
    events:   [(label, rel_x), ...]，rel_x ∈ [0, 1]，例如:
              [("0", 0.05), ("1s", 0.24), ("6s", 0.60), ("6.5s", 0.72), ("按SB2", 0.94)]
    channels: [(name, [(start_idx, end_idx), ...]), ...]，列表内为高电平区间索引，例如:
              [("KM1", [(0, 4)]), ("KM3", [(1, 2)]), ("KM2", [(3, 4)])]
    """
    rng = rng or np.random.default_rng()

    event_xs = []
    for _, rel in events:
        ex = float(x) + float(rel) * float(width) + float(rng.uniform(-2.5, 2.5))
        if event_xs and ex < event_xs[-1] + 18.0:
            ex = event_xs[-1] + 18.0
        event_xs.append(ex)

    base_ys = []
    cur_y = float(y_top) - pulse_h - 14.0
    for _ in channels:
        base_ys.append(cur_y + float(rng.uniform(-1.5, 1.5)))
        cur_y -= row_gap

    # 1. 竖向手绘虚线辅助线（与波形在同一手写层，统一参与后处理）
    for i, ex in enumerate(event_xs):
        yt = float(y_top) + float(rng.uniform(-6.0, 6.0))
        yb = base_ys[-1] - 10.0 + float(rng.uniform(-6.0, 6.0))
        dx_t = float(rng.uniform(-1.2, 1.2))
        dx_b = float(rng.uniform(-1.2, 1.2))
        draw_hand_dashed_line(
            c, (ex + dx_t, yt), (ex + dx_b, yb),
            width=line_width * 0.62, alpha=0.58,
            dash_len=5.5, gap_len=3.5, color=color, rng=rng,
        )

        lbl = compact_mixed_spaces(events[i][0])
        c.saveState()
        c.translate(ex + signed(rng,1.5,2.5),
                    float(y_top) + 12.0 + signed(rng,1.5,2.5))
        c.rotate(signed(rng,1,1.5))
        if draw_label_fn:
            draw_label_fn(c, lbl)  # 需以 (0, 0) 为中心绘制（含中文“按SB2”时必传）
        else:
            tw = float(c.stringWidth(lbl, alnum_font, alnum_size * 0.93))
            draw_hand_alnum(c, lbl, -tw * 0.5, 0, font_name=alnum_font,
                            font_size=alnum_size, color=color, rng=rng)
        c.restoreState()

    # 2. 各通道波形与左侧标签
    for ch_idx, (name, pulses) in enumerate(channels):
        by = base_ys[ch_idx]
        ph = pulse_h + float(rng.uniform(-1.5, 1.5))
        ty = by + ph
        left_x = float(x) + signed(rng,2,5)
        right_x = float(x) + float(width) + signed(rng,2,5)

        cname = compact_mixed_spaces(name)
        c.saveState()
        c.translate(float(x) - 24.0 + signed(rng,1.5,2.5),
                    by + ph * 0.35 + signed(rng,1.5,2.5))
        c.rotate(signed(rng,1,1.5))
        if draw_label_fn:
            draw_label_fn(c, cname)
        else:
            tw = float(c.stringWidth(cname, alnum_font, alnum_size * 0.93))
            draw_hand_alnum(c, cname, -tw * 0.5, 0, font_name=alnum_font,
                            font_size=alnum_size, color=color, rng=rng)
        c.restoreState()

        prev_x = left_x
        for s_idx, e_idx in sorted(pulses):
            rx_b = event_xs[s_idx] + float(rng.uniform(-0.5, 0.5))
            r_tilt = float(np.clip(ph * np.tan(np.deg2rad(signed(rng,1,2))), -0.9, 0.9))
            rx_t = rx_b + r_tilt
            draw_hand_stroke(
                c, (prev_x, by), (rx_b, by), width=line_width, color=color,
                overshoot=(0.4, rng.uniform(0.3, 0.6)), ruler_mode=True, rng=rng,
            )
            draw_hand_stroke(
                c, (rx_b, by), (rx_t, ty), width=line_width, color=color,
                overshoot=(rng.uniform(0.3, 0.6), rng.uniform(0.3, 0.6)),
                bow=0.25, jitter=0.14, rng=rng,
            )

            fx_t = event_xs[e_idx] + float(rng.uniform(-0.5, 0.5))
            f_tilt = float(np.clip(ph * np.tan(np.deg2rad(signed(rng,1,2))), -0.9, 0.9))
            fx_b = fx_t + f_tilt
            draw_hand_stroke(
                c, (rx_t, ty), (fx_t, ty), width=line_width, color=color,
                overshoot=(rng.uniform(0.3, 0.6), rng.uniform(0.3, 0.6)),
                ruler_mode=True, rng=rng,
            )
            draw_hand_stroke(
                c, (fx_t, ty), (fx_b, by), width=line_width, color=color,
                overshoot=(rng.uniform(0.3, 0.6), rng.uniform(0.3, 0.6)),
                bow=0.25, jitter=0.14, rng=rng,
            )
            prev_x = fx_b

        draw_hand_stroke(
            c, (prev_x, by), (right_x, by), width=line_width, color=color,
            overshoot=(rng.uniform(0.3, 0.6), 0.4), ruler_mode=True, rng=rng,
        )


def draw_hand_plc_list(c, x, y_top, col_width, columns, row_h=19.0,
                       token_gap=11.0, pad_left=10.0, main_line_width=0.95,
                       font_name="Caveat", font_size=12.0, color=INK_COLOR, rng=None):
    """绘制四列手绘 PLC 指令表：每行起始 X 随机游走，取消 Tab 对齐；
    竖分割线更细，底端跟随相邻两列中较长那一列并带随机伸缩。
    """
    rng = rng or np.random.default_rng()
    col_bottoms = []

    for c_idx, rows in enumerate(columns):
        col_x = float(x) + c_idx * float(col_width)
        walk_x = 0.0
        cur_y = float(y_top)
        for tokens in rows:
            walk_x = float(np.clip(walk_x + rng.uniform(-1.5, 1.5), -4.5, 4.5))
            tx = col_x + pad_left + walk_x
            ty = cur_y + float(rng.uniform(-0.7, 0.7))
            for tok in tokens:
                w = draw_hand_alnum(
                    c, compact_mixed_spaces(tok), tx, ty,
                    font_name=font_name, font_size=font_size,
                    color=color, tight_alnum=True, rng=rng,
                )
                tx += w + token_gap + signed(rng,2,3)
            cur_y -= row_h + float(rng.uniform(-0.8, 0.8))
        col_bottoms.append(cur_y + row_h)

    for i in range(len(columns) - 1):
        div_x = float(x) + (i + 1) * float(col_width)
        dx_t = float(rng.uniform(-1.2, 1.2))
        dx_b = float(rng.uniform(-1.2, 1.2))
        yt = float(y_top) + 12.0 + float(rng.uniform(-3.0, 5.0))
        yb = min(col_bottoms[i], col_bottoms[i + 1]) - 8.0 + float(rng.uniform(-4.0, 4.0))
        div_w = main_line_width * float(rng.uniform(0.75, 0.85))
        draw_hand_stroke(
            c, (div_x + dx_t, yt), (div_x + dx_b, yb),
            width=div_w, color=color, overshoot=0.6,
            ruler_mode=True, rng=rng,
        )

def draw_hand_sqrt(c, x, y, content_w, content_h, width=0.95, rng=None):
    """手绘根号，x 为被开方内容的起始横坐标，y 为基线。"""
    rng = rng or np.random.default_rng()
    hook_w = max(5.0, content_h * 0.45)
    pts = [
        (x - hook_w, y + content_h * 0.40),
        (x - hook_w * 0.68, y + content_h * 0.48),
        (x - hook_w * 0.32, y - content_h * 0.12),
        (x + 0.3, y + content_h * 1.12),
        (x + content_w + 2.5, y + content_h * 1.12 + rng.uniform(-0.5, 0.7)),
    ]
    for i in range(len(pts) - 1):
        os = 0.5 if i in (0, len(pts) - 2) else 0.12
        draw_hand_stroke(c, pts[i], pts[i + 1], width=width,
                         bow=0.4, jitter=0.18, overshoot=os, rng=rng)


def draw_hand_frac_bar(c, x, y_mid, bar_w, width=0.95, rng=None):
    """手绘带轻微随机倾角的分数线。"""
    rng = rng or np.random.default_rng()
    tilt = rng.uniform(-0.6, 0.8)
    draw_hand_stroke(c, (x - 1.5, y_mid - tilt * 0.4),
                     (x + bar_w + 1.5, y_mid + tilt * 0.6),
                     width=width, bow=0.45, jitter=0.18, overshoot=0.8, rng=rng)
