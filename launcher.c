/* T_VideoPlayer (TVP) ランチャー
 * 家族共通の探索順で Python を探し、exe と同じフォルダの main.py を起動する。
 *   1. D:\Program Files\MyTools\python\python312 (共用ハブ)
 *   2. exe の隣の python フォルダ
 *   3. どちらも無ければエラー表示
 * アイコンは t_video_player.rc 経由で埋め込む (PE32+ の正しい位置に
 * リソースとして入るよう、windres + gcc でビルドすること)。
 */
#include <windows.h>
#include <stdio.h>

static int file_exists(const wchar_t *path) {
    DWORD attr = GetFileAttributesW(path);
    return attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}

/* folder の中の pythonw.exe (無ければ python.exe) を out に書く。見つかれば 1。 */
static int find_python(const wchar_t *folder, wchar_t *out, size_t outlen) {
    wchar_t candidate[MAX_PATH];
    _snwprintf(candidate, MAX_PATH, L"%s\\pythonw.exe", folder);
    if (file_exists(candidate)) {
        wcsncpy(out, candidate, outlen);
        return 1;
    }
    _snwprintf(candidate, MAX_PATH, L"%s\\python.exe", folder);
    if (file_exists(candidate)) {
        wcsncpy(out, candidate, outlen);
        return 1;
    }
    return 0;
}

int WINAPI WinMain(HINSTANCE hInst, HINSTANCE hPrev, LPSTR cmd, int show) {
    wchar_t exe_path[MAX_PATH];
    wchar_t exe_dir[MAX_PATH];
    wchar_t python_exe[MAX_PATH];
    wchar_t script_path[MAX_PATH];
    wchar_t hub_folder[MAX_PATH];
    wchar_t local_folder[MAX_PATH];
    wchar_t cmdline[MAX_PATH * 3];
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;

    (void)hInst; (void)hPrev; (void)cmd; (void)show;

    GetModuleFileNameW(NULL, exe_path, MAX_PATH);
    wcsncpy(exe_dir, exe_path, MAX_PATH);
    {
        wchar_t *sep = wcsrchr(exe_dir, L'\\');
        if (sep) *sep = L'\0';
    }

    /* 1. 共用ハブ */
    _snwprintf(hub_folder, MAX_PATH, L"D:\\Program Files\\MyTools\\python\\python312");
    /* 2. exe の隣の python フォルダ */
    _snwprintf(local_folder, MAX_PATH, L"%s\\python", exe_dir);

    if (!find_python(hub_folder, python_exe, MAX_PATH) &&
        !find_python(local_folder, python_exe, MAX_PATH)) {
        MessageBoxW(NULL,
            L"Python が見つかりません。\n"
            L"D:\\Program Files\\MyTools\\python\\python312 か、\n"
            L"アプリと同じフォルダの python フォルダが必要です。",
            L"T_VideoPlayer (TVP)", MB_OK | MB_ICONERROR);
        return 1;
    }

    _snwprintf(script_path, MAX_PATH, L"%s\\main.py", exe_dir);
    if (!file_exists(script_path)) {
        MessageBoxW(NULL, L"main.py が見つかりません。",
                    L"T_VideoPlayer (TVP)", MB_OK | MB_ICONERROR);
        return 1;
    }

    {
        /* 自分の引数部分を取り出して、そのまま後ろに付ける。
         * ファイルの関連付けで開かれた時、動画ファイルのパスが
         * ここに入ってくる */
        wchar_t *args = GetCommandLineW();
        if (*args == L'"') {
            args++;
            while (*args && *args != L'"') args++;
            if (*args) args++;
        } else {
            while (*args && *args != L' ' && *args != L'\t') args++;
        }
        while (*args == L' ' || *args == L'\t') args++;
        _snwprintf(cmdline, MAX_PATH * 3, L"\"%s\" \"%s\" %s",
                   python_exe, script_path, args);
    }

    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));
    if (!CreateProcessW(NULL, cmdline, NULL, NULL, FALSE, 0, NULL, exe_dir,
                        &si, &pi)) {
        MessageBoxW(NULL, L"起動に失敗しました。",
                    L"T_VideoPlayer (TVP)", MB_OK | MB_ICONERROR);
        return 1;
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return 0;
}
