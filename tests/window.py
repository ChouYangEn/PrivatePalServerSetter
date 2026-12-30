"""視窗測試共用：開主視窗、執行一段操作、關掉。"""
import faulthandler
import gc
import os
import tempfile
import tkinter as tk
import unittest
from typing import Callable
from unittest import mock

from palsetter import app, core


def _run(server: core.Server, use: Callable) -> list[str]:
    errors: list[str] = []
    with tempfile.TemporaryDirectory() as local, mock.patch.dict(os.environ, PALSETTER_LOCAL=local), \
            mock.patch.object(core, "server_running", return_value=False):
        core.save_base(str(server.base))
        try:
            a = app.App("test", errors.append)
        except tk.TclError as e:
            raise unittest.SkipTest(f"沒有畫面：{e}") from None

        def go() -> None:
            use(a)
            a.root.after(1500, a.root.destroy)

        a.root.after(200, go)
        a.root.after(15000, a.root.destroy)
        a.root.mainloop()
    return errors


def run(server: core.Server, use: Callable) -> list[str]:
    """回傳執行中的錯誤。視窗整個卡死時，一分鐘後印出卡在哪裡並結束，不會讓測試一直等。"""
    faulthandler.dump_traceback_later(60, exit=True)
    try:
        return _run(server, use)
    finally:  # 視窗物件若在別的執行緒被回收，Tcl 會讓整個程序中止：先在這裡收掉，剩下的不再回收
        faulthandler.cancel_dump_traceback_later()
        gc.collect()
        gc.freeze()
