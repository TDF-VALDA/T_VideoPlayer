# -*- coding: utf-8 -*-
# T_VideoPlayer (TVP) のファイルの関連付けを登録する。
#
# 現在のユーザー (HKCU) の範囲だけに書く。管理者権限は不要で、
# 他のユーザーには影響しない。登録するもの:
#   - ProgID "T_VideoPlayer.VideoFile"
#     (表示名、関連付け用アイコン=フィルム缶、開くコマンド)
#   - 各拡張子 (.mp4 等) の既定をこの ProgID にする
#   - Applications\T_VideoPlayer.exe
#     (「プログラムから開く」や既定のアプリ一覧に出すため。
#     こちらのアイコンはアプリ用=フィルムカメラ。
#     v0.1.0 ではここにもフィルム缶を指定していて、
#     設定画面でアプリのアイコンがフィルム缶になっていた)
#
# Windows の UserChoice (ユーザーが既定のアプリ画面で選んだ
# 記録) がある拡張子では、そちらが優先されて既定が
# 変わらないことがある。その場合は Windows の設定
# (アプリ > 既定のアプリ) で選び直す。
#
# 使い方: python register_association.py [インストール先フォルダ]
# 省略時はこのファイルと同じフォルダをインストール先とする。
import os
import sys

EXTS = (".mp4", ".m4v", ".mov", ".mkv", ".webm",
        ".avi", ".wmv", ".mpg", ".mpeg", ".ts")
PROG_ID = "T_VideoPlayer.VideoFile"
APP_EXE = "T_VideoPlayer.exe"


def main():
    if sys.platform != "win32":
        print("Windows 専用です。")
        return 1
    import winreg

    base = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
        os.path.dirname(os.path.abspath(__file__))
    exe = os.path.join(base, APP_EXE)
    # 動画ファイル側のアイコン (フィルム缶) と、アプリ側の
    # アイコン (フィルムカメラ) は別物。取り違えないこと
    file_icon = os.path.join(base, "tvp_file_icon.ico")
    app_icon = os.path.join(base, "tvp.ico")
    if not os.path.isfile(exe):
        print("見つかりません:", exe)
        return 1

    def set_value(key_path, name, value):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                              key_path) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    classes = r"Software\Classes"
    # ProgID 本体
    set_value(classes + "\\" + PROG_ID, None, "動画ファイル")
    set_value(classes + "\\" + PROG_ID + r"\DefaultIcon", None,
              '"%s",0' % file_icon)
    set_value(classes + "\\" + PROG_ID + r"\shell\open\command",
              None, '"%s" "%%1"' % exe)
    # 各拡張子の既定
    for ext in EXTS:
        set_value(classes + "\\" + ext, None, PROG_ID)
        set_value(classes + "\\" + ext + r"\OpenWithProgids",
                  PROG_ID, "")
    # 「プログラムから開く」用
    app_key = classes + r"\Applications" + "\\" + APP_EXE
    set_value(app_key, "FriendlyAppName", "T_VideoPlayer (TVP)")
    # アプリとしてのアイコンはフィルムカメラ (tvp.ico)
    set_value(app_key + r"\DefaultIcon", None, '"%s",0' % app_icon)
    set_value(app_key + r"\shell\open\command", None,
              '"%s" "%%1"' % exe)
    for ext in EXTS:
        set_value(app_key + r"\SupportedTypes", ext, "")

    # エクスプローラーへ変更を知らせる
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
    except Exception:
        pass
    print("関連付けを登録しました:", exe)
    print("拡張子:", " ".join(EXTS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
