"""PrivatePalServerSetter 主程式：雙擊開啟主視窗。

    pythonw.exe launcher.pyw                    開啟主視窗（已經開著就把它叫到前面）
    python.exe  launcher.pyw --selftest FILE    開視窗、把狀態寫進 FILE、關閉（建置與測試用）

pythonw.exe 沒有主控台，錯誤寫在 %LOCALAPPDATA%\\PrivatePalServerSetter\\launcher.log。只用標準函式庫。
"""
import os
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from palsetter import APP_NAME, __version__, core  # noqa: E402

TITLE = "帕魯私人伺服器"


def log_error(text: str) -> None:
    try:
        f = core.local_dir() / "launcher.log"
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "a", encoding="utf-8") as out:
            out.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {__version__}\n{text.rstrip()}\n")
    except OSError:
        pass


def already_running() -> bool:
    """同一時間只開一份；安裝程式也用這個名稱（AppMutex）提醒先關閉。"""
    if os.name != "nt":
        return False
    import ctypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW(None, False, APP_NAME)  # 不關閉 handle：程式結束時由 Windows 釋放
    if ctypes.get_last_error() != 183:  # ERROR_ALREADY_EXISTS
        return False
    hwnd = ctypes.windll.user32.FindWindowW(None, TITLE)
    if hwnd:
        ctypes.windll.user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        ctypes.windll.user32.SetForegroundWindow(hwnd)
    return True


def main() -> int:
    selftest = sys.argv[2] if len(sys.argv) == 3 and sys.argv[1] == "--selftest" else None
    if not selftest and already_running():
        return 0
    try:
        from palsetter.app import App

        App(TITLE, log_error).run(selftest)
        return 0
    except Exception:  # noqa: BLE001 - 沒有主控台，原因要留在記錄檔
        log_error(traceback.format_exc())
        raise


if __name__ == "__main__":
    sys.exit(main())
