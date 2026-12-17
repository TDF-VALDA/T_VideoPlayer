#!/usr/bin/env python3
# TVP レイアウト案 M/N/O の絵を描く (実寸ピクセルで描画)
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
BG = (18, 20, 24)
MENU_BG = (38, 40, 48)
VIDEO_TOP = (28, 34, 42)
VIDEO_BOT = (52, 60, 70)
BTN = (52, 60, 72)
BTN_EDGE = (140, 150, 165)
TEXT = (235, 238, 242)
MUTED = (170, 178, 190)
GREEN = (46, 176, 92)
GREEN_DARK = (32, 140, 72)
TRACK = (78, 84, 96)
AB_GREEN = (80, 220, 140)

def font(size):
    return ImageFont.truetype(FONT, size)

def text_center(d, cx, cy, s, size=17, color=TEXT):
    f = font(size)
    bb = d.textbbox((0, 0), s, font=f)
    d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], cy - (bb[3] - bb[1]) / 2 - bb[1]),
           s, font=f, fill=color)

def button(d, x, y, w, h, label, size=17):
    d.rounded_rectangle([x, y, x + w, y + h], radius=9, fill=BTN, outline=BTN_EDGE, width=1)
    text_center(d, x + w / 2, y + h / 2, label, size)

def play_button(d, cx, cy, r=26):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GREEN, outline=(240, 245, 240), width=2)
    d.polygon([(cx - 9, cy - 13), (cx - 9, cy + 13), (cx + 14, cy)], fill=(255, 255, 255))

def slider(d, x, y, w, frac=0.45, ab=None):
    # y = 中心
    d.rounded_rectangle([x, y - 6, x + w, y + 6], radius=6, fill=TRACK)
    if ab:
        ax, bx = x + w * ab[0], x + w * ab[1]
        d.rectangle([ax, y - 6, bx, y + 6], fill=GREEN_DARK)
        for px in (ax, bx):
            d.rectangle([px - 2, y - 11, px + 2, y + 11], fill=AB_GREEN)
    d.rounded_rectangle([x, y - 6, x + w * frac, y + 6], radius=6, fill=GREEN)
    kx = x + w * frac
    d.ellipse([kx - 8, y - 11, kx + 8, y + 11], fill=(245, 245, 245))

def frame(w, video_h, ctrl_h, caption):
    h = 36 + video_h + ctrl_h
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 36], fill=MENU_BG)
    for i, s in enumerate(["ファイル", "表示", "設定"]):
        text_center(d, 42 + i * 78, 18, s, 16)
    f = font(15)
    bb = d.textbbox((0, 0), caption, font=f)
    d.text((w - 14 - (bb[2] - bb[0]), 10), caption, font=f, fill=MUTED)
    for yy in range(video_h):
        t = yy / max(video_h - 1, 1)
        c = tuple(int(VIDEO_TOP[i] + (VIDEO_BOT[i] - VIDEO_TOP[i]) * t) for i in range(3))
        d.line([(0, 36 + yy), (w, 36 + yy)], fill=c)
    # OSD
    d.rounded_rectangle([16, 50, 118, 98], radius=10, fill=(8, 10, 12))
    text_center(d, 67, 74, "再生", 24)
    return img, d, 36 + video_h  # 操作部分の上端y

def seek_row(d, w, y):
    slider(d, 16, y + 16, w - 32, frac=0.38, ab=(0.55, 0.78))
    f = font(16)
    d.text((16, y + 30), "0:12.340 / 3:45.000", font=f, fill=TEXT)
    return y + 58

def right_block(d, x, y, w):
    # 音量 / ピッチ / A・B・解除 / A-B時間 を縦積み (絵 layout_l の右側)
    f = font(16)
    d.text((x, y), "音量", font=f, fill=TEXT)
    slider(d, x + 52, y + 11, w - 52, frac=0.5)
    button(d, x, y + 30, w, 36, "ピッチ：1.0x ▼")
    bw = (w - 16) / 3
    button(d, x, y + 74, 64, 36, "A")
    button(d, x + 72, y + 74, 64, 36, "B")
    button(d, x + w - 88, y + 74, 88, 36, "解除")
    text_center(d, x + w / 2, y + 126, "A 0:40.000 - B 1:05.000", 16, AB_GREEN)
    return y + 142

# ---------- 案M: 幅560、右塊を下に回す ----------
def plan_m():
    w = 560
    video_h = int(w * 9 / 16)
    ctrl_h = 58 + 146 + 8 + 142 + 10
    img, d, y = frame(w, video_h, ctrl_h, "案M 幅560")
    y = seek_row(d, w, y)
    # 横一列 + 中央列 (全画面/再生/停止)
    bw, bh, gap = 64, 38, 8
    col_w = 84
    row_w = 3 * bw + 2 * gap + gap + col_w + gap + 3 * bw + 2 * gap
    x0 = (w - row_w) / 2
    cy = y + 73  # 再生中心
    labels_l = ["◀ 5S", "◀ 1S", "◀ 1F"]
    labels_r = ["1F ▶", "1S ▶", "5S ▶"]
    for i in range(3):
        button(d, x0 + i * (bw + gap), cy - bh / 2, bw, bh, labels_l[i])
        button(d, x0 + 3 * bw + 2 * gap + gap + col_w + gap + i * (bw + gap),
               cy - bh / 2, bw, bh, labels_r[i])
    cx = x0 + 3 * bw + 2 * gap + gap + col_w / 2
    button(d, cx - col_w / 2, cy - 26 - 6 - bh, col_w, bh, "全画面")
    play_button(d, cx, cy, 26)
    button(d, cx - col_w / 2, cy + 26 + 6, col_w, bh, "■ 停止")
    y += 146 + 8
    right_block(d, (w - 232) / 2, y, 232)
    img.save("/home/hatch/workspace/tvp-dev/layout_m.png")
    print("M", img.size, "row_w", row_w)

# ---------- 案N: 幅740、右塊は右のまま ----------
def plan_n():
    w = 748
    video_h = int(w * 9 / 16)
    ctrl_h = 58 + 150 + 10
    img, d, y = frame(w, video_h, ctrl_h, "案N 幅748")
    y = seek_row(d, w, y)
    bw, bh, gap = 56, 38, 8
    col_w = 84
    row_w = 3 * bw + 2 * gap + gap + col_w + gap + 3 * bw + 2 * gap
    x0 = 16
    cy = y + 73
    labels_l = ["◀ 5S", "◀ 1S", "◀ 1F"]
    labels_r = ["1F ▶", "1S ▶", "5S ▶"]
    for i in range(3):
        button(d, x0 + i * (bw + gap), cy - bh / 2, bw, bh, labels_l[i], 16)
        button(d, x0 + 3 * bw + 2 * gap + gap + col_w + gap + i * (bw + gap),
               cy - bh / 2, bw, bh, labels_r[i], 16)
    cx = x0 + 3 * bw + 2 * gap + gap + col_w / 2
    button(d, cx - col_w / 2, cy - 26 - 6 - bh, col_w, bh, "全画面")
    play_button(d, cx, cy, 26)
    button(d, cx - col_w / 2, cy + 26 + 6, col_w, bh, "■ 停止")
    right_block(d, w - 16 - 232, y + 2, 232)
    img.save("/home/hatch/workspace/tvp-dev/layout_n.png")
    print("N", img.size, "row_w", row_w, "need", 16 + row_w + 16 + 232 + 16)

# ---------- 案O: 幅480、送りボタンを上下2段に分ける ----------
def plan_o():
    w = 480
    video_h = int(w * 9 / 16)
    ctrl_h = 58 + 146 + 8 + 108 + 10
    img, d, y = frame(w, video_h, ctrl_h, "案O 幅480")
    y = seek_row(d, w, y)
    bw, bh, gap = 64, 38, 8
    col_w = 84
    # 上段: ◀5S ◀1S | 全画面 | 1S▶ 5S▶
    # 中段:    ◀1F | 再生   | 1F▶
    # 下段:         停止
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
    # 下段: 音量行、ピッチ+A・B・解除を1行、A-B時間
    f = font(16)
    d.text((16, y), "音量", font=f, fill=TEXT)
    slider(d, 68, y + 11, w - 68 - 16, frac=0.5)
    by = y + 30
    button(d, 16, by, 176, 36, "ピッチ：1.0x ▼", 16)
    button(d, 200, by, 56, 36, "A")
    button(d, 264, by, 56, 36, "B")
    button(d, w - 16 - 80, by, 80, 36, "解除")
    text_center(d, w / 2, by + 54, "A 0:40.000 - B 1:05.000", 16, AB_GREEN)
    img.save("/home/hatch/workspace/tvp-dev/layout_o.png")
    print("O", img.size, "total_w", total_w)

plan_m(); plan_n(); plan_o()
