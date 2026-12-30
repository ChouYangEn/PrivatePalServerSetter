"""檢查新版本：版本比較、下載核對，以及主視窗怎麼問、怎麼做。"""
import hashlib
import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

from palsetter import core, updates

from . import window
from .test_gameconf import make_server

APP_INFO = '''"2394010"
{ "depots" { "1006" { "manifests" { "public" { "gid" "4559160656493359681" "size" "1" } } }
 "branches" { "beta" { "buildid" "999" "pwdrequired" "1" } "public" { "buildid"		"27406539" "timeupdated" "1797832179" } } } }
'''
MANIFEST = '"AppState"\n{\n\t"appid"\t\t"2394010"\n\t"buildid"\t\t"%s"\n\t"TargetBuildID"\t\t"0"\n}\n'
EXE = b"MZ" + bytes(range(256)) * 1000


class VersionTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.server = core.Server(d.name)

    def test_order(self):
        order = ["2.1-alpha1", "2.1", "2.2", "2.2.1", "2.3", "2.10", "3.0"]
        self.assertEqual(sorted(reversed(order), key=updates.number), order)
        self.assertEqual(updates.number("v2.2"), updates.number("2.2.0"))

    def test_server_builds(self):
        self.assertEqual(updates.parse_app_info(APP_INFO), "27406539")
        self.assertEqual(updates.parse_app_info("No app info for AppID 2394010 found"), "")
        self.assertRaises(updates.Unknown, updates.server_outdated, self.server)  # 不知道目前的版本
        f = self.server.root / "steamapps" / "appmanifest_2394010.acf"
        f.parent.mkdir(parents=True)
        f.write_text(MANIFEST % "27406539")
        self.assertRaises(updates.Unknown, updates.server_outdated, self.server)  # 沒有 SteamCMD
        exe = self.server.base / "steamcmd" / "steamcmd.exe"
        exe.parent.mkdir()
        exe.touch()
        for text, mine, want in ((APP_INFO, "27406539", False), (APP_INFO, "27000000", True), (APP_INFO, "28000000", True)):
            f.write_text(MANIFEST % mine)
            with mock.patch.object(core, "output", return_value=text):
                self.assertIs(updates.server_outdated(self.server), want)
        with mock.patch.object(core, "output", return_value=""):
            self.assertRaises(updates.Unknown, updates.server_outdated, self.server)


class ReleaseTest(unittest.TestCase):
    """用本機的假 GitHub。"""

    def setUp(self):
        test = self
        self.answer: object = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = EXE if self.path.endswith(".exe") else test.answer if isinstance(test.answer, bytes) else json.dumps(test.answer).encode()
                self.send_response(200 if test.answer is not None else 404)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        web = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=web.serve_forever, daemon=True).start()
        self.addCleanup(web.server_close)
        self.addCleanup(web.shutdown)
        self.site = f"http://127.0.0.1:{web.server_port}"
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.local = Path(d.name)
        for p in (mock.patch.object(updates, "API", self.site + "/api"), mock.patch.object(updates, "REPO_URL", self.site),
                  mock.patch.object(core, "local_dir", return_value=self.local), mock.patch.dict("os.environ", no_proxy="127.0.0.1")):
            p.start()
            self.addCleanup(p.stop)

    def release(self, tag: str, sha: str = hashlib.sha256(EXE).hexdigest(), name: str = updates.SETUP) -> dict:
        return {"tag_name": tag, "assets": [{"name": "other.sha256"}, {
            "name": name, "size": len(EXE), "digest": f"sha256:{sha}", "browser_download_url": f"{self.site}/releases/download/{tag}/{name}"}]}

    def test_new_release(self):
        self.answer = self.release("v2.4")
        self.assertEqual(updates.new_release("2.3").version, "2.4")
        self.assertIsNone(updates.new_release("2.4"))
        self.assertIsNone(updates.new_release("2.10"))
        for bad in (None, b"<html>", {}, [], self.release("v2.4", name="x.exe")):
            self.answer = bad
            self.assertRaises(updates.Unknown, updates.new_release, "2.3")

    def test_download_is_verified(self):
        self.answer = self.release("v2.4")
        seen: list[int] = []
        path = updates.download(updates.new_release("2.3"), seen.append)
        self.assertEqual(path.read_bytes(), EXE)
        self.assertEqual(seen[-1], 99)
        self.answer = self.release("v2.5", sha="0" * 64)  # 內容被換過
        self.assertRaises(updates.Unknown, updates.download, updates.new_release("2.3"))
        self.assertEqual(list((self.local / "update").iterdir()), [])
        good = updates.Release("2.4", self.site + "/releases/download/v2.4/x.exe", "", 1)
        self.assertRaises(updates.Unknown, updates.download, good)  # 沒有檢查碼
        self.assertRaises(updates.Unknown, updates.download, good._replace(sha256="0" * 64, url="http://example.com/x.exe"))


class WindowTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.server = make_server(Path(d.name))
        self.ran: list[str] = []

    def use(self, fn) -> None:
        def run(cmd, on_line) -> int:
            self.ran.append(next(a for a in ("start", "stop", "update") if a in cmd))
            return 0

        def go(a) -> None:
            self.a = a
            fn(a)
            end = time.monotonic() + 8
            while a.busy and time.monotonic() < end:
                a.root.update()
                time.sleep(.01)

        with mock.patch.object(core, "run_command", run):
            self.assertEqual(window.run(self.server, go), [])

    def test_start_asks_before_updating(self):
        for outdated, answer, want in ((True, True, ["update", "start"]), (True, False, ["start"]), (True, None, []),
                                       (False, None, ["start"]), (updates.Unknown("連不上 Steam"), None, ["start"])):
            self.ran.clear()
            check = {"side_effect": outdated} if isinstance(outdated, Exception) else {"return_value": outdated}
            with mock.patch.object(updates, "server_outdated", **check), \
                    mock.patch("tkinter.messagebox.askyesnocancel", return_value=answer) as ask:
                self.use(lambda a: a.toggle())
            self.assertEqual(self.ran, want, (outdated, answer))
            self.assertEqual(ask.called, outdated is True)
        self.assertIn("連不上 Steam", str(self.a.lines))

    def test_steam_is_asked_once(self):
        """沒有網路時，背景檢查等過一次，開服就不用再等；更新之後要重新問。"""
        with mock.patch.object(updates, "server_outdated", side_effect=updates.Unknown("連不上 Steam")) as ask:
            def go(a) -> None:
                self.assertRaises(updates.Unknown, a.server_outdated, a.server)
                a.toggle()

            self.use(go)
            self.assertEqual((self.ran, ask.call_count), (["start"], 1))
            with mock.patch("tkinter.messagebox.askokcancel", return_value=True):
                self.use(lambda a: (setattr(a, "checked", (time.monotonic(), True)), a.update_server()))
            self.assertIsNone(self.a.checked)

    def test_update_while_running_starts_again(self):
        def go(a) -> None:
            a.running = a.outdated = True
            a.refresh()
            self.assertIn("有新版", str(a.home.update_button.cget("text")))
            a.update_server()

        with mock.patch("tkinter.messagebox.askokcancel", return_value=True):
            self.use(go)
        self.assertEqual(self.ran, ["update", "start"])
        self.assertIs(self.a.outdated, False)

    def test_self_update(self):
        """檢查到新版 → 下載 → 執行安裝檔 → 關掉視窗。"""
        release = updates.Release("9.9", "u", "s", 1)
        closed: list[int] = []

        def go(a) -> None:
            destroy, a.root.destroy = a.root.destroy, lambda: closed.append(1)
            a.check_self()
            end = time.monotonic() + 8
            while not closed and time.monotonic() < end:
                a.root.update()
                time.sleep(.01)
            self.assertEqual(a.upgrade.cget("text"), "更新到 9.9")
            a.root.destroy = destroy

        with mock.patch.object(updates, "can_self_update", return_value=True), mock.patch.object(updates, "install") as install, \
                mock.patch.object(updates, "download", return_value=Path("setup.exe")), \
                mock.patch.object(updates, "new_release", return_value=release), \
                mock.patch("tkinter.messagebox.askokcancel", return_value=True):
            self.use(go)
        install.assert_called_once_with(Path("setup.exe"))
        self.assertEqual(closed, [1])


if __name__ == "__main__":
    unittest.main()
