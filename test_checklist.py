# TVP v0.1.2 仕様チェックリスト追加検証 (offscreen、無音のみ)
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
check("タイトル", window.windowTitle(), "T_VideoPlayer (TVP) v0.1.2")
check("音量50%から", window.volume_slider.value(), 50)
check("速度1.0から", window.playback_rate, 1.0)
check("速度表示", [b.text() for b in window.transport_btns][5], "1.0x ▼")
menus = {a.text(): [x.text() for x in a.menu().actions()] for a in window.menuBar().actions() if a.menu()}
check("メニュー構成", list(menus), ["ファイル", "表示", "設定"])
check("表示メニューは情報のみ(字幕なし)", menus["表示"], ["情報"])
btn_texts = [b.text() for b in window.findChildren(QPushButton)]
check("字幕ボタンなし", any("字幕" in t for t in btn_texts), False)
check("再生列の並び", [b.text() for b in window.transport_btns],
      ["◀ 5S","◀ 1S","◀ 1F","再生","停止","1.0x ▼","1F ▶","1S ▶","5S ▶","A","B","解除"])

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
print("FAILURES:", fails if fails else "none")
sys.exit(1 if fails else 0)
