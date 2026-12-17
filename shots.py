# -*- coding: utf-8 -*-
# 仕様書用の画面画像を撮る (offscreen)。
# Linux 上の見た目なので、Windows の色や幅の断定には使わない。
# テスト動画は無音のものだけ使う。
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
sys.path.insert(0, "/home/hatch/workspace/common-parts")

from PySide6.QtWidgets import QApplication
import mytools_common as mc
import main as tvp

app = QApplication(sys.argv)
mc.apply_base_palette(app)
app.setStyleSheet(app.styleSheet() + tvp.SCROLLBAR_STYLE)
font = app.font()
font.setPointSize(14)
app.setFont(font)

window = tvp.MainWindow()
window.resize(1280, 870)
window.show()
mc.apply_font_size(14)
window.audio.setVolume(0)
app.processEvents()

# 無音テスト動画を開いて一時停止し、A-B区間も設定した状態で撮る
video = "/tmp/tvp-test/silent.mp4"
if os.path.isfile(video):
    tvp.STORE.set("resume_positions", tvp.resume_remove(
        tvp.STORE.get("resume_positions"), video))
    window.set_input(video)
    end = time.time() + 8
    while time.time() < end and (window._loading
                                 or window.player.duration() <= 0):
        app.processEvents()
        time.sleep(0.05)
    window.player.pause()
    window.player.setPosition(2000)
    window.set_ab_point("A")
    window.player.setPosition(5000)
    window.set_ab_point("B")
    window.player.setPosition(3000)
    app.processEvents()
    time.sleep(0.3)
    app.processEvents()

os.makedirs(os.path.join(BASE, "shots"), exist_ok=True)
# 操作表示 (OSD) とA-B区間の緑表示が出た状態で撮る (v0.1.2)
window.show_osd("ピッチ：1.5x")
app.processEvents()
window.grab().save(os.path.join(BASE, "shots", "01-main.png"))
window.grab().save(os.path.join(BASE, "shots", "05-osd-ab.png"))

window.show_video_info()
app.processEvents()
window._info_dialog.grab().save(
    os.path.join(BASE, "shots", "02-info.png"))
window._info_dialog.close()

# 全画面でコントロールが出た状態
window.toggle_fullscreen()
app.processEvents()
time.sleep(0.3)
app.processEvents()
window._show_controls()
app.processEvents()
window.grab().save(os.path.join(BASE, "shots", "03-fullscreen.png"))
window.toggle_fullscreen()
app.processEvents()

dlg = tvp.SettingsDialog(window)
dlg.show()
app.processEvents()
dlg.grab().save(os.path.join(BASE, "shots", "04-settings.png"))
dlg.close()

window.close()
print("shots/01-main.png, shots/02-info.png, "
      "shots/03-fullscreen.png, shots/04-settings.png を撮りました")
