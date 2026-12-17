#!/usr/bin/env python3
# TVP レイアウト案V (案U改訂) の絵を描く (実寸ピクセル)
# 全画面ボタンを消し、再生と停止を上に移動する。
# 上段: ◀5S ◀1S | 再生 | 1S▶ 5S▶ / 下段: ◀1F | 停止 | 1F▶
# 他は案Uのまま: 下段ピッチ・A・B・解除、解除の横にVol.と縦バー
# (Vol.の上端=停止ボタンの上端、バーの下端=解除ボタンの下端)、A-B時間、横幅480
src = open("/home/hatch/workspace/tvp-dev/draw_layout_mno.py").read()
exec(src.split("# ---------- 案M")[0])  # 共通の描画部品だけ取り込む

def vslider(d, cx, y, h, frac=0.5):
    # 縦バー: y=上端、h=高さ。下側が緑の溜まり、つまみは楕円
    d.rounded_rectangle([cx - 6, y, cx + 6, y + h], radius=6, fill=TRACK)
    fill_h = h * frac
    d.rounded_rectangle([cx - 6, y + h - fill_h, cx + 6, y + h], radius=6, fill=GREEN)
    ky = y + h - fill_h
    d.ellipse([cx - 11, ky - 8, cx + 11, ky + 8], fill=(245, 245, 245))

def plan_v():
    w = 480
    video_h = int(w * 9 / 16)
    # 案Uのctrl_hは288。送り部分が146→102に縮む分、44低くなる
    ctrl_h = 58 + 102 + 8 + 36 + 30 + 10
    img, d, y = frame(w, video_h, ctrl_h, "案V 幅480")
    y = seek_row(d, w, y)
    bw, bh, gap = 64, 38, 8
    col_w = 84
    total_w = 2 * bw + gap + gap + col_w + gap + 2 * bw + gap  # 372 (案Uと同じ)
    x0 = (w - total_w) / 2
    cx = x0 + 2 * bw + gap + gap + col_w / 2
    top_y = y
    # 上段: 再生 (直径52) の中心に送りボタンの中心を合わせる
    play_cy = top_y + 26
    btn_y = play_cy - bh / 2
    button(d, x0, btn_y, bw, bh, "◀ 5S")
    button(d, x0 + bw + gap, btn_y, bw, bh, "◀ 1S")
    play_button(d, cx, play_cy, 26)
    button(d, cx + col_w / 2 + gap, btn_y, bw, bh, "1S ▶")
    button(d, cx + col_w / 2 + gap + bw + gap, btn_y, bw, bh, "5S ▶")
    # 下段: 停止を真ん中に、両脇に1F
    stop_top = top_y + 52 + 6
    button(d, cx - col_w / 2 - gap - bw, stop_top, bw, bh, "◀ 1F")
    button(d, cx - col_w / 2, stop_top, col_w, bh, "■ 停止")
    button(d, cx + col_w / 2 + gap, stop_top, bw, bh, "1F ▶")
    y += 102 + 8
    # 下段1列: ピッチ(152) / A(40) / B(40) / 解除(52)、その横に音量の列 (案Uと同じ)
    row_w = 152 + 8 + 40 + 8 + 40 + 8 + 52  # 308
    vol_col_w = 36
    group_w = row_w + gap + vol_col_w  # 352
    rx = (w - group_w) / 2
    button(d, rx, y, 152, 36, "ピッチ：1.0x ▼", 16)
    button(d, rx + 160, y, 40, 36, "A")
    button(d, rx + 208, y, 40, 36, "B")
    button(d, rx + 256, y, 52, 36, "解除", 16)
    # 音量縦バー: 解除の横。「Vol.」の上端=停止ボタンの上端 (案Uと同じ決め方)、
    # バーの下端=解除ボタンの下端。停止も下段も同じだけ上がるので高さは案Uと同じ
    vol_cx = rx + row_w + gap + vol_col_w / 2
    f = font(16)
    bb = d.textbbox((0, 0), "Vol.", font=f)
    vol_text_w = bb[2] - bb[0]
    vol_text_h = bb[3] - bb[1]
    text_center(d, vol_cx, stop_top + vol_text_h / 2, "Vol.", 16)
    bar_y = stop_top + vol_text_h + 4
    bar_h = (y + 36) - bar_y
    vslider(d, vol_cx, bar_y, bar_h, frac=0.5)
    text_center(d, rx + row_w / 2, y + 36 + 15, "A 0:40.000 - B 1:05.000", 16, AB_GREEN)
    img.save("/home/hatch/workspace/tvp-dev/layout_v.png")
    print("V", img.size, "ctrl_h", ctrl_h, "transport_w", total_w,
          "bottom_group_w", group_w, "bar_h", bar_h,
          "vol_text", vol_text_w, "x", vol_text_h)

plan_v()
