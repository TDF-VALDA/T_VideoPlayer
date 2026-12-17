#!/usr/bin/env python3
# TVP レイアウト案Q (案P改訂) の絵を描く (実寸ピクセル)
# 音量縦バーを右端に置き、高さは送りボタン縦2個分 (38x2+隙間8=84px)
# 下段1列は ピッチ / A / B / 解除、その下にA-B時間
src = open("/home/hatch/workspace/tvp-dev/draw_layout_mno.py").read()
exec(src.split("# ---------- 案M")[0])  # 共通の描画部品だけ取り込む

def vslider(d, cx, y, h, frac=0.5):
    # 縦バー: y=上端、h=高さ。下側が緑の溜まり、つまみは楕円
    d.rounded_rectangle([cx - 6, y, cx + 6, y + h], radius=6, fill=TRACK)
    fill_h = h * frac
    d.rounded_rectangle([cx - 6, y + h - fill_h, cx + 6, y + h], radius=6, fill=GREEN)
    ky = y + h - fill_h
    d.ellipse([cx - 11, ky - 8, cx + 11, ky + 8], fill=(245, 245, 245))

def plan_q():
    w = 480
    video_h = int(w * 9 / 16)
    ctrl_h = 58 + 146 + 8 + 36 + 30 + 10
    img, d, y = frame(w, video_h, ctrl_h, "案Q 幅480")
    y = seek_row(d, w, y)
    bw, bh, gap = 64, 38, 8
    col_w = 84
    # 送り2段は左寄せ (右端に音量バーの場所を作る)
    total_w = 2 * bw + gap + gap + col_w + gap + 2 * bw + gap  # 372
    x0 = 16
    cx = x0 + 2 * bw + gap + gap + col_w / 2
    top_y = y
    mid_cy = top_y + bh + 6 + 26
    button(d, x0, top_y, bw, bh, "◀ 5S")
    button(d, x0 + bw + gap, top_y, bw, bh, "◀ 1S")
    button(d, cx - col_w / 2, top_y, col_w, bh, "全画面")
    button(d, cx + col_w / 2 + gap, top_y, bw, bh, "1S ▶")
    button(d, cx + col_w / 2 + gap + bw + gap, top_y, bw, bh, "5S ▶")
    button(d, cx - col_w / 2 - gap - bw, mid_cy - bh / 2, bw, bh, "◀ 1F")
    play_button(d, cx, mid_cy, 26)
    button(d, cx + col_w / 2 + gap, mid_cy - bh / 2, bw, bh, "1F ▶")
    button(d, cx - col_w / 2, mid_cy + 26 + 6, col_w, bh, "■ 停止")
    # 音量縦バー: 右端、高さはボタン縦2個分 (38x2+8=84)
    vol_cx = w - 16 - 24
    vslider(d, vol_cx, top_y, 2 * bh + gap, frac=0.5)
    text_center(d, vol_cx, top_y + 2 * bh + gap + 14, "音量", 16)
    y += 146 + 8
    # 下段1列: ピッチ(152) / A(40) / B(40) / 解除(52) を送り2段の幅に合わせて中央寄せ
    row_w = 152 + 8 + 40 + 8 + 40 + 8 + 52
    rx = x0 + (total_w - row_w) / 2
    button(d, rx, y, 152, 36, "ピッチ：1.0x ▼", 16)
    button(d, rx + 160, y, 40, 36, "A")
    button(d, rx + 208, y, 40, 36, "B")
    button(d, rx + 256, y, 52, 36, "解除", 16)
    text_center(d, x0 + total_w / 2, y + 36 + 15, "A 0:40.000 - B 1:05.000", 16, AB_GREEN)
    img.save("/home/hatch/workspace/tvp-dev/layout_q.png")
    print("Q", img.size, "ctrl_h", ctrl_h, "transport_w", total_w,
          "min_w_est", 16 + total_w + 8 + 48 + 16)

plan_q()
