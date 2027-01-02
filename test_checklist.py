# TVP v0.1.26 仕様チェックリスト追加検証 (offscreen、無音のみ)
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
sys.path.insert(0, "/home/hatch/workspace/tvp-dev")
sys.path.insert(0, "/home/hatch/workspace/common-parts")
import main as tvp
from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QCursor, QDragEnterEvent, QDragMoveEvent, QDropEvent, QKeyEvent, QMouseEvent
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget
import mytools_common as mc

fails = []
def check(name, got, want):
    ok = got == want
    print(("OK " if ok else "NG ") + name, "" if ok else f"got={got!r} want={want!r}")
    if not ok: fails.append(name)

app = QApplication(sys.argv)
mc.apply_base_palette(app)
window = tvp.MainWindow()
# 動画が無い起動時は最小幅で出す (2026-12-17 TDF決定)
check("動画なし起動は最小幅",
      (window.width(), window.height()), (480, 495))
window.resize(1180, 760)
window.show(); window.activateWindow(); app.processEvents()
window.audio.setVolume(0)

def wait_for(cond, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond(): return True
        time.sleep(0.05)
    return cond()

# 起動直後の状態
check("タイトル", window.windowTitle(), "T_VideoPlayer (TVP) v0.1.26")
check("音量は保存値(無ければ50%)から", window.volume_slider.value(), 50)
# 音量の前回値保持 (2026-12-20 TDF命令): 実キーで上げ、
# 設定ファイルへ保存され、作り直した窓 (再起動相当) が
# その値で始まること。速度は1.0開始のまま
QTest.keyClick(window, Qt.Key.Key_Up); app.processEvents()
check("↑で音量55%", window.volume_slider.value(), 55)
import json as _json
with open(tvp.SETTINGS_PATH, encoding="utf-8") as _f:
    check("音量が設定ファイルへ保存", _json.load(_f).get("volume"), 55)
_reloaded = mc.Store(tvp.SETTINGS_PATH, {"volume": tvp.DEFAULT_VOLUME})
check("再読込した保存値55", _reloaded.get("volume"), 55)
# 別プロセスで起動し直して前回値で始まるか (実再起動)
import subprocess as _sp
_code = (
    "import sys; sys.path.insert(0, '/home/hatch/workspace/tvp-dev');"
    "sys.path.insert(0, '/home/hatch/workspace/common-parts');"
    "import main as tvp;"
    "from PySide6.QtWidgets import QApplication;"
    "app = QApplication(sys.argv); w = tvp.MainWindow();"
    "w.audio.setVolume(0);"
    "print('VOLUME', w.volume_slider.value(), w.playback_rate)")
_out = _sp.run([sys.executable, "-c", _code],
               capture_output=True, text=True, timeout=60,
               env={**os.environ, "QT_QPA_PLATFORM": "offscreen",
                    "QT_MEDIA_BACKEND": "ffmpeg"})
check("再起動で音量55%・速度1.0から",
      "VOLUME 55 1.0" in _out.stdout, True)
QTest.keyClick(window, Qt.Key.Key_Down); app.processEvents()
check("音量を50%へ戻す", window.volume_slider.value(), 50)
window.audio.setVolume(0)
check("速度1.0から", window.playback_rate, 1.0)
check("速度表示", [b.text() for b in window.transport_btns][8], "1.0x")
menus = {a.text(): [x.text() for x in a.menu().actions()] for a in window.menuBar().actions() if a.menu()}
check("メニュー構成", list(menus), ["ファイル", "表示", "設定"])
check("表示メニューは情報のみ(字幕なし)", menus["表示"], ["情報"])
btn_texts = [b.text() for b in window.findChildren(QPushButton)]
check("字幕ボタンなし", any("字幕" in t for t in btn_texts), False)
check("再生列の並び", [b.text() for b in window.transport_btns],
      ["5秒戻る","1秒戻る","1フレーム戻る","","1フレーム進む","1秒進む","5秒進む","停止","1.0x","A","B","解除"])
check("設定ボタンなし", "設定" in btn_texts, False)
check("設定はメニューから", menus["設定"], ["設定を開く", "バージョン情報"])

VIDEO = "/tmp/tvp-test/silent.mp4"
tvp.STORE.set("resume_positions", tvp.resume_remove(tvp.STORE.get("resume_positions"), VIDEO))
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
check("開いたら即再生", window.player.playbackState(), QMediaPlayer.PlaybackState.PlayingState)

# 情報別窓 12項目
window.show_video_info(); app.processEvents()
check("情報別窓12項目", len(window._info_dialog.panel.value_labels), 12)
window._info_dialog.close()
# 別窓を閉じたらメイン画面がアクティブに戻る (実機の動き)。
# アクティブに戻った直後のクリックはアクティブ化クリックと
# して数えない仕様 (v0.1.6) のため、人がクリックするまでの
# 間隔を置く
window.activateWindow(); app.processEvents()
time.sleep(0.3); app.processEvents()

# シングルクリックで一時停止/再生 (映像部品へ実マウスイベント)
def click_video():
    c = window.video.rect().center()
    for et in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        ev = QMouseEvent(et, QPointF(c), QPointF(window.video.mapToGlobal(c)),
                         Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier)
        app.sendEvent(window.video, ev)
    app.processEvents()
click_video(); time.sleep(0.45); app.processEvents()
check("シングルクリックで一時停止", window.player.playbackState(), QMediaPlayer.PlaybackState.PausedState)
click_video(); time.sleep(0.45); app.processEvents()
check("シングルクリックで再生", window.player.playbackState(), QMediaPlayer.PlaybackState.PlayingState)

# v0.1.6: 非アクティブからの画面クリックは一時停止しない
# (2026-12-17 TDF決定)。別窓をアクティブにして非アクティブ状態を作る
def dblclick_video():
    c = window.video.rect().center()
    for et in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
               QEvent.Type.MouseButtonDblClick, QEvent.Type.MouseButtonRelease):
        ev = QMouseEvent(et, QPointF(c), QPointF(window.video.mapToGlobal(c)),
                         Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier)
        app.sendEvent(window.video, ev)
    app.processEvents()
_other = QWidget()
_other.setWindowTitle("other")
_other.show(); _other.activateWindow(); app.processEvents()
check("非アクティブ状態を作れた", window.isActiveWindow(), False)
click_video(); time.sleep(0.45); app.processEvents()
check("非アクティブからのクリックで一時停止しない",
      window.player.playbackState(), QMediaPlayer.PlaybackState.PlayingState)
# アクティブ化直後のクリックも数えない (Windowsでは
# アクティブ化通知がクリックより先に届くため)
window.activateWindow(); app.processEvents()
click_video(); time.sleep(0.45); app.processEvents()
check("アクティブ化直後のクリックで一時停止しない",
      window.player.playbackState(), QMediaPlayer.PlaybackState.PlayingState)
# アクティブになって少し経てば通常通り切り替わる
click_video(); time.sleep(0.45); app.processEvents()
check("アクティブ状態のクリックで一時停止",
      window.player.playbackState(), QMediaPlayer.PlaybackState.PausedState)
click_video(); time.sleep(0.45); app.processEvents()
check("アクティブ状態のクリックで再生",
      window.player.playbackState(), QMediaPlayer.PlaybackState.PlayingState)
# 非アクティブ→クリック→すぐダブルクリックしても全画面にならない
_other.activateWindow(); app.processEvents()
check("再び非アクティブ", window.isActiveWindow(), False)
click_video()
window.activateWindow(); app.processEvents()
dblclick_video(); time.sleep(0.45); app.processEvents()
check("非アクティブからのダブルクリックで全画面にならない",
      window._fullscreen, False)
check("その時も再生状態不変",
      window.player.playbackState(), QMediaPlayer.PlaybackState.PlayingState)
# アクティブ状態のダブルクリックは従来通り全画面
time.sleep(0.7); app.processEvents()
dblclick_video(); app.processEvents()
check("アクティブ状態のダブルクリックで全画面", window._fullscreen, True)
dblclick_video(); app.processEvents()
check("ダブルクリックで全画面を抜ける", window._fullscreen, False)
_other.close(); window.activateWindow(); app.processEvents()
time.sleep(0.3); app.processEvents()

# A-B: ボタンの実クリックで設定→解除
window.player.setPosition(1000); app.processEvents()
ab_btns = {b.text(): b for b in window.transport_btns}
QTest.mouseClick(ab_btns["A"], Qt.MouseButton.LeftButton); app.processEvents()
window.player.setPosition(3000); app.processEvents()
QTest.mouseClick(ab_btns["B"], Qt.MouseButton.LeftButton); app.processEvents()
check("A/Bボタンで区間設定", (window._ab_a, window._ab_b), (1000, 3000))
QTest.mouseClick(ab_btns["解除"], Qt.MouseButton.LeftButton); app.processEvents()
check("解除ボタンで区間解除", (window._ab_a, window._ab_b), (None, None))

def send_key(key, mods=Qt.KeyboardModifier.NoModifier):
    target = app.focusWidget() or window
    for et in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(target, QKeyEvent(et, key, mods))
    app.processEvents()

# v0.1.5: ←→単独で5秒 + OSD実経路 (ボタンフォーカス状態で)
window.player.pause(); window.player.setPosition(1000)
app.processEvents(); time.sleep(0.15); app.processEvents()
window.activateWindow(); window.play_btn.setFocus(); app.processEvents()
check("再生ボタンにフォーカス", app.focusWidget() is window.play_btn, True)
send_key(Qt.Key.Key_Right); time.sleep(0.15); app.processEvents()
check("→単独で5秒進む", window.player.position(), 6000)
check("→でOSD早送り5秒 (別窓)",
      (window.osd_label.isVisible(), window.osd_label.text(),
       window.osd_label.isWindow()), (True, "早送り 5秒", True))
send_key(Qt.Key.Key_Left); time.sleep(0.15); app.processEvents()
check("←単独で5秒戻る", window.player.position(), 1000)
check("←でOSD巻き戻し5秒", window.osd_label.text(), "巻き戻し 5秒")
send_key(Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
time.sleep(0.15); app.processEvents()
check("Shift+→で1秒進む", window.player.position(), 2000)
send_key(Qt.Key.Key_Period); time.sleep(0.15); app.processEvents()
check(".で1F進む", window.player.position(), 2033)
send_key(Qt.Key.Key_Comma); time.sleep(0.15); app.processEvents()
check(",で1F戻る", window.player.position(), 2000)
# 再生ボタンの実クリックでOSD
QTest.mouseClick(window.play_btn, Qt.MouseButton.LeftButton)
app.processEvents()
check("再生ボタン実クリックでOSD再生",
      (window.player.playbackState(), window.osd_label.text(),
       window.osd_label.isVisible()),
      (QMediaPlayer.PlaybackState.PlayingState, "再生", True))
QTest.mouseClick(window.play_btn, Qt.MouseButton.LeftButton)
app.processEvents()
check("一時停止実クリックでOSD一時停止",
      (window.player.playbackState(), window.osd_label.text()),
      (QMediaPlayer.PlaybackState.PausedState, "一時停止"))

# F11 / Alt+Enter (フォーカス部品宛て)
window.play_btn.setFocus(); app.processEvents()
send_key(Qt.Key.Key_F11); app.processEvents()
check("F11で全画面", window._fullscreen, True)
check("F11直後コントロール非表示", window.controls_panel.isVisible(), False)
# 全画面中スペース (ボタンフォーカス)。パネルは別窓なので、
# マウス移動で出してからフォーカスする (実経路)
window._mouse_moved(QCursor.pos() + QPoint(60, 60))
app.processEvents()
check("全画面パネル表示", window.controls_panel.isVisible(), True)
window.play_btn.setFocus(); app.processEvents()
state = window.player.playbackState()
for et in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
    app.sendEvent(app.focusWidget(), QKeyEvent(et, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier))
app.processEvents()
check("全画面中スペースで切替", window.player.playbackState() != state, True)
send_key(Qt.Key.Key_F11); app.processEvents()
check("F11で通常画面", window._fullscreen, False)
send_key(Qt.Key.Key_Return, Qt.KeyboardModifier.AltModifier); app.processEvents()
check("Alt+Enterで全画面", window._fullscreen, True)
send_key(Qt.Key.Key_Return, Qt.KeyboardModifier.AltModifier); app.processEvents()
check("Alt+Enterで通常画面", window._fullscreen, False)

# ドロップ: 映像の外は受けない / 中は受ける (映像部品宛て実イベント)
def drop_at(target, local_pos, path):
    # 実ドラッグと同じ順序で送る (Drop単体はQtが配達しない)
    mime = QMimeData(); mime.setUrls([QUrl.fromLocalFile(path)])
    ev = None
    for cls in (QDragEnterEvent, QDragMoveEvent, QDropEvent):
        ev = cls(local_pos, Qt.DropAction.CopyAction, mime,
                 Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        app.sendEvent(target, ev); app.processEvents()
    return ev.isAccepted()
before = window._input_path
# 映像の外 (窓の下端) へ落とす
drop_at(window, QPoint(5, window.height() - 5), "/tmp/tvp-test/silent.mkv")
check("映像外ドロップは開かない", window._input_path, before)
# 映像部品の中心へ落とす (位置は映像部品のローカル座標)
video_child = window.video.findChildren(QWidget)[0]
drop_at(video_child, video_child.rect().center(), "/tmp/tvp-test/silent.mkv")
check("映像内ドロップで開く", window._input_path, "/tmp/tvp-test/silent.mkv")
wait_for(lambda: window.player.duration() > 0 and not window._loading)
check("ドロップで即再生", window.player.playbackState(), QMediaPlayer.PlaybackState.PlayingState)

# 最後まで再生したら続き位置が消え、次回頭から
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
dur = window.player.duration()
window.player.setPosition(dur - 400); window.player.play()
ended = wait_for(lambda: window.player.mediaStatus() == QMediaPlayer.MediaStatus.EndOfMedia, 6.0)
check("最後まで再生", ended, True)
app.processEvents(); time.sleep(0.3); app.processEvents()
check("見終わりで続き位置消去",
      tvp.resume_lookup(tvp.STORE.get("resume_positions"), VIDEO), None)
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
check("見終わり後は頭から", window.player.position() < 1500, True)
window.player.pause()

# 設定ダイアログ表示中はスペースを奪わない (モーダル相当: 表示してフォーカス)
dlg = tvp.SettingsDialog(window)
dlg.show(); dlg.activateWindow(); app.processEvents()
state = window.player.playbackState()
target = app.focusWidget() or dlg
for et in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
    app.sendEvent(target, QKeyEvent(et, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier))
app.processEvents()
check("設定ダイアログ中スペースで再生状態不変", window.player.playbackState(), state)
dlg.close(); window.activateWindow(); app.processEvents()

# 通常画面 Esc で終了 (窓が閉じる)
window.show(); window.activateWindow(); app.processEvents()
send_key(Qt.Key.Key_Escape); app.processEvents()
check("通常画面Escで閉じる", window.isVisible(), False)

print()

# --- v0.1.10 レイアウト (案Z3を数値で照合) ---
check("再生ボタンは文字なし", window.play_btn.text(), "")
# 印は再生状態と一致する (再生中は一時停止の印、それ以外は三角)
_playing = window.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
check("再生ボタンの印が状態と一致", window.play_btn._playing, _playing)
check("再生ボタンの読み上げ名", window.play_btn.accessibleName(),
      "一時停止" if _playing else "再生")
# 設定はメニューから開ける (設定ボタンは無い)
_settings_action = [x for a in window.menuBar().actions() if a.menu()
                    for x in a.menu().actions()
                    if x.text() == "設定を開く"][0]
# 設定画面はモーダルなので、開いたら閉じる予約をしてから押す
from PySide6.QtCore import QTimer as _QTimer
_settings_opened = []
def _close_settings():
    for w in app.topLevelWidgets():
        if isinstance(w, tvp.SettingsDialog) and w.isVisible():
            _settings_opened.append(True)
            w.close()
_QTimer.singleShot(300, _close_settings)
_settings_action.trigger(); app.processEvents()
check("設定メニューで設定画面が開く", _settings_opened, [True])
# 全画面ボタンは無い (案Z3)。全画面はダブルクリック・
# F11・Alt+Enter、戻るのはダブルクリック・Esc等
check("全画面ボタンなし", hasattr(window, "fullscreen_btn"), False)
# 再生ボタンは横一列に合う丸 (52x52)、緑の丸に三角/一時停止印
check("再生ボタン大きさ", (window.play_btn.width(), window.play_btn.height()), (52, 52))
def center(w):
    p = w.mapTo(window, w.rect().center())
    return p.x(), p.y()
px, py = center(window.play_btn)
# 案Z3: 上段 ◀5S ◀1S 再生 1S▶ 5S▶、2段目 ◀1F 停止 1F▶、
# 下段ピッチ・A・B・解除。再生中心からの差を照合する
for name, btn, want in [
    ("5S戻しの位置", window.back5_btn, (-121, 0)),
    ("1S戻しの位置", window.back1_btn, (-71, 0)),
    ("1S送りの位置", window.fwd1_btn, (71, 0)),
    ("5S送りの位置", window.fwd5_btn, (121, 0)),
    ("1F戻しの位置", window.frame_back_btn, (-50, 51)),
    ("停止の位置", window.stop_btn, (0, 51)),
    ("1F送りの位置", window.frame_fwd_btn, (50, 51)),
    ("ピッチの位置", window.rate_btn, (-75, 102)),
]:
    cx, cy = center(btn)
    check(name, (cx - px, cy - py), want)
# ボタンの間は差し替え前と同じ感じ (2026-12-26 TDF命令):
# 隣同士8px、再生の両脇24px、下段も8px、解除からVol.まで12px
def _gap(left_btn, right_btn):
    return (right_btn.mapTo(window, right_btn.rect().topLeft()).x()
            - left_btn.mapTo(window, left_btn.rect().topLeft()).x()
            - left_btn.width())
check("上段の間隔 (8/24/24/8)",
      [_gap(window.back5_btn, window.back1_btn),
       _gap(window.back1_btn, window.play_btn),
       _gap(window.play_btn, window.fwd1_btn),
       _gap(window.fwd1_btn, window.fwd5_btn)], [8, 24, 24, 8])
check("2段目の間隔 (8/8)",
      [_gap(window.frame_back_btn, window.stop_btn),
       _gap(window.stop_btn, window.frame_fwd_btn)], [8, 8])
check("下段の間隔 (8/8/8) と解除からVol.まで12",
      [_gap(window.rate_btn, window.ab_a_btn),
       _gap(window.ab_a_btn, window.ab_b_btn),
       _gap(window.ab_b_btn, window.ab_clear_btn),
       _gap(window.ab_clear_btn, window.volume_label)],
      [8, 8, 8, 12])
check("段の中心がそろう (上段・2段目・下段)",
      [center(window.back5_btn)[0] + center(window.fwd5_btn)[0],
       center(window.frame_back_btn)[0]
       + center(window.frame_fwd_btn)[0],
       center(window.rate_btn)[0] - 46
       + center(window.ab_clear_btn)[0] + 21],
      [2 * px, 2 * px, 2 * px])
for name, btn, want in [
    ("送りボタン大きさ", window.back5_btn, (42, 38)),
    ("停止ボタン大きさ", window.stop_btn, (42, 38)),
    ("ピッチボタン大きさ", window.rate_btn, (92, 36)),
    ("Aボタン大きさ", window.ab_a_btn, (42, 36)),
    ("Bボタン大きさ", window.ab_b_btn, (42, 36)),
    ("解除ボタン大きさ", window.ab_clear_btn, (42, 36)),
    ("音量バー大きさ", window.volume_slider, (24, 71)),
]:
    check(name, (btn.width(), btn.height()), want)
check("ピッチ表示に▼なし", "▼" in window.rate_btn.text(), False)
check("Vol.表示", window.volume_label.text(), "Vol.")
check("音量バーは縦", window.volume_slider.orientation(),
      Qt.Orientation.Vertical)
check("Vol.上端=停止上端",
      window.volume_label.mapTo(window, window.volume_label.rect().topLeft()).y()
      == window.stop_btn.mapTo(window, window.stop_btn.rect().topLeft()).y(), True)
check("バー下端=解除下端",
      window.volume_slider.mapTo(window, window.volume_slider.rect().bottomLeft()).y()
      == window.ab_clear_btn.mapTo(window, window.ab_clear_btn.rect().bottomLeft()).y(), True)
check("A-B時間は下段の下・同じ中心",
      center(window.ab_label)[1] > center(window.ab_a_btn)[1]
      and center(window.ab_label)[0] == px, True)
# ボタンの文字が縦中央にある (字形の実寸で測る)
for _name, _btn in [("ピッチ", window.rate_btn),
                    ("A", window.ab_a_btn)]:
    _was_enabled = _btn.isEnabled()
    _btn.setEnabled(True); app.processEvents()
    _img = _btn.grab().toImage()
    _ys = [y for y in range(_img.height())
           for x in range(_img.width())
           if _img.pixelColor(x, y).lightness() > 200]
    _offset = (min(_ys) + max(_ys)) / 2 - _img.height() / 2
    check(f"{_name}ボタンの文字が縦中央 (ずれ{_offset:+.1f}px)",
          abs(_offset) <= 1.5, True)
    _btn.setEnabled(_was_enabled)
check("最小サイズ", (window.minimumSize().width(),
                      window.minimumSize().height()), (480, 495))
# 狭くしてもボタンが重ならない (最小サイズ)
window.resize(480, 495)
app.processEvents()
rects = []
for b in window.transport_btns + [
                                  window.volume_slider,
                                  window.volume_label, window.ab_label]:
    r = b.geometry()
    tl = b.mapTo(window, r.topLeft())
    rects.append((getattr(b, "text", lambda: type(b).__name__)(),
                  tl.x(), tl.y(), tl.x() + r.width(), tl.y() + r.height()))
overlap = []
for i in range(len(rects)):
    for j in range(i + 1, len(rects)):
        a, c = rects[i], rects[j]
        if a[1] < c[3] and c[1] < a[3] and a[2] < c[4] and c[2] < a[4]:
            overlap.append((a[0], c[0]))
check("最小サイズで重なりなし", overlap, [])
window.resize(1180, 760)
app.processEvents()
# F11で全画面に入って、Escで抜けられる (ボタンは無い)
QTest.keyClick(window, Qt.Key.Key_F11)
app.processEvents()
check("F11で全画面", window._fullscreen, True)
check("全画面入直後は非表示", window.controls_panel.isVisible(), False)
# v0.1.14: 全画面でカーソルが止まって3秒でカーソルも消え、
# 動かしたらカーソルとパネルが出る (2026-12-20 TDF命令)。
# 消えた状態はアプリ全体の上書きカーソルが Blank かで見る
def cursor_hidden():
    override = app.overrideCursor()
    return override is not None and \
        override.shape() == Qt.CursorShape.BlankCursor
check("全画面入直後はカーソル表示", cursor_hidden(), False)
# 実マウス移動でパネルが出ること (内部関数を直接呼ばない。
# Windowsでは映像描画面がMouseMoveを吸うため、カーソル位置の
# 見張りでも出ることを合わせて確認する)
from PySide6.QtGui import QCursor, QCursor
QCursor.setPos(window.video.mapToGlobal(window.video.rect().center())
               + type(window.video.rect().center())(30, 30))
QTest.qWait(300)
app.processEvents()
check("マウス移動で全画面コントロール表示",
      window.controls_panel.isVisible(), True)
check("マウス移動でカーソル表示", cursor_hidden(), False)
# マウスが止まって3秒でパネルとカーソルが消えること
QTest.qWait(3200)
app.processEvents()
check("3秒で全画面コントロール非表示",
      window.controls_panel.isVisible(), False)
check("3秒でカーソル非表示", cursor_hidden(), True)
# 消えた状態でマウスを動かしたら、カーソルとパネルが出る
QCursor.setPos(window.video.mapToGlobal(window.video.rect().center())
               + type(window.video.rect().center())(-40, -20))
QTest.qWait(300)
app.processEvents()
check("カーソル非表示からマウス移動で表示",
      (cursor_hidden(), window.controls_panel.isVisible()),
      (False, True))
# シークバーを押しっぱなし (ドラッグ中) は、止まっていても
# パネルとカーソルを消さない (操作の邪魔をしない)
QTest.mousePress(window.seek_slider, Qt.MouseButton.LeftButton)
app.processEvents()
QTest.qWait(3400)
app.processEvents()
check("ドラッグ中はパネルとカーソルを消さない",
      (window.controls_panel.isVisible(), cursor_hidden()),
      (True, False))
QTest.mouseRelease(window.seek_slider, Qt.MouseButton.LeftButton)
app.processEvents()
# 離して止まれば3秒で消え、Escで抜けたらカーソルは戻る
QTest.qWait(3400)
app.processEvents()
check("ドラッグ後に止まって3秒でカーソル非表示",
      cursor_hidden(), True)
QTest.keyClick(window, Qt.Key.Key_Escape)
app.processEvents()
check("Escで全画面を抜ける", window._fullscreen, False)
check("全画面を抜けたらカーソル表示に戻る",
      cursor_hidden(), False)
# 全画面に入ってマウスを一度も動かさなくても、3秒で
# カーソルは消える (パネルは出ないまま)
QTest.keyClick(window, Qt.Key.Key_F11)
app.processEvents()
QTest.qWait(3400)
app.processEvents()
check("全画面入後マウス無移動でも3秒でカーソル非表示",
      (cursor_hidden(), window.controls_panel.isVisible()),
      (True, False))
QTest.keyClick(window, Qt.Key.Key_Escape)
app.processEvents()
check("無移動のまま抜けてもカーソル表示に戻る",
      (window._fullscreen, cursor_hidden()), (False, False))

# v0.1.15: 全画面でピッチ選択が操作パネルの裏に出て選べない
# (2026-12-20 TDF指摘)。メニューにも最前面指定を付け、
# 開いている間はパネルを前面へ出さない
check("ピッチ選択メニューに最前面指定",
      bool(window.rate_menu.windowFlags()
           & Qt.WindowType.WindowStaysOnTopHint), True)
QTest.keyClick(window, Qt.Key.Key_F11)
app.processEvents()
QCursor.setPos(window.video.mapToGlobal(window.video.rect().center())
               + type(window.video.rect().center())(30, 30))
QTest.qWait(300)
app.processEvents()
check("ピッチ確認前にパネル表示",
      window.controls_panel.isVisible(), True)
# ピッチボタンを実クリックして選択メニューを開く
QTest.mouseClick(window.rate_btn, Qt.MouseButton.LeftButton)
app.processEvents()
QTest.qWait(200)
app.processEvents()
check("全画面でピッチ選択メニューが開く",
      (window.rate_menu.isVisible(),
       app.activePopupWidget() is window.rate_menu), (True, True))
# メニューを開いたままマウスを動かしても、パネルとカーソルは
# 消えず、メニューは開いたまま (裏へ回らない)
QCursor.setPos(window.rate_menu.mapToGlobal(
    window.rate_menu.rect().center()))
QTest.qWait(3400)
app.processEvents()
check("メニュー表示中はパネルとカーソルを消さない",
      (window.rate_menu.isVisible(),
       window.controls_panel.isVisible(), cursor_hidden()),
      (True, True, False))
# 速度を選んだらピッチが変わり、OSDが出る
act15 = window.rate_actions[1.5]
pos15 = window.rate_menu.actionGeometry(act15).center()
QTest.mouseClick(window.rate_menu, Qt.MouseButton.LeftButton,
                 Qt.KeyboardModifier.NoModifier, pos15)
app.processEvents()
check("全画面でピッチ選択できる",
      (window.playback_rate, window.rate_btn.text(),
       window.osd_label.text().split("\n")[0],
       "\n" in window.osd_label.text()),
      (1.5, "1.5x", "ピッチ：1.5x", True))
check("選択後はメニューが閉じる",
      window.rate_menu.isVisible(), False)
# 閉じたら通常の3秒消去に戻る
QTest.qWait(3400)
app.processEvents()
check("メニューを閉じたら3秒でパネルとカーソル非表示",
      (window.controls_panel.isVisible(), cursor_hidden()),
      (False, True))
QTest.keyClick(window, Qt.Key.Key_Escape)
app.processEvents()
check("ピッチ確認後にEscで抜けてカーソル表示",
      (window._fullscreen, cursor_hidden()), (False, False))
# ピッチを1.0へ戻す (後の確認に影響させない)
window.set_playback_rate(1.0)
app.processEvents()

# v0.1.11: 「停止しました。」は時間では消えず、
# 正常に再生が始まったら消える (2026-12-18 TDF決定)
QTest.mouseClick(window.stop_btn, Qt.MouseButton.LeftButton)
app.processEvents()
check("停止で停止しました表示", window.status_label.text(), "停止しました。")
QTest.qWait(3200)
app.processEvents()
check("停止表示は時間で消えない", window.status_label.text(), "停止しました。")
QTest.mouseClick(window.play_btn, Qt.MouseButton.LeftButton)
wait_for(lambda: window.player.playbackState()
         == QMediaPlayer.PlaybackState.PlayingState)
app.processEvents()
check("再生で停止表示が消える", window.status_label.text(), "")

# v0.1.12: ホイール上下で音量上下 (2026-12-18 TDF命令)。
# 上で+5%、下で-5%、OSD「ボリューム：n%」。
# 映像上・シークバー上・音量バー上・全画面で二重に効かない
from PySide6.QtGui import QWheelEvent
def send_wheel(widget, angle_y):
    c = widget.rect().center()
    ev = QWheelEvent(QPointF(c), QPointF(widget.mapToGlobal(c)),
                     QPoint(0, 0), QPoint(0, angle_y),
                     Qt.MouseButton.NoButton,
                     Qt.KeyboardModifier.NoModifier,
                     Qt.ScrollPhase.NoScrollPhase, False)
    app.sendEvent(widget, ev)
    app.processEvents()
window.volume_slider.setValue(50); app.processEvents()
send_wheel(window.video, 120)
check("ホイール上で音量+5%とOSD",
      (window.volume_slider.value(), window.osd_label.text()),
      (55, "ボリューム：55%"))
seek_before = window.seek_slider.value()
send_wheel(window.seek_slider, -120)
check("シークバー上のホイール下で音量-5%のみ",
      (window.volume_slider.value(),
       window.seek_slider.value() == seek_before), (50, True))
send_wheel(window.volume_slider, 120)
check("音量バー上のホイール上で二重に効かない",
      window.volume_slider.value(), 55)
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
send_wheel(window.video, -120)
check("全画面でホイール下で音量-5%",
      (window._fullscreen, window.volume_slider.value()),
      (True, 50))
QTest.keyClick(window, Qt.Key.Key_Escape); app.processEvents()

# v0.1.12: 起動中に動画をダブルクリックしたら、起動中の
# TVPでその動画を開く (2026-12-18 TDF命令)。2つ目の起動が
# パスを渡す経路を、別スレッドからの送信で確認する。
# 自動再生と続き位置 (4000ms) が適用されること
import threading
MKV = "/tmp/tvp-test/silent.mkv"
tvp.STORE.set("resume_positions",
              tvp.resume_update(tvp.STORE.get("resume_positions"),
                                MKV, 4000))
instance_server = tvp.InstanceServer(window)
sent = {}
def send_path():
    sent["ok"] = tvp._send_to_running_instance(MKV)
thread = threading.Thread(target=send_path)
thread.start()
wait_for(lambda: window._input_path == MKV
         and window.player.position() >= 4000
         and window.player.playbackState()
         == QMediaPlayer.PlaybackState.PlayingState)
thread.join(timeout=5)
check("2つ目の起動から渡された動画を開く",
      (sent.get("ok"), window._input_path), (True, MKV))
check("渡された動画に続き位置が適用される",
      window.player.position() >= 4000, True)
check("渡された動画は自動再生",
      window.player.playbackState(),
      QMediaPlayer.PlaybackState.PlayingState)
# ファイル無しの2つ目起動は、動画を変えず前面に出すだけ
sent.clear()
thread = threading.Thread(
    target=lambda: sent.update(
        ok=tvp._send_to_running_instance(None)))
thread.start()
wait_for(lambda: sent.get("ok") is True)
thread.join(timeout=5)
check("ファイル無しの2つ目起動は前面に出すだけ",
      (sent.get("ok"), window._input_path), (True, MKV))
instance_server.server.close()

# v0.1.13: メニューバーの文字サイズ (2026-12-19 兄弟会議室
# 経由 TDF指示、HTEで非選択時は小さくマウスを合わせると
# 大きくなる症状)。フォントサイズ設定にメニューバー文字が
# 追随し、非選択時とホバー時で大きさが変わらないこと。
# 文字の明るいピクセルの範囲で測る
from PySide6.QtGui import QEnterEvent
def menubar_text_size():
    app.processEvents(); QTest.qWait(80); app.processEvents()
    mb = window.menuBar()
    img = mb.grab().toImage()
    r = mb.actionGeometry(mb.actions()[0])
    xs, ys = [], []
    for y in range(r.y(), r.y() + r.height()):
        for x in range(r.x(), r.x() + r.width()):
            c = img.pixelColor(x, y)
            if c.red() > 170 and c.green() > 170 and c.blue() > 170:
                xs.append(x); ys.append(y)
    return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1)
mb = window.menuBar()
check("メニューバーへスタイルシート指定なし",
      mb.styleSheet(), "")
tvp.apply_font_size(10)
small = menubar_text_size()
tvp.apply_font_size(20)
large_before = menubar_text_size()
check("フォントサイズ設定にメニュー文字が追随",
      large_before[0] > small[0] * 1.5
      and large_before[1] > small[1] * 1.5, True)
r0 = mb.actionGeometry(mb.actions()[0])
pos0 = QPointF(r0.center())
gpos0 = QPointF(mb.mapToGlobal(r0.center()))
app.sendEvent(mb, QEnterEvent(pos0, pos0, gpos0))
app.sendEvent(mb, QMouseEvent(QEvent.MouseMove, pos0, gpos0,
                              Qt.NoButton, Qt.NoButton,
                              Qt.NoModifier))
check("メニューホバーで選択状態になる",
      mb.activeAction(), mb.actions()[0])
large_hover = menubar_text_size()
check("ホバーでメニュー文字が大きくならない",
      (abs(large_hover[0] - large_before[0]) <= 1,
       large_hover[1] == large_before[1]), (True, True))
app.sendEvent(mb, QEvent(QEvent.Leave))
mb.setActiveAction(None)
tvp.apply_font_size(14)

# v0.1.17: 二重起動ダイアログは最前面 (2026-12-20 TDF決定、
# 兄弟共通)。受け渡し失敗時の表示経路。execを差し替えて
# 表示中の窓の旗・表示状態・文言を実物で確認する
from PySide6.QtWidgets import QMessageBox as _QMB
_seen = {}
_orig_exec = _QMB.exec
def _fake_exec(self):
    _seen["topmost"] = bool(
        self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
    _seen["visible"] = self.isVisible()
    _seen["text"] = self.text()
    self.hide()
    return 0
_QMB.exec = _fake_exec
try:
    tvp.mc.notify_already_running(tvp.APP_NAME)
finally:
    _QMB.exec = _orig_exec
check("二重起動ダイアログは最前面で表示",
      (_seen.get("topmost"), _seen.get("visible"),
       _seen.get("text")),
      (True, True, "すでに起動しています。"))

# v0.1.18: エラーものは最前面 (2026-12-20 TDF決定、全兄弟)。
# TVPのエラー表示は2経路 (開けないファイル・再生エラー)。
# どちらも実経路で出し、表示中の旗・表示状態・文言を確認する
_errs = []
def _fake_exec2(self):
    _errs.append((
        bool(self.windowFlags()
             & Qt.WindowType.WindowStaysOnTopHint),
        self.isVisible(), self.text()))
    self.hide()
    return 0
_QMB.exec = _fake_exec2
try:
    window.set_input("/tmp/tvp-test/nai-video.mp4")
    window._player_error(QMediaPlayer.Error.ResourceError,
                         "テスト用エラー")
finally:
    _QMB.exec = _orig_exec
check("開けないファイルのエラーは最前面で表示",
      (_errs[0][0], _errs[0][1],
       "ファイルが見つかりません。" in _errs[0][2]),
      (True, True, True))
check("再生エラーの表示は最前面で表示",
      (_errs[1][0], _errs[1][1],
       "再生できませんでした。" in _errs[1][2]),
      (True, True, True))
# 全画面パネルも最前面の別窓なので、エラー表示 (モーダル窓)
# が開いている間にマウスが動いても、パネルが前に出て
# エラー表示を埋めないこと。閉じたら従来通り前に出ること
QTest.keyClick(window, Qt.Key.Key_F11)
app.processEvents()
_during = {}
from PySide6.QtCore import QTimer as _QTimer
def _while_error_shown():
    # エラー表示が出ている間にマウスが動いた想定
    _during["modal"] = app.activeModalWidget() is not None
    _during["topmost"] = bool(
        app.activeModalWidget().windowFlags()
        & Qt.WindowType.WindowStaysOnTopHint)
    window._last_mouse_pos = QPoint(-100, -100)
    window._mouse_moved(QPoint(10, 10))
    _during["panel_visible"] = window.controls_panel.isVisible()
    app.activeModalWidget().accept()
_QTimer.singleShot(300, _while_error_shown)
tvp.mc.show_error(window, tvp.APP_NAME, "エラー表示中")
app.processEvents()
check("エラー表示中はパネルを出さない・前面へ出さない",
      (_during.get("modal"), _during.get("topmost"),
       _during.get("panel_visible")),
      (True, True, False))
window._last_mouse_pos = QPoint(-100, -100)
window._mouse_moved(QPoint(20, 20))
check("エラー表示を閉じたらパネルは出る",
      window.controls_panel.isVisible(), True)
QTest.keyClick(window, Qt.Key.Key_Escape)
app.processEvents()
check("エラー確認後に全画面を抜けられる",
      window._fullscreen, False)


# v0.1.19: 全画面の操作表示 (OSD) は文字の下に時間も出す
# (2026-12-24 TDF決定)。全部の操作が対象、時間はシークバー
# 右と同じ表示 (現在/残り切替を反映)、表示時間は文字と同じ
# 約2秒で一緒に消え、繰り返し操作で延びる。通常画面は従来通り
import re as _re
_time_re = _re.compile(r"^-?\d+:\d\d:\d\d / \d+:\d\d:\d\d$")
def osd_lines():
    return window.osd_label.text().split("\n")
tvp.STORE.set("resume_positions", tvp.resume_remove(
    tvp.STORE.get("resume_positions"), VIDEO))
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading
         and window.player.playbackState()
         == QMediaPlayer.PlaybackState.PlayingState)
window.volume_slider.setValue(50); app.processEvents()
window.audio.setVolume(0)
if window._time_remaining:
    QTest.mouseClick(window.time_label, Qt.MouseButton.LeftButton)
    app.processEvents()
# 通常画面: 一時停止OSDは文字だけ (時間なし)
QTest.keyClick(window, Qt.Key.Key_Space); app.processEvents()
check("通常画面OSDは文字だけ",
      (window._fullscreen, osd_lines()), (False, ["一時停止"]))
_normal_osd_h = window.osd_label.height()
# 先頭へ戻してから全画面へ (位置を決定的にする)
QTest.keyClick(window, Qt.Key.Key_Left); app.processEvents()
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
check("全画面に入れる (OSD時間確認)", window._fullscreen, True)
# 早送り: 文字の下に現在時間/全体
QTest.keyClick(window, Qt.Key.Key_Right); app.processEvents()
_lines = osd_lines()
check("全画面早送りOSDに時間",
      (_lines[0], len(_lines),
       _lines[1] if len(_lines) > 1 else "",
       bool(_time_re.match(_lines[1])) if len(_lines) > 1 else False),
      ("早送り 5秒", 2,
       tvp.time_display_text(5000, window.player.duration(), False),
       True))
check("時間付きOSDは2行分の高さ",
      window.osd_label.height() > _normal_osd_h, True)
# 再生・一時停止・ボリュームも時間付き
QTest.keyClick(window, Qt.Key.Key_Space); app.processEvents()
_lines = osd_lines()
check("全画面再生OSDに時間",
      (_lines[0], len(_lines),
       bool(_time_re.match(_lines[1])) if len(_lines) > 1 else False),
      ("再生", 2, True))
QTest.keyClick(window, Qt.Key.Key_Space); app.processEvents()
_lines = osd_lines()
check("全画面一時停止OSDに時間",
      (_lines[0], len(_lines),
       bool(_time_re.match(_lines[1])) if len(_lines) > 1 else False),
      ("一時停止", 2, True))
QTest.keyClick(window, Qt.Key.Key_Up); app.processEvents()
window.audio.setVolume(0)
_lines = osd_lines()
check("全画面ボリュームOSDに時間",
      (_lines[0], len(_lines),
       bool(_time_re.match(_lines[1])) if len(_lines) > 1 else False),
      ("ボリューム：55%", 2, True))
# 表示時間は文字と同じ約2秒。繰り返し操作で延び、一緒に消える
QTest.qWait(1500); app.processEvents()
check("OSDは1.5秒後も表示中", window.osd_label.isVisible(), True)
QTest.keyClick(window, Qt.Key.Key_Down); app.processEvents()
window.audio.setVolume(0)
QTest.qWait(1500); app.processEvents()
check("繰り返し操作でOSD表示が延びる",
      (window.osd_label.isVisible(), osd_lines()[0]),
      (True, "ボリューム：50%"))
QTest.qWait(1200); app.processEvents()
check("OSDは約2秒で時間ごと消える",
      window.osd_label.isVisible(), False)
# 残り時間切替を反映する: 通常画面で時間表示を実クリックして
# 残り時間にし、全画面の巻き戻しOSDが - 付きになること
QTest.keyClick(window, Qt.Key.Key_Escape); app.processEvents()
QTest.mouseClick(window.time_label, Qt.MouseButton.LeftButton)
app.processEvents()
check("時間表示が残り時間に切り替わる",
      (window._time_remaining,
       window.time_label.text().startswith("-")), (True, True))
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
QTest.keyClick(window, Qt.Key.Key_Left); app.processEvents()
_lines = osd_lines()
check("全画面巻き戻しOSDは残り時間表示",
      (_lines[0], len(_lines),
       _lines[1].startswith("-") if len(_lines) > 1 else False,
       bool(_time_re.match(_lines[1])) if len(_lines) > 1 else False),
      ("巻き戻し 5秒", 2, True, True))
# 表示中に全画面を抜けたら文字だけに戻る (通常画面は従来通り)
QTest.keyClick(window, Qt.Key.Key_Escape); app.processEvents()
check("全画面を抜けたらOSDは文字だけ",
      (window._fullscreen, osd_lines()), (False, ["巻き戻し 5秒"]))
# 切替を現在時間へ戻す (設定を元に戻す)
QTest.mouseClick(window.time_label, Qt.MouseButton.LeftButton)
app.processEvents()
check("時間表示を現在時間へ戻す", window._time_remaining, False)
window.audio.setVolume(0)

# v0.1.20: ボタン絵をHVE案Dに統一 (2026-12-25 TDF決定)。
# 中心位置・段構成は案Z3のまま (上の位置照合で確認済み)。
# バルーンは操作名+キーで同種全部、押せない時も出す
_icon_btns = [window.back5_btn, window.back1_btn,
              window.frame_back_btn, window.stop_btn,
              window.frame_fwd_btn, window.fwd1_btn,
              window.fwd5_btn, window.ab_a_btn,
              window.ab_b_btn, window.ab_clear_btn]
check("記号ボタンの種類と小さい数字",
      [(b.kind, b.badge) for b in _icon_btns],
      [("back5", "5"), ("back1", "1"), ("frame_back", "F"),
       ("stop", ""), ("frame_fwd", "F"), ("fwd1", "1"),
       ("fwd5", "5"), ("ab_a", ""), ("ab_b", ""),
       ("ab_clear", "")])
check("バルーンは操作名+キーで同種全部",
      [b.toolTip() for b in window.transport_btns],
      ["5秒戻る (← / Ctrl+←)", "1秒戻る (Shift+←)",
       "1フレーム戻る (,)", window.play_btn.toolTip(),
       "1フレーム進む (.)", "1秒進む (Shift+→)",
       "5秒進む (→ / Ctrl+→)", "停止 (頭に戻る)",
       "ピッチ (再生速度) 1.0x",
       "今の位置をリピートの始点Aにする",
       "今の位置をリピートの終点Bにする",
       "リピート区間を解除する"])
check("再生バルーンにキー",
      window.play_btn.toolTip() in
      ("再生 (スペース)", "一時停止 (スペース)"), True)
check("バルーンは押せない時も出す指定が全部",
      all(b.testAttribute(
          Qt.WidgetAttribute.WA_AlwaysShowToolTips)
          for b in window.transport_btns), True)
# 絵が実際に描かれている (明るい画素・色画素の有無)。
# バッジの小さい数字は右下の黄色画素で見る
def _color_pixels(btn, pred):
    _was = btn.isEnabled()
    btn.setEnabled(True); app.processEvents()
    _img = btn.grab().toImage()
    _n = sum(1 for _y in range(_img.height())
             for _x in range(_img.width())
             if pred(_img.pixelColor(_x, _y)))
    btn.setEnabled(_was)
    return _n
for _name, _btn in [("5S戻し", window.back5_btn),
                    ("1S戻し", window.back1_btn),
                    ("1F戻し", window.frame_back_btn),
                    ("停止■", window.stop_btn),
                    ("1F送り", window.frame_fwd_btn),
                    ("1S送り", window.fwd1_btn),
                    ("5S送り", window.fwd5_btn)]:
    check(_name + "の記号が描かれている",
          _color_pixels(_btn, lambda c: c.lightness() > 200) > 40,
          True)
for _name, _btn in [("5S戻し", window.back5_btn),
                    ("1F送り", window.fwd5_btn)]:
    check(_name + "の小さい数字が描かれている",
          _color_pixels(_btn, lambda c: c.red() > 180
                        and 100 < c.green() < 220
                        and c.blue() < 100) > 3, True)
check("Aのリピート矢印が緑で描かれている",
      _color_pixels(window.ab_a_btn,
                    lambda c: c.green() > 150
                    and c.red() < 150) > 20, True)
check("解除の斜線が赤で描かれている",
      _color_pixels(window.ab_clear_btn,
                    lambda c: c.red() > 180
                    and c.green() < 140) > 10, True)
# ボタン操作を実クリックで全種 (位置が決定的に動くこと)
window.player.pause()
window.player.setPosition(4000); app.processEvents()
time.sleep(0.15); app.processEvents()
QTest.mouseClick(window.fwd1_btn, Qt.MouseButton.LeftButton)
app.processEvents(); time.sleep(0.15); app.processEvents()
check("1S送りボタン実クリック", window.player.position(), 5000)
QTest.mouseClick(window.back1_btn, Qt.MouseButton.LeftButton)
app.processEvents(); time.sleep(0.15); app.processEvents()
check("1S戻しボタン実クリック", window.player.position(), 4000)
QTest.mouseClick(window.fwd5_btn, Qt.MouseButton.LeftButton)
app.processEvents(); time.sleep(0.15); app.processEvents()
check("5S送りボタン実クリック", window.player.position(), 9000)
QTest.mouseClick(window.back5_btn, Qt.MouseButton.LeftButton)
app.processEvents(); time.sleep(0.15); app.processEvents()
check("5S戻しボタン実クリック", window.player.position(), 4000)
QTest.mouseClick(window.frame_fwd_btn, Qt.MouseButton.LeftButton)
app.processEvents(); time.sleep(0.15); app.processEvents()
check("1F送りボタン実クリック", window.player.position(), 4033)
QTest.mouseClick(window.frame_back_btn, Qt.MouseButton.LeftButton)
app.processEvents(); time.sleep(0.15); app.processEvents()
check("1F戻しボタン実クリック", window.player.position(), 4000)
QTest.mouseClick(window.stop_btn, Qt.MouseButton.LeftButton)
app.processEvents(); time.sleep(0.15); app.processEvents()
check("停止ボタン実クリックで頭へ",
      (window.player.position(), window.status_label.text()),
      (0, "停止しました。"))
# 全画面パネルも同じボタン (同じ部品が別窓へ移るだけ)
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
check("全画面パネルも同じ記号ボタン",
      (window._fullscreen,
       window.back5_btn.window() is window.controls_panel,
       window.stop_btn.kind, window.rate_btn.text()),
      (True, True, "stop", "1.0x"))
# 全画面で停止しても全画面のまま (今回の指示に含まれない)
window._mouse_moved(QCursor.pos() + QPoint(80, 80))
app.processEvents()
window.player.setPosition(3000); app.processEvents()
QTest.mouseClick(window.stop_btn, Qt.MouseButton.LeftButton)
app.processEvents(); time.sleep(0.15); app.processEvents()
check("全画面で停止しても全画面のまま",
      (window._fullscreen, window.player.position()), (True, 0))
QTest.keyClick(window, Qt.Key.Key_Escape); app.processEvents()
check("停止確認後に全画面を抜ける", window._fullscreen, False)

# v0.1.20: 全画面で再生終了したら元のサイズ・位置に戻す
# (2026-12-26 TDF命令)。入る前の形を変えて確認する
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.player.pause(); app.processEvents()
window.resize(720, 580); window.move(25, 35); app.processEvents()
_before = (window.x(), window.y(), window.width(), window.height())
window.player.setPosition(window.player.duration() - 400)
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
check("終了確認で全画面に入る", window._fullscreen, True)
window.player.play()
_ended = wait_for(
    lambda: window.player.mediaStatus()
    == QMediaPlayer.MediaStatus.EndOfMedia, 6.0)
app.processEvents(); time.sleep(0.3); app.processEvents()
check("全画面で最後まで再生", _ended, True)
check("全画面終了で通常画面へ戻る", window._fullscreen, False)
check("全画面終了で元のサイズ・位置に戻る",
      (window.x(), window.y(), window.width(), window.height()),
      _before)
check("全画面終了でも終了表示と続き位置消去",
      (window.status_label.text(),
       tvp.resume_lookup(tvp.STORE.get("resume_positions"), VIDEO)),
      ("終了しました。", None))
# 通常画面で終了した場合は従来通り (サイズを変えない)
window.resize(640, 540); window.move(40, 50); app.processEvents()
_before = (window.x(), window.y(), window.width(), window.height())
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.player.pause()
window.resize(640, 540); window.move(40, 50); app.processEvents()
_before = (window.x(), window.y(), window.width(), window.height())
window.player.setPosition(window.player.duration() - 400)
window.player.play()
_ended = wait_for(
    lambda: window.player.mediaStatus()
    == QMediaPlayer.MediaStatus.EndOfMedia, 6.0)
app.processEvents(); time.sleep(0.3); app.processEvents()
check("通常画面で最後まで再生", _ended, True)
check("通常画面終了はサイズ・位置そのまま",
      (window._fullscreen, window.x(), window.y(),
       window.width(), window.height()),
      (False,) + _before)
# A-Bリピート中は終了扱いにならない (全画面のまま繰り返す)
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.player.pause()
window.player.setPosition(1000); app.processEvents()
QTest.mouseClick(window.ab_a_btn, Qt.MouseButton.LeftButton)
window.player.setPosition(2000); app.processEvents()
QTest.mouseClick(window.ab_b_btn, Qt.MouseButton.LeftButton)
app.processEvents()
check("リピート区間設定 (終了確認)",
      (window._ab_a, window._ab_b), (1000, 2000))
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
window.player.setPosition(1800); window.player.play()
_wrapped = wait_for(lambda: window.player.position() < 1500, 5.0)
app.processEvents()
check("全画面リピートは始点へ戻り全画面のまま",
      (_wrapped, window._fullscreen), (True, True))
QTest.mouseClick(window.ab_clear_btn, Qt.MouseButton.LeftButton)
app.processEvents()
check("解除ボタン実クリック (全画面)",
      (window._ab_a, window._ab_b), (None, None))
window.player.pause()
QTest.keyClick(window, Qt.Key.Key_Escape); app.processEvents()
check("リピート確認後に全画面を抜ける", window._fullscreen, False)
window.audio.setVolume(0)

# v0.1.22: 全画面を抜けたら入る前の位置・大きさへ正確に
# 戻ること (2026-12-27 TDF報告「戻ったが飛んだ」+応答なし)。
# 手動で抜ける全経路 (Esc / F11 / Alt+Enter / ダブルクリック)
# と、位置・大きさを変えた複数形、最大化から、で確認する
def _shape():
    return (window.x(), window.y(), window.width(), window.height())

def _set_shape(x, y, w, h):
    window.resize(w, h); window.move(x, y)
    app.processEvents(); time.sleep(0.1); app.processEvents()
    return _shape()

for _i, (_x, _y, _w, _h) in enumerate(
        [(25, 35, 720, 580), (60, 20, 560, 520),
         (10, 60, 640, 560)]):
    _before = _set_shape(_x, _y, _w, _h)
    QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
    QTest.keyClick(window, Qt.Key.Key_Escape)
    app.processEvents(); time.sleep(0.2); app.processEvents()
    check(f"Escで抜けて元の形へ戻る{_i + 1}",
          (window._fullscreen, _shape()), (False, _before))
_before = _set_shape(45, 40, 680, 540)
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
QTest.keyClick(window, Qt.Key.Key_F11)
app.processEvents(); time.sleep(0.2); app.processEvents()
check("F11で抜けて元の形へ戻る",
      (window._fullscreen, _shape()), (False, _before))
_before = _set_shape(35, 55, 600, 530)
QTest.keyClick(window, Qt.Key.Key_Return,
               Qt.KeyboardModifier.AltModifier)
app.processEvents()
check("Alt+Enterで全画面 (復元確認)", window._fullscreen, True)
QTest.keyClick(window, Qt.Key.Key_Return,
               Qt.KeyboardModifier.AltModifier)
app.processEvents(); time.sleep(0.2); app.processEvents()
check("Alt+Enterで抜けて元の形へ戻る",
      (window._fullscreen, _shape()), (False, _before))
_before = _set_shape(50, 30, 700, 570)
window.activateWindow(); app.processEvents()
time.sleep(0.3); app.processEvents()
dblclick_video(); time.sleep(0.2); app.processEvents()
check("ダブルクリックで全画面 (復元確認)",
      window._fullscreen, True)
dblclick_video(); time.sleep(0.3); app.processEvents()
check("ダブルクリックで抜けて元の形へ戻る",
      (window._fullscreen, _shape()), (False, _before))
# 最大化から入ったら最大化へ戻り、通常形も入る前のまま
_before = _set_shape(40, 45, 660, 550)
window.showMaximized(); app.processEvents()
time.sleep(0.1); app.processEvents()
check("最大化できた (復元確認)", window.isMaximized(), True)
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
QTest.keyClick(window, Qt.Key.Key_Escape)
app.processEvents(); time.sleep(0.2); app.processEvents()
check("最大化から全画面→最大化へ戻る",
      (window._fullscreen, window.isMaximized()), (False, True))
window.showNormal(); app.processEvents()
time.sleep(0.1); app.processEvents()
check("最大化を解くと入る前の通常形",
      _shape(), _before)
# まるごと画面外の形へは戻さず、画面内へ寄せる
# (一部はみ出しは寄せない作りだが、offscreenでは窓枠の
# 分だけずれて測れるため、ここでは画面外の分だけ見る)
_before = _set_shape(3000, 3000, 640, 540)
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
QTest.keyClick(window, Qt.Key.Key_Escape)
app.processEvents(); time.sleep(0.2); app.processEvents()
_avail = window.screen().availableGeometry()
check("画面外へは戻さず画面内へ寄せる",
      (window._fullscreen,
       window.frameGeometry().intersects(_avail)),
      (False, True))
# 終了でないのに終了用経路が呼ばれても抜けない
# (一拍の間に再生し直した場合の守り)
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.player.pause(); window.player.setPosition(1000)
app.processEvents()
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
window._exit_fullscreen_after_end(); app.processEvents()
check("終了でなければ全画面のまま", window._fullscreen, True)
QTest.keyClick(window, Qt.Key.Key_Escape); app.processEvents()
# 全画面終了でもう一つの形で戻ること (実再生で最後まで)
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.player.pause()
_before = _set_shape(70, 25, 580, 515)
window.player.setPosition(window.player.duration() - 400)
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
window.player.play()
_ended = wait_for(
    lambda: window.player.mediaStatus()
    == QMediaPlayer.MediaStatus.EndOfMedia, 6.0)
app.processEvents(); time.sleep(0.3); app.processEvents()
check("全画面終了で元の形へ戻る (2つ目の形)",
      (_ended, window._fullscreen, _shape()),
      (True, False, _before))
window.audio.setVolume(0)

# v0.1.23: Home・End・PageUp・PageDown は何もしない
# (2026-12-28 TDF)。シークバー/音量バーにフォーカスが
# あるとスライダー標準動作で先頭・最後尾/音量0・100へ
# 飛んでいた。全フォーカス形で実キー確認
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.player.pause(); window.player.setPosition(4000)
app.processEvents(); time.sleep(0.2); app.processEvents()
for _fname, _focus in (("シークバー", window.seek_slider),
                       ("音量バー", window.volume_slider),
                       ("再生ボタン", window.play_btn),
                       ("停止ボタン", window.transport_btns[7]),
                       ("映像", window.video),
                       ("窓", window)):
    for _kname, _key in (("Home", Qt.Key.Key_Home),
                         ("End", Qt.Key.Key_End),
                         ("PageUp", Qt.Key.Key_PageUp),
                         ("PageDown", Qt.Key.Key_PageDown)):
        window.volume_slider.setValue(50)
        window.player.setPosition(4000)
        app.processEvents()
        _seek_before = window.seek_slider.value()
        _focus.setFocus(); app.processEvents()
        QTest.keyClick(_focus, _key); app.processEvents()
        check(f"{_fname}フォーカスで{_kname}は何もしない",
              (window.seek_slider.value(),
               window.volume_slider.value(),
               abs(window.player.position() - 4000) < 500),
              (_seek_before, 50, True))
        window.audio.setVolume(0)
# 全画面パネルにフォーカスがある時も同じ
QTest.keyClick(window, Qt.Key.Key_F11); app.processEvents()
window.seek_slider.setFocus(); app.processEvents()
_seek_before = window.seek_slider.value()
QTest.keyClick(window.seek_slider, Qt.Key.Key_End)
app.processEvents()
check("全画面でEndは何もしない",
      (window._fullscreen, window.seek_slider.value(),
       window.volume_slider.value()),
      (True, _seek_before, 50))
QTest.keyClick(window, Qt.Key.Key_Escape); app.processEvents()
window.audio.setVolume(0)

# v0.1.24: 終了後の送り戻しで画像が出る (2026-12-30 TDF報告:
# 終了後だけ黒いまま)。全同種 (5秒ボタン/カーソルキー/
# シークバー/1Fボタン/1Fキー) で実操作し、一時停止状態・
# フレーム到着・「終了しました。」消去・続き位置記憶を確認
_frames = []
window.player.videoSink().videoFrameChanged.connect(
    lambda f: _frames.append(1))
def _play_to_end():
    window.set_input(VIDEO)
    wait_for(lambda: window.player.duration() > 0
             and not window._loading)
    window.player.setPosition(window.player.duration() - 300)
    window.player.play()
    ok = wait_for(lambda: window.player.mediaStatus()
                  == QMediaPlayer.MediaStatus.EndOfMedia, 6.0)
    app.processEvents(); time.sleep(0.2); app.processEvents()
    return ok
def _check_after_end_seek(name):
    app.processEvents(); time.sleep(0.4); app.processEvents()
    resume = tvp.resume_lookup(
        tvp.STORE.get("resume_positions"), VIDEO)
    check(name,
          (window.player.playbackState()
           == QMediaPlayer.PlaybackState.PausedState,
           len(_frames) > 0,
           window.status_label.text(),
           resume is not None
           and abs(resume - window.player.position()) < 600),
          (True, True, "", True))
    window.audio.setVolume(0)
for _name, _act in (
        ("終了後5秒戻しボタンで画像が出る",
         lambda: QTest.mouseClick(
             window.back5_btn, Qt.MouseButton.LeftButton)),
        ("終了後左キーで画像が出る",
         lambda: QTest.keyClick(window, Qt.Key.Key_Left)),
        ("終了後1F戻しボタンで画像が出る",
         lambda: QTest.mouseClick(
             window.frame_back_btn, Qt.MouseButton.LeftButton)),
        ("終了後コンマキーで画像が出る",
         lambda: QTest.keyClick(window, Qt.Key.Key_Comma))):
    check(_name + " (前提: 終了)", _play_to_end(), True)
    _frames.clear()
    _act(); app.processEvents()
    _check_after_end_seek(_name)
# シークバーはつまみを実ドラッグする
check("終了後シークバーで画像が出る (前提: 終了)",
      _play_to_end(), True)
_frames.clear()
_slider = window.seek_slider
_handle_x = min(_slider.width() - 10,
                int(_slider.width() * _slider.value() / 1000))
QTest.mousePress(_slider, Qt.MouseButton.LeftButton,
                 Qt.KeyboardModifier.NoModifier,
                 QPoint(_handle_x, _slider.height() // 2))
QTest.mouseMove(_slider, QPoint(_slider.width() // 2,
                                _slider.height() // 2))
QTest.mouseRelease(_slider, Qt.MouseButton.LeftButton,
                   Qt.KeyboardModifier.NoModifier,
                   QPoint(_slider.width() // 2,
                          _slider.height() // 2))
app.processEvents()
_check_after_end_seek("終了後シークバーで画像が出る")
# 終了後に戻してから再生できる
QTest.keyClick(window, Qt.Key.Key_Space)
_playing = wait_for(lambda: window.player.playbackState()
                    == QMediaPlayer.PlaybackState.PlayingState, 3.0)
check("終了後に戻して再生できる", _playing, True)
window.player.pause(); window.audio.setVolume(0)

# v0.1.26: 現在地は菱形・白 (2027-01-02 TDF決定)。
# 印はつまみ中心の移動範囲内 (幅400・つまみ24なら
# 中心は12〜388)、菱形は黒枠なし・全体白で上下の
# 頂点が帯の上下に接触、中心縦線は濃い灰色で形の中
# だけ。白楕円つまみの二重描きが無いことも確認
_seek = tvp.SeekSlider(Qt.Orientation.Horizontal)
_seek.setRange(0, 1000)
_seek.setFixedHeight(32)
_seek.resize(400, 32)
_seek.setStyleSheet(tvp.SEEK_SLIDER_STYLE)
_seek.setEnabled(True)
_seek.show(); app.processEvents()
_seek.set_ab(0, 10000, 10000)
_seek.setValue(500); app.processEvents()
_img = _seek.grab().toImage()
_green_cols = [
    x for x in range(_img.width())
    if sum(1 for y in range(_img.height())
           if _img.pixelColor(x, y).green() > 200
           and _img.pixelColor(x, y).red() < 50
           and 80 < _img.pixelColor(x, y).blue() < 170) > 20]
check("A印が中心移動範囲の左端 (12付近)",
      bool(_green_cols) and abs(min(_green_cols) - 12) <= 4,
      True)
check("B印が中心移動範囲の右端 (388付近)",
      bool(_green_cols) and abs(max(_green_cols) - 388) <= 4,
      True)
_seek.set_ab(None, None, 10000)
for _value, _want_x in ((0, 12), (100, 50), (500, 200),
                        (1000, 388)):
    _seek.setValue(_value); app.processEvents()
    _img = _seek.grab().toImage()
    _cy = _img.height() // 2
    _white = [(x, y) for x in range(_img.width())
              for y in range(_img.height())
              if _img.pixelColor(x, y).red() > 250
              and _img.pixelColor(x, y).green() > 250
              and _img.pixelColor(x, y).blue() > 250]
    _xs = [p[0] for p in _white]; _ys = [p[1] for p in _white]
    # 菱形の横幅は中心±8px (白楕円24px幅が残れば±12)
    check(f"菱形の中心・幅 value={_value}",
          bool(_xs) and abs((min(_xs) + max(_xs)) / 2 - _want_x) <= 2
          and max(_xs) - min(_xs) <= 17, True)
    # 上下の頂点が帯の上下 (中心±10px) に接触。
    # 頂点付近は細く純白にならないので、純白の範囲が
    # 帯の内側で上下に十分広がることで確認
    check(f"菱形の上下 value={_value}",
          bool(_ys) and min(_ys) >= _cy - 11
          and max(_ys) <= _cy + 11
          and max(_ys) - min(_ys) >= 13, True)
    # 中心縦線は濃い灰色
    check(f"菱形の中心線 value={_value}",
          40 < _img.pixelColor(_want_x, _cy).red() < 110, True)
_seek.close()

print("FAILURES:", fails if fails else "none")
sys.exit(1 if fails else 0)
