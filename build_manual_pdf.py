# -*- coding: utf-8 -*-
# TVP 仕様書 (マニュアル) PDF を作る (WTH の build_manual_pdf.py と同じ方式)
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import (QTextDocument, QPdfWriter, QPageSize, QPageLayout,
                           QFont, QImage)
from PySide6.QtCore import QMarginsF, QSizeF, QUrl

app = QApplication(sys.argv)

SHOTS = os.path.join(BASE, "shots")
OUT = sys.argv[1]

writer = QPdfWriter(OUT)
writer.setPageSize(QPageSize(QPageSize.A4))
writer.setResolution(300)
writer.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Millimeter)
writer.setTitle("T_VideoPlayer (TVP) 仕様書")
writer.setCreator("バルダ")

doc = QTextDocument()
doc.setDefaultFont(QFont("Noto Sans CJK JP", 46))
full = writer.pageLayout().fullRectPixels(300)
margin_px = int(15 / 25.4 * 300)
doc.setPageSize(QSizeF(full.width() - 2 * margin_px,
                       full.height() - 2 * margin_px))

IMGS = {
    "img01": ("01-main.png", 2000),
    "img02": ("02-info.png", 800),
    "img03": ("03-fullscreen.png", 2000),
    "img04": ("04-settings.png", 800),
}
for key, (fname, _w) in IMGS.items():
    doc.addResource(QTextDocument.ImageResource, QUrl(key),
                    QImage(os.path.join(SHOTS, fname)))


def img(key):
    _f, w = IMGS[key]
    return ("<p align='center'><img src='%s' width='%d'></p>"
            "<p align='center' style='font-size:37pt; color:#666666'>"
            "※画面は開発中のものです</p>" % (key, w))


H1 = "style='font-size:92pt; font-weight:bold'"
H2 = "style='font-size:62pt; font-weight:bold; page-break-before: always'"
H2N = "style='font-size:62pt; font-weight:bold'"
P = "style='font-size:46pt; line-height:1.5'"
LI = "style='font-size:46pt; line-height:1.5'"
PRE = "style='font-size:40pt; line-height:1.4'"


html = f"""
<p {H1}>T_VideoPlayer (TVP) 仕様書</p>
<p {P}>v0.1.26 / 2027年1月2日</p>

<h2 {H2N}>1. 目的</h2>
<p {P}>動画プレイヤー T_VideoPlayer の最初の形。
HyperVideoEditor (HVE) のプレイヤー部分を土台に、編集用の
余白を無くして映像をウィンドウいっぱいに広げた
「見るための」アプリ。字幕はまだ出さない
(HVE 側で見た目が決まるまで)。</p>

<h2 {H2}>2. メイン画面</h2>
{img('img01')}
<ul>
<li {LI}>映像表示がウィンドウいっぱい。下にシークバーと再生まわり</li>
<li {LI}>対応形式は mp4 / m4v / mov / mkv / webm / avi / wmv /
mpg / mpeg / ts。ドロップ受付は黒い再生画面だけ。
複数ドロップしたら最初の1本だけ開く。プレイリストは無い</li>
<li {LI}>開く・ドロップしたら即再生する。同じ動画は前の位置から
続き再生する (パスで1000本まで。最後まで見たものと
停止を押したものは次回頭から)</li>
<li {LI}>再生まわりは送りボタン2段。ボタンの絵はHVEと統一した
記号+小さい数字 (5秒=三角3つ+5、1秒=三角2つ+1、
1フレーム=縦棒+三角+F、停止=■のみ)。上段は5秒戻る、1秒戻る、
緑の丸い再生ボタン、1秒進む、5秒進む、2段目は1フレーム戻る、
停止、1フレーム進む。下段はピッチボタン (値だけ「1.0x」)、
A・B (緑のリピート矢印)、解除 (円に赤い斜線)、解除の右に
「Vol.」と縦の音量バー、その下中央にA-B時間表示。
ボタンの間は隣同士8px、再生の両脇24pxで段ごとに中央揃え。
全画面ボタンは無く、設定はメニューから開く</li>
<li {LI}>画面クリックとスペースキーで再生 / 一時停止。
→キー単独で5秒進み、←キー単独で5秒戻る
(Shift+左右で1秒、Ctrl+左右で5秒、, . キーでコマ送り)。
Home・End・PageUp・PageDown は何もしない。
速度は0.25〜2.0倍、ピッチ補正有効。音量は前回値で始める (初回50%)</li>
<li {LI}>操作表示 (OSD): 操作したら映像の左上に半透明で約2秒、
再生・一時停止・早送り・巻き戻し (秒数付き)・速度変更
(「ピッチ：1.5x」)・音量変更 (「ボリューム：n%」) を出す。
全画面では文字の下に時間も出す (シークバーの右と同じ表示で
現在時間/全体、または残り時間/全体。表示時間は文字と同じ
約2秒)。通常画面は文字だけ。
映像の後ろに隠れないよう別窓で出す</li>
</ul>

<h2 {H2}>3. A-Bリピート</h2>
<ul>
<li {LI}>Aで始点、Bで終点を決め、解除まで無限に繰り返す</li>
<li {LI}>終点が始点より前なら入れ替えて区間にする</li>
<li {LI}>区間外へシークしても設定は維持し、引き戻さない。
区間内へ戻ればリピート再開。別の動画を開いたら解除</li>
<li {LI}>シークバーで A から B の範囲を緑の帯にし、A と B の
位置に緑の印を付ける。片方だけの時は印だけ。現在地は
白い菱形+中心の縦線で、印と現在地はつまみ中心の
移動範囲に合わせる</li>
</ul>

<h2 {H2}>4. 動画情報</h2>
{img('img02')}
<p {P}>表示＞情報 で別窓に出す。常時表示はしない。
項目は HVE と同じ12項目 (ファイル形式、長さ、解像度、
フレーム率、映像・音声のコーデックとビットレート、
総ビットレート、チャンネル、サンプルレート、ファイルサイズ)。
取れない項目は「-」表示。</p>

<h2 {H2}>5. 全画面</h2>
{img('img03')}
<p {P}>ダブルクリック、Alt+Enter、F11 で
切り替え、全画面中の Esc で抜ける (全画面ボタンは無い)。
全画面ではボタンとシークバーが消え、マウスを動かした
時だけ下に出て、止まって3秒で消える。マウスカーソルも
止まって3秒で消え、動かすと出る。全画面を抜けると
カーソルは表示に戻る。コントロールは通常画面と同じ配置。
全画面で再生が最後まで終わったら、全画面を抜けて入る前の
ウィンドウサイズ・位置に戻る (最大化から入った場合は
最大化に戻る。手動で抜けた場合も同じ)。</p>

<h2 {H2}>6. 設定画面</h2>
{img('img04')}
<p {P}>文字サイズ (10〜20ポイント、既定14) のみ。
設定・画面の大きさと位置・続き位置は隣の settings.json
に保存する。</p>

<h2 {H2}>7. 起動方法</h2>
<p {P}>T_VideoPlayer.exe を実行する。Python は
D:\\Program Files\\MyTools\\python\\python312 (共用置き場)、
無ければこのフォルダの中の python フォルダの順で探す。
エクスプローラーで動画ファイルをダブルクリックしても開く
(ファイルの関連付け)。複数起動はできない。</p>
<p {P}>起動直後に識別名 TDF.T_VideoPlayer を名乗り、
タスクバーで兄弟アプリとまとめられないようにする。
AL (AppLauncher) から開いても別タスクとして開くことまで
含めてルール (2026-12-16)。</p>
"""

doc.setHtml(html)
doc.print_(writer)
print("仕様書PDFを作りました:", OUT)
