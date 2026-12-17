#!/usr/bin/env python3
# TVP レイアウト案Z3 (案Z2改訂) の絵を描く (実寸ピクセル)
# TDF: 「確かに、左が広い？全体的に左へ移動できる？今の配置 (相対位置はそのまま) で、全体を中央揃えみたいなこと？」
# TDF: 「ピッチの行とその下の緑文字のところ、1F 停止 1Fの位置に合わせるようにできる？ボタンはそのまま。中央揃えっていうのかな？
# Vol.と重なるようなら、Vol.を右へ移動。ただし、5Sのボタンよりかははみ出ないように」
# ピッチ行とA-B時間を、2段目 (◀1F 停止 1F▶) と同じ中心 (窓の中心) に中央揃えする。
# バーの下端は解除ボタンの下端、Vol.の上端は停止ボタンの上端、横幅480のまま。
src = open("/home/hatch/workspace/tvp-dev/draw_layout_mno.py").read()
exec(src.split("# ---------- 案M")[0])  # 共通の描画部品だけ取り込む

def vslider(d, cx, y, h, frac=0.5):
    d.rounded_rectangle([cx - 6, y, cx + 6, y + h], radius=6, fill=TRACK)
    fill_h = h * frac
    d.rounded_rectangle([cx - 6, y + h - fill_h, cx + 6, y + h], radius=6, fill=GREEN)
    ky = y + h - fill_h
    d.ellipse([cx - 11, ky - 8, cx + 11, ky + 8], fill=(245, 245, 245))

w = 480
video_h = int(w * 9 / 16)
ctrl_h = 58 + 102 + 8 + 36 + 30 + 10
img, d, y = frame(w, video_h, ctrl_h, "案Z3 幅480")
y = seek_row(d, w, y)
bw, bh, gap = 64, 38, 8
col_w = 84
total_w = 2 * bw + gap + gap + col_w + gap + 2 * bw + gap  # 372
SHIFT = -8  # 操作部分全体を左へ (相対位置はそのまま)
x0 = (w - total_w) / 2 + SHIFT
cx = x0 + 2 * bw + gap + gap + col_w / 2
top_y = y
play_cy = top_y + 26
btn_y = play_cy - bh / 2
button(d, x0, btn_y, bw, bh, "◀ 5S")
button(d, x0 + bw + gap, btn_y, bw, bh, "◀ 1S")
play_button(d, cx, play_cy, 26)
button(d, cx + col_w / 2 + gap, btn_y, bw, bh, "1S ▶")
s5_x = cx + col_w / 2 + gap + bw + gap
button(d, s5_x, btn_y, bw, bh, "5S ▶")
stop_top = top_y + 52 + 6
button(d, cx - col_w / 2 - gap - bw, stop_top, bw, bh, "◀ 1F")
button(d, cx - col_w / 2, stop_top, col_w, bh, "■ 停止")
button(d, cx + col_w / 2 + gap, stop_top, bw, bh, "1F ▶")
y += 102 + 8

# 下段1列: ピッチ(104) / A(40) / B(40) / 解除(52)。ボタン大きさ・間隔8はそのまま、
# 行そのものを2段目 (◀1F 停止 1F▶) と同じ中心に中央揃えする
pitch_w = 104
row_w = pitch_w + 8 + 40 + 8 + 40 + 8 + 52  # 260
vol_col_w = 36
rx = (w - row_w) / 2 + SHIFT  # 行の中心 = 2段目の中心 (全体と一緒に移動)
button(d, rx, y, pitch_w, 36, "ピッチ1.0x", 16)
button(d, rx + pitch_w + 8, y, 40, 36, "A")
button(d, rx + pitch_w + 56, y, 40, 36, "B")
kaijo_x = rx + pitch_w + 104
button(d, kaijo_x, y, 52, 36, "解除", 16)
kaijo_right = kaijo_x + 52

# 「5S ▶」(ボタン文字17px) の「S」の中心位置を測る
f17 = font(17)
bb_all = d.textbbox((0, 0), "5S ▶", font=f17)
bb_5 = d.textbbox((0, 0), "5", font=f17)
bb_5s = d.textbbox((0, 0), "5S", font=f17)
text_left = s5_x + bw / 2 - (bb_all[2] - bb_all[0]) / 2
s_left = text_left + (bb_5[2] - bb_5[0])
s_right = text_left + (bb_5s[2] - bb_5s[0])
s_cx = (s_left + s_right) / 2

old_vol_cx = rx + row_w + gap + vol_col_w / 2  # 案Xでの中心
vol_shift = 12  # 案Zから少し右へ (解除との間隔を適度にする)
vol_cx = s_cx + vol_shift

f = font(16)
bb = d.textbbox((0, 0), "Vol.", font=f)
vol_text_h = bb[3] - bb[1]
vol_text_w = bb[2] - bb[0]
text_center(d, vol_cx, stop_top + vol_text_h / 2, "Vol.", 16)
bar_y = stop_top + vol_text_h + 4
bar_h = (y + 36) - bar_y
vslider(d, vol_cx, bar_y, bar_h, frac=0.5)
text_center(d, w / 2 + SHIFT, y + 36 + 15, "A 0:40.000 - B 1:05.000", 16, AB_GREEN)
img.save("/home/hatch/workspace/tvp-dev/layout_z3.png")
print("案Z3", img.size)
print("shift", SHIFT)
print("vol shift from Z", vol_shift)
print("5S button x", s5_x, "-", s5_x + bw, "text", text_left, "-", text_left + (bb_all[2] - bb_all[0]))
print("S x", s_left, "-", s_right, "S center", s_cx)
print("vol center old", old_vol_cx, "new", vol_cx, "moved", vol_cx - old_vol_cx)
print("kaijo right", kaijo_right, "gap to bar track", (vol_cx - 6) - kaijo_right,
      "gap to knob", (vol_cx - 11) - kaijo_right, "old gap to track", (old_vol_cx - 6) - kaijo_right)
print("Vol. text x", vol_cx - vol_text_w / 2, "-", vol_cx + vol_text_w / 2, "bar_h", bar_h)

row2_left = cx - col_w / 2 - gap - bw
row2_right = cx + col_w / 2 + gap + bw
print("row2 (1F/stop/1F) x", row2_left, "-", row2_right, "width", row2_right - row2_left, "center", (row2_left + row2_right) / 2)
print("pitch row x", rx, "-", rx + row_w, "width", row_w, "center", rx + row_w / 2)
print("pitch buttons sum", pitch_w + 40 + 40 + 52, "gaps 8x3")
print("overhang each side vs row2", row2_left - rx, (rx + row_w) - row2_right)
print("kaijo right", kaijo_right, "Vol text left", vol_cx - vol_text_w / 2, "gap", (vol_cx - vol_text_w / 2) - kaijo_right)
print("5S right edge", s5_x + bw, "Vol text right", vol_cx + vol_text_w / 2)
