#!/usr/bin/env python3
# TVP レイアウト案W/X (案V改訂) の絵を描く (実寸ピクセル)
# TDF: 案Vを候補に、ピッチボタンの横幅をもっと小さくできないか。
# 案W: 「ピッチ：」を省いて「1.0x ▼」だけ (152→76px)
# 案X: 「ピッチ1.0x」 (：と▼を省く、152→104px)
# 他は案Vのまま (横幅480)。詰めた分、下段の塊は中央寄せ。
src = open("/home/hatch/workspace/tvp-dev/draw_layout_mno.py").read()
exec(src.split("# ---------- 案M")[0])  # 共通の描画部品だけ取り込む

def vslider(d, cx, y, h, frac=0.5):
    d.rounded_rectangle([cx - 6, y, cx + 6, y + h], radius=6, fill=TRACK)
    fill_h = h * frac
    d.rounded_rectangle([cx - 6, y + h - fill_h, cx + 6, y + h], radius=6, fill=GREEN)
    ky = y + h - fill_h
    d.ellipse([cx - 11, ky - 8, cx + 11, ky + 8], fill=(245, 245, 245))

def plan(pitch_w, pitch_label, caption, filename):
    w = 480
    video_h = int(w * 9 / 16)
    ctrl_h = 58 + 102 + 8 + 36 + 30 + 10
    img, d, y = frame(w, video_h, ctrl_h, caption)
    y = seek_row(d, w, y)
    bw, bh, gap = 64, 38, 8
    col_w = 84
    total_w = 2 * bw + gap + gap + col_w + gap + 2 * bw + gap  # 372
    x0 = (w - total_w) / 2
    cx = x0 + 2 * bw + gap + gap + col_w / 2
    top_y = y
    play_cy = top_y + 26
    btn_y = play_cy - bh / 2
    button(d, x0, btn_y, bw, bh, "◀ 5S")
    button(d, x0 + bw + gap, btn_y, bw, bh, "◀ 1S")
    play_button(d, cx, play_cy, 26)
    button(d, cx + col_w / 2 + gap, btn_y, bw, bh, "1S ▶")
    button(d, cx + col_w / 2 + gap + bw + gap, btn_y, bw, bh, "5S ▶")
    stop_top = top_y + 52 + 6
    button(d, cx - col_w / 2 - gap - bw, stop_top, bw, bh, "◀ 1F")
    button(d, cx - col_w / 2, stop_top, col_w, bh, "■ 停止")
    button(d, cx + col_w / 2 + gap, stop_top, bw, bh, "1F ▶")
    y += 102 + 8
    # 下段1列: ピッチ(pitch_w) / A(40) / B(40) / 解除(52)、その横に音量の列。
    # 詰めた分は塊全体を中央寄せ (部品同士の隙間は案Vと同じ8px)
    row_w = pitch_w + 8 + 40 + 8 + 40 + 8 + 52
    vol_col_w = 36
    group_w = row_w + gap + vol_col_w
    rx = (w - group_w) / 2
    button(d, rx, y, pitch_w, 36, pitch_label, 16)
    button(d, rx + pitch_w + 8, y, 40, 36, "A")
    button(d, rx + pitch_w + 56, y, 40, 36, "B")
    button(d, rx + pitch_w + 104, y, 52, 36, "解除", 16)
    vol_cx = rx + row_w + gap + vol_col_w / 2
    f = font(16)
    bb = d.textbbox((0, 0), "Vol.", font=f)
    vol_text_h = bb[3] - bb[1]
    text_center(d, vol_cx, stop_top + vol_text_h / 2, "Vol.", 16)
    bar_y = stop_top + vol_text_h + 4
    bar_h = (y + 36) - bar_y
    vslider(d, vol_cx, bar_y, bar_h, frac=0.5)
    text_center(d, rx + row_w / 2, y + 36 + 15, "A 0:40.000 - B 1:05.000", 16, AB_GREEN)
    img.save(filename)
    # 最長表示の文字幅 (この絵のフォント16px) も測って出す
    longest = pitch_label.replace("1.0x", "0.25x")
    bb = d.textbbox((0, 0), longest, font=font(16))
    print(caption, img.size, "pitch_w", pitch_w, "longest", longest,
          "text_w", bb[2] - bb[0], "bottom_group_w", group_w, "bar_h", bar_h)

# 案W: 倍率だけ。最長「0.25x ▼」59px + 左右余白で76px
plan(76, "1.0x ▼", "案W 幅480", "/home/hatch/workspace/tvp-dev/layout_w.png")
# 案X: 「ピッチ」は残し、：と▼を省く。最長「ピッチ0.25x」87px + 余白で104px
plan(104, "ピッチ1.0x", "案X 幅480", "/home/hatch/workspace/tvp-dev/layout_x.png")
