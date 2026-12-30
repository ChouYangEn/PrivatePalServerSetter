"""主視窗：每一頁都打得開，工作進行中與結束後的狀態正確。"""
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from palsetter import app, core, theme

from . import window
from .test_gameconf import make_server


def settle(root, seconds: float = 3) -> bool:
    """把排隊中的事件處理完；一直有新事件（例如重畫又觸發重畫）就回傳 False，不會卡住測試。"""
    end = time.monotonic() + seconds
    while root.tk.dooneevent(2):  # 2 = TCL_DONT_WAIT
        if time.monotonic() > end:
            return False
    return True


def everything(w) -> list:
    return [w, *(x for c in w.winfo_children() for x in everything(c))]


class AppTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name)

    def test_icons_and_art_exist(self):
        """程式裡用到的圖示都在 icons.json；主視覺各種縮放都有。"""
        used = set()
        for f in ("app", "pages", "widgets", "settings_ui", "mods_ui"):
            text = (core.ROOT / "palsetter" / f"{f}.py").read_text(encoding="utf-8")
            used |= set(re.findall(r'\bicon(?:_button)?\((?:\w+, )?"([a-z0-9-]+)"', text)) | set(re.findall(r'"icon": "([a-z0-9-]+)"', text))
        used |= {icon for _, _, icon, _ in app.NAV}
        self.assertGreater(len(used), 10)
        self.assertEqual(used - set(theme._icons()[1]), set())
        self.assertEqual(sorted(p.name for p in theme.ASSETS.glob("hero-*.png")), [f"hero-{n}.png" for n in (100, 125, 150, 200, 300)])

    def test_pages(self):
        s = make_server(self.base)
        seen = []

        def use(a) -> None:
            for name, *_ in app.NAV:
                a.go(name)
                a.root.update()
                seen.append((name, a.page.winfo_ismapped(), a.nav[name].instate(["selected"])))
            a.go("settings")
            a.page.vars["ExpRate"].set("3")
            with mock.patch("tkinter.messagebox.askokcancel", return_value=False):  # 還沒儲存：可以選擇留下來
                a.go("home")
            seen.append(type(a.page).__name__)
            with mock.patch("tkinter.messagebox.askokcancel", return_value=True):
                a.go("home")
            seen.append(type(a.page).__name__)
            a.say("==> 開服")
            a.set_busy(True)
            seen.append((a.home.hero.state["kind"], a.home.hero.state["label"]))
            a.set_busy(False)
            a.running = True
            a.refresh()
            seen.append((a.home.hero.state["kind"], a.home.hero.state["pill"]))
            seen.append(a.log.get("1.0", "end").strip()[-2:])

        self.assertEqual(window.run(s, use), [])
        self.assertEqual(seen, [(n, 1, True) for n, *_ in app.NAV] + ["SettingsPage", "HomePage", ("busy", "處理中…"), ("stop", "ONLINE"), "開服"])

    def test_mouse_never_freezes_the_window(self):
        """滑鼠移到每一頁的每個元件上，視窗都要馬上靜下來。"""
        stuck = []

        def sweep(a, name: str) -> bool:
            for w in everything(a.root):
                if w.winfo_ismapped():
                    w.event_generate("<Enter>", x=2, y=2)
                    w.event_generate("<Motion>", warp=True, x=w.winfo_width() // 2, y=w.winfo_height() // 2)
                    if not settle(a.root):
                        stuck.append(f"{name}: {w}")
                        return False
            return True

        def hero(a, name: str) -> bool:
            h, clicks = a.page.hero, []
            h.command = lambda: clicks.append(1)
            x0, y0, x1, y1 = h.bbox("button")
            for x, y in ((x0 + 5, y1 - 5), ((x0 + x1) // 2, (y0 + y1) // 2), (x1 + 60, y0), (x0 + 5, y0 + 5)):
                h.event_generate("<Motion>", warp=True, x=x, y=y)
                if not settle(a.root):
                    stuck.append(f"{name}: 大按鈕")
                    return False
            self.assertTrue(h.hot)
            a.set_busy(True)  # 滑鼠還在按鈕上時換狀態
            a.set_busy(False)
            h.event_generate("<ButtonPress-1>", x=x0 + 5, y=y0 + 5)
            h.event_generate("<ButtonRelease-1>", x=x0 + 5, y=y0 + 5)
            if not settle(a.root):
                stuck.append(f"{name}: 按下大按鈕")
                return False
            self.assertEqual(clicks, [1])
            return True

        def installed(a) -> None:
            if hero(a, "home"):
                for name, *_ in app.NAV:
                    a.go(name)
                    settle(a.root)
                    if not sweep(a, name):
                        return

        self.assertEqual(window.run(core.Server(str(self.base / "none")), lambda a: hero(a, "setup") and sweep(a, "setup")), [])
        self.assertEqual(window.run(make_server(self.base), installed), [])
        self.assertEqual(stuck, [])

    def test_setup_then_home(self):
        """還沒安裝時是安裝頁；裝好以後換成主控台。"""
        s = core.Server(str(self.base / "none"))
        seen = []

        def use(a) -> None:
            seen.append(type(a.page).__name__)
            a.server = make_server(self.base)
            a.start()
            seen.append(type(a.page).__name__)

        self.assertEqual(window.run(s, use), [])
        self.assertEqual(seen, ["SetupPage", "HomePage"])

    def test_wrap(self):
        """中英混排：英文單字不拆開，標點不放在行首。"""
        s = make_server(self.base)
        out = []
        text = "把規則貼到 Tailscale 後台的 Access controls，再按 Save。新帳號可以整段取代。"
        window.run(s, lambda a: out.extend(a.theme.wrap(text, w) for w in range(60, 400, 20)))
        for wrapped in out:
            self.assertEqual(re.sub(r"\s", "", wrapped), re.sub(r"\s", "", text))
            for line in wrapped.split("\n"):
                self.assertNotIn(line[:1], "，。")
            self.assertIn("Tailscale", wrapped)


if __name__ == "__main__":
    unittest.main()
