#!/usr/bin/env python3
# TVP レイアウト案S (案Q改訂) の絵を描く (実寸ピクセル)
# 音量縦バーは下段「解除」の横 (右隣)。上端は下段1列の上端、
# 下端はA-B時間表示の行の下端に合わせる (36+30=66px、ボタン縦約2個分)
# 「音量」の文字はバーの上 (停止ボタンの右側の空き) に置く
src = open("/home/hatch/workspace/tvp-dev/draw_layout_mno.py").read()
exec(src.split("# ---------- 案M")[0])  # 共通の描画部品だけ取り込む

def vslider(d, cx, y, h, frac=0.5):
    # 縦バー: y=上端、h=高さ。下側が緑の溜まり、つまみは楕円
    d.rounded_rectangle([cx - 6, y, cx + 6, y + h], radius=6, fill=TRACK)
    fill_h = h * frac
    d.rounded_rectangle([cx - 6, y + h - fill_h, cx + 6, y + h], radius=6, fill=GREEN)
    ky = y + h - fill_h
    d.ellipse([cx - 11, ky - 8, cx + 11, ky + 8], fill=(245, 245, 245))

def plan_s():
    w = 480
    video_h = int(w * 9 / 16)
    ctrl_h = 58 + 146 + 8 + 36 + 30 + 10
    img, d, y = frame(w, video_h, ctrl_h, "案S 幅480")
    y = seek_row(d, w, y)
    bw, bh, gap = 64, 38, 8
    col_w = 84
    # 送り2段は案Pと同じく中央寄せ (音量バーはここには置かない)
    total_w = 2 * bw + gap + gap + col_w + gap + 2 * bw + gap  # 372
    x0 = (w - total_w) / 2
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
    y += 146 + 8
    # 下段1列: ピッチ(152) / A(40) / B(40) / 解除(52)、その横に音量の列(48)
    row_w = 152 + 8 + 40 + 8 + 40 + 8 + 52  # 308
    vol_col_w = 48
    group_w = row_w + gap + vol_col_w  # 364
    rx = (w - group_w) / 2
    button(d, rx, y, 152, 36, "ピッチ：1.0x ▼", 16)
    button(d, rx + 160, y, 40, 36, "A")
    button(d, rx + 208, y, 40, 36, "B")
    button(d, rx + 256, y, 52, 36, "解除", 16)
    # 音量縦バー: 解除の横。下端=解除ボタンの下端、高さはボタン縦2個分72pxで上へ伸びる
    vol_cx = rx + row_w + gap + vol_col_w / 2
    bar_h = 72  # ボタン36px x 2
    bar_y = y + 36 - bar_h  # 下端を解除の下端 (y+36) に合わせる
    text_center(d, vol_cx, bar_y - 13, "音量", 16)
    vslider(d, vol_cx, bar_y, bar_h, frac=0.5)
    # A-B時間はピッチ〜解除の列の中央
    text_center(d, rx + row_w / 2, y + 36 + 15, "A 0:40.000 - B 1:05.000", 16, AB_GREEN)
    img.save("/home/hatch/workspace/tvp-dev/layout_s.png")
    print("R", img.size, "ctrl_h", ctrl_h, "transport_w", total_w,
          "bottom_group_w", group_w, "bar_h", bar_h,
          "min_w_est", max(total_w, group_w) + 32)

plan_s()
