# -*- coding: utf-8 -*-
# T_VideoPlayer (TVP) v0.1.20 のテスト。画面なしで判定できる分と、
# offscreen で画面を作って無音テスト動画を再生する分を確認する。
# Linux 上の確認なので、Windows 実機の再生可否は断定しない。
# テスト動画は無音のものだけ使う (音の出るテスト動画禁止)。
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_MEDIA_BACKEND", "ffmpeg")
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
sys.path.insert(0, "/home/hatch/workspace/common-parts")

import main as tvp

failures = []


def check(name, got, want):
    if got != want:
        failures.append("%s: got=%r want=%r" % (name, got, want))
        print("NG", name, "got=", got, "want=", want)
    else:
        print("OK", name)


# 形式判定
with tempfile.TemporaryDirectory() as tmp:
    for ext in tvp.SUPPORTED_EXTS:
        path = os.path.join(tmp, "movie" + ext.upper())
        with open(path, "wb") as f:
            f.write(b"x")
        check("対応形式 " + ext, tvp.video_error(path), None)
    txt = os.path.join(tmp, "memo.txt")
    with open(txt, "wb") as f:
        f.write(b"x")
    err = tvp.video_error(txt)
    check("txtは弾く", err is not None and ".txt" in err, True)
    check("無いファイルは弾く",
          tvp.video_error(os.path.join(tmp, "no.mp4")) is not None, True)

# 続き再生の並び
entries = []
entries = tvp.resume_update(entries, "/tmp/a.mp4", 1000)
entries = tvp.resume_update(entries, "/tmp/b.mp4", 2000)
check("続き位置の参照", tvp.resume_lookup(entries, "/tmp/a.mp4"), 1000)
entries = tvp.resume_update(entries, "/tmp/a.mp4", 3000)
check("続き位置の更新", tvp.resume_lookup(entries, "/tmp/a.mp4"), 3000)
check("更新で後ろへ回る", entries[-1][0], "/tmp/a.mp4")
entries = tvp.resume_remove(entries, "/tmp/a.mp4")
check("続き位置の削除", tvp.resume_lookup(entries, "/tmp/a.mp4"), None)
many = []
for i in range(1005):
    many = tvp.resume_update(many, "/tmp/%04d.mp4" % i, 100)
check("1000本まで", len(many), 1000)
check("古い順に消える", tvp.resume_lookup(many, "/tmp/0000.mp4"), None)
check("新しい分は残る",
      tvp.resume_lookup(many, "/tmp/1004.mp4"), 100)

# A-B区間
check("A設定", tvp.ab_set(None, None, 1000, "A"), (1000, None))
check("B設定", tvp.ab_set(1000, None, 2000, "B"), (1000, 2000))
check("BがAより前なら入れ替え",
      tvp.ab_set(2000, None, 1000, "B"), (1000, 2000))
check("Aを終点より後へ直すと入れ替え",
      tvp.ab_set(1000, 2000, 3000, "A"), (2000, 3000))
check("終点を跨いだら戻る",
      tvp.ab_should_repeat(1000, 2000, 1990, 2010, True), True)
check("区間内では戻らない",
      tvp.ab_should_repeat(1000, 2000, 1500, 1600, True), False)
check("区間外へシークしたら引き戻さない",
      tvp.ab_should_repeat(1000, 2000, 5000, 5100, True), False)
check("一時停止中は戻らない",
      tvp.ab_should_repeat(1000, 2000, 1990, 2010, False), False)
check("未設定では戻らない",
      tvp.ab_should_repeat(None, None, 0, 9999, True), False)

# 時間表示 (2026-12-17 TDF決定): 時分秒、総再生時間は常に出す、
# 残り時間は先頭に -
check("時間表示: 現在時間",
      tvp.time_display_text(754000, 2199000, False),
      "0:12:34 / 0:36:39")
check("時間表示: 残り時間",
      tvp.time_display_text(754000, 2199000, True),
      "-0:24:05 / 0:36:39")
check("時間表示: 動画なし",
      tvp.time_display_text(0, 0, False), "0:00:00 / 0:00:00")
check("時間表示: 残りが負にならない",
      tvp.time_display_text(5000, 3000, True),
      "-0:00:00 / 0:00:03")

# 動画を開いた時の最適サイズ (2026-12-17 TDF決定):
# 原寸+操作部分、画面より大きい動画は比率を保って縮める、
# 小さい動画は最小幅・最小高さが下限
check("最適サイズ: 原寸が収まる",
      tvp.optimal_window_size(640, 360, 1920, 1040, 380),
      (640, 740))
check("最適サイズ: 大きい動画は画面に収まるまで縮める",
      tvp.optimal_window_size(3840, 2160, 1920, 1040, 380),
      (1173, 1040))
check("最適サイズ: 小さい動画は最小幅・原寸+chrome",
      tvp.optimal_window_size(320, 180, 1920, 1040, 380),
      (480, 560))
check("最適サイズ: 横長でも高さが収まる",
      tvp.optimal_window_size(1920, 800, 1280, 720, 380),
      (816, 720))

# 画面 (offscreen) と無音動画の再生
from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QCursor, QDropEvent, QKeyEvent, QMouseEvent
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import mytools_common as mc

app = QApplication(sys.argv)
mc.apply_base_palette(app)
app.setStyleSheet(app.styleSheet() + tvp.SCROLLBAR_STYLE)
window = tvp.MainWindow()
window.resize(1180, 760)
window.show()
app.processEvents()
# テストでは音量を0にする (無音動画だが念のため)
window.audio.setVolume(0)

check("title", window.windowTitle(), "T_VideoPlayer (TVP) v0.1.20")
check("transport labels",
      [b.text() for b in window.transport_btns],
      ["5秒戻る", "1秒戻る", "1フレーム戻る", "",
       "1フレーム進む", "1秒進む", "5秒進む",
       "停止", "1.0x", "A", "B", "解除"])
menus = [a.text() for a in window.menuBar().actions()]
check("menus", menus, ["ファイル", "表示", "設定"])
check("play disabled at start", window.play_btn.isEnabled(), False)

# v0.1.8 案Z3レイアウト: 上段 ◀5S ◀1S 再生 1S▶ 5S▶、
# 2段目 ◀1F 停止 1F▶、下段ピッチ・A・B・解除、解除の右に
# Vol.と音量縦バー、その下中央にA-B時間。全画面ボタンなし。
# 最小幅480px (画面右1/4置き)
def _center(widget):
    point = widget.mapTo(window, widget.rect().center())
    return point.x(), point.y()


check("全画面ボタンなし", hasattr(window, "fullscreen_btn"), False)
_px, _py = _center(window.play_btn)
for _name, _btn, _want in [
    ("5S戻しの位置", window.back5_btn, (-154, 0)),
    ("1S戻しの位置", window.back1_btn, (-82, 0)),
    ("1S送りの位置", window.fwd1_btn, (82, 0)),
    ("5S送りの位置", window.fwd5_btn, (154, 0)),
    ("1F戻しの位置", window.frame_back_btn, (-82, 51)),
    ("停止の位置", window.stop_btn, (0, 51)),
    ("1F送りの位置", window.frame_fwd_btn, (82, 51)),
    ("ピッチの位置", window.rate_btn, (-78, 102)),
]:
    _cx, _cy = _center(_btn)
    check(_name, (_cx - _px, _cy - _py), _want)
check("再生ボタンは52pxの丸",
      (window.play_btn.width(), window.play_btn.height()), (52, 52))
check("ピッチボタン大きさ・▼なし",
      (window.rate_btn.width(), window.rate_btn.height(),
       "▼" in window.rate_btn.text()), (92, 36, False))
check("Vol.表示", window.volume_label.text(), "Vol.")
check("音量バーは縦・高さ71",
      (window.volume_slider.orientation(),
       window.volume_slider.height()),
      (Qt.Orientation.Vertical, 71))
check("Vol.上端=停止上端・バー下端=解除下端",
      (window.volume_label.mapTo(window, window.volume_label.rect().topLeft()).y()
       == window.stop_btn.mapTo(window, window.stop_btn.rect().topLeft()).y()
       and window.volume_slider.mapTo(window, window.volume_slider.rect().bottomLeft()).y()
       == window.ab_clear_btn.mapTo(window, window.ab_clear_btn.rect().bottomLeft()).y()),
      True)
check("A-B時間は下段の下・同じ中心",
      _center(window.ab_label)[1] > _center(window.ab_a_btn)[1]
      and _center(window.ab_label)[0] == _px, True)
check("最小サイズ", (window.minimumSize().width(),
                      window.minimumSize().height()), (480, 495))
window.resize(480, 495)
app.processEvents()
_rects = []
for _b in window.transport_btns + [window.volume_slider,
                                   window.volume_label,
                                   window.ab_label]:
    _tl = _b.mapTo(window, _b.rect().topLeft())
    _rects.append((_tl.x(), _tl.y(),
                   _tl.x() + _b.width(), _tl.y() + _b.height()))
check("最小サイズで重なりなし",
      [(a, c) for i, a in enumerate(_rects) for c in _rects[i + 1:]
       if a[0] < c[2] and c[0] < a[2]
       and a[1] < c[3] and c[1] < a[3]], [])

# v0.1.10 時間表示: シークバーの行の右端、クリックで
# 現在時間と残り時間が切り替わり、状態を保持する
window._time_remaining = False
window._update_time_label(754000, 2199000)
app.processEvents()
_seek_tl = window.seek_slider.mapTo(
    window, window.seek_slider.rect().topLeft())
_time_tl = window.time_label.mapTo(
    window, window.time_label.rect().topLeft())
check("時間表示はシークバーと同じ行の右端",
      (_time_tl.y() == _seek_tl.y()
       and _time_tl.x() > _seek_tl.x() + window.seek_slider.width()
       and _time_tl.x() + window.time_label.width()
       == window.width() - 16), True)
check("時間表示: 現在時間の文字",
      window.time_label.text(), "0:12:34 / 0:36:39")
window.resize(1180, 760)
app.processEvents()


def wait_for(cond, timeout=8.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.05)
    return cond()


VIDEO = "/tmp/tvp-test/silent.mp4"
VIDEO2 = "/tmp/tvp-test/silent.mkv"
# 前回の続き位置を消してから始める
tvp.STORE.set("resume_positions", tvp.resume_remove(
    tvp.STORE.get("resume_positions"), VIDEO))

window.set_input(VIDEO)
loaded = wait_for(lambda: window.player.duration() > 0
                  and not window._loading)
check("読み込み完了", loaded, True)
check("開いたら即再生",
      window.player.playbackState(),
      QMediaPlayer.PlaybackState.PlayingState)
check("尺が取れる", window.player.duration() >= 7000, True)

# 時間表示クリックで現在時間と残り時間が切り替わる (実クリック)
window.player.pause()
window.player.setPosition(2000)
wait_for(lambda: abs(window.player.position() - 2000) < 500)
app.processEvents()
_dur = window.player.duration()
check("時間表示: 再生中の現在時間",
      window.time_label.text(),
      tvp.time_display_text(window.player.position(), _dur, False))
_seek_w = window.seek_slider.width()
QTest.mouseClick(window.time_label, Qt.MouseButton.LeftButton)
app.processEvents()
check("時間表示クリックで残り時間",
      window.time_label.text(),
      tvp.time_display_text(window.player.position(), _dur, True))
check("切り替え状態を保持する設定",
      tvp.STORE.get("time_remaining"), True)
check("切り替えでシークバー幅が跳ねない",
      window.seek_slider.width(), _seek_w)
QTest.mouseClick(window.time_label, Qt.MouseButton.LeftButton)
app.processEvents()
check("もう一度クリックで現在時間",
      window.time_label.text(),
      tvp.time_display_text(window.player.position(), _dur, False))
check("切り替え状態を戻して保持",
      tvp.STORE.get("time_remaining"), False)
window.player.play()
check("動画情報の形式", window._video_info.get("file_format"), "MP4 (isom)")
check("動画情報の解像度",
      (window._video_info.get("width"),
       window._video_info.get("height")), (320, 180))

# 情報の別窓
window.show_video_info()
app.processEvents()
check("情報別窓が開く", window._info_dialog.isVisible(), True)
check("情報別窓の解像度表示",
      window._info_dialog.panel.value_labels["resolution"].text(),
      "320×180")
window._info_dialog.close()

# スペースキーで再生/一時停止。実フォーカス経路で確かめる:
# フォーカスのある部品宛てに押下+解放を送る。
# v0.1.0 のテストは window.keyPressEvent を直接呼んでいて、
# ボタンにフォーカスがあるとスペースがボタンの押下に使われ
# 設定画面が開く不具合を見逃した (2026-12-16 TDF指摘)
from PySide6.QtWidgets import QPushButton as _QPushButton
window.activateWindow()
app.processEvents()


def press_space_real():
    target = app.focusWidget() or window
    for etype in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(target, QKeyEvent(
            etype, Qt.Key.Key_Space,
            Qt.KeyboardModifier.NoModifier))
    app.processEvents()


def settings_dialog_open():
    return any(isinstance(w, tvp.SettingsDialog) and w.isVisible()
               for w in app.topLevelWidgets())


# 設定ボタンは絵に無いので置いていない (v0.1.4)。
# 代わりに停止ボタンにフォーカスがある状態で確かめる
check("設定ボタンなし", any(
    b.text() == "設定"
    for b in window.findChildren(_QPushButton)), False)
window.stop_btn.setFocus()
app.processEvents()
press_space_real()
check("停止ボタンfocusでスペース一時停止",
      window.player.playbackState(),
      QMediaPlayer.PlaybackState.PausedState)
check("スペースで設定画面が開かない", settings_dialog_open(), False)
# 再生ボタンにフォーカス
window.play_btn.setFocus()
app.processEvents()
press_space_real()
check("再生ボタンfocusでスペース再生",
      window.player.playbackState(),
      QMediaPlayer.PlaybackState.PlayingState)
# シークバーにフォーカス
window.seek_slider.setFocus()
app.processEvents()
press_space_real()
check("シークバーfocusでスペース一時停止",
      window.player.playbackState(),
      QMediaPlayer.PlaybackState.PausedState)
# 音量スライダーにフォーカス
window.volume_slider.setFocus()
app.processEvents()
press_space_real()
check("音量focusでスペース再生",
      window.player.playbackState(),
      QMediaPlayer.PlaybackState.PlayingState)
window.player.pause()
app.processEvents()

# A-B設定 (BがAより前なら入れ替え)
window.player.setPosition(3000)
window.set_ab_point("A")
window.player.setPosition(1000)
window.set_ab_point("B")
check("A-B入れ替え", (window._ab_a, window._ab_b), (1000, 3000))
check("A-B時刻表示", "A 0:01.000 - B 0:03.000" in
      window.ab_label.text(), True)

# リピート: 区間内を再生して終点を跨ぐと始点へ戻る
window.player.setPosition(2800)
window._last_position = 2800
window.player.play()
repeated = wait_for(lambda: window.player.position() < 2000, 4.0)
check("終点で始点へ戻る", repeated, True)
window.player.pause()

# 区間外へシークしても設定は残り、引き戻されない
window.seek_slider.setValue(750)  # 約6秒
window._seek_finished()
check("区間外シークで設定維持", (window._ab_a, window._ab_b),
      (1000, 3000))
check("区間外へ移動", window.player.position() >= 5000, True)

# 別の動画を開いたらA-B解除、mkvも再生できる
window.set_input(VIDEO2)
check("別動画でA-B解除", (window._ab_a, window._ab_b), (None, None))
loaded2 = wait_for(lambda: window.player.duration() > 0
                   and not window._loading)
check("mkv読み込み", loaded2, True)
check("mkvの形式表示", window._video_info.get("file_format"), "MKV")
window.player.pause()

# 続き再生: 位置を覚えて開き直すとそこから
window.set_input(VIDEO)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.player.setPosition(6000)
window._save_resume()
saved = tvp.resume_lookup(tvp.STORE.get("resume_positions"), VIDEO)
check("続き位置を覚える", saved is not None and saved >= 5500, True)
window.set_input(VIDEO2)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.set_input(VIDEO)
wait_for(lambda: not window._loading)
# 頭から再生しても届かない位置にいることで判定する
# (旧テストは3000ms判定で、頭からでも3秒で合格していた)
resumed = wait_for(lambda: window.player.position() >= 5500, 2.0)
check("続き位置から再生 (切替経路)", resumed, True)

# 停止で頭に戻り、続き位置が消える
window.stop_playback()
app.processEvents()
check("停止で頭へ", window.player.position(), 0)
check("停止で続き位置が消える",
      tvp.resume_lookup(tvp.STORE.get("resume_positions"), VIDEO), None)

# 複数ドロップは最初の1本だけ
mime = QMimeData()
mime.setUrls([QUrl.fromLocalFile(VIDEO2), QUrl.fromLocalFile(VIDEO)])
center = window.video.rect().center()
pos_in_window = window.video.mapTo(window, center)
event = QDropEvent(
    pos_in_window, Qt.DropAction.CopyAction, mime,
    Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
handled = window._handle_drop(event, pos_in_window)
check("ドロップ受理", handled, True)
check("最初の1本だけ開く", window._input_path, VIDEO2)
wait_for(lambda: window.player.duration() > 0 and not window._loading)
window.player.pause()

# 全画面切替とコントロールの出し入れ
# 実機相当の経路で確かめる: 入った瞬間は非表示、マウス移動
# イベント (映像部品宛て) で表示、止まって3秒で非表示。
# v0.1.0 のテストは「入ったら表示」を正としてしまい、
# _show_controls() を直接呼んでいたため見逃した
window.toggle_fullscreen()
app.processEvents()
check("全画面に入る", window._fullscreen, True)
check("入った瞬間はコントロール非表示",
      window.controls_panel.isVisible(), False)


def send_mouse_move(global_pos):
    local = window.video.mapFromGlobal(global_pos)
    event = QMouseEvent(
        QEvent.Type.MouseMove, QPointF(local), QPointF(global_pos),
        Qt.MouseButton.NoButton, Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier)
    app.sendEvent(window.video, event)
    app.processEvents()


# 位置の変わらない移動イベントでは出ない
send_mouse_move(QCursor.pos())
check("動いていない移動では出ない",
      window.controls_panel.isVisible(), False)
# 実際に動かすと出る
send_mouse_move(QCursor.pos() + QPoint(40, 40))
check("マウス移動で表示", window.controls_panel.isVisible(), True)
check("全画面パネルは別窓・最前面",
      window.controls_panel.isWindow()
      and bool(window.controls_panel.windowFlags()
               & Qt.WindowType.WindowStaysOnTopHint), True)
# 止まって3秒で消える (実時間で確認)
hidden = wait_for(lambda: not window.controls_panel.isVisible(), 5.0)
check("止まって3秒で消える", hidden, True)
# 消えた後、同じ位置の移動イベントでは出直さない
send_mouse_move(QCursor.pos())
check("消えた後は動くまで出ない",
      window.controls_panel.isVisible(), False)
send_mouse_move(QCursor.pos() + QPoint(80, 80))
check("もう一度動かすと再表示",
      window.controls_panel.isVisible(), True)
# Escで全画面を抜ける (終了しない)
window.keyPressEvent(QKeyEvent(
    QEvent.Type.KeyPress, Qt.Key.Key_Escape,
    Qt.KeyboardModifier.NoModifier))
app.processEvents()
check("Escで全画面を抜ける", window._fullscreen, False)
check("通常画面でコントロール表示",
      window.controls_panel.isVisible(), True)

# ダブルクリック判別: 2回押しで再生/一時停止が起きない
state_before = window.player.playbackState()
window._video_pressed()
window._video_pressed()
window._video_double_clicked()
app.processEvents()
time.sleep(0.4)
app.processEvents()
check("ダブルクリックで全画面", window._fullscreen, True)
check("ダブルクリックで再生状態は変わらない",
      window.player.playbackState(), state_before)
window.toggle_fullscreen()
app.processEvents()

# --- v0.1.2: 速度ボタン幅・操作表示 (OSD)・A-Bシークバー表示 ---
# 速度ボタン: 全表記が幅に収まる (実機で「2.0x」の「0」しか
# 見えなかった不具合。文字幅+余白がボタン幅未満かで確かめる)
for rate in tvp.PLAYBACK_RATES:
    window.set_playback_rate(rate)
    app.processEvents()
    text_width = window.rate_btn.fontMetrics().horizontalAdvance(
        window.rate_btn.text())
    check("速度表記が収まる " + window.rate_btn.text(),
          text_width + 24 <= window.rate_btn.width(), True)
window.set_playback_rate(1.0)
app.processEvents()

# OSD: 再生・一時停止・早送り・巻き戻し・ピッチの4種
window.player.pause()
app.processEvents()
window.toggle_play()
check("OSD再生", (window.osd_label.isVisible(),
                   window.osd_label.text()), (True, "再生"))
window.toggle_play()
check("OSD一時停止", window.osd_label.text(), "一時停止")
window.step_seconds(5000)
check("OSD早送り", window.osd_label.text(), "早送り 5秒")
window.step_seconds(-1000)
check("OSD巻き戻し", window.osd_label.text(), "巻き戻し 1秒")
window.set_playback_rate(1.5)
check("OSDピッチ形式", window.osd_label.text(), "ピッチ：1.5x")
window.set_playback_rate(1.0)
# 連続操作では2秒を数え直す: 1.5秒後に操作し直したら、
# さらに1.5秒後もまだ出ていて、その後消える (実時間)
time.sleep(1.5)
app.processEvents()
window.step_seconds(1000)
time.sleep(1.5)
app.processEvents()
check("OSD連続操作で数え直し", window.osd_label.isVisible(), True)
osd_hidden = wait_for(lambda: not window.osd_label.isVisible(), 3.0)
check("OSD約2秒で消える", osd_hidden, True)
# 停止・A/B・音量では出さない (仕様に無い分は増やさない)
window.stop_playback()
app.processEvents()
check("停止ではOSDなし", window.osd_label.isVisible(), False)

# A-Bシークバー表示: 片方だけは印だけ、両方で帯、解除で消える
def green_pixels(widget):
    image = widget.grab().toImage()
    count = 0
    for y in range(image.height()):
        for x in range(image.width()):
            c = image.pixelColor(x, y)
            # A-Bの印の濃い緑だけを数える (進んだ分の緑とは別)
            if c.green() > 180 and c.red() < 60 \
                    and c.green() > c.blue() + 60:
                count += 1
    return count

window.player.setPosition(1000)
window.set_ab_point("A")
app.processEvents()
check("Aだけ印", (window.seek_slider._ab_a_ratio is not None,
                   window.seek_slider._ab_b_ratio), (True, None))
check("A印が描かれる", green_pixels(window.seek_slider) > 0, True)
window.player.setPosition(5000)
window.set_ab_point("B")
app.processEvents()
check("A-B両方", (window.seek_slider._ab_a_ratio is not None,
                   window.seek_slider._ab_b_ratio is not None),
      (True, True))
check("A-B帯が描かれる", green_pixels(window.seek_slider) > 50, True)
window.clear_ab()
app.processEvents()
check("解除で印が消える",
      (window.seek_slider._ab_a_ratio,
       window.seek_slider._ab_b_ratio), (None, None))
check("解除でA-Bの緑が消える", green_pixels(window.seek_slider), 0)

# 全画面でもOSDが出る
window.toggle_fullscreen()
app.processEvents()
window.player.pause()
window.toggle_play()
app.processEvents()
check("全画面でOSD表示", (window._fullscreen,
                           window.osd_label.isVisible(),
                           window.osd_label.text()),
      (True, True, "再生\n" + tvp.time_display_text(
          window._last_position, window.player.duration(),
          window._time_remaining)))
window.toggle_fullscreen()
app.processEvents()
window.player.pause()

# --- v0.1.5: ←→単独で5秒、OSDが実経路で出るか ---
# 内部関数の直接呼び出しではなく、ボタンの実クリックと
# フォーカスのある部品宛てのキー送出で確かめる。
# OSD は映像描画面の後ろに隠れない別窓であること、
# 位置が映像の左上であること、実際に文字が描かれている
# こと (grab の白い画素)、フォーカスを奪わないことまで見る
# (2026-12-17 TDF報告「文字でないけど？」。
#  旧テストは isVisible と文字だけ見ていて、Windows で
#  映像の後ろに隠れることを見逃した)


def settle():
    app.processEvents()
    time.sleep(0.15)
    app.processEvents()


def send_key_real(key, mods=Qt.KeyboardModifier.NoModifier):
    target = app.focusWidget() or window
    for etype in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(target, QKeyEvent(etype, key, mods))
    settle()


window.activateWindow()
window.player.pause()
window.player.setPosition(1000)
settle()
# 5S▶ ボタンの実クリックで早送り OSD
QTest.mouseClick(window.fwd5_btn, Qt.MouseButton.LeftButton)
settle()
check("5Sボタン実クリックで5秒進む", window.player.position(), 6000)
check("ボタン操作でOSD早送り",
      (window.osd_label.isVisible(), window.osd_label.text()),
      (True, "早送り 5秒"))
check("OSDは別窓", window.osd_label.isWindow(), True)
check("OSDは枠なし・最前面・フォーカスを取らない",
      bool(window.osd_label.windowFlags()
           & Qt.WindowType.FramelessWindowHint)
      and bool(window.osd_label.windowFlags()
               & Qt.WindowType.WindowStaysOnTopHint)
      and bool(window.osd_label.windowFlags()
               & Qt.WindowType.WindowDoesNotAcceptFocus)
      and bool(window.osd_label.windowFlags()
               & Qt.WindowType.WindowTransparentForInput), True)
check("OSDの位置は映像の左上",
      window.osd_label.geometry().topLeft(),
      window.video.mapToGlobal(QPoint(16, 16)))
_osd_img = window.osd_label.grab().toImage()
_white = sum(1 for _y in range(_osd_img.height())
             for _x in range(_osd_img.width())
             if _osd_img.pixelColor(_x, _y).red() > 200
             and _osd_img.pixelColor(_x, _y).green() > 200)
check("OSDの文字が実際に描かれている", _white > 50, True)
check("OSDでメイン画面のフォーカスを奪わない",
      window.isActiveWindow(), True)
# ←→単独で5秒 (再生ボタンにフォーカスがある状態で)
window.play_btn.setFocus()
app.processEvents()
check("再生ボタンにフォーカスがある",
      app.focusWidget() is window.play_btn, True)
send_key_real(Qt.Key.Key_Left)
check("←単独で5秒戻る", window.player.position(), 1000)
check("←でOSD巻き戻し", window.osd_label.text(), "巻き戻し 5秒")
send_key_real(Qt.Key.Key_Right)
check("→単独で5秒進む", window.player.position(), 6000)
check("→でOSD早送り", window.osd_label.text(), "早送り 5秒")
send_key_real(Qt.Key.Key_Left, Qt.KeyboardModifier.ShiftModifier)
check("Shift+←で1秒戻る", window.player.position(), 5000)
check("Shift+←でOSD巻き戻し1秒",
      window.osd_label.text(), "巻き戻し 1秒")
send_key_real(Qt.Key.Key_Left, Qt.KeyboardModifier.ControlModifier)
check("Ctrl+←で5秒戻る", window.player.position(), 0)
# コマ送りは , . キーで残る
window.player.setPosition(2000)
settle()
send_key_real(Qt.Key.Key_Period)
check(".で1F進む", window.player.position(), 2033)
send_key_real(Qt.Key.Key_Comma)
check(",で1F戻る", window.player.position(), 2000)
# v0.1.7: カーソルキーはフォーカス位置によらず
# 上下で音量 (5%刻み)、左右で早送り・戻し。
# 音量バーにフォーカスが残っても左右で音量が動かない
window.volume_slider.setValue(50)
settle()
for _focus_name, _focus_widget in [
        ("音量バー", window.volume_slider),
        ("シークバー", window.seek_slider),
        ("ボタン", window.fwd5_btn)]:
    window.activateWindow()
    _focus_widget.setFocus()
    app.processEvents()
    check(_focus_name + "にフォーカス",
          app.focusWidget() is _focus_widget, True)
    window.player.setPosition(1000)
    settle()
    send_key_real(Qt.Key.Key_Right)
    check(_focus_name + "focusで→5秒進む・音量不変",
          (window.player.position(), window.volume_slider.value()),
          (6000, 50))
    send_key_real(Qt.Key.Key_Up)
    check(_focus_name + "focusで↑音量55%+OSD",
          (window.volume_slider.value(), window.osd_label.text(),
           window.osd_label.isVisible()),
          (55, "ボリューム：55%", True))
    send_key_real(Qt.Key.Key_Down)
    check(_focus_name + "focusで↓音量50%+OSD",
          (window.volume_slider.value(), window.osd_label.text()),
          (50, "ボリューム：50%"))
# 画面クリック後 (フォーカスが音量バーに残った形) でも同じ
window.volume_slider.setFocus()
app.processEvents()
window.player.setPosition(1000)
settle()
send_key_real(Qt.Key.Key_Left)
check("音量バーfocus残りで←5秒戻る・音量不変",
      (window.player.position(), window.volume_slider.value()),
      (0, 50))
# 音量の端 (0と100) でもOSDは今の値を出す
window.volume_slider.setValue(100)
settle()
send_key_real(Qt.Key.Key_Up)
check("音量100%で↑しても100%+OSD",
      (window.volume_slider.value(), window.osd_label.text()),
      (100, "ボリューム：100%"))
window.volume_slider.setValue(0)
settle()
send_key_real(Qt.Key.Key_Down)
check("音量0%で↓しても0%+OSD",
      (window.volume_slider.value(), window.osd_label.text()),
      (0, "ボリューム：0%"))
window.volume_slider.setValue(50)
window.player.setPosition(2000)
settle()
# v0.1.7: 動画を開いたら最適サイズに拡大する。
# 小さい動画 (320x180) は最小幅480のまま
window.player.pause()
window.move(5, 5)
app.processEvents()
_chrome = window.height() - window.video.height()
window.set_input("/tmp/tvp-test/silent.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
check("小さい動画は最小幅のまま",
      (window.width(), window.height()), (480, 495))
# 中くらいの動画 (640x360) は原寸+操作部分の高さ
window.set_input("/tmp/tvp-test/silent-medium.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
check("中くらいの動画は原寸+操作部分",
      (window.width(), window.height()), (640, _chrome + 360))
# 右上に置いた状態で開くと、右上基準で左下へ広がり
# 画面外にはみ出さない (2026-12-17 TDF決定)
_avail = window.screen().availableGeometry()
window.set_input("/tmp/tvp-test/silent.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
_frame = window.frameGeometry()
window.move(_avail.x() + _avail.width() - _frame.width()
            + (window.x() - _frame.x()),
            _avail.y() + (window.y() - _frame.y()))
app.processEvents()
_right_top = (window.frameGeometry().x()
              + window.frameGeometry().width(),
              window.frameGeometry().y())
window.set_input("/tmp/tvp-test/silent-medium.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
check("右上基準で左へ広がる (右端・上端不変)",
      (window.frameGeometry().x()
       + window.frameGeometry().width(),
       window.frameGeometry().y()), _right_top)
check("右上から広がっても画面内",
      window.frameGeometry().x() >= _avail.x()
      and window.frameGeometry().y() >= _avail.y(), True)
# 大きい動画 (1920x1080) は画面に収まるまで縮める
window.set_input("/tmp/tvp-test/silent-large.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
check("大きい動画は画面に収まる",
      window.frameGeometry().width() <= _avail.width()
      and window.frameGeometry().height() <= _avail.height(),
      True)
check("大きい動画は原寸より縮む", window.width() < 1920, True)
check("大きい動画は比率を保つ",
      abs(window.width() / max(1, window.height() - _chrome)
          - 16 / 9) < 0.02, True)
check("大きい動画でも右端・上端不変で画面内",
      (window.frameGeometry().x()
       + window.frameGeometry().width(),
       window.frameGeometry().y()) == _right_top
      and window.frameGeometry().x() >= _avail.x()
      and window.frameGeometry().y() >= _avail.y(), True)
# 左上に置いた場合は逆に、左端・上端基準で右下へ広がる
window.set_input("/tmp/tvp-test/silent.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
_frame = window.frameGeometry()
window.move(_avail.x() + (window.x() - _frame.x()),
            _avail.y() + (window.y() - _frame.y()))
app.processEvents()
_left_top = (window.frameGeometry().x(),
             window.frameGeometry().y())
window.set_input("/tmp/tvp-test/silent-medium.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
check("左上基準で右へ広がる (左端・上端不変)",
      (window.frameGeometry().x(), window.frameGeometry().y()),
      _left_top)
# 左下に置いた場合は左端・下端基準で右上へ広がる
window.set_input("/tmp/tvp-test/silent.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
_frame = window.frameGeometry()
window.move(_avail.x() + (window.x() - _frame.x()),
            _avail.y() + _avail.height() - _frame.height()
            + (window.y() - _frame.y()))
app.processEvents()
_left_bottom = (window.frameGeometry().x(),
                window.frameGeometry().y()
                + window.frameGeometry().height())
window.set_input("/tmp/tvp-test/silent-medium.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
check("左下基準で右上へ広がる (左端・下端不変)",
      (window.frameGeometry().x(),
       window.frameGeometry().y()
       + window.frameGeometry().height()), _left_bottom)
check("左下から広がっても画面内",
      window.frameGeometry().y() >= _avail.y(), True)
# 最大化中は勝手に変えない
window.showMaximized()
app.processEvents()
_max_size = (window.width(), window.height())
window.set_input("/tmp/tvp-test/silent-medium.mp4")
wait_for(lambda: window.player.duration() > 0
         and not window._loading)
settle()
window.player.pause()
check("最大化中はサイズを変えない",
      (window.width(), window.height()), _max_size)
window.showNormal()
window.resize(900, 700)
window.activateWindow()
app.processEvents()
# スペース (ボタンフォーカス) で再生/一時停止 OSD
window.play_btn.setFocus()
app.processEvents()
check("スペース前に再生ボタンへフォーカス",
      app.focusWidget() is window.play_btn, True)
send_key_real(Qt.Key.Key_Space)
check("スペースで再生+OSD",
      (window.player.playbackState(), window.osd_label.text(),
       window.osd_label.isVisible()),
      (QMediaPlayer.PlaybackState.PlayingState, "再生", True))
send_key_real(Qt.Key.Key_Space)
check("スペースで一時停止+OSD",
      (window.player.playbackState(), window.osd_label.text()),
      (QMediaPlayer.PlaybackState.PausedState, "一時停止"))
check("スペースで設定画面が開かない (v0.1.5でも)",
      settings_dialog_open(), False)
# 再生ボタンの実クリックでも OSD
QTest.mouseClick(window.play_btn, Qt.MouseButton.LeftButton)
settle()
check("再生ボタン実クリック+OSD",
      (window.player.playbackState(), window.osd_label.text(),
       window.osd_label.isVisible()),
      (QMediaPlayer.PlaybackState.PlayingState, "再生", True))
QTest.mouseClick(window.play_btn, Qt.MouseButton.LeftButton)
settle()
check("一時停止ボタン実クリック+OSD",
      (window.player.playbackState(), window.osd_label.text()),
      (QMediaPlayer.PlaybackState.PausedState, "一時停止"))
# 全画面中: コントロール表示 (実マウス移動) と ←→・スペース OSD
window.player.setPosition(1000)
settle()
send_key_real(Qt.Key.Key_F11)
settle()
check("F11で全画面", window._fullscreen, True)
check("全画面入直後はコントロール非表示",
      window.controls_panel.isVisible(), False)
check("全画面コントロールはネイティブ窓",
      window.controls_panel.testAttribute(
          Qt.WidgetAttribute.WA_NativeWindow), True)
send_mouse_move(QCursor.pos() + QPoint(120, 120))
check("全画面でマウス移動でコントロール表示",
      window.controls_panel.isVisible(), True)
window.activateWindow()
window.play_btn.setFocus()
app.processEvents()
send_key_real(Qt.Key.Key_Right)
check("全画面で→5秒+OSD",
      (window.player.position(), window.osd_label.isVisible(),
       window.osd_label.text()),
      (6000, True, "早送り 5秒\n" + tvp.time_display_text(
          6000, window.player.duration(),
          window._time_remaining)))
check("全画面でOSDの位置は映像の左上",
      window.osd_label.geometry().topLeft(),
      window.video.mapToGlobal(QPoint(16, 16)))
send_key_real(Qt.Key.Key_Space)
check("全画面でスペース再生+OSD",
      (window.player.playbackState(),
       window.osd_label.text().split("\n")[0],
       len(window.osd_label.text().split("\n"))),
      (QMediaPlayer.PlaybackState.PlayingState, "再生", 2))
send_key_real(Qt.Key.Key_Space)
window.player.pause()
send_key_real(Qt.Key.Key_Escape)
settle()
check("Escで全画面を抜ける", window._fullscreen, False)

window.close()
app.processEvents()

print()
if failures:
    print("FAILURES:", len(failures))
    for f in failures:
        print(" -", f)
    sys.exit(1)
print("ALL OK")
