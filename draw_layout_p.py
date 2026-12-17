#!/usr/bin/env python3
# TVP レイアウト案P (案O改訂) の絵を描く (実寸ピクセル)
# 下段1列: 音量バー / ピッチ / A / B / 解除、その下にA-B時間
src = open("/home/hatch/workspace/tvp-dev/draw_layout_mno.py").read()
exec(src.split("# ---------- 案M")[0])  # 共通の描画部品だけ取り込む

def plan_p():
    w = 480
    video_h = int(w * 9 / 16)
    # 操作部分: シーク58 + 送り2段146 + 隙間8 + 下段1列36 + A-B時間30 + 余白10
    ctrl_h = 58 + 146 + 8 + 36 + 30 + 10
    img, d, y = frame(w, video_h, ctrl_h, "案P 幅480")
    y = seek_row(d, w, y)
    bw, bh, gap = 64, 38, 8
    col_w = 84
    # 上段: ◀5S ◀1S | 全画面 | 1S▶ 5S▶ / 中段: ◀1F 再生 1F▶ / 下段: 停止
    total_w = 2 * bw + gap + gap + col_w + gap + 2 * bw + gap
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
    # 下段1列: 音量ラベル+バー(124px) / ピッチ(140px) / A(40) / B(40) / 解除(52)
    # 案Oでピッチボタンは x16〜192。音量バーは x52〜176 で、その位置あたりまで
    f = font(16)
    d.text((14, y + 8), "音量", font=f, fill=TEXT)
    slider(d, 52, y + 18, 124, frac=0.5)
    button(d, 184, y, 140, 36, "ピッチ：1.0x ▼", 16)
    button(d, 330, y, 40, 36, "A")
    button(d, 376, y, 40, 36, "B")
    button(d, 422, y, 52, 36, "解除", 16)
    text_center(d, w / 2, y + 36 + 15, "A 0:40.000 - B 1:05.000", 16, AB_GREEN)
    img.save("/home/hatch/workspace/tvp-dev/layout_p.png")
    print("P", img.size, "ctrl_h", ctrl_h)

plan_p()
