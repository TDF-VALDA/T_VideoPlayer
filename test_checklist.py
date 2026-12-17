# TVP v0.1.5 仕様チェックリスト追加検証 (offscreen、無音のみ)
import os, sys, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
sys.path.insert(0, "/home/hatch/workspace/tvp-dev")
sys.path.insert(0, "/home/hatch/workspace/common-parts")
import main as tvp
from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent, QKeyEvent, QMouseEvent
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
check("タイトル", window.windowTitle(), "T_VideoPlayer (TVP) v0.1.5")
check("音量50%から", window.volume_slider.value(), 50)
check("速度1.0から", window.playback_rate, 1.0)
check("速度表示", [b.text() for b in window.transport_btns][8], "ピッチ：1.0x ▼")
menus = {a.text(): [x.text() for x in a.menu().actions()] for a in window.menuBar().actions() if a.menu()}
check("メニュー構成", list(menus), ["ファイル", "表示", "設定"])
check("表示メニューは情報のみ(字幕なし)", menus["表示"], ["情報"])
btn_texts = [b.text() for b in window.findChildren(QPushButton)]
check("字幕ボタンなし", any("字幕" in t for t in btn_texts), False)
check("再生列の並び", [b.text() for b in window.transport_btns],
      ["◀ 5S","◀ 1S","◀ 1F","","1F ▶","1S ▶","5S ▶","■ 停止","ピッチ：1.0x ▼","A","B","解除"])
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
# 全画面中スペース (ボタンフォーカス)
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

# --- v0.1.5 レイアウト (横一列か数値で照合) ---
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
# 全画面ボタンがあって、動画なしでも押せる
check("全画面ボタン", window.fullscreen_btn.text(), "全画面")
check("全画面ボタン有効", window.fullscreen_btn.isEnabled(), True)
# 再生ボタンは横一列に合う丸 (64x64)、緑の丸に三角/一時停止印
check("再生ボタン大きさ", (window.play_btn.width(), window.play_btn.height()), (64, 64))
def center(w):
    p = w.mapTo(window, w.rect().center())
    return p.x(), p.y()
px, py = center(window.play_btn)
# 横一列: 停止 | ◀5S ◀1S ◀1F 再生 1F▶ 1S▶ 5S▶ | 全画面
# 中心yが全て同じで、中心xが左から順に並ぶ。再生中心からの差も照合
for name, btn, want in [
    ("停止の位置", window.stop_btn, (-362, 0)),
    ("5S戻しの位置", window.back5_btn, (-256, 0)),
    ("1S戻しの位置", window.back1_btn, (-168, 0)),
    ("1F戻しの位置", window.frame_back_btn, (-80, 0)),
    ("1F送りの位置", window.frame_fwd_btn, (80, 0)),
    ("1S送りの位置", window.fwd1_btn, (168, 0)),
    ("5S送りの位置", window.fwd5_btn, (256, 0)),
    ("全画面の位置", window.fullscreen_btn, (362, 0)),
]:
    cx, cy = center(btn)
    check(name, (cx - px, cy - py), want)
for name, btn, want in [
    ("送りボタン大きさ", window.back5_btn, (80, 46)),
    ("全画面ボタン大きさ", window.fullscreen_btn, (100, 46)),
    ("停止ボタン大きさ", window.stop_btn, (100, 46)),
    ("ピッチボタン大きさ", window.rate_btn, (240, 44)),
    ("Aボタン大きさ", window.ab_a_btn, (64, 44)),
    ("解除ボタン大きさ", window.ab_clear_btn, (92, 44)),
    ("A-B時間大きさ", window.ab_label, (220, 44)),
]:
    check(name, (btn.width(), btn.height()), want)
# 下の段: 左にピッチ、右にA・B・解除・A-B時間。音量は時刻と同じ行
check("ピッチは再生列の下", center(window.rate_btn)[1] > py, True)
check("Aはピッチと同じ段", center(window.ab_a_btn)[1], center(window.rate_btn)[1])
check("BはAの右", center(window.ab_b_btn)[0] > center(window.ab_a_btn)[0], True)
check("解除はBの右", center(window.ab_clear_btn)[0] > center(window.ab_b_btn)[0], True)
check("A-B時間は解除の右・同じ段",
      center(window.ab_label)[0] > center(window.ab_clear_btn)[0]
      and center(window.ab_label)[1] == center(window.rate_btn)[1], True)
check("ピッチはAより左", center(window.rate_btn)[0] < center(window.ab_a_btn)[0], True)
check("音量は時刻と同じ行・再生列の上",
      center(window.volume_slider)[1] == center(window.time_label)[1]
      and center(window.volume_slider)[1] < py, True)
check("最小サイズ", (window.minimumSize().width(),
                      window.minimumSize().height()), (880, 540))
# 狭くしてもボタンが重ならない (最小サイズ)
window.resize(880, 540)
app.processEvents()
rects = []
for b in window.transport_btns + [window.fullscreen_btn,
                                  window.volume_slider, window.ab_label]:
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
# 全画面ボタンで入って、全画面中もボタンで抜けられる
window.fullscreen_btn.click()
app.processEvents()
check("全画面ボタンで全画面", window._fullscreen, True)
check("全画面入直後は非表示", window.controls_panel.isVisible(), False)
window._show_controls()
app.processEvents()
check("全画面コントロール表示", window.controls_panel.isVisible(), True)
window.fullscreen_btn.click()
app.processEvents()
check("全画面ボタンで抜ける", window._fullscreen, False)

print("FAILURES:", fails if fails else "none")
sys.exit(1 if fails else 0)
