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

from PySide6.QtCore import QPoint
from PySide6.QtGui import QPainter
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
tvp.apply_font_size(14)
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
    # 動画を開くと最適サイズになるため、撮影用に大きく戻す
    window.resize(1280, 870)
    app.processEvents()
    window.player.setPosition(2000)
    window.set_ab_point("A")
    window.player.setPosition(5000)
    window.set_ab_point("B")
    window.player.setPosition(3000)
    app.processEvents()
    time.sleep(0.3)
    app.processEvents()

os.makedirs(os.path.join(BASE, "shots"), exist_ok=True)


def grab_with_osd():
    """窓の画像に、別窓のOSDを実際の表示位置へ重ねて返す。

    OSD は映像描画面の後ろに隠れないよう別窓にした
    (v0.1.5) ため、窓だけの grab には写らない。
    画面で見える形に合成する。
    """
    image = window.grab().toImage()
    if window.osd_label.isVisible():
        offset = (window.osd_label.geometry().topLeft()
                  - window.mapToGlobal(QPoint(0, 0)))
        painter = QPainter(image)
        painter.drawImage(offset, window.osd_label.grab().toImage())
        painter.end()
    return image


# 操作表示 (OSD) とA-B区間の緑表示が出た状態で撮る (v0.1.2)
window.show_osd("ピッチ：1.5x")
app.processEvents()
grab_with_osd().save(os.path.join(BASE, "shots", "01-main.png"))
grab_with_osd().save(os.path.join(BASE, "shots", "05-osd-ab.png"))

window.show_video_info()
app.processEvents()
window._info_dialog.grab().save(
    os.path.join(BASE, "shots", "02-info.png"))
window._info_dialog.close()

# 全画面でコントロールが出た状態
window.toggle_fullscreen()
app.processEvents()
# offscreen の画面は 800x800 しかなく、操作部分が
# 重なって写るため、実機の全画面に近い大きさに戻して撮る
window.resize(1280, 870)
app.processEvents()
window._place_controls()
app.processEvents()
time.sleep(0.3)
app.processEvents()
window._show_controls()
window.show_osd("早送り 5秒")
app.processEvents()
# 全画面パネルは別窓なので、窓の画像の下端へ合成する
_fs_image = grab_with_osd()
_panel_image = window.controls_panel.grab().toImage()
_painter = QPainter(_fs_image)
_painter.drawImage(
    0, _fs_image.height() - _panel_image.height(), _panel_image)
_painter.end()
_fs_image.save(os.path.join(BASE, "shots", "03-fullscreen.png"))
_fs_image.save(os.path.join(
    BASE, "shots", "08-fullscreen-panel.png"))
window.toggle_fullscreen()
app.processEvents()

dlg = tvp.SettingsDialog(window)
dlg.show()
app.processEvents()
dlg.grab().save(os.path.join(BASE, "shots", "04-settings.png"))
dlg.close()

# 最小幅480pxの通常画面 (配置照合用)。操作表示は消して撮る
window.osd_label.hide()
window.resize(480, 495)
app.processEvents()
time.sleep(0.3)
app.processEvents()
grab_with_osd().save(os.path.join(BASE, "shots", "06-narrow.png"))

window.close()
print("shots/01-main.png, shots/02-info.png, "
      "shots/03-fullscreen.png, shots/04-settings.png, "
      "shots/05-osd-ab.png を撮りました")
