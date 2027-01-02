# -*- coding: utf-8 -*-
# T_VideoPlayer (TVP) v0.1.25
#
# 動画プレイヤー T_VideoPlayer の最初の形です。
# HyperVideoEditor (HVE) v0.1.10 のプレイヤー部分を土台に、
# 編集用の余白 (左の情報パネル・右と下の仮置き) を無くし、
# 映像をウィンドウいっぱいに広げた「見るための」アプリです
# (2026-12-16、TDF決定)。
#
# HVE との違い:
# - 開く・ドロップしたら即再生する (HVE は編集ソフトなので
#   一時停止で開く。プレイヤーは即再生、2026-12-16 TDF)
# - 同じ動画は前の位置から続き再生する (パスで1000本まで)
# - A・B・解除ボタンで指定区間を無限リピートする
# - 停止ボタンがある (止めて頭に戻り、続き位置を消す)
# - 動画情報は常時表示せず、表示＞情報 で別窓に出す
# - MP4 以外 (mkv、webm 等) も再生できる
# - 全画面表示がある (ダブルクリック / Alt+Enter / F11)。
#   全画面ではボタンとシークバーが消え、マウスを動かした
#   時だけ下に出て、止まって3秒で消える。マウスカーソルも
#   止まって3秒で消え、動かすと出る (2026-12-20 TDF命令)
# - 字幕はまだ出さない (見た目が HVE 側で決まるまで)
#
# 見た目や作法は兄弟アプリと家族共通部品 (mytools_common) に
# 揃えています。再生は QtMultimedia (QMediaPlayer +
# QVideoWidget) を使います。共用置き場の Python には
# QtMultimedia が入っていないため、同梱 python フォルダ側の
# PySide6 に足した分を読みに行きます
# (_enable_bundled_multimedia 参照)。

import getpass
import json
import os
import struct
import sys
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _enable_bundled_multimedia():
    """同梱 python の PySide6 に足した QtMultimedia を読めるようにする。

    ランチャーは共用置き場の Python を先に探すが、そちらには
    QtMultimedia (PySide6-Addons 側) が入っていない。そこで
    アプリの隣の python フォルダにある PySide6 を、読み込み先の
    後ろへ足しておく。共用側に将来入れば、そちらが先に使われる。
    """
    local_pyside = os.path.join(
        BASE_DIR, "python", "Lib", "site-packages", "PySide6")
    if not os.path.isdir(local_pyside):
        return
    try:
        import PySide6
    except ImportError:
        return
    if local_pyside not in list(PySide6.__path__):
        PySide6.__path__.append(local_pyside)
    if sys.platform == "win32":
        # Qt6Multimedia.dll や ffmpeg 系 DLL の置き場所を伝える
        try:
            os.add_dll_directory(local_pyside)
        except (AttributeError, OSError):
            pass
        os.environ["PATH"] = (local_pyside + os.pathsep
                              + os.environ.get("PATH", ""))


_enable_bundled_multimedia()

from PySide6.QtCore import (
    QEvent, QPoint, QPointF, QRect, QRectF, Qt, QTimer, QUrl)
from PySide6.QtGui import (
    QColor, QCursor, QFont, QGuiApplication, QPainter, QPen,
    QPolygonF)
from PySide6.QtMultimedia import QAudioOutput, QMediaMetaData, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QLabel,
    QMenu,
    QMenuBar,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QStyle,
    QStyleFactory,
    QStyleOptionSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import mytools_common as mc

APP_NAME = "T_VideoPlayer (TVP)"
VERSION = "0.1.26"
BUILD_DATE = "2027-01-02"
DEFAULT_FONT_SIZE = 14
# 音量は前回値を覚えて次回起動時もその値で始める
# (2026-12-20 TDF命令)。初回・保存が無い時は50%
DEFAULT_VOLUME = 50
# 再生速度の選択肢。起動中は保持し、再起動で1.0に戻す
# (2026-12-15 TDF指示)。ピッチ補正は有効にする
PLAYBACK_RATES = (0.25, 0.5, 1.0, 1.25, 1.5, 1.75, 2.0)
DEFAULT_PLAYBACK_RATE = 1.0
# ボタンの絵はHVE案Dに統一 (2026-12-25 TDF決定)。
# 記号ボタンは42px幅、ピッチは一番長い表示が入る92px
ICON_BUTTON_WIDTH = 42
RATE_BUTTON_WIDTH = 92


def format_playback_rate(rate):
    """速度表示 (1.0x の形)。"""
    text = "%g" % rate
    if "." not in text:
        text += ".0"
    return text + "x"

SETTINGS_PATH = os.path.join(BASE_DIR, "settings.json")
ICON_PNG_PATH = os.path.join(BASE_DIR, "tvp_icon.png")
# 受け付ける動画の拡張子 (2026-12-16 TDF決定)
SUPPORTED_EXTS = (".mp4", ".m4v", ".mov", ".mkv", ".webm",
                  ".avi", ".wmv", ".mpg", ".mpeg", ".ts")
# 箱 (ボックス) を読んで情報を取れる形式
BOX_FORMAT_EXTS = (".mp4", ".m4v", ".mov")
# 続き再生を覚える本数。超えたら古い順に消す (2026-12-16)
RESUME_LIMIT = 1000

# スクロールバーは家族統一 (2026-12-05色味、2026-12-12端ボタン)。
# 端に▲▼◀▶ボタンを付け、縦は1行ずつ、横は1列分跳ばず
# ピクセル単位で約30pxずつ動かす (兄弟共通ルール)。
SCROLL_H_STEP_PX = 30
_SCROLL_ARROWS = {
    "up": "iVBORw0KGgoAAAANSUhEUgAAAAsAAAALCAYAAACprHcmAAAAMUlEQVR4nGNgoCu4c+fOf2ziTLgUYtOAoRgfQFGMbho6nwmXBDZx0p2By1RCtlIPAACGLiA4TfKooAAAAABJRU5ErkJggg==",
    "down": "iVBORw0KGgoAAAANSUhEUgAAAAsAAAALCAYAAACprHcmAAAAPUlEQVR4nGNgoBVgZGBgYLhz585/QgpVVFQYmWAMQgoZGBgYmEhxBlwxLtORxZlwSWDjk+QMrICY0KEuAABrDQotiJqn/QAAAABJRU5ErkJggg==",
    "left": "iVBORw0KGgoAAAANSUhEUgAAAAsAAAALCAYAAACprHcmAAAARElEQVR4nGNgoCa4c+fOfxibiViFDAwMDCzEKMJpMi6FKCbjU4RhsoqKCqOKigojUYqRNRGyASu4c+fOf2Kch6KBLJsAMy8d8Cw1lZgAAAAASUVORK5CYII=",
    "right": "iVBORw0KGgoAAAANSUhEUgAAAAsAAAALCAYAAACprHcmAAAAQElEQVR4nGNgIAfcuXPnPyE1TKRoYEIXuHPnzn9cmjAU47MFp2JstrDgU6yiosJIlMnoCrGajE0RVvcRVEQKAACwwh3yiTSuWQAAAABJRU5ErkJggg==",
}


def _scroll_arrow_paths():
    """矢印PNGを一時フォルダへ書き出し、パス辞書を返す。"""
    import base64
    import tempfile
    folder = os.path.join(tempfile.gettempdir(), "mytools_scroll_arrows")
    os.makedirs(folder, exist_ok=True)
    paths = {}
    for name, data in _SCROLL_ARROWS.items():
        path = os.path.join(folder, "arrow_%s.png" % name)
        if not os.path.exists(path):
            with open(path, "wb") as f:
                f.write(base64.b64decode(data))
        paths[name] = path.replace(chr(92), "/")
    return paths


def scrollbar_style():
    """端ボタン付きスクロールバーのスタイルシートを返す。"""
    p = _scroll_arrow_paths()
    return """
QScrollBar:vertical {
    background: #1e1e1e; width: 16px; margin: 16px 0 16px 0;
}
QScrollBar::handle:vertical {
    background: #8a8a8a; min-height: 30px; border-radius: 6px;
}
QScrollBar::handle:vertical:hover { background: #aaaaaa; }
QScrollBar::sub-line:vertical, QScrollBar::add-line:vertical {
    background: #3a3a3a; height: 16px; width: 16px;
    subcontrol-origin: margin;
}
QScrollBar::sub-line:vertical { subcontrol-position: top; }
QScrollBar::add-line:vertical { subcontrol-position: bottom; }
QScrollBar::sub-line:vertical:hover,
QScrollBar::add-line:vertical:hover { background: #555555; }
QScrollBar::up-arrow:vertical { image: url(%(up)s); width: 11px; height: 11px; }
QScrollBar::down-arrow:vertical { image: url(%(down)s); width: 11px; height: 11px; }
QScrollBar:horizontal {
    background: #1e1e1e; height: 16px; margin: 0 16px 0 16px;
}
QScrollBar::handle:horizontal {
    background: #8a8a8a; min-width: 30px; border-radius: 6px;
}
QScrollBar::handle:horizontal:hover { background: #aaaaaa; }
QScrollBar::sub-line:horizontal, QScrollBar::add-line:horizontal {
    background: #3a3a3a; width: 16px; height: 16px;
    subcontrol-origin: margin;
}
QScrollBar::sub-line:horizontal { subcontrol-position: left; }
QScrollBar::add-line:horizontal { subcontrol-position: right; }
QScrollBar::sub-line:horizontal:hover,
QScrollBar::add-line:horizontal:hover { background: #555555; }
QScrollBar::left-arrow:horizontal { image: url(%(left)s); width: 11px; height: 11px; }
QScrollBar::right-arrow:horizontal { image: url(%(right)s); width: 11px; height: 11px; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
""" % p


def apply_scroll_steps(widget):
    """一覧・テキスト欄の端ボタン動き量を家族共通にそろえる。

    縦は1行ずつ (部品の行単位)、横は約30pxずつ。
    """
    vbar = widget.verticalScrollBar()
    if vbar is not None:
        vbar.setSingleStep(1)
    hbar = widget.horizontalScrollBar()
    if hbar is not None:
        hbar.setSingleStep(SCROLL_H_STEP_PX)


SCROLLBAR_STYLE = scrollbar_style()

STORE = mc.Store(SETTINGS_PATH, {
    "font_size": DEFAULT_FONT_SIZE,
    "last_input_dir": "",
    # 続き再生の位置 ([パス, ミリ秒] の並び。古い順)
    "resume_positions": [],
    # 時間表示は現在時間か残り時間か (クリックで切替、
    # 次回起動時も保持する。2026-12-17 TDF決定)
    "time_remaining": False,
    # 音量は前回値を保持する (2026-12-20 TDF命令)。
    # 初回・保存が無い時は50%
    "volume": DEFAULT_VOLUME,
})
mc.bind_store(STORE)

# メニューバーの文字サイズについて (2026-12-19 兄弟会議室経由
# TDF指示、兄弟全員チェック): HTE でフォントサイズ設定が
# メニューバーへ均一に効かず、非選択時は小さく、マウスを
# 合わせると大きくなる症状が出た。AL の実機確認では、
# QMenuBar へのスタイルシート指定 (font-size) は Windows
# 実機で無効で、Windows 標準スタイルがメニューバーの文字を
# システムの小さいフォントで描くことが原因だった。
# 直し方は家族共通部品の style_menubar (メニューバーと
# メニューだけ Fusion スタイルにしてフォントを明示する)。
# 共通部品の apply_font_size と add_standard_menus から
# 呼ばれる。TVP 側では、文字サイズ追随を妨げる疑いのある
# QMenuBar へのスタイルシート指定を外した (HTE v1.2.16 と
# 同じ形。指定なしで追随する RRM/PS と同じ)。
# 共通部品が古い場合 (style_menubar が無い) は、同じことを
# ここで行う


def _style_menus_fusion():
    """共通部品に style_menubar が無い場合の代わり。
    メニューバーとメニューだけ Fusion スタイルにし、
    フォントを明示する (共通部品 style_menubar と同じ作り)。"""
    app = QApplication.instance()
    if app is None:
        return
    for top in app.topLevelWidgets():
        for bar in top.findChildren(QMenuBar):
            style = QStyleFactory.create("Fusion")
            style.setParent(bar)
            targets = [bar]
            for action in bar.actions():
                if action.menu() is not None:
                    targets.append(action.menu())
            for w in targets:
                w.setStyle(style)
                w.setFont(app.font())
def apply_font_size(size):
    """文字の大きさを全体へ付け直す。家族共通部品の付け直しで
    メニューバーとメニューも Fusion スタイル＋フォント明示に
    なる (共通部品が新しい場合)。古い共通部品では代わりに
    ここで同じことをする。表示メニューのように標準メニューの
    後から足したメニューも、ここで拾われる。
    ピッチ選択メニューのようなメニューバー以外のメニューは
    共通部品の対象外なので、ここで同じく Fusion にする。"""
    mc.apply_font_size(size)
    if not hasattr(mc, "style_menubar"):
        _style_menus_fusion()
        return
    app = QApplication.instance()
    if app is None:
        return
    for top in app.topLevelWidgets():
        for menu in top.findChildren(QMenu):
            style = QStyleFactory.create("Fusion")
            style.setParent(menu)
            menu.setStyle(style)
            menu.setFont(app.font())


# ----------------------------------------------------------------------
# 画面とは独立した小さな判定 (テスト対象)
# ----------------------------------------------------------------------

def format_time(ms):
    """ミリ秒を 0:00 / 1:23:45 の形にする。負の値は 0:00。"""
    total = max(0, int(ms)) // 1000
    hours, rest = divmod(total, 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return "%d:%02d:%02d" % (hours, minutes, seconds)
    return "%d:%02d" % (minutes, seconds)


DEFAULT_FPS = 30.0


def frame_step_ms(fps):
    """1フレーム分の時間をミリ秒で返す。

    fps が取れない・おかしい場合は 30fps 換算 (約33ミリ秒) にする。
    """
    try:
        fps = float(fps)
    except (TypeError, ValueError):
        fps = 0.0
    if fps <= 0 or fps > 1000:
        fps = DEFAULT_FPS
    return max(1, int(round(1000.0 / fps)))


def frame_step_target(position, duration, fps, direction):
    """コマ送り先の時刻 (ミリ秒)。direction は +1 (進む) / -1 (戻る)。

    先頭より前、末尾より後へは行かない。
    """
    target = int(position) + (1 if direction >= 0 else -1) * frame_step_ms(fps)
    target = max(0, target)
    if duration and int(duration) > 0:
        target = min(target, int(duration))
    return target


def seek_target(position, duration, delta_ms):
    """秒移動先の時刻 (ミリ秒)。先頭・末尾を超えない。"""
    target = int(position) + int(delta_ms)
    target = max(0, target)
    if duration and int(duration) > 0:
        target = min(target, int(duration))
    return target


def format_time_ms(ms):
    """現在時刻用。コマ送りが見えるようミリ秒まで出す (0:01.234)。"""
    ms = max(0, int(ms))
    return "%s.%03d" % (format_time(ms), ms % 1000)


def format_time_hms(ms):
    """ミリ秒を時分秒 0:00:00 の形にする。負の値は 0:00:00。"""
    total = max(0, int(ms)) // 1000
    hours, rest = divmod(total, 3600)
    minutes, seconds = divmod(rest, 60)
    return "%d:%02d:%02d" % (hours, minutes, seconds)


def time_display_text(position, duration, remaining):
    """再生時間表示の文字 (2026-12-17 TDF決定)。

    現在時間は「0:12:34 / 0:36:39」、残り時間は
    「-0:24:05 / 0:36:39」。総再生時間は常に出す。
    """
    position = max(0, int(position))
    duration = max(0, int(duration))
    if remaining:
        left = "-"
        value = max(0, duration - position)
    else:
        left = ""
        value = position
    return "%s%s / %s" % (
        left, format_time_hms(value), format_time_hms(duration))


def video_error(path):
    """動画として開けない理由を返す。開ける形なら None。

    中身のコーデックまではここでは見ない (再生側のエラーで知らせる)。
    """
    if not path:
        return "ファイルが指定されていません。"
    if not os.path.isfile(path):
        return "ファイルが見つかりません。\n" + path
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTS:
        return ("対応していない形式です。\n%s\n拡張子が %s です。\n"
                "対応形式: %s"
                % (path, ext or "(なし)",
                   "、".join(e[1:] for e in SUPPORTED_EXTS)))
    return None


# ----------------------------------------------------------------------
# 続き再生とA-Bリピートの判定 (画面とは独立。テスト対象)
# ----------------------------------------------------------------------

def _resume_key(path):
    """続き位置の照合キー (パスの表記ゆれをそろえる)。"""
    return os.path.normcase(os.path.abspath(path)) if path else ""


def resume_lookup(entries, path):
    """覚えた続き位置 (ミリ秒) を返す。無ければ None。"""
    key = _resume_key(path)
    for entry in entries or []:
        if len(entry) == 2 and _resume_key(entry[0]) == key:
            try:
                ms = int(entry[1])
            except (TypeError, ValueError):
                return None
            return ms if ms > 0 else None
    return None


def resume_update(entries, path, ms, limit=RESUME_LIMIT):
    """続き位置を覚えた新しい並びを返す (古い順、最大 limit 本)。

    同じパスは新しい位置に置き換えて一番後ろへ回す。
    ms が 0 以下なら覚えず、そのパスの記録を消す。
    """
    key = _resume_key(path)
    rest = [list(e) for e in (entries or [])
            if len(e) == 2 and _resume_key(e[0]) != key]
    if ms and int(ms) > 0:
        rest.append([os.path.abspath(path), int(ms)])
    return rest[-limit:] if limit else rest


def resume_remove(entries, path):
    """そのパスの続き位置を消した並びを返す。"""
    return resume_update(entries, path, 0)


def ab_set(a_ms, b_ms, position, which):
    """A / B ボタンで区間を設定した (始点, 終点) を返す。

    which は "A" か "B"。終点が始点より前になったら入れ替えて
    区間にする (2026-12-16 TDF決定)。
    """
    position = max(0, int(position))
    if which == "A":
        a_ms = position
    else:
        b_ms = position
    if a_ms is not None and b_ms is not None and b_ms < a_ms:
        a_ms, b_ms = b_ms, a_ms
    return a_ms, b_ms


def ab_should_repeat(a_ms, b_ms, last_position, position, playing):
    """終点を過ぎたので始点へ戻すべきかを返す。

    区間の中を再生していて終点を跨いだ時だけ True。区間の外へ
    シークした場合は跨いだことにならない (last_position が
    区間外にある) ので引き戻さない (2026-12-16 TDF決定)。
    """
    if a_ms is None or b_ms is None or not playing:
        return False
    return last_position < b_ms <= position


# ----------------------------------------------------------------------
# 動画の基本情報 (表示＞情報 の別窓に出す。2026-12-16 TDF決定)
#
# QtMultimedia のメタデータだけではチャンネル数やサンプルレート等
# が取れないため、MP4 の箱 (ボックス) を直接読んで取る。取れない
# 項目は None のままにし、表示は「-」にする (推測で埋めない)。
# ----------------------------------------------------------------------

VIDEO_INFO_ITEMS = [
    ("file_format", "ファイル形式"),
    ("duration", "長さ"),
    ("resolution", "解像度"),
    ("frame_rate", "フレーム率"),
    ("video_codec", "映像コーデック"),
    ("video_bitrate", "映像ビットレート"),
    ("total_bitrate", "総ビットレート"),
    ("audio_codec", "音声コーデック"),
    ("audio_bitrate", "音声ビットレート"),
    ("channels", "チャンネル"),
    ("sample_rate", "サンプルレート"),
    ("file_size", "ファイルサイズ"),
]

_CODEC_NAMES = {
    "avc1": "H.264 (avc1)",
    "avc3": "H.264 (avc3)",
    "hev1": "H.265 (hev1)",
    "hvc1": "H.265 (hvc1)",
    "mp4v": "MPEG-4 (mp4v)",
    "av01": "AV1 (av01)",
    "vp09": "VP9 (vp09)",
    "vp08": "VP8 (vp08)",
    "mp4a": "MPEG-4 Audio (mp4a)",
    "ac-3": "Dolby Digital (ac-3)",
    "ec-3": "Dolby Digital Plus (ec-3)",
    "alac": "Apple Lossless (alac)",
    "Opus": "Opus",
    "fLaC": "FLAC (fLaC)",
    "samr": "AMR (samr)",
    "sawb": "AMR-WB (sawb)",
    ".mp3": "MP3 (.mp3)",
    "mp3 ": "MP3",
}


def codec_name(fourcc):
    """コーデックの4文字コードを読みやすい名前にする。"""
    if not fourcc:
        return None
    return _CODEC_NAMES.get(fourcc, fourcc)


def format_bitrate(bps):
    """ビット/秒を 346kbps の形にする。取れなければ「-」。"""
    try:
        bps = float(bps)
    except (TypeError, ValueError):
        return "-"
    if bps <= 0:
        return "-"
    if bps >= 1000 * 1000:
        return "%.2fMbps" % (bps / (1000 * 1000))
    return "%dkbps" % int(round(bps / 1000))


def format_file_size(size):
    """バイト数を 123.4 MB の形にする。取れなければ「-」。"""
    try:
        size = float(size)
    except (TypeError, ValueError):
        return "-"
    if size < 0:
        return "-"
    if size < 1024:
        return "%d B" % int(size)
    for unit in ("KB", "MB", "GB", "TB"):
        size /= 1024
        if size < 1024 or unit == "TB":
            return "%.1f %s" % (size, unit)
    return "-"


def format_sample_rate(rate):
    """Hz を 44.100 kHz の形にする。取れなければ「-」。"""
    try:
        rate = float(rate)
    except (TypeError, ValueError):
        return "-"
    if rate <= 0:
        return "-"
    return "%.3f kHz" % (rate / 1000)


def format_channels(channels):
    """チャンネル数を 2 (ステレオ) の形にする。"""
    try:
        channels = int(channels)
    except (TypeError, ValueError):
        return "-"
    if channels <= 0:
        return "-"
    names = {1: "モノラル", 2: "ステレオ"}
    if channels in names:
        return "%d (%s)" % (channels, names[channels])
    return "%d" % channels


def format_frame_rate(fps):
    """fps を 30.00 フレーム/秒 の形にする。"""
    try:
        fps = float(fps)
    except (TypeError, ValueError):
        return "-"
    if fps <= 0 or fps > 1000:
        return "-"
    return "%.2f フレーム/秒" % fps


def video_info_texts(info):
    """情報辞書を表示用の {キー: 文字} にする。無い項目は「-」。"""
    info = info or {}
    width = info.get("width")
    height = info.get("height")
    resolution = "-"
    if width and height:
        resolution = "%d×%d" % (int(width), int(height))
    duration_ms = info.get("duration_ms")
    return {
        "file_format": info.get("file_format") or "-",
        "duration": (format_time(duration_ms)
                     if duration_ms else "-"),
        "resolution": resolution,
        "frame_rate": format_frame_rate(info.get("fps")),
        "video_codec": info.get("video_codec") or "-",
        "video_bitrate": format_bitrate(info.get("video_bitrate")),
        "total_bitrate": format_bitrate(info.get("total_bitrate")),
        "audio_codec": info.get("audio_codec") or "-",
        "audio_bitrate": format_bitrate(info.get("audio_bitrate")),
        "channels": format_channels(info.get("channels")),
        "sample_rate": format_sample_rate(info.get("sample_rate")),
        "file_size": format_file_size(info.get("file_size")),
    }


def _iter_boxes(f, start, end):
    """MP4 の箱を (種類, 中身の開始位置, 中身の終わり) で順に返す。"""
    pos = start
    while pos + 8 <= end:
        f.seek(pos)
        header = f.read(8)
        if len(header) < 8:
            return
        size, kind = struct.unpack(">I4s", header)
        header_size = 8
        if size == 1:
            raw = f.read(8)
            if len(raw) < 8:
                return
            size = struct.unpack(">Q", raw)[0]
            header_size = 16
        elif size == 0:
            size = end - pos
        if size < header_size or pos + size > end + 8:
            return
        yield kind.decode("latin-1"), pos + header_size, pos + size
        pos += size


def _read_at(f, pos, count):
    f.seek(pos)
    return f.read(count)


def _parse_mvhd_mdhd(f, start, end):
    """mvhd / mdhd から (timescale, duration) を取る。"""
    data = _read_at(f, start, min(end - start, 32))
    if len(data) < 20:
        return None, None
    version = data[0]
    try:
        if version == 1:
            timescale, duration = struct.unpack(">IQ", data[20:32])
        else:
            timescale, duration = struct.unpack(">II", data[12:20])
    except struct.error:
        return None, None
    return timescale or None, duration or None


def _parse_esds_object_type(data):
    """esds の中身から objectTypeIndication を取る (AAC判定用)。"""
    # version/flags 4バイトの後に記述子が続く
    pos = 4
    while pos + 2 <= len(data):
        tag = data[pos]
        pos += 1
        length = 0
        for _ in range(4):
            if pos >= len(data):
                return None
            byte = data[pos]
            pos += 1
            length = (length << 7) | (byte & 0x7F)
            if not byte & 0x80:
                break
        if tag == 0x04 and pos < len(data):
            return data[pos]
        if tag == 0x03:
            # ES_ID 2バイト + flags 1バイト (flags次第で追加あり)。
            # 中の記述子へ進むため、ここでは飛ばさずに続ける
            pos += 3
            continue
        pos += length
    return None


def _parse_stsd(f, start, end):
    """stsd の最初の項目からコーデック等の手がかりを取る。"""
    data = _read_at(f, start, end - start)
    result = {}
    if len(data) < 16:
        return result
    entry_count = struct.unpack(">I", data[4:8])[0]
    if entry_count < 1:
        return result
    entry_size, kind = struct.unpack(">I4s", data[8:16])
    kind = kind.decode("latin-1")
    entry = data[8:8 + entry_size] if entry_size >= 8 else data[8:]
    result["codec_fourcc"] = kind
    if len(entry) >= 36:
        # 映像項目は幅・高さが決まった位置にある。音声項目で
        # 読むと意味が違うため、呼び側で種類を見て使い分ける
        result["width"], result["height"] = struct.unpack(
            ">HH", entry[32:36])
        result["channels"] = struct.unpack(">H", entry[24:26])[0]
        result["sample_rate"] = struct.unpack(
            ">I", entry[32:36])[0] / 65536.0
    if kind == "mp4a":
        # esds の objectTypeIndication 0x40 は AAC
        at = entry.find(b"esds")
        if at >= 4:
            esds_size = struct.unpack(
                ">I", entry[at - 4:at])[0]
            esds = entry[at + 4:at - 4 + esds_size]
            if _parse_esds_object_type(esds) == 0x40:
                result["codec_name_override"] = "AAC (mp4a)"
    return result


def _parse_stts(f, start, end):
    """stts から (総サンプル数, 総時間[tick]) を取る。"""
    data = _read_at(f, start, end - start)
    if len(data) < 8:
        return None, None
    count = struct.unpack(">I", data[4:8])[0]
    total_samples = 0
    total_ticks = 0
    pos = 8
    for _ in range(count):
        if pos + 8 > len(data):
            break
        samples, delta = struct.unpack(">II", data[pos:pos + 8])
        total_samples += samples
        total_ticks += samples * delta
        pos += 8
    return total_samples or None, total_ticks or None


def _parse_stsz(f, start, end):
    """stsz からサンプルの合計バイト数を取る。"""
    data = _read_at(f, start, end - start)
    if len(data) < 12:
        return None
    sample_size, count = struct.unpack(">II", data[4:12])
    if sample_size:
        return sample_size * count
    entries = data[12:12 + count * 4]
    usable = len(entries) // 4
    if not usable:
        return None
    return sum(struct.unpack(">%dI" % usable, entries[:usable * 4]))


def _parse_trak(f, start, end):
    """trak 1本分の情報 (種類・コーデック・大きさ・時間等)。"""
    track = {}
    for kind, body, box_end in _iter_boxes(f, start, end):
        if kind != "mdia":
            continue
        for sub, sub_body, sub_end in _iter_boxes(f, body, box_end):
            if sub == "mdhd":
                timescale, duration = _parse_mvhd_mdhd(
                    f, sub_body, sub_end)
                track["timescale"] = timescale
                track["duration_ticks"] = duration
            elif sub == "hdlr":
                data = _read_at(f, sub_body, min(sub_end - sub_body, 12))
                if len(data) >= 12:
                    track["handler"] = data[8:12].decode("latin-1")
            elif sub == "minf":
                for inner, inner_body, inner_end in _iter_boxes(
                        f, sub_body, sub_end):
                    if inner != "stbl":
                        continue
                    for leaf, leaf_body, leaf_end in _iter_boxes(
                            f, inner_body, inner_end):
                        if leaf == "stsd":
                            track.update(_parse_stsd(
                                f, leaf_body, leaf_end))
                        elif leaf == "stts":
                            samples, ticks = _parse_stts(
                                f, leaf_body, leaf_end)
                            track["samples"] = samples
                            track["stts_ticks"] = ticks
                        elif leaf == "stsz":
                            track["total_bytes"] = _parse_stsz(
                                f, leaf_body, leaf_end)
    return track


def parse_mp4_info(path):
    """MP4ファイルの基本情報を辞書で返す。取れない項目は入れない。

    映像・音声はそれぞれ最初のトラックを見る。ビットレートは
    サンプル合計バイト数とトラックの長さから、総ビットレートは
    ファイルサイズと長さから計算する。
    """
    info = {}
    try:
        info["file_size"] = os.path.getsize(path)
    except OSError:
        return info
    try:
        f = open(path, "rb")
    except OSError:
        return info
    with f:
        file_end = info["file_size"]
        tracks = []
        for kind, body, box_end in _iter_boxes(f, 0, file_end):
            if kind == "ftyp":
                data = _read_at(f, body, min(box_end - body, 8))
                if len(data) >= 4:
                    brand = data[0:4].decode("latin-1").strip()
                    if brand:
                        info["file_format"] = "MP4 (%s)" % brand
            elif kind == "moov":
                for sub, sub_body, sub_end in _iter_boxes(
                        f, body, box_end):
                    if sub == "mvhd":
                        timescale, duration = _parse_mvhd_mdhd(
                            f, sub_body, sub_end)
                        if timescale and duration:
                            info["duration_ms"] = int(
                                duration * 1000 / timescale)
                    elif sub == "trak":
                        tracks.append(_parse_trak(f, sub_body, sub_end))
    for track in tracks:
        timescale = track.get("timescale")
        ticks = track.get("duration_ticks") or track.get("stts_ticks")
        seconds = (ticks / timescale) if timescale and ticks else None
        bitrate = None
        if seconds and track.get("total_bytes"):
            bitrate = track["total_bytes"] * 8 / seconds
        name = (track.get("codec_name_override")
                or codec_name(track.get("codec_fourcc")))
        if track.get("handler") == "vide" and "video_codec" not in info:
            if name:
                info["video_codec"] = name
            if track.get("width") and track.get("height"):
                info["width"] = track["width"]
                info["height"] = track["height"]
            if bitrate:
                info["video_bitrate"] = bitrate
            if seconds and track.get("samples"):
                info["fps"] = track["samples"] / seconds
            if not info.get("duration_ms") and seconds:
                info["duration_ms"] = int(seconds * 1000)
        elif track.get("handler") == "soun" and "audio_codec" not in info:
            if name:
                info["audio_codec"] = name
            if bitrate:
                info["audio_bitrate"] = bitrate
            if track.get("channels"):
                info["channels"] = track["channels"]
            if track.get("sample_rate"):
                info["sample_rate"] = track["sample_rate"]
    if info.get("duration_ms") and info.get("file_size"):
        info["total_bitrate"] = (
            info["file_size"] * 8 * 1000 / info["duration_ms"])
    return info


class VideoInfoPanel(QFrame):
    """動画の基本情報 (項目名と値の2列)。情報の別窓の中身。"""

    def __init__(self):
        super().__init__()
        self.setStyleSheet(
            "QFrame { border: 1px solid #555555; background: #3a3a3a; }"
            "QLabel { border: none; background: transparent;"
            " color: #f0f0f0; }")
        layout = QVBoxLayout(self)
        title = QLabel("動画情報")
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)
        self.value_labels = {}
        for row, (key, label_text) in enumerate(VIDEO_INFO_ITEMS):
            name_label = QLabel(label_text)
            name_label.setStyleSheet("color: #cccccc;")
            value_label = QLabel("-")
            value_label.setWordWrap(True)
            grid.addWidget(name_label, row, 0)
            grid.addWidget(value_label, row, 1)
            self.value_labels[key] = value_label
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        layout.addStretch()

    def set_info(self, info):
        """情報辞書を表示する。None なら全部「-」。"""
        texts = video_info_texts(info)
        for key, label in self.value_labels.items():
            label.setText(texts[key])


class VideoInfoDialog(mc.GeoDialog):
    """動画情報の別窓 (表示＞情報。2026-12-16 TDF決定)。

    常時表示はせず、選んだ時だけ出す。大きさと位置は覚える
    (家族共通ルール)。
    """

    GEO_KEY = "video_info"

    def __init__(self, parent, info):
        super().__init__(parent)
        self.setWindowTitle("情報")
        self.resize(420, 480)
        layout = QVBoxLayout(self)
        self.panel = VideoInfoPanel()
        self.panel.set_info(info)
        layout.addWidget(self.panel, 1)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        close_btn = QPushButton("閉じる")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    def set_info(self, info):
        self.panel.set_info(info)


# ----------------------------------------------------------------------
# 設定画面 (文字サイズ。RRM の設定 その他 と同じ形)
# ----------------------------------------------------------------------

class SettingsDialog(mc.GeoDialog):
    GEO_KEY = "settings"

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("設定")
        self.resize(420, 180)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("文字サイズ"))
        current = int(STORE.get("font_size") or DEFAULT_FONT_SIZE)
        self.font_spin = mc.StepperEdit(10, 20, current)
        row.addWidget(self.font_spin)
        row.addWidget(QLabel("ポイント 最大20"))
        row.addStretch()
        layout.addLayout(row)
        layout.addStretch()
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self.accept)
        cancel_btn = QPushButton("キャンセル")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def accept(self):
        size = self.font_spin.value()
        apply_font_size(size)
        STORE.set("font_size", size)
        super().accept()


def loading_status_text(path):
    """読み込み中表示の状況文字。"""
    name = os.path.basename(path) if path else ""
    return "読み込み中: " + name if name else "読み込み中"


def optimal_window_size(video_w, video_h, avail_w, avail_h,
                        chrome_h, min_w=480, min_h=495):
    """動画を開いた時のウィンドウの最適サイズを決める。

    決め方 (2026-12-17 TDF決定): 動画は原寸を基本にし、
    操作部分など映像以外の高さ (chrome_h) を足した
    ウィンドウが画面の使える範囲 (avail_w x avail_h) に
    収まるよう、大きい動画は比率を保って縮める。
    小さい動画は無理に拡大せず、横は最小幅 min_w、
    縦は最小高さ min_h を下限にする。
    """
    if video_w <= 0 or video_h <= 0:
        return (min_w, min_h)
    max_video_w = max(1, avail_w)
    max_video_h = max(1, avail_h - chrome_h)
    scale = min(1.0, max_video_w / video_w,
                max_video_h / video_h)
    width = max(min_w, int(round(video_w * scale)))
    height = max(min_h, chrome_h + int(round(video_h * scale)))
    return (width, height)


def media_status_action(status):
    """メディア状態から読み込み表示の扱いを決める。

    戻り値は "show" (表示) / "hide" (消す) / "error" (失敗) / None。
    """
    MediaStatus = QMediaPlayer.MediaStatus
    if status in (MediaStatus.LoadingMedia, MediaStatus.StalledMedia):
        return "show"
    if status in (MediaStatus.LoadedMedia, MediaStatus.BufferedMedia):
        return "hide"
    if status == MediaStatus.InvalidMedia:
        return "error"
    if status == MediaStatus.EndOfMedia:
        return "end"
    return None


class LoadingBar(QWidget):
    """読み込み中バー (HTE の進行状況ダイアログと同じ見た目)。

    形は HTE 実物照合 (2026-12-12): 「進行状況:」+ ブロック式
    バー + 状況の文字 + キャンセル。動画の読み込みは進捗率が
    取れないため、不定形バーにする (範囲 0〜0 でブロックが
    流れ続ける)。別窓のダイアログではなくメイン画面の中に
    置く (読み込みは非同期で、画面を塞がないため)。
    """

    def __init__(self, on_cancel):
        super().__init__()
        self._on_cancel = on_cancel
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(QLabel("進行状況:"))
        self.bar = QProgressBar()
        self.bar.setRange(0, 0)  # 不定形 (進捗率が取れないため)
        # ブロックが進むタイプのバー (HTE と同じ指定)
        self.bar.setStyleSheet(
            "QProgressBar { border: 1px solid #888; height: 22px; }"
            "QProgressBar::chunk { background: #0078d7; width: 12px;"
            " margin: 1px; }"
       )
        layout.addWidget(self.bar, 1)
        self.status_label = QLabel("")
        layout.addWidget(self.status_label)
        cancel_btn = QPushButton("キャンセル")
        cancel_btn.clicked.connect(self._cancel)
        layout.addWidget(cancel_btn)
        self.hide()

    def show_immediately(self, text):
        """操作の最初からバーを見せる (HTE と同じ出し方)。"""
        self.status_label.setText(text)
        self.show()

    def _cancel(self):
        self.status_label.setText("中止しています…")
        self.hide()
        self._on_cancel()

    def finish(self):
        """読み込み完了・失敗で消す。"""
        self.hide()


class DropVideoWidget(QVideoWidget):
    """映像表示 (黒い再生画面)。

    シングルクリックで一時停止↔再生、ダブルクリックで全画面
    切替 (2026-12-16 TDF決定)。判別はメイン画面側で、シングル
    クリックの確定を少し遅らせることで行う。
    ドロップはここでは受け付けない (HVE v0.1.8 の教訓:
    子部品に吸われて届かない)。受付はメイン画面側で行い、
    位置が再生画面の範囲内の時だけ受理する。
    """

    def __init__(self, on_press, on_double_click):
        super().__init__()
        self._on_press = on_press
        self._on_double_click = on_double_click
        self.setAcceptDrops(False)
        self.setMouseTracking(True)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_press()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_double_click()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class TimeLabel(QLabel):
    """再生時間表示。クリックで現在時間と残り時間を切り替える
    (2026-12-17 TDF決定)。"""

    def __init__(self, on_click):
        super().__init__("")
        self._on_click = on_click
        self.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("クリックで現在時間／残り時間を切り替え")

    def sizeHint(self):
        # 残り時間表示 (先頭に - が付く分) の幅で固定し、
        # 切り替えのたびにシークバーの幅が跳ねないようにする
        hint = super().sizeHint()
        width = self.fontMetrics().horizontalAdvance(
            "-0:00:00 / 0:00:00") + 4
        hint.setWidth(max(hint.width(), width))
        return hint

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click()
            event.accept()
            return
        super().mousePressEvent(event)


class SeekSlider(QSlider):
    """シークバー。A-B区間を緑で示す (2026-12-16 TDF決定)。

    AからBの範囲は緑の帯、AとBの位置には緑の印を付ける。
    片方だけ付けた時はその位置に印だけ出す。そうしないと
    区間がどこか分からない、というTDFの指摘から。
    現在地は菱形・白 (黒枠なし・全体白、上下の頂点が
    帯の上下に接触、中心縦線は濃い灰色で形の中だけ。
    2027-01-02 TDF決定)。印と帯はつまみ中心の移動範囲に
    合わせる (溝の全幅で計算すると両端で中心とずれる)。
    """

    # つまみの幅 (SEEK_SLIDER_STYLE の handle width と同じ)。
    # 中心はこの半分だけ溝の端から内側を移動する
    HANDLE_WIDTH = 24

    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        # A・Bの位置 (動画全体に対する割合 0〜1)。未設定は None
        self._ab_a_ratio = None
        self._ab_b_ratio = None

    def set_ab(self, a_ms, b_ms, duration_ms):
        """A・Bの時刻 (ミリ秒) と動画の長さから印の位置を決める。"""
        def ratio(ms):
            if ms is None or not duration_ms or duration_ms <= 0:
                return None
            return max(0.0, min(1.0, ms / duration_ms))
        self._ab_a_ratio = ratio(a_ms)
        self._ab_b_ratio = ratio(b_ms)
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        # 溝 (groove) の矩形をスタイルから取り、その上に重ねる
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        groove = self.style().subControlRect(
            QStyle.ComplexControl.CC_Slider, option,
            QStyle.SubControl.SC_SliderGroove, self)
        if groove.width() <= self.HANDLE_WIDTH:
            return

        # つまみ中心の移動範囲に印を合わせる (中心ずれ修正。
        # 溝の全幅で計算すると、両端でつまみ中心と
        # つまみ半分だけずれる)
        def x_of(ratio):
            ratio = 0.0 if ratio is None else ratio
            return (groove.left() + self.HANDLE_WIDTH / 2
                    + max(0.0, min(1.0, ratio))
                    * (groove.width() - self.HANDLE_WIDTH))

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # A-Bの範囲は緑の帯 (溝より少し太くして見分けやすく)
        if self._ab_a_ratio is not None \
                and self._ab_b_ratio is not None:
            band_height = max(8, groove.height() + 4)
            top = groove.center().y() - band_height // 2
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(46, 204, 113, 170))
            painter.drawRoundedRect(
                int(x_of(self._ab_a_ratio)), int(top),
                max(2, int(x_of(self._ab_b_ratio)
                           - x_of(self._ab_a_ratio))),
                int(band_height), 3, 3)
        # AとBの位置の印 (帯より濃い緑の縦線。現在地に
        # 重なっても縁が見える太さにする。HVEと同じ考え)
        painter.setPen(QPen(QColor(0, 230, 118), 7))
        for ratio in (self._ab_a_ratio, self._ab_b_ratio):
            if ratio is None:
                continue
            x = int(round(x_of(ratio)))
            painter.drawLine(x, 1, x, self.height() - 2)
        # 現在地 菱形・白 (2027-01-02 TDF決定): 黒枠なし・
        # 全体白、上下の頂点が帯 (溝+4px) の上下に接触。
        # 中心縦線は濃い灰色で菱形の中だけ。標準の白楕円
        # つまみは透明にして二重描きを消す (つかめる範囲と
        # 中心移動範囲は幅24pxのまま維持)
        span = max(1, self.maximum() - self.minimum())
        ratio = (self.value() - self.minimum()) / span
        x = x_of(ratio)
        cy = groove.center().y()
        half_h = max(8, groove.height() + 4) / 2
        half_w = 8
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 255, 255))
        painter.drawPolygon(QPolygonF([
            QPointF(x, cy - half_h),
            QPointF(x + half_w, cy),
            QPointF(x, cy + half_h),
            QPointF(x - half_w, cy)]))
        painter.setPen(QPen(QColor(70, 70, 70), 2))
        painter.drawLine(int(round(x)), int(round(cy - half_h)),
                         int(round(x)), int(round(cy + half_h)))
        painter.end()


class PlayButton(QPushButton):
    """丸い再生ボタン。

    緑の丸に白い三角を描き、再生中は一時停止の印
    (縦棒2本) に切り替える。文字は出さない
    (2026-12-17 TDF指摘「絵の通りに直して」)。
    v0.1.5 で再生まわりを横一列に戻したため、大きさは
    一列に合う 64px にした (印の形はそのまま縮小)。
    v0.1.6 でボタン全体を小さくするため 52px にした。
    """

    def __init__(self):
        super().__init__("")
        self._playing = False
        self.setFixedSize(52, 52)
        self.setToolTip("再生 (スペース)")
        self.setAccessibleName("再生")
        # 押せない時でもバルーンを出す (動画を開く前でも
        # 何のボタンか分かるように。同種全部同じ形)
        self.setAttribute(
            Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)

    def set_playing(self, playing):
        """再生中かどうかで印と読み上げ名を切り替える。"""
        self._playing = bool(playing)
        name = "一時停止" if self._playing else "再生"
        self.setToolTip(name + " (スペース)")
        self.setAccessibleName(name)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            fill = QColor(90, 98, 110)
            edge = QColor(138, 146, 158)
            mark = QColor(200, 204, 210)
        elif self.isDown():
            fill = QColor(37, 138, 73)
            edge = QColor(220, 255, 230)
            mark = QColor(255, 255, 255)
        else:
            fill = QColor(46, 170, 90)
            edge = QColor(220, 255, 230)
            mark = QColor(255, 255, 255)
        painter.setPen(QPen(edge, 3))
        painter.setBrush(fill)
        painter.drawEllipse(self.rect().adjusted(2, 2, -2, -2))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(mark)
        cx = self.width() / 2
        cy = self.height() / 2
        # 印の位置と大きさはボタンの大きさに比例させる
        # (104px の時の絵の位置を基準にする)
        scale = self.width() / 104.0
        if self._playing:
            # 一時停止の印: 縦棒2本
            painter.drawRoundedRect(
                int(cx - 20 * scale), int(cy - 24 * scale),
                max(2, int(14 * scale)), int(48 * scale), 3, 3)
            painter.drawRoundedRect(
                int(cx + 6 * scale), int(cy - 24 * scale),
                max(2, int(14 * scale)), int(48 * scale), 3, 3)
        else:
            # 再生の印: 白い三角 (絵の位置と大きさの比例)
            painter.drawPolygon(QPolygonF([
                QPointF(cx - 16 * scale, cy - 25 * scale),
                QPointF(cx - 16 * scale, cy + 25 * scale),
                QPointF(cx + 30 * scale, cy),
            ]))
        painter.end()


class ControlButton(QPushButton):
    """操作まわりのボタン。文字を自前で描く。

    Windows 実機で文字が下揃えに見えると TDF 指摘
    (2026-12-17)。標準の描画はフォントの行高
    (ascent/descent) で中央に置くため、Windows の
    日本語フォントでは字形そのものが下に寄って見える。
    ここでは字形の実寸 (tightBoundingRect) の中心が
    ボタンの中心に来るよう描くので、フォントが
    変わっても見た目が中央になる。
    色は layout_l の絵から引き継いだ濃い青灰色に明るい縁。
    バルーン (ツールチップ) は押せない状態でも出す
    (HVE案Dと同じ形。動画を開く前でも何のボタンか
    分かるように、同種全部同じ形)。
    """

    def __init__(self, text, accent=None):
        super().__init__(text)
        self._hover = False
        self._accent = accent
        self.setAttribute(
            Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def _colors(self):
        if not self.isEnabled():
            fill = QColor(43, 48, 56)
            edge = QColor(86, 94, 106)
            text_color = (QColor(220, 90, 90)
                          if self._accent == "red"
                          else QColor(154, 162, 174))
        elif self.isDown() or self.isChecked():
            fill = QColor(42, 48, 56)
            edge = QColor(150, 200, 230)
            text_color = QColor(240, 240, 240)
        elif self._hover:
            fill = QColor(61, 68, 80)
            edge = QColor(120, 130, 148)
            text_color = QColor(240, 240, 240)
        else:
            fill = QColor(52, 58, 68)
            edge = QColor(120, 130, 148)
            text_color = QColor(240, 240, 240)
        if self._accent == "red" and self.isEnabled():
            text_color = QColor(255, 90, 90)
        return fill, edge, text_color

    def _draw_content(self, painter, text_color):
        # 文字は字形の実寸の中心をボタンの中心に合わせる
        painter.setPen(text_color)
        painter.setFont(self.font())
        metrics = painter.fontMetrics()
        tight = metrics.tightBoundingRect(self.text())
        x = (self.width() - tight.width()) / 2 - tight.x()
        y = (self.height() - tight.height()) / 2 - tight.y()
        painter.drawText(QPointF(x, y), self.text())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        fill, edge, text_color = self._colors()
        painter.setPen(QPen(edge, 2))
        painter.setBrush(fill)
        painter.drawRoundedRect(
            self.rect().adjusted(1, 1, -1, -1), 10, 10)
        self._draw_content(painter, text_color)
        # フォーカスがある時は内側に点線の枠を出す
        if self.hasFocus():
            painter.setPen(QPen(QColor(220, 255, 230), 1,
                                Qt.PenStyle.DotLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(
                self.rect().adjusted(4, 4, -4, -4), 8, 8)
        painter.end()


class IconButton(ControlButton):
    """案Dの記号ボタン (HVEと統一、2026-12-25 TDF決定)。

    記号+右下の小さい数字/文字でコンパクトにしつつ
    分かりやすくする。絵はHVE v0.1.20の実装通り:
    5秒=三角3つ+5、1秒=三角2つ+1、1F=縦棒+三角+F、
    A/B=緑のリピート矢印+文字、解除=円に斜線。
    停止はHVEに無いボタンなので■のみ (2026-12-25
    TDF決定)。小さい数字/文字は文字サイズ設定に依らず
    固定の大きさで描く (ボタン幅が固定のため)。
    text() は読み上げ・識別用の名前で、そのままでは
    描かない (A/Bの文字だけ描く)。
    """

    def __init__(self, kind, text, badge="", accent=None):
        super().__init__(text, accent=accent)
        self.kind = kind
        self.badge = badge
        self.setAccessibleName(text)

    def _triangle(self, painter, cx, cy, half_w, half_h,
                  direction, color):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        if direction < 0:
            points = [QPointF(cx + half_w, cy - half_h),
                      QPointF(cx + half_w, cy + half_h),
                      QPointF(cx - half_w, cy)]
        else:
            points = [QPointF(cx - half_w, cy - half_h),
                      QPointF(cx - half_w, cy + half_h),
                      QPointF(cx + half_w, cy)]
        painter.drawPolygon(QPolygonF(points))

    def _draw_content(self, painter, text_color):
        kind = self.kind
        w = self.width()
        h = self.height()
        cx = w / 2.0
        cy = h / 2.0
        enabled = self.isEnabled()
        main = text_color
        green = (QColor(80, 220, 130) if enabled
                 else QColor(90, 140, 110))
        red = (QColor(255, 80, 80) if enabled
               else QColor(220, 90, 90))
        amber = (QColor(240, 180, 40) if enabled
                 else QColor(170, 140, 80))
        if kind in ("back5", "back1", "fwd1", "fwd5"):
            direction = -1 if kind.startswith("back") else 1
            count = 3 if kind.endswith("5") else 2
            # 三角を少し重ねて並べ、数は大きさ (5>1) を表す
            step = 9.0
            start = cx - step * (count - 1) / 2.0 - 2
            for i in range(count):
                self._triangle(painter, start + step * i,
                               cy - 2, 6, 9, direction, main)
        elif kind in ("frame_back", "frame_fwd"):
            direction = -1 if kind == "frame_back" else 1
            # 縦棒+三角 (Premiere/DaVinciの1Fの形)
            bar_x = cx + 9 * direction - 2
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(main)
            painter.drawRect(QRectF(bar_x - 2, cy - 11, 4, 18))
            self._triangle(painter, cx - 4 * direction,
                           cy - 2, 7, 9, direction, main)
        elif kind == "stop":
            # 停止は■のみ (2026-12-25 TDF決定)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(main)
            painter.drawRect(QRectF(cx - 9, cy - 9, 18, 18))
        elif kind in ("ab_a", "ab_b"):
            # 緑のリピート矢印 (円弧+矢じり) とA/Bの文字
            painter.setPen(QPen(green, 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(cx - 13, cy - 13, 26, 26),
                            30 * 16, 300 * 16)
            self._triangle(painter, cx + 13, cy - 7, 5, 5, 1,
                           green)
            font = QFont(self.font())
            font.setPointSize(13)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(main)
            metrics = painter.fontMetrics()
            tight = metrics.tightBoundingRect(self.text())
            painter.drawText(
                QPointF((w - tight.width()) / 2 - tight.x(),
                        (h - tight.height()) / 2 - tight.y()),
                self.text())
        elif kind == "ab_clear":
            # 円に赤い斜線 (解除)
            painter.setPen(QPen(main, 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QRectF(cx - 11, cy - 11, 22, 22))
            painter.setPen(QPen(red, 3))
            painter.drawLine(QPointF(cx - 9, cy + 9),
                             QPointF(cx + 9, cy - 9))
        # 右下の小さい数字/文字 (案Dの要)。固定の大きさ
        if self.badge:
            font = QFont(self.font())
            font.setPointSize(8)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(amber)
            metrics = painter.fontMetrics()
            tight = metrics.tightBoundingRect(self.badge)
            painter.drawText(
                QPointF(w - 4 - tight.width() - tight.x(),
                        h - 3 - tight.height() - tight.y()),
                self.badge)


# シークバーは太く、進んだ分は緑。現在地は菱形・白を
# 自前で描くので、標準つまみは透明 (幅は維持)
SEEK_SLIDER_STYLE = (
    "QSlider::groove:horizontal { height: 16px;"
    " background: #464c56; border-radius: 8px; }"
    "QSlider::sub-page:horizontal { height: 16px;"
    " background: #5ac878; border-radius: 8px; }"
    "QSlider::add-page:horizontal { height: 16px;"
    " background: #464c56; border-radius: 8px; }"
    "QSlider::handle:horizontal { width: 24px; height: 32px;"
    " margin: -8px 0px; background: transparent;"
    " border: none; }")

# 音量スライダーも太めで、進んだ分は緑
# 音量バーは縦 (2026-12-17 TDF決定)。カーソル上下で音量、
# 左右で早送り・戻し、と向きを合わせるため
VOLUME_SLIDER_STYLE = (
    "QSlider::groove:vertical { width: 12px;"
    " background: #464c56; border-radius: 6px; }"
    # 縦では sub-page がつまみの上側になるため、緑は
    # 下側 (add-page) に付ける (音量の溜まりは下から)
    "QSlider::sub-page:vertical { width: 12px;"
    " background: #464c56; border-radius: 6px; }"
    "QSlider::add-page:vertical { width: 12px;"
    " background: #5ac878; border-radius: 6px; }"
    "QSlider::handle:vertical { width: 24px; height: 18px;"
    " margin: 0px -6px; background: #f0f0f0;"
    " border: none; border-radius: 9px; }")


# ----------------------------------------------------------------------
# メイン画面 (映像がウィンドウいっぱい、下に再生まわり)
# ----------------------------------------------------------------------


class ControlsArea(QWidget):
    """再生まわりと下段を決まった配置通りに置く場所。

    段構成は2026-12-17 TDF決定 (layout_z3.png)。ボタン絵の
    差し替え (2026-12-25) 後、間は差し替え前と同じ感じに
    詰めた (2026-12-26 TDF命令)。全体は窓の中心から左へ
    8px寄せた中心に合わせる。幅が変わっても相対位置は
    変えず、中心だけ追随する。
    高さは186px固定 (上段52+隙間6+2段目38+隙間14+
    下段36+A-B時間30+下余白10)。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(186)
        self._widgets = {}

    def set_widgets(self, **widgets):
        self._widgets = widgets
        for widget in widgets.values():
            widget.setParent(self)
        self._place()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place()

    def _place(self):
        if not self._widgets:
            return
        w = self._widgets
        cx = self.width() // 2 - 8
        # ボタンの間は差し替え前と同じ感じに詰める
        # (2026-12-26 TDF命令)。差し替え前 (ボタン64px幅
        # 時代) の実測は、隣同士8px、再生の両脇24px。
        # 記号ボタン42px幅でも同じすき間にし、段ごとに
        # 中央揃えする。全体は窓の中心から左へ8px寄せた
        # 中心 (cx) に合わせ、Vol.分だけ右が重い分を均す。
        # 上段: 5S 1S 再生 1S 5S (全体284px)
        w["back5"].move(cx - 142, 7)
        w["back1"].move(cx - 92, 7)
        w["play"].move(cx - 26, 0)
        w["fwd1"].move(cx + 50, 7)
        w["fwd5"].move(cx + 100, 7)
        # 2段目: 1F 停止 1F (全体142px、間隔8px)
        w["frame_back"].move(cx - 71, 58)
        w["stop"].move(cx - 21, 58)
        w["frame_fwd"].move(cx + 29, 58)
        # 下段: ピッチ A B 解除 (全体242px、間隔8px。
        # 中心は2段目と同じ cx)
        rx = cx - 121
        w["rate"].move(rx, 110)
        w["ab_a"].move(rx + 100, 110)
        w["ab_b"].move(rx + 150, 110)
        w["ab_clear"].move(rx + 200, 110)
        # Vol. と音量縦バーは解除の右。解除の右端から
        # ラベルまで12px (差し替え前と同じ)。Vol.の上端は
        # 停止ボタンの上端、バーの下端は解除ボタンの下端
        vol_cx = cx + 151
        w["volume_label"].setGeometry(vol_cx - 18, 58, 36, 17)
        w["volume_slider"].setGeometry(vol_cx - 12, 75, 24, 71)
        # A-B時間は下段の下、同じ中心に緑で
        w["ab_label"].setGeometry(rx, 146, 242, 30)


class MainWindow(mc.FamilyMainWindow):
    def __init__(self):
        # FamilyMainWindow が前回の大きさと位置を戻す
        super().__init__()
        self.setWindowTitle("%s v%s" % (APP_NAME, VERSION))
        # 動画が無い起動時は最小幅で出す (2026-12-17
        # TDF決定)。位置は前回のまま、大きさだけ最小にする。
        # 動画を開いたら、その動画の最適サイズに拡大する。
        # 縮小は拡大の逆操作にする: 保存された拡大後の窓の
        # 近い辺 (右半分なら右端、下半分なら下端) を基準に
        # 480x495 へ縮める。左上固定で縮めると、右端基準で
        # 広がった分だけ閉じて開くたびに窓が左・上へずれる
        # (2026-12-18 TDF指摘「位置記憶がおかしい」)
        self.setWindowState(Qt.WindowState.WindowNoState)
        rect = self.geometry()
        screen = self.screen()
        avail = screen.availableGeometry() if screen else rect
        x = rect.x()
        y = rect.y()
        if rect.center().x() >= avail.center().x():
            x = rect.x() + rect.width() - 480
        if rect.center().y() >= avail.center().y():
            y = rect.y() + rect.height() - 495
        x = max(avail.x(), min(x, avail.x() + avail.width() - 480))
        y = max(avail.y(), min(y, avail.y() + avail.height() - 495))
        self.setGeometry(x, y, 480, 495)
        # レイアウトが崩れない最小の大きさ。横は案Z3の送り2段
        # が収まる幅で、画面右1/4ぐらいに置ける 480px まで
        # 小さくできる (2026-12-17 TDF決定)。縦は操作部分
        # (送り2段+下段) が収まる高さ
        self.setMinimumSize(480, 495)
        # ドロップはメイン画面で受け付け、位置が黒い再生画面の
        # 範囲内の時だけ受理する (HVE と同じ形)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self._input_path = ""
        self._video_info = {}
        self._seeking = False
        self.loading_bar = None
        self._loading = False
        # 続き再生: 読み込み完了後にこの位置へ飛ぶ
        self._pending_resume_ms = None
        self._pending_autoplay = False
        # 今開いた動画の LoadingMedia を見たか。切り替え時は
        # 前の動画の LoadedMedia が先に届くことがあり、それを
        # 読み込み完了と誤認すると続き位置が捨てられる
        # (2026-12-18 TDF指摘「レジューム再生もダメ」)
        self._load_started = False
        # 見終わり・停止で続き位置を消した直後は保存し直さない
        self._resume_cleared = False
        self._last_saved_position = -1
        # A-Bリピート区間 (ミリ秒)。未設定は None
        self._ab_a = None
        self._ab_b = None
        # 時間表示が残り時間かどうか (クリックで切替、保持する)
        self._time_remaining = bool(STORE.get("time_remaining"))
        self._last_position = 0
        # ホイールの細かい回転の溜め (1ノッチ=120で音量5%)
        self._wheel_remainder = 0
        # 全画面とコントロールの出し入れ
        self._fullscreen = False
        # 最後に見たマウス位置。全画面に入った瞬間や窓が動いた
        # だけでは、マウスが動いていないのに MouseMove が来る
        # ことがあるので、位置が変わった時だけ「動いた」とみなす
        self._last_mouse_pos = None
        # 全画面でマウスカーソルを消しているか
        # (2026-12-20 TDF命令: 止まって3秒で消し、
        # 動かしたら出す。全画面を抜けたら必ず戻す)
        self._cursor_hidden = False
        self._info_dialog = None
        # シングル/ダブルクリック判別: シングルの確定を遅らせる
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.setInterval(250)
        self._click_timer.timeout.connect(self.toggle_play)
        self._last_press_ms = 0
        # 非アクティブからの画面クリックは、ウィンドウを
        # アクティブにするだけにして一時停止しない
        # (2026-12-17 TDF決定)。Windows ではアクティブ化の
        # 通知がクリックより先に届くことがあるため、
        # 「非アクティブ→アクティブになった時刻」と
        # 「アクティブ化クリックと判定した時刻」を覚えておく
        self._is_active = False
        self._ever_active = False
        self._activated_ms = None
        self._activation_press_ms = None
        # OSD別窓にアクティブを奪われた場合は、戻ってきても
        # アクティブ化クリック判定の対象にしない
        # (自分の窓同士の行き来でクリックが無効になると困る)
        self._deactivated_by_osd_ms = None
        # 全画面でマウスが止まって3秒でコントロールと
        # マウスカーソルを消す (同じ3秒)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(3000)
        self._hide_timer.timeout.connect(self._hide_controls)
        # 全画面中はカーソル位置を定期的に見張る。
        # Windows では映像の描画面 (ネイティブ子窓) が
        # マウス移動を吸ってしまい、MouseMove イベントが
        # アプリまで届かないことがある (2026-12-17 TDF報告
        # 「全画面表示中マウス動かしても操作パネルでない」)。
        # イベントに頼らず位置の変化で判定する
        self._cursor_timer = QTimer(self)
        self._cursor_timer.setInterval(100)
        self._cursor_timer.timeout.connect(self._poll_cursor)

        # メニューバー: ファイル / 表示 / 設定。
        # ファイルには「動画ファイルを開く」を終了の前に足し、
        # 表示には「情報」を置く (2026-12-16 TDF決定)
        self.add_standard_menus("設定を開く", self.show_settings,
                                self.show_about)
        file_menu = self.menuBar().actions()[0].menu()
        open_action = file_menu.addAction("動画ファイルを開く")
        open_action.triggered.connect(self.open_input_dialog)
        quit_action = file_menu.actions()[0]
        file_menu.removeAction(quit_action)
        file_menu.addAction(quit_action)
        view_menu = QMenu("表示", self)
        info_action = view_menu.addAction("情報")
        info_action.triggered.connect(self.show_video_info)
        settings_action = self.menuBar().actions()[1]
        self.menuBar().insertMenu(settings_action, view_menu)

        # 再生まわり (QtMultimedia)
        self.player = QMediaPlayer(self)
        # ピッチ補正 (速度を変えても音程を保つ)。ffmpeg
        # バックエンドで使える (main() で明示指定)
        if hasattr(self.player, "setPitchCompensation"):
            self.player.setPitchCompensation(True)
        self.playback_rate = DEFAULT_PLAYBACK_RATE
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        # 音量は前回値で始める (保存が無ければ50%)
        try:
            volume = int(STORE.get("volume"))
        except (TypeError, ValueError):
            volume = DEFAULT_VOLUME
        volume = max(0, min(100, volume))
        self.audio.setVolume(volume / 100.0)

        central = QWidget()
        central.setMouseTracking(True)
        # 操作まわりは黒に近い背景
        central.setStyleSheet(
            "background: #14171c; color: #d7dde6;")
        self.setCentralWidget(central)
        self._central = central
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self._root_layout = root
        # メニューバーへスタイルシート指定は入れない。
        # 入れると Windows 実機で文字サイズ指定が効かず、
        # 非選択時は小さいまま・マウスを合わせた時だけ大きく
        # 見える (2026-12-19 AL実機確認・HTE症状、兄弟全員
        # チェック)。指定なしで追随する RRM/PS と同じ形にし、
        # 文字サイズは共通部品 style_menubar (Fusion) で
        # 効かせる。濃い背景と広い項目間隔はやめた

        # 案内文言を消した場所は詰め切らず、少し余白を残す
        # (HVE と同じ形)
        self.top_spacer = QWidget()
        self.top_spacer.setFixedHeight(10)
        root.addWidget(self.top_spacer)
        self.file_label = QLabel("")
        root.addWidget(self.file_label)
        self.loading_bar = LoadingBar(self._cancel_loading)
        root.addWidget(self.loading_bar)

        self.video = DropVideoWidget(self._video_pressed,
                                     self._video_double_clicked)
        self.video.setStyleSheet("background: #000000;")
        self.video.setMinimumSize(320, 180)
        self.player.setVideoOutput(self.video)
        # 再生画面とその子部品 (QWindowContainer等) 宛ての
        # drag/drop とマウス移動も拾えるよう、イベントフィルタを
        # 付ける。子部品は後から生えることがあるので ChildAdded
        # でも付ける
        self._watch_video_drops(self.video)
        root.addWidget(self.video, 1)

        # 操作表示 (OSD): 操作したら映像の左上に半透明で
        # 約2秒出す (2026-12-16 TDF決定)。出すのは再生・
        # 一時停止・早送り・巻き戻し・速度変更 (「ピッチ：1.5x」)
        # と音量変更 (「ボリューム：n%」、2026-12-17追加)。
        # マウス操作とフォーカスは邪魔しない。
        #
        # OSD はメイン画面の中の部品ではなく、枠なしの
        # 別窓 (ツール窓) にする (2026-12-17 TDF報告
        # 「操作した時の画面左上に一時停止とか、文字でない
        # けど？」)。QVideoWidget の映像描画面は Windows では
        # 同じ窓の中に重ねた部品より前に出てしまい、raise()
        # しても文字が映像の後ろに隠れる。offscreen の
        # テストとスクリーンショットでは重ね描きされるため
        # 見えていた。別窓なら映像より前に出る
        # (全画面でも同じ位置に出る)
        self.osd_label = QLabel(
            "", self,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput)
        self.osd_label.setStyleSheet(
            "background: rgba(0, 0, 0, 160); color: #ffffff;"
            " border-radius: 6px; padding: 6px 14px;"
            " font-size: 18pt; font-weight: bold;")
        self.osd_label.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.osd_label.setAttribute(
            Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.osd_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.osd_label.hide()
        self._osd_timer = QTimer(self)
        self._osd_timer.setSingleShot(True)
        self._osd_timer.setInterval(2000)
        self._osd_timer.timeout.connect(self.osd_label.hide)

        # シークバーと再生まわりは1つの部品にまとめる。
        # 全画面ではこれを映像の下に重ねて出し入れする
        self.controls_panel = QWidget()
        # 全画面では映像の上に重ねる。映像描画面の後ろに
        # 隠れないよう、OSD と同じ理由でネイティブ窓にする
        # (2026-12-17)。通常画面ではレイアウトの中の
        # 部品としてそのまま使う
        self.controls_panel.setAttribute(
            Qt.WidgetAttribute.WA_NativeWindow, True)
        self.controls_panel.setMouseTracking(True)
        self.controls_panel.setStyleSheet(
            "background: #14171c; color: #d7dde6;")
        panel_layout = QVBoxLayout(self.controls_panel)
        panel_layout.setContentsMargins(16, 6, 16, 8)
        panel_layout.setSpacing(4)

        self.seek_slider = SeekSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 1000)
        self.seek_slider.setEnabled(False)
        self.seek_slider.setFixedHeight(32)
        self.seek_slider.setStyleSheet(SEEK_SLIDER_STYLE)
        self.seek_slider.sliderPressed.connect(self._seek_started)
        self.seek_slider.sliderReleased.connect(self._seek_finished)
        # 時間表示はシークバーの行の右端 (2026-12-17 TDF決定)。
        # クリックで現在時間と残り時間を切り替える
        self.time_label = TimeLabel(self._toggle_time_remaining)
        self.time_label.setText(time_display_text(
            0, 0, self._time_remaining))
        seek_row = QHBoxLayout()
        seek_row.setContentsMargins(0, 0, 0, 0)
        seek_row.setSpacing(8)
        seek_row.addWidget(self.seek_slider, 1)
        seek_row.addWidget(self.time_label)
        panel_layout.addLayout(seek_row)

        # レイアウトは案Z3 (2026-12-17 TDF決定)。
        # 送り2段 (再生は上段、停止は2段目)、下段1列。
        # ボタン全体は v0.1.6 で小さくした (TDF決定)
        # ボタンの絵はHVE案Dに統一 (2026-12-25 TDF決定)。
        # バルーンは操作名+キーで、同種全部に付ける。
        # キーはTVPの割り当て (左右単独で5秒、Shiftで1秒、
        # , . で1F)
        self.back5_btn = IconButton("back5", "5秒戻る", badge="5")
        self.back5_btn.setToolTip("5秒戻る (← / Ctrl+←)")
        self.back5_btn.clicked.connect(lambda: self.step_seconds(-5000))
        self.back1_btn = IconButton("back1", "1秒戻る", badge="1")
        self.back1_btn.setToolTip("1秒戻る (Shift+←)")
        self.back1_btn.clicked.connect(lambda: self.step_seconds(-1000))
        self.frame_back_btn = IconButton(
            "frame_back", "1フレーム戻る", badge="F")
        self.frame_back_btn.setToolTip("1フレーム戻る (,)")
        self.frame_back_btn.clicked.connect(lambda: self.step_frame(-1))
        self.play_btn = PlayButton()
        self.play_btn.clicked.connect(self.toggle_play)
        # 全画面ボタンは置かない (2026-12-17 TDF決定、案Z3)。
        # 全画面はダブルクリック・F11・Alt+Enter、戻るのは
        # ダブルクリック・Esc・F11・Alt+Enter
        # 停止: 止めて頭に戻り、続き位置を消す (2026-12-16)。
        # 絵は■のみ (2026-12-25 TDF決定)
        self.stop_btn = IconButton("stop", "停止")
        self.stop_btn.setToolTip("停止 (頭に戻る)")
        self.stop_btn.clicked.connect(self.stop_playback)
        # ピッチボタンは下段1列の2番目。案Dでは値だけ
        # 「1.0x」と出し (▼なし)、幅は一番長い表示
        # (0.25x/1.25x/1.75x) が入る92pxにする
        self.rate_btn = ControlButton("1.0x")
        self.rate_btn.setToolTip("ピッチ (再生速度) 1.0x")
        self.rate_btn.setAccessibleName("ピッチ (再生速度)")
        self.rate_menu = QMenu(self.rate_btn)
        # 全画面の操作パネルは最前面の別窓なので、ピッチ選択
        # メニューにも最前面指定を付けないと、パネルの裏に出て
        # 選べない (2026-12-20 TDF指摘)。通常画面でも害はない
        self.rate_menu.setWindowFlags(
            self.rate_menu.windowFlags()
            | Qt.WindowType.WindowStaysOnTopHint)
        # 開くたびに前面へ出す (最前面同士では後から出た方が前)
        self.rate_menu.aboutToShow.connect(self.rate_menu.raise_)
        self.rate_actions = {}
        for rate in PLAYBACK_RATES:
            action = self.rate_menu.addAction(format_playback_rate(rate))
            action.setCheckable(True)
            action.setChecked(rate == DEFAULT_PLAYBACK_RATE)
            action.triggered.connect(
                lambda _checked=False, r=rate: self.set_playback_rate(r))
            self.rate_actions[rate] = action
        self.rate_btn.setMenu(self.rate_menu)
        self.frame_fwd_btn = IconButton(
            "frame_fwd", "1フレーム進む", badge="F")
        self.frame_fwd_btn.setToolTip("1フレーム進む (.)")
        self.frame_fwd_btn.clicked.connect(lambda: self.step_frame(1))
        self.fwd1_btn = IconButton("fwd1", "1秒進む", badge="1")
        self.fwd1_btn.setToolTip("1秒進む (Shift+→)")
        self.fwd1_btn.clicked.connect(lambda: self.step_seconds(1000))
        self.fwd5_btn = IconButton("fwd5", "5秒進む", badge="5")
        self.fwd5_btn.setToolTip("5秒進む (→ / Ctrl+→)")
        self.fwd5_btn.clicked.connect(lambda: self.step_seconds(5000))
        # A-Bリピート (2026-12-16 TDF決定)
        self.ab_a_btn = IconButton("ab_a", "A")
        self.ab_a_btn.setToolTip("今の位置をリピートの始点Aにする")
        self.ab_a_btn.clicked.connect(lambda: self.set_ab_point("A"))
        self.ab_b_btn = IconButton("ab_b", "B")
        self.ab_b_btn.setToolTip("今の位置をリピートの終点Bにする")
        self.ab_b_btn.clicked.connect(lambda: self.set_ab_point("B"))
        self.ab_clear_btn = IconButton("ab_clear", "解除")
        self.ab_clear_btn.setToolTip("リピート区間を解除する")
        self.ab_clear_btn.clicked.connect(self.clear_ab)
        self.transport_btns = [
            self.back5_btn, self.back1_btn, self.frame_back_btn,
            self.play_btn,
            self.frame_fwd_btn, self.fwd1_btn, self.fwd5_btn,
            self.stop_btn, self.rate_btn,
            self.ab_a_btn, self.ab_b_btn, self.ab_clear_btn,
        ]
        for btn in self.transport_btns:
            btn.setEnabled(False)
        # 大きさは案Dの絵の通り。記号ボタン42px幅で統一、
        # 再生52の丸、ピッチは一番長い表示が入る92px。
        # 中心位置は案Z3のままで、すき間が広がる
        for btn in (self.back5_btn, self.back1_btn,
                    self.frame_back_btn, self.frame_fwd_btn,
                    self.fwd1_btn, self.fwd5_btn, self.stop_btn):
            btn.setFixedSize(ICON_BUTTON_WIDTH, 38)
        self.rate_btn.setFixedSize(RATE_BUTTON_WIDTH, 36)
        self.ab_a_btn.setFixedSize(ICON_BUTTON_WIDTH, 36)
        self.ab_b_btn.setFixedSize(ICON_BUTTON_WIDTH, 36)
        self.ab_clear_btn.setFixedSize(ICON_BUTTON_WIDTH, 36)

        # 配置は案Z3 (2026-12-17 TDF決定、layout_z3.png)。
        # 上段 5S 1S 再生 1S 5S、2段目 1F 停止 1F、
        # 下段にピッチ・A・B・解除、解除の右にVol.と音量
        # 縦バー、その下中央にA-B時間表示。全体は左へ8px
        self.volume_label = QLabel("Vol.")
        self.volume_label.setAlignment(
            Qt.AlignmentFlag.AlignHCenter
            | Qt.AlignmentFlag.AlignTop)
        # 絵のVol.はボタン文字より小さい。ピリオドまで
        # バーに隠れず見える大きさにする
        self.volume_label.setStyleSheet("font-size: 11pt;")
        self.volume_slider = QSlider(Qt.Orientation.Vertical)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(max(0, min(100, volume)))
        self.volume_slider.setStyleSheet(VOLUME_SLIDER_STYLE)
        self.volume_slider.valueChanged.connect(self._volume_changed)
        self.ab_label = QLabel("")
        self.ab_label.setAlignment(
            Qt.AlignmentFlag.AlignHCenter
            | Qt.AlignmentFlag.AlignVCenter)
        self.ab_label.setStyleSheet("color: #96e6af;")
        self.controls_area = ControlsArea()
        self.controls_area.set_widgets(
            back5=self.back5_btn, back1=self.back1_btn,
            play=self.play_btn, fwd1=self.fwd1_btn,
            fwd5=self.fwd5_btn, frame_back=self.frame_back_btn,
            stop=self.stop_btn, frame_fwd=self.frame_fwd_btn,
            rate=self.rate_btn, ab_a=self.ab_a_btn,
            ab_b=self.ab_b_btn, ab_clear=self.ab_clear_btn,
            volume_label=self.volume_label,
            volume_slider=self.volume_slider,
            ab_label=self.ab_label)
        panel_layout.addWidget(self.controls_area)
        root.addWidget(self.controls_panel)
        # 全画面でコントロール上をマウスが動いた分も拾う
        # (ボタン等の子部品に吸われると、動かしているのに
        # 3秒で消えてしまう)
        for widget in [self.controls_panel] + \
                self.controls_panel.findChildren(QWidget):
            widget.setMouseTracking(True)
            widget.installEventFilter(self)

        self.status_label = QLabel("")
        self.status_label.setFixedHeight(22)
        root.addWidget(self.status_label)
        # 状態表示は時間で消さず、正常に再生が始まったら
        # 消す (2026-12-18 TDF決定: 時間で消えると確認
        # できない場合がありそうなため)
        # 設定ボタンは置かない (2026-12-17 TDF指摘)。
        # 設定はメニューの「設定」から開く

        self.player.positionChanged.connect(self._position_changed)
        self.player.durationChanged.connect(self._duration_changed)
        self.player.playbackStateChanged.connect(self._state_changed)
        self.player.mediaStatusChanged.connect(self._media_status_changed)
        self.player.errorOccurred.connect(self._player_error)

        # スペースはフォーカスがどこにあっても再生/一時停止に
        # する (2026-12-16 TDF)。ボタンにフォーカスがあると
        # スペースはボタンの押下に使われてしまい、メイン画面の
        # keyPressEvent まで届かない (設定ボタンにフォーカスが
        # あると設定画面が開いていた)。アプリ全体のイベント
        # フィルタで先に拾う
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    # --- ドラッグ&ドロップ (再生画面の範囲内だけ受理) ---

    def _watch_video_drops(self, widget):
        widget.installEventFilter(self)
        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)

    def _video_rect_in_window(self):
        """再生画面の矩形をメイン画面座標で返す。"""
        return QRect(self.video.mapTo(self, QPoint(0, 0)),
                     self.video.size())

    def _drop_inside_video(self, pos_in_window):
        return self._video_rect_in_window().contains(pos_in_window)

    def _handle_drag(self, event, pos_in_window):
        """dragEnter/dragMove 共通。受理したら True。"""
        if (event.mimeData().hasUrls()
                and self._drop_inside_video(pos_in_window)):
            event.acceptProposedAction()
            return True
        event.ignore()
        return False

    def _handle_drop(self, event, pos_in_window):
        """drop 共通。受理して開いたら True。"""
        urls = event.mimeData().urls()
        if urls and self._drop_inside_video(pos_in_window):
            event.acceptProposedAction()
            self.set_input(urls[0].toLocalFile())
            return True
        event.ignore()
        return False

    def dragEnterEvent(self, event):
        self._handle_drag(event, event.position().toPoint())

    def dragMoveEvent(self, event):
        self._handle_drag(event, event.position().toPoint())

    def dropEvent(self, event):
        self._handle_drop(event, event.position().toPoint())

    def eventFilter(self, watched, event):
        # 全画面パネルは別窓なので、パネルにフォーカスがある時の
        # F11 / Alt+Enter / Esc もここで拾う
        if event.type() == QEvent.Type.KeyPress and (
                event.key() == Qt.Key.Key_F11
                or (event.key() in (Qt.Key.Key_Return,
                                    Qt.Key.Key_Enter)
                    and event.modifiers()
                    & Qt.KeyboardModifier.AltModifier)
                or (event.key() == Qt.Key.Key_Escape
                    and self._fullscreen)):
            app = QApplication.instance()
            focus = app.focusWidget() if app is not None else None
            if focus is None or focus.window() in (
                    self, self.controls_panel):
                if event.key() == Qt.Key.Key_Escape:
                    self._exit_fullscreen()
                else:
                    self.toggle_fullscreen()
                return True
        if event.type() in (QEvent.Type.KeyPress,
                            QEvent.Type.KeyRelease) and \
                event.key() == Qt.Key.Key_Space and \
                not event.modifiers() & (
                    Qt.KeyboardModifier.ControlModifier
                    | Qt.KeyboardModifier.AltModifier
                    | Qt.KeyboardModifier.MetaModifier):
            # 設定ダイアログ等の別窓・文字入力欄・開いている
            # メニューでは通常の入力を邪魔しない
            app = QApplication.instance()
            focus = app.focusWidget() if app is not None else None
            if app is not None and \
                    app.activeModalWidget() is None and \
                    app.activePopupWidget() is None and \
                    (self.isActiveWindow()
                     or app.activeWindow() is self.osd_label
                     or app.activeWindow() is self.controls_panel) and not isinstance(
                        focus, (QLineEdit, QTextEdit, QPlainTextEdit,
                                QSpinBox, QComboBox)):
                if event.type() == QEvent.Type.KeyPress and \
                        not event.isAutoRepeat():
                    self.toggle_play()
                # 離した時も止める (ボタンのクリックにしない)
                return True
        if event.type() == QEvent.Type.KeyPress and \
                event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right,
                                Qt.Key.Key_Up, Qt.Key.Key_Down,
                                Qt.Key.Key_Home, Qt.Key.Key_End,
                                Qt.Key.Key_PageUp,
                                Qt.Key.Key_PageDown):
            # カーソルキーは、どこにフォーカスがあっても
            # 上下で音量、左右で早送り・戻しにする
            # (2026-12-17 TDF決定)。音量バーにフォーカスが
            # 残ると画面クリック後でも矢印で音量が動いて
            # しまうため、スライダーでも優先する。
            # Home・End・PageUp・PageDown は何もしない
            # (2026-12-28 TDF「これいらない」)。シークバーに
            # フォーカスがあるとスライダーの標準動作で
            # 先頭・最後尾へ一瞬飛び、音量バーでは音量が
            # 0・100に変わってしまうため、ここで止める。
            # 別窓・文字入力欄・開いているメニューでは
            # 通常の操作を邪魔しない
            app = QApplication.instance()
            focus = app.focusWidget() if app is not None else None
            if app is not None and \
                    app.activeModalWidget() is None and \
                    app.activePopupWidget() is None and \
                    (self.isActiveWindow()
                     or app.activeWindow() is self.osd_label
                     or app.activeWindow() is self.controls_panel) and \
                    (focus is None or focus.window() is self
                     or focus.window() is self.controls_panel) and \
                    not isinstance(
                        focus, (QLineEdit, QTextEdit, QPlainTextEdit,
                                QSpinBox, QComboBox)):
                if event.key() in (Qt.Key.Key_Home,
                                   Qt.Key.Key_End,
                                   Qt.Key.Key_PageUp,
                                   Qt.Key.Key_PageDown):
                    return True
                if event.key() in (Qt.Key.Key_Up,
                                   Qt.Key.Key_Down):
                    if self._volume_key(event.key(),
                                        event.modifiers()):
                        return True
                elif self._seek_key(event.key(),
                                    event.modifiers()):
                    return True
        if event.type() == QEvent.Type.Wheel:
            # ホイール上下で音量上下 (2026-12-18 TDF命令)。
            # 上で上げる、下で下げる。刻みはカーソル上下と
            # 同じ5%。映像上・全画面・操作パネル上でも効く。
            # シークバーや音量バー上でもここで先に拾って
            # 止めるので、二重には効かない。設定ダイアログ等の
            # 別窓や開いているメニューでは通常の操作を邪魔しない
            app = QApplication.instance()
            target_window = watched.window() \
                if isinstance(watched, QWidget) else None
            if app is not None and \
                    app.activeModalWidget() is None and \
                    app.activePopupWidget() is None and \
                    target_window in (self, self.controls_panel):
                delta = event.angleDelta().y()
                if not delta:
                    delta = event.pixelDelta().y()
                if delta:
                    self._wheel_remainder += delta
                    steps = int(self._wheel_remainder / 120)
                    if steps:
                        self._wheel_remainder -= steps * 120
                        self._change_volume(5 * steps)
                    return True
        # 再生画面・子部品宛ての drag/drop は、位置をメイン画面
        # 座標へ直して同じ判定にかける。子部品に吸われて
        # メイン画面まで届かない経路への備え
        if event.type() == QEvent.Type.ChildAdded:
            child = event.child()
            if isinstance(child, QWidget):
                self._watch_video_drops(child)
        elif event.type() == QEvent.Type.MouseMove:
            # 全画面ではマウスを動かしたらコントロールを出す
            self._mouse_moved(event.globalPosition().toPoint())
        elif event.type() == QEvent.Type.MouseButtonPress \
                and self._fullscreen:
            # 全画面でクリックしたら、カーソルを出して3秒を
            # 数え直す (消えたカーソルのままクリックした時に、
            # どこを押したか分かるように。パネルは出さない)。
            # クリック自体の処理はそのまま通す
            target_window = watched.window() \
                if isinstance(watched, QWidget) else None
            if target_window in (self, self.controls_panel):
                self._last_mouse_pos = \
                    event.globalPosition().toPoint()
                self._show_cursor()
                self._hide_timer.start(3000)
        elif event.type() in (QEvent.Type.DragEnter,
                              QEvent.Type.DragMove,
                              QEvent.Type.Drop):
            pos = watched.mapTo(self, event.position().toPoint())
            if event.type() == QEvent.Type.Drop:
                self._handle_drop(event, pos)
            else:
                self._handle_drag(event, pos)
            return True
        return super().eventFilter(watched, event)

    # --- 画面の動き ---

    def show_settings(self):
        SettingsDialog(self).exec()

    def show_about(self):
        mc.show_about(
            self, APP_NAME, VERSION, BUILD_DATE,
            "動画プレイヤーです。指定区間のリピートと、"
            "前の位置からの続き再生ができます。",
            ICON_PNG_PATH)

    def show_video_info(self):
        # 表示＞情報: 動画情報の別窓 (常時表示はしない)
        if self._info_dialog is None:
            self._info_dialog = VideoInfoDialog(self, self._video_info)
        else:
            self._info_dialog.set_info(self._video_info)
        self._info_dialog.show()
        self._info_dialog.raise_()
        self._info_dialog.activateWindow()

    def refresh(self):
        # F5: 開いているファイルを読み直す (家族共用ルール)。
        # 同じ動画なので、位置とA-B区間はそのまま引き継ぐ
        if self._input_path:
            position = self.player.position()
            self.set_input(self._input_path, keep_ab=True,
                           resume_ms=position)

    def open_input_dialog(self):
        start = STORE.get("last_input_dir") or ""
        patterns = " ".join("*" + ext for ext in SUPPORTED_EXTS)
        path, _ = QFileDialog.getOpenFileName(
            self, "動画ファイルを開く", start,
            "動画ファイル (%s);;全てのファイル (*.*)" % patterns)
        if path:
            self.set_input(path)

    def set_input(self, path, keep_ab=False, resume_ms=None):
        problem = video_error(path)
        if problem:
            mc.show_error(self, APP_NAME, problem)
            self._set_status("開けませんでした。")
            return
        # 前の動画の続き位置を覚えてから切り替える
        if self._input_path and os.path.abspath(path) != \
                os.path.abspath(self._input_path):
            self._save_resume()
        self._input_path = path
        STORE.set("last_input_dir", os.path.dirname(path))
        self.file_label.setText(os.path.basename(path))
        # 別の動画を開いたらA-B区間は解除する (2026-12-16)
        if not keep_ab:
            self._ab_a = None
            self._ab_b = None
            self._update_ab_label()
        # 動画情報: 箱を読める形式は箱から、それ以外は
        # ファイルサイズと形式名だけ先に入れ、残りは再生側
        # メタデータで補う。取れない項目は「-」
        ext = os.path.splitext(path)[1].lower()
        if ext in BOX_FORMAT_EXTS:
            self._video_info = parse_mp4_info(path)
            if not self._video_info.get("file_format"):
                self._video_info["file_format"] = ext[1:].upper()
        else:
            self._video_info = {"file_format": ext[1:].upper()}
            try:
                self._video_info["file_size"] = os.path.getsize(path)
            except OSError:
                pass
        if self._info_dialog is not None:
            self._info_dialog.set_info(self._video_info)
        # 続き再生の位置 (読み込み完了後に飛ぶ)
        if resume_ms is None:
            resume_ms = resume_lookup(
                STORE.get("resume_positions"), path)
        self._pending_resume_ms = resume_ms
        self._load_started = False
        self._resume_cleared = False
        self._last_position = 0
        self._last_saved_position = -1
        # ドロップ直後から読み込み中が分かるよう、先にバーを出す
        self._show_loading(path)
        # 同じ動画の開き直し (見終わり後など) は、一度空にして
        # から開く。同じURLのままだと読み込み通知が来ず、
        # 終わりの位置のままになることがある
        if self.player.source() == QUrl.fromLocalFile(path):
            self.player.setSource(QUrl())
        self.player.setSource(QUrl.fromLocalFile(path))
        self._pending_autoplay = True
        # プレイヤーなので開いたら即再生する (2026-12-16)。
        # HVE は編集ソフトなので一時停止で開く、という使い分け
        self.player.play()
        for btn in self.transport_btns:
            btn.setEnabled(True)
        self.seek_slider.setEnabled(True)
        self.status_label.setText(loading_status_text(path))

    # --- 続き再生 ---

    def _save_resume(self, position=None):
        """今の位置を続き位置として覚える (見終わり・停止の直後は除く)。

        位置を指定した場合はその位置を覚える (シーク直後は
        player.position() がまだ古い位置を返すことがあるため)。
        """
        if not self._input_path or self._resume_cleared:
            return
        if position is None:
            position = self.player.position()
        if position <= 0:
            return
        STORE.set("resume_positions", resume_update(
            STORE.get("resume_positions"), self._input_path, position))
        self._last_saved_position = position

    def _clear_resume(self):
        """続き位置を消す (最後まで再生・停止の時)。"""
        if self._input_path:
            STORE.set("resume_positions", resume_remove(
                STORE.get("resume_positions"), self._input_path))
        self._resume_cleared = True
        self._pending_resume_ms = None

    def _show_loading(self, path):
        self._loading = True
        self.loading_bar.show_immediately(loading_status_text(path))

    def _hide_loading(self):
        self._loading = False
        self.loading_bar.finish()

    def _cancel_loading(self):
        # キャンセル: 読み込みを止める。F5で読み直せるよう
        # ファイル名は残し、再生まわりは止めた状態にする
        self._loading = False
        self.player.stop()
        self.player.setSource(QUrl())
        for btn in self.transport_btns:
            btn.setEnabled(False)
        self.seek_slider.setEnabled(False)
        self._set_status("読み込みを中止しました。")

    def _media_status_changed(self, status):
        action = media_status_action(status)
        if action == "show":
            self._load_started = True
            if not self._loading:
                self._show_loading(self._input_path)
        elif action == "hide":
            if self._loading and self._load_started:
                self._hide_loading()
                # 続き再生を先に適用する (情報取得や窓拡大で
                # 例外が出ても続き位置を捨てないため)
                if self._pending_autoplay:
                    # 読み込み前に出した再生指示が効いていない
                    # 場合に備え、読み込み完了でもう一度再生する
                    self.player.play()
                    self._pending_autoplay = False
                if self._pending_resume_ms:
                    duration = self.player.duration()
                    if duration <= 0 or \
                            self._pending_resume_ms < duration:
                        self.player.setPosition(
                            self._pending_resume_ms)
                        self._last_position = self._pending_resume_ms
                    self._pending_resume_ms = None
                self._fill_info_from_metadata()
                # 動画を開いたら最適サイズに拡大する
                # (2026-12-17 TDF決定)
                self._fit_window_to_video()
                # パス付きの状態文言は出さない (HVE と同じ形)。
                # ファイル名は上のファイル名ラベルで分かる
                self._set_status("")
        elif action == "end":
            # 本当に最後まで再生したら、次回は頭から (2026-12-16)
            self._hide_loading()
            self._clear_resume()
            self._set_status("終了しました。")
            # 全画面で再生終了したら、全画面を抜けて入る前の
            # ウィンドウサイズ・位置に戻す (2026-12-26 TDF命令)。
            # 停止ボタンはここを通らないので従来通り全画面のまま。
            # A-Bリピート中は終点で始点へ戻るため、ここには
            # 来ない (区間外で最後まで行った場合は対象)。
            # ただし通知の中でそのまま窓を大きくいじると、
            # 再生側の後片付けと重なって応答しなくなることが
            # あった (2026-12-27 TDF報告: 戻ったが飛び、その後
            # 強制終了)。一拍置いて、通知処理が終わってから
            # 抜ける
            if self._fullscreen:
                QTimer.singleShot(
                    0, self._exit_fullscreen_after_end)
        elif action == "error":
            self._hide_loading()
            self._set_status("再生できませんでした。")

    def _fill_info_from_metadata(self):
        """箱で取れなかった項目を再生側メタデータで補う。

        取れない項目は「-」のまま (推測で埋めない)。
        """
        info = dict(self._video_info)
        if self.player.duration() > 0 and not info.get("duration_ms"):
            info["duration_ms"] = self.player.duration()
        meta = self.player.metaData()

        def value(key):
            try:
                return meta.value(key)
            except Exception:
                return None

        Key = QMediaMetaData.Key
        resolution = value(Key.Resolution)
        if resolution is not None and not info.get("width"):
            try:
                if resolution.width() > 0 and resolution.height() > 0:
                    info["width"] = resolution.width()
                    info["height"] = resolution.height()
            except AttributeError:
                pass
        fps = self.current_fps()
        if fps and not info.get("fps"):
            info["fps"] = fps
        for info_key, meta_key in (
                ("video_codec", Key.VideoCodec),
                ("audio_codec", Key.AudioCodec),
                ("video_bitrate", Key.VideoBitRate),
                ("audio_bitrate", Key.AudioBitRate)):
            found = value(meta_key)
            if found and not info.get(info_key):
                info[info_key] = found
        if info.get("duration_ms") and info.get("file_size") \
                and not info.get("total_bitrate"):
            info["total_bitrate"] = (
                info["file_size"] * 8 * 1000 / info["duration_ms"])
        self._video_info = info
        if self._info_dialog is not None:
            self._info_dialog.set_info(info)

    def _fit_window_to_video(self):
        """動画の最適サイズにウィンドウを合わせる。

        原寸を基本に、画面に収まる範囲まで比率を保って
        縮める (optimal_window_size)。画面の近い側の辺を
        基準にして内側へ大きくする (2026-12-17 TDF決定。
        右上なら左・下へ、左上なら右・下へ)。画面から
        はみ出す場合は画面内に収まるよう寄せる。
        全画面中・最大化中は勝手に変えない。
        """
        if self._fullscreen or self.isFullScreen() \
                or self.isMaximized() or self.isMinimized():
            return
        video_w = self._video_info.get("width") or 0
        video_h = self._video_info.get("height") or 0
        if not video_w or not video_h:
            return
        screen = self.screen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        # 映像以外の高さ (メニュー・ファイル名・操作部分・
        # 状態表示) と、窓枠の分を差し引いて計算する。
        # 読み込みバーは消えた直後でレイアウトが追いついて
        # いないことがあるため、部品の高さから数える
        chrome_h = (self.menuBar().height()
                    + self.top_spacer.height()
                    + max(self.file_label.height(),
                          self.file_label.sizeHint().height())
                    + self.controls_panel.sizeHint().height()
                    + self.status_label.height())
        frame_w = self.frameGeometry().width() - self.width()
        frame_h = self.frameGeometry().height() - self.height()
        width, height = optimal_window_size(
            int(video_w), int(video_h),
            avail.width() - frame_w, avail.height() - frame_h,
            chrome_h,
            self.minimumSize().width(),
            self.minimumSize().height())
        # 画面の近い側の辺を基準にして内側へ大きくする。
        # 右半分にあれば右端基準で左へ、左半分なら左端
        # 基準で右へ。下半分にあれば下端基準で上へ、
        # 上半分なら上端基準で下へ (2026-12-17 TDF決定)
        frame = self.frameGeometry()
        anchor_right = (frame.x() + frame.width() / 2
                        >= avail.x() + avail.width() / 2)
        anchor_bottom = (frame.y() + frame.height() / 2
                         >= avail.y() + avail.height() / 2)
        right = frame.x() + frame.width()
        bottom = frame.y() + frame.height()
        left = frame.x()
        top = frame.y()
        self.resize(width, height)
        frame = self.frameGeometry()
        x = right - frame.width() if anchor_right else left
        y = bottom - frame.height() if anchor_bottom else top
        x = max(avail.x(), min(x, avail.x() + avail.width()
                               - frame.width()))
        y = max(avail.y(), min(y, avail.y() + avail.height()
                               - frame.height()))
        self.move(x + (self.x() - frame.x()),
                  y + (self.y() - frame.y()))

    # --- 操作表示 (OSD) ---

    def _osd_display_text(self, text):
        """OSDに出す文字。全画面の時だけ文字の下に時間を付ける。

        時間はシークバーの右と同じ表示 (現在時間/全体、または
        残り時間/全体。切替状態をそのまま反映) で、表示時間も
        文字と同じ約2秒 (2026-12-24 TDF決定)。通常画面は
        従来通り文字だけ。位置は _last_position を使う:
        早送り・巻き戻し直後は player.position() がまだ
        移動前の値を返すことがあるため。
        """
        if not self._fullscreen:
            return text
        return "%s\n%s" % (text, time_display_text(
            self._last_position, self.player.duration(),
            self._time_remaining))

    def _refresh_osd_text(self):
        """表示中のOSDの文字を今の画面状態に合わせて作り直す。

        全画面の出入りで時間の有無が変わるため。表示時間の
        数え直しはしない。
        """
        base = getattr(self, "_osd_base_text", None)
        if base is None or not self.osd_label.isVisible():
            return
        self.osd_label.setText(self._osd_display_text(base))
        self.osd_label.adjustSize()
        self._place_osd()

    def show_osd(self, text):
        """映像の左上に半透明で約2秒出す (2026-12-16)。

        連続操作では表示を更新して2秒を数え直す。全画面では
        文字の下に時間も出す (2026-12-24 TDF決定)。
        """
        was_active = self.isActiveWindow()
        self._osd_base_text = text
        self.osd_label.setText(self._osd_display_text(text))
        self.osd_label.adjustSize()
        self._place_osd()
        self.osd_label.show()
        self.osd_label.raise_()
        # 別窓を出したことでメイン画面のフォーカスが
        # 奪われたら戻す (奪われるとスペースや左右矢印が
        # 効かなくなる。環境によっては起こる)
        if was_active and not self.isActiveWindow():
            self.activateWindow()
        self._osd_timer.start()

    def _place_osd(self):
        # 映像の左上から少し内側。OSD は別窓なので、
        # 画面上の座標 (global) で置く
        self.osd_label.move(self.video.mapToGlobal(QPoint(16, 16)))

    def _set_status(self, text):
        # 状態表示。時間では消さず、正常に再生が始まったら
        # _state_changed で消す (2026-12-18 TDF決定)
        self.status_label.setText(text)

    def toggle_play(self):
        # 再生ボタン・画面クリック・スペースキー共通。
        # 未読込・中止後は動かさない
        if not self._input_path or self.player.source().isEmpty():
            return
        if self.player.playbackState() == \
                QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self._save_resume()
            self.show_osd("一時停止")
        else:
            # 見終わった状態から再生したら頭から
            duration = self.player.duration()
            if duration > 0 and self.player.position() >= duration:
                self.player.setPosition(0)
                self._last_position = 0
                self._resume_cleared = False
            self.player.play()
            self.show_osd("再生")

    def stop_playback(self):
        # 停止: 止めて頭に戻り、続き位置を消す (2026-12-16)
        if not self._input_path:
            return
        self.player.pause()
        self.player.setPosition(0)
        self._last_position = 0
        self._clear_resume()
        self._update_time_label(0, self.player.duration())
        self._set_status("停止しました。")

    # --- A-Bリピート ---

    def set_ab_point(self, which):
        if not self._input_path:
            return
        self._ab_a, self._ab_b = ab_set(
            self._ab_a, self._ab_b, self.player.position(), which)
        self._update_ab_label()

    def clear_ab(self):
        self._ab_a = None
        self._ab_b = None
        self._update_ab_label()

    def _update_ab_label(self):
        # シークバーの緑の帯と印も一緒に更新する (2026-12-16)。
        # 解除・別動画では両方 None になって消える
        self.seek_slider.set_ab(
            self._ab_a, self._ab_b, self.player.duration())
        if self._ab_a is None and self._ab_b is None:
            self.ab_label.setText("")
            return
        a_text = (format_time_ms(self._ab_a)
                  if self._ab_a is not None else "-")
        b_text = (format_time_ms(self._ab_b)
                  if self._ab_b is not None else "-")
        self.ab_label.setText("A %s - B %s" % (a_text, b_text))

    # --- 画面クリックと全画面 ---

    def _video_pressed(self):
        # シングルクリックの確定を250ミリ秒遅らせる。
        # その間に2回目が来たらダブルクリックとして扱い、
        # 再生/一時停止はしない
        import time
        now = int(time.monotonic() * 1000)
        # 非アクティブからのクリックはアクティブ化だけにし、
        # 一時停止/再生の切り替えはしない (2026-12-17
        # TDF決定)。判定は2通り:
        # - クリック時点でまだ非アクティブ
        # - 非アクティブからアクティブになった直後
        #   (150ミリ秒以内) のクリック。Windows では
        #   アクティブ化の通知がクリックより先に届くため
        app = QApplication.instance()
        osd_active = app is not None \
            and app.activeWindow() in (self.osd_label,
                                   self.controls_panel)
        if (not self.isActiveWindow() and not osd_active) or (
                not osd_active
                and self._activated_ms is not None
                and now - self._activated_ms < 150):
            self._activation_press_ms = now
            self._click_timer.stop()
            return
        if now - self._last_press_ms < 300:
            self._click_timer.stop()
        else:
            self._click_timer.start()
        self._last_press_ms = now

    def _video_double_clicked(self):
        self._click_timer.stop()
        # 非アクティブからの1回目はダブルクリックに数えない
        # (2026-12-17 TDF決定)。アクティブ化クリックの直後
        # (ダブルクリックと判定される間隔内) に来た
        # ダブルクリックは、アクティブ化後の2回目として
        # 全画面にはしない
        import time
        now = int(time.monotonic() * 1000)
        if self._activation_press_ms is not None \
                and now - self._activation_press_ms < 600:
            self._activation_press_ms = None
            return
        self.toggle_fullscreen()

    def toggle_fullscreen(self):
        if self._fullscreen:
            self._exit_fullscreen()
        else:
            self._enter_fullscreen()

    def _exit_fullscreen_after_end(self):
        """再生終了で全画面を抜ける (通知から一拍置いた後)。

        一拍の間に手動で抜けていたり、再生し直していたり
        したら何もしない。
        """
        if not self._fullscreen:
            return
        if self.player.mediaStatus() != \
                QMediaPlayer.MediaStatus.EndOfMedia:
            return
        self._exit_fullscreen()

    def _enter_fullscreen(self):
        if self._fullscreen:
            return
        # 入る前の形は geometry() で覚え、setGeometry() で
        # 戻す対にする。ただし戻す順番とタイミングが肝心で、
        # パネルをレイアウトへ戻す前に当てたり、showNormal
        # 直後の落ち着く前に一度だけ当てたりすると、
        # Windowsでは位置・大きさがずれる
        # (2026-12-27 TDF報告「飛んだ」)。抜ける側で
        # レイアウトへ戻してから当て、一拍置いてもう一度
        # 同じ形を当てる。
        # saveGeometry / restoreGeometry の対は、画面に
        # 収まるよう Qt 側で位置を寄せてしまうため、一部
        # はみ出して置いていた形がそのまま戻らないので
        # 使わない。
        # 最大化していたかどうかも一緒に覚え、抜ける時に
        # 最大化へ戻す (通常形は OS 側が覚えている)
        self._normal_geometry = self.geometry()
        self._was_maximized = bool(
            self.windowState()
            & Qt.WindowState.WindowMaximized)
        # 抜けた後の遅延復元が、再び入った全画面へ
        # 割り込まないよう、入るたびに世代を進める
        self._fullscreen_seq = getattr(
            self, "_fullscreen_seq", 0) + 1
        self._fullscreen = True
        self.menuBar().hide()
        self.top_spacer.hide()
        self.file_label.hide()
        self.status_label.hide()
        # コントロールをレイアウトから外し、別窓にして映像の
        # 下に重ねる。同じ窓の子部品のままだと、Windowsでは
        # 映像描画面が前面に強制され raise_() してもパネルが
        # 映像の後ろに隠れる (OSDで実証済み。2026-12-18
        # TDF指摘「全画面パネルがまだ出ない」)
        self._root_layout.removeWidget(self.controls_panel)
        # フォーカスを持ったまま親を変えると落ちる環境がある
        focus = QApplication.instance().focusWidget()
        if focus is not None and focus.window() is self:
            focus.clearFocus()
        self.controls_panel.hide()
        self.controls_panel.setParent(
            self,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint)
        self.controls_panel.setAttribute(
            Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.controls_panel.setStyleSheet(
            "background: rgba(30, 30, 30, 200);")
        self.showFullScreen()
        self._place_controls()
        # 入った瞬間は映像だけにする (2026-12-16 TDF
        # 「全部画面にして！(マウス動かすまで)」)。
        # マウスを動かすまでコントロールは出さない。
        # 入る前からマウスが動いていても同じ
        self.controls_panel.hide()
        # 表示中のOSDがあれば全画面の形 (時間付き) にする
        self._refresh_osd_text()
        self._show_cursor()
        self._last_mouse_pos = QCursor.pos()
        # カーソルも、止まったまま3秒で消える
        # (パネルは出さないまま。2026-12-20 TDF命令)
        self._hide_timer.start(3000)
        self._cursor_timer.start()

    def _restore_normal_shape(self, seq):
        """全画面に入る前の位置・大きさ (最大化含む) へ戻す。

        seq は入った時の世代。再び全画面に入っていたり、
        窓が閉じていたりしたら何もしない。
        """
        if self._fullscreen or not self.isVisible():
            return
        if seq != getattr(self, "_fullscreen_seq", 0):
            return
        if getattr(self, "_was_maximized", False):
            # 通常形は OS 側が覚えているので触らず、
            # 最大化状態だけ戻す
            if not self.isMaximized():
                self.showMaximized()
            return
        if self.isMaximized():
            self.showNormal()
        # geometry() で覚えた形を setGeometry() で戻す対。
        # 一拍置いた2回目も同じ形を当てるので、1回目が
        # 落ち着く前の状態に引っ張られていても直る
        rect = getattr(self, "_normal_geometry", None)
        if rect is not None:
            self.setGeometry(rect)
        # 復元先がまるごと画面外なら画面内へ寄せる
        # (モニタ構成が変わった時などに窓が見失われない
        # ように)。一部はみ出して置いていた形は、そのまま
        # 戻す (勝手に寄せるとそれ自体が「飛ぶ」になる)
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        avail = screen.availableGeometry()
        frame = self.frameGeometry()
        if frame.intersects(avail):
            return
        dx = avail.x() - frame.x()
        dy = avail.y() - frame.y()
        # move() は窓枠の内側 (geometry) の左上を指定する
        self.move(self.geometry().x() + dx,
                  self.geometry().y() + dy)

    def _exit_fullscreen(self):
        if not self._fullscreen:
            return
        self._fullscreen = False
        # パネル別窓からメイン画面へ戻るアクティブ化は、
        # アクティブ化クリック判定の対象にしない
        self._panel_return = True
        self._hide_timer.stop()
        self._cursor_timer.stop()
        # 全画面を抜けたらカーソルは必ず表示に戻す
        self._show_cursor()
        self.showNormal()
        self.menuBar().show()
        self.top_spacer.show()
        self.file_label.show()
        self.status_label.show()
        # コントロールを元の場所 (映像の下) へ戻す。
        # 位置・大きさの復元は、パネルをレイアウトへ
        # 戻し終わってから行う。先に復元して後から
        # レイアウトへ入れると、再計算に引っ張られて
        # 形がずれる余地がある (2026-12-27 TDF報告)
        self.controls_panel.setStyleSheet(
            "background: #14171c; color: #d7dde6;")
        focus = QApplication.instance().focusWidget()
        if focus is not None:
            focus.clearFocus()
        self.controls_panel.hide()
        self.controls_panel.setParent(self._central,
                                      Qt.WindowType.Widget)
        index = self._root_layout.indexOf(self.status_label)
        self._root_layout.insertWidget(index, self.controls_panel)
        self.controls_panel.show()
        # 入る前の形へ戻す。showNormal 直後とレイアウト
        # 再計算が落ち着く前だと Windows でずれることが
        # あるため、その場で一度戻し、一拍置いてもう一度
        # 同じ形へ戻す (世代が変わっていたら何もしない)
        seq = getattr(self, "_fullscreen_seq", 0)
        self._restore_normal_shape(seq)
        QTimer.singleShot(
            0, lambda: self._restore_normal_shape(seq))
        self.activateWindow()
        # 表示中のOSDがあれば通常画面の形 (文字だけ) に戻す
        self._refresh_osd_text()

    def _place_controls(self):
        # 全画面のコントロールを画面の下端に置く
        if not self._fullscreen:
            return
        width = self._central.width()
        height = self.controls_panel.sizeHint().height()
        # 別窓なので画面座標で置く
        top_left = self._central.mapToGlobal(
            QPoint(0, self._central.height() - height))
        self.controls_panel.setGeometry(
            top_left.x(), top_left.y(), width, height)
        # メニューやモーダル窓 (エラー表示等) が開いている
        # 間はパネルを前面へ出さない。マウス移動のたびに
        # raise_() すると、ピッチ選択メニューやエラー表示が
        # パネルの裏へ回って選べなく・気づけなくなる
        # (メニュー: 2026-12-20 TDF指摘、エラー最前面:
        # 2026-12-20 TDF決定)
        app = QApplication.instance()
        if app is None or (app.activePopupWidget() is None
                           and app.activeModalWidget() is None):
            self.controls_panel.raise_()

    def _show_controls(self):
        if not self._fullscreen:
            return
        # メニューやモーダル窓 (エラー表示等) が開いている
        # 間はパネルを出したり前面へ出したりしない。出ている
        # パネルはそのまま残し、消す判定は _hide_controls が
        # 開いている間は先送りする
        app = QApplication.instance()
        if app is not None and (app.activePopupWidget() is not None
                                or app.activeModalWidget()
                                is not None):
            return
        self._place_controls()
        self.controls_panel.show()
        self.controls_panel.raise_()
        self._hide_timer.start(3000)

    def _hide_controls(self):
        # マウスが止まって3秒で、コントロールとカーソルを
        # 消す (コントロールは2026-12-16、カーソルは
        # 2026-12-20 TDF命令。同じ3秒)。
        # コントロール上にマウスが乗っていても、動いていな
        # ければ消す (乗っている間ずっと出続けるのを防ぐ)。
        # ただしボタン押しっぱなし (シークバー等のドラッグ中)
        # やメニュー・別窓が開いている間は、操作の邪魔に
        # なるので消さず、少し待って見直す
        if not self._fullscreen:
            return
        app = QApplication.instance()
        if QApplication.mouseButtons() \
                != Qt.MouseButton.NoButton or (
                    app is not None and (
                        app.activePopupWidget() is not None
                        or app.activeModalWidget() is not None)):
            self._hide_timer.start(500)
            return
        self.controls_panel.hide()
        self._hide_cursor()
        self._last_mouse_pos = QCursor.pos()

    def _hide_cursor(self):
        # 全画面中だけカーソルを消す。映像描画面 (ネイティブ
        # 子窓) の上でも消えるよう、窓ごとの指定ではなく
        # アプリ全体の上書きカーソルを使う
        if not self._fullscreen or self._cursor_hidden:
            return
        QApplication.setOverrideCursor(
            QCursor(Qt.CursorShape.BlankCursor))
        self._cursor_hidden = True

    def _show_cursor(self):
        if not self._cursor_hidden:
            return
        QApplication.restoreOverrideCursor()
        self._cursor_hidden = False

    def _mouse_moved(self, global_pos):
        # 全画面でマウスが実際に動いた時だけ、カーソルと
        # コントロールを出す
        if not self._fullscreen:
            return
        if global_pos == self._last_mouse_pos:
            return
        self._last_mouse_pos = global_pos
        self._show_cursor()
        self._show_controls()

    def _poll_cursor(self):
        # 全画面中、カーソル位置の変化を見張る。
        # 映像描画面にマウス移動イベントを吸われても、
        # 位置が変わればここで拾える
        self._mouse_moved(QCursor.pos())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_controls()
        if self.osd_label.isVisible():
            self._place_osd()

    def moveEvent(self, event):
        super().moveEvent(event)
        # OSD は別窓なので、窓の移動に合わせて置き直す
        if hasattr(self, "osd_label") and self.osd_label.isVisible():
            self._place_osd()

    def mouseMoveEvent(self, event):
        self._mouse_moved(event.globalPosition().toPoint())
        super().mouseMoveEvent(event)

    def current_fps(self):
        """動画の fps (メタデータ)。取れなければ None。"""
        try:
            value = self.player.metaData().value(
                QMediaMetaData.Key.VideoFrameRate)
        except Exception:
            return None
        try:
            fps = float(value)
        except (TypeError, ValueError):
            return None
        return fps if 0 < fps <= 1000 else None

    def _seek_to(self, target):
        """指定位置へ移動する (ボタン・キー・シークバー共通)。

        動画終了後は停止状態で、位置を変えるだけでは
        フレームが出ず黒いままになる (2026-12-30 TDF報告)。
        終了後の移動では一時停止状態にしてから位置を変え、
        その位置の画像を出す。「終了しました。」は消し、
        移動先を続き位置として覚える (2026-12-30・31 TDF決定)。
        """
        ended = self.player.mediaStatus() == \
            QMediaPlayer.MediaStatus.EndOfMedia
        if ended:
            self.player.pause()
        self._last_position = target
        self.player.setPosition(target)
        self._update_time_label(target, self.player.duration())
        if ended:
            self._set_status("")
            self._resume_cleared = False
            self._save_resume(target)

    def step_frame(self, direction):
        """1フレーム進む / 戻る。再生中なら一時停止してから動かす。"""
        if not self._input_path:
            return
        if self.player.playbackState() == \
                QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        target = frame_step_target(
            self.player.position(), self.player.duration(),
            self.current_fps(), direction)
        self._seek_to(target)

    def step_seconds(self, delta_ms):
        """1秒 / 5秒の前後移動。再生状態は維持する。"""
        if not self._input_path:
            return
        target = seek_target(
            self.player.position(), self.player.duration(), delta_ms)
        self._seek_to(target)
        seconds = abs(delta_ms) // 1000
        self.show_osd("%s %d秒" % (
            "早送り" if delta_ms > 0 else "巻き戻し", seconds))

    def _seek_key(self, key, modifiers):
        """左右矢印の移動。処理したら True。

        単独で5秒 (2026-12-17 TDF命令「→で5秒進む、
        ←で5秒戻る」)、Shift+左右で1秒、Ctrl+左右で5秒。
        コマ送りは , . キーと 1F ボタンで行う。
        早送り・巻き戻しの OSD は step_seconds が出す。
        """
        if key not in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            return False
        if modifiers & (Qt.KeyboardModifier.AltModifier
                        | Qt.KeyboardModifier.MetaModifier):
            return False
        direction = -1 if key == Qt.Key.Key_Left else 1
        if modifiers & Qt.KeyboardModifier.ShiftModifier \
                and not modifiers & Qt.KeyboardModifier.ControlModifier:
            self.step_seconds(direction * 1000)
        else:
            self.step_seconds(direction * 5000)
        return True

    def keyPressEvent(self, event):
        # スペースで再生/一時停止、Alt+Enter / F11 で全画面切替、
        # 全画面中の Esc は全画面を抜ける (通常画面の Esc は終了)。
        # 左右矢印単独で5秒、Shift+左右で1秒、Ctrl+左右で5秒、
        # , . キーで1F移動。上下矢印で音量変更。
        # カーソルキーはフォーカス位置によらず効く
        # (通常は eventFilter が先に拾う)
        key = event.key()
        if key == Qt.Key.Key_Escape and self._fullscreen:
            self._exit_fullscreen()
            event.accept()
            return
        if key == Qt.Key.Key_F11 or (
                key in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and event.modifiers()
                & Qt.KeyboardModifier.AltModifier):
            self.toggle_fullscreen()
            event.accept()
            return
        if key == Qt.Key.Key_Space:
            self.toggle_play()
            event.accept()
            return
        if key == Qt.Key.Key_Comma:
            self.step_frame(-1)
            event.accept()
            return
        if key == Qt.Key.Key_Period:
            self.step_frame(1)
            event.accept()
            return
        if key in (Qt.Key.Key_Home, Qt.Key.Key_End,
                   Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            # 何もしない (2026-12-28 TDF)。通常は
            # eventFilter が先に止める
            event.accept()
            return
        if self._volume_key(key, event.modifiers()):
            event.accept()
            return
        if self._seek_key(key, event.modifiers()):
            event.accept()
            return
        super().keyPressEvent(event)

    def _state_changed(self, state):
        # 再生ボタンは文字ではなく印で示す。
        # 再生中は一時停止の印、それ以外は三角
        self.play_btn.set_playing(
            state == QMediaPlayer.PlaybackState.PlayingState)
        # 正常に再生が始まったら状態表示を消す
        # (停止・終了・エラーとも。2026-12-18 TDF決定)
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.status_label.setText("")

    def _duration_changed(self, duration):
        self._update_time_label(self.player.position(), duration)
        # 長さが分かったらA-Bの印の位置も決め直す
        self.seek_slider.set_ab(self._ab_a, self._ab_b, duration)

    def _position_changed(self, position):
        duration = self.player.duration()
        # A-Bリピート: 区間の中を再生して終点を跨いだら始点へ。
        # 区間外へシークした場合は引き戻さない (2026-12-16)
        playing = self.player.playbackState() == \
            QMediaPlayer.PlaybackState.PlayingState
        if ab_should_repeat(self._ab_a, self._ab_b,
                            self._last_position, position, playing):
            self._last_position = self._ab_a
            self.player.setPosition(self._ab_a)
            return
        self._last_position = position
        if not self._seeking and duration > 0:
            self.seek_slider.setValue(
                int(position * 1000 / duration))
        self._update_time_label(position, duration)
        # 続き位置は5秒進むごとに覚える (急な終了への備え)
        if playing and self._pending_resume_ms is None and \
                position - self._last_saved_position >= 5000:
            self._save_resume()

    def _update_time_label(self, position, duration):
        self.time_label.setText(time_display_text(
            position, duration, self._time_remaining))

    def _toggle_time_remaining(self):
        """時間表示を現在時間と残り時間で切り替える。
        状態は次回起動時も保持する (2026-12-17)。"""
        self._time_remaining = not self._time_remaining
        STORE.set("time_remaining", self._time_remaining)
        self._update_time_label(
            self.player.position(), self.player.duration())

    def _seek_started(self):
        self._seeking = True

    def _seek_finished(self):
        self._seeking = False
        duration = self.player.duration()
        if duration > 0:
            target = int(self.seek_slider.value() * duration / 1000)
            # シーク先を「前の位置」にして、区間外へ飛んだ時に
            # 終点を跨いだ扱いにしない (_seek_to が行う)
            self._seek_to(target)
            self._save_resume(target)

    def set_playback_rate(self, rate):
        """再生速度を変える。起動中は保持、再起動で1.0に戻る。"""
        if rate not in PLAYBACK_RATES:
            return
        self.playback_rate = rate
        self.player.setPlaybackRate(rate)
        self.rate_btn.setText(format_playback_rate(rate))
        self.rate_btn.setToolTip(
            "ピッチ (再生速度) " + format_playback_rate(rate))
        for r, action in self.rate_actions.items():
            action.setChecked(r == rate)
        # 速度の表示は「ピッチ：1.5x」の形 (2026-12-16 TDF指定)
        self.show_osd("ピッチ：%s" % format_playback_rate(rate))

    def _volume_key(self, key, modifiers):
        """上下矢印の音量変更。処理したら True。

        上で上げる、下で下げる。刻みは5% (2026-12-17、
        TDF未指定のため5%刻み)。音量バーは縦で、
        カーソルの向きと合わせる。
        """
        if key not in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            return False
        if modifiers & (Qt.KeyboardModifier.ControlModifier
                        | Qt.KeyboardModifier.AltModifier
                        | Qt.KeyboardModifier.MetaModifier):
            return False
        self._change_volume(5 if key == Qt.Key.Key_Up else -5)
        return True

    def _change_volume(self, delta):
        """音量を delta% 変えて「ボリューム：n%」を出す。"""
        value = max(0, min(100, self.volume_slider.value() + delta))
        # 値が変われば _volume_changed がOSDを出す。
        # 端で変わらない時も今の音量を出す
        self.volume_slider.setValue(value)
        self.show_osd("ボリューム：%d%%" % value)

    def _volume_changed(self, value):
        # 前回値として保存し、次回起動時もこの値で始める
        # (2026-12-20 TDF命令)。
        # 変更中は左上に「ボリューム：n%」を出す
        # (2026-12-17 TDF決定)
        STORE.set("volume", int(value))
        self.audio.setVolume(value / 100.0)
        self.show_osd("ボリューム：%d%%" % value)

    def _player_error(self, error, message):
        if error == QMediaPlayer.Error.NoError:
            return
        self._hide_loading()
        text = "再生できませんでした。"
        if message:
            text += "\n" + message
        if self._input_path:
            text += "\n" + self._input_path
        self._set_status("再生できませんでした。")
        mc.show_error(self, APP_NAME, text)

    def changeEvent(self, event):
        super().changeEvent(event)
        # アクティブ/非アクティブの切り替わりを覚える
        # (非アクティブからの画面クリック判定に使う)。
        # 起動時の最初のアクティブ化は対象にしない
        # (開いてすぐのクリックを無効にしないため)
        if event.type() == QEvent.Type.ActivationChange:
            if self.isActiveWindow():
                import time
                now = int(time.monotonic() * 1000)
                # OSDに奪われてすぐ戻ってきた場合は対象外。
                # 時間が経っていれば、他所から戻ってきた
                # ものとしてアクティブ化時刻を記録する
                osd_return = (self._deactivated_by_osd_ms
                              is not None and now
                              - self._deactivated_by_osd_ms < 300) \
                    or getattr(self, "_panel_return", False)
                self._panel_return = False
                if self._ever_active and not self._is_active \
                        and not osd_return:
                    self._activated_ms = now
                self._deactivated_by_osd_ms = None
                self._is_active = True
                self._ever_active = True
            else:
                self._is_active = False
                app = QApplication.instance()
                if app is not None and hasattr(self, "osd_label") \
                        and app.activeWindow() in (self.osd_label,
                        getattr(self, "controls_panel", None)):
                    import time
                    self._deactivated_by_osd_ms = int(
                        time.monotonic() * 1000)
        # 最小化したら別窓の OSD も消す (残らないように)
        if event.type() == QEvent.Type.WindowStateChange \
                and self.isMinimized() \
                and hasattr(self, "osd_label"):
            self.osd_label.hide()
            if hasattr(self, "controls_panel"):
                self.controls_panel.hide()

    def closeEvent(self, event):
        # 続き位置を覚えてから閉じる (見終わり・停止の直後は除く)
        self.osd_label.hide()
        self.controls_panel.hide()
        self._save_resume()
        if self._fullscreen:
            self._exit_fullscreen()
        self.player.stop()
        super().closeEvent(event)


def add_multimedia_plugin_path(app):
    """マルチメディアのプラグイン置き場 (同梱分) を足す。

    addLibraryPath は「plugins フォルダそのもの」を指す形でないと
    multimedia プラグインが見つからず、再生が始まらない
    (2026-12-12 実機で確認: No QtMultimedia backends found)。
    """
    local_plugins = os.path.join(
        BASE_DIR, "python", "Lib", "site-packages", "PySide6",
        "plugins")
    if os.path.isdir(local_plugins):
        app.addLibraryPath(local_plugins)
        return local_plugins
    return None


# ----------------------------------------------------------------------
# 起動中のTVPへ動画を渡す (単一起動のまま開き直す)
# ----------------------------------------------------------------------
# 複数起動は家族共通で禁止だが、起動中に動画ファイルを
# ダブルクリックしたら、その動画を起動中のTVPで開く
# (2026-12-18 TDF命令)。2つ目の起動はファイルパスを
# ローカルソケット (Windowsでは名前付きパイプ) で
# 起動中のTVPへ渡して、すぐ終了する。

def _instance_server_name():
    """起動中TVPへの受け渡し窓口の名前。利用者ごとに分ける。"""
    try:
        user = getpass.getuser()
    except Exception:
        user = ""
    return "T_VideoPlayer-%s" % (user or "default")


def _send_to_running_instance(path):
    """起動中のTVPへ動画パスを渡す。渡せたら True。

    path が None の時は「窓を前面に出して」だけを伝える
    (ファイル無しの2つ目起動)。起動直後で受け口がまだ
    できていない場合に備え、少しの間くり返し試す。
    """
    if sys.platform == "win32":
        # 起動中TVPが窓を前面に出せるよう許可しておく
        # (Windowsの前面化制限対策。失敗しても続ける)
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        except Exception:
            pass
    payload = json.dumps({"path": path}).encode("utf-8")
    deadline = time.monotonic() + 3.0
    while True:
        sock = QLocalSocket()
        sock.connectToServer(_instance_server_name())
        if sock.waitForConnected(300):
            sock.write(payload)
            sock.flush()
            if sock.bytesToWrite() == 0 \
                    or sock.waitForBytesWritten(2000):
                # 受け取った合図を待ってから終わる
                # (渡す前に終了して取りこぼさないため)
                sock.waitForReadyRead(2000)
                sock.disconnectFromServer()
                return True
            sock.abort()
            return False
        sock.abort()
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)


class InstanceServer:
    """起動中TVP側の受け口。渡された動画を開き、窓を前面に出す。"""

    def __init__(self, window):
        self.window = window
        self.server = QLocalServer()
        # 前回の異常終了で残った受け口があれば片付ける
        QLocalServer.removeServer(_instance_server_name())
        self.server.newConnection.connect(self._on_connection)
        self.server.listen(_instance_server_name())

    def _on_connection(self):
        sock = self.server.nextPendingConnection()
        if sock is None:
            return
        sock.readyRead.connect(lambda: self._on_ready(sock))
        sock.disconnected.connect(sock.deleteLater)
        # すでに届いている分があればすぐ読む
        if sock.bytesAvailable():
            self._on_ready(sock)

    def _on_ready(self, sock):
        data = bytes(sock.readAll())
        if not data:
            return
        try:
            path = json.loads(data.decode("utf-8")).get("path")
        except (ValueError, UnicodeDecodeError, AttributeError):
            path = None
        # 受け取った合図を返す (2つ目の起動はこれを待つ)
        sock.write(b"OK")
        sock.flush()
        window = self.window
        if window.isMinimized():
            window.showNormal()
        window.raise_()
        window.activateWindow()
        if path:
            # 自動再生・続き位置は通常の開き方と同じ
            window.set_input(path)


def main():
    # タスクバーで兄弟アプリとまとめられないよう名乗る
    # (QApplication を作る前。家族共通部品)
    # AL (AppLauncher) から開いても別タスクとして開くための名乗り
    # (2026-12-16、ルール。QApplication を作る前)
    mc.set_app_user_model_id("TDF.T_VideoPlayer")
    # ピッチ補正が使える ffmpeg バックエンドを明示する
    # (windowsmediaplugin も同梱のため。2026-12-15)
    os.environ["QT_MEDIA_BACKEND"] = "ffmpeg"
    app = QApplication(sys.argv)
    add_multimedia_plugin_path(app)
    mc.apply_base_palette(app)
    app.setStyleSheet(app.styleSheet() + SCROLLBAR_STYLE)
    # 2重起動の禁止 (家族共通の決まり)。すでに起動していたら、
    # 渡された動画を起動中のTVPで開いてもらい、自分は終了する
    # (2026-12-18 TDF命令)。ファイル無しの時は起動中の窓を
    # 前面に出す。受け渡しに失敗した時だけ従来の表示を出す
    lock = mc.acquire_single_instance("T_VideoPlayer.lock")
    if lock is None:
        path = sys.argv[1] if len(sys.argv) > 1 else None
        if _send_to_running_instance(path):
            return
        mc.notify_already_running(APP_NAME)
        return
    app._lock = lock  # ロックをアプリと一緒に生かしておく
    # 全体の文字の大きさ (覚えた大きさ、無ければ既定の14ポイント)
    size = int(STORE.get("font_size") or DEFAULT_FONT_SIZE)
    font = app.font()
    font.setPointSize(size)
    app.setFont(font)
    app.setWindowIcon(mc.load_app_icon(ICON_PNG_PATH))
    window = MainWindow()
    # 2つ目の起動から動画を受け取る受け口を開く
    app._instance_server = InstanceServer(window)
    window.show()
    # 保存済みの文字サイズを、起動直後の表示にも効かせる
    # (app.setFont だけでは Windows で効かない前例があるため)
    apply_font_size(size)
    # コマンドラインで動画ファイルを渡されたら、それを開く
    # (ファイルの関連付けで開かれた場合もここに来る)
    if len(sys.argv) > 1:
        window.set_input(sys.argv[1])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
