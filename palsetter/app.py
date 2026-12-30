"""主視窗：側邊選單、頁面切換、背景工作。耗時的事都在背景執行緒跑，介面更新一律用 self.ui() 排回主執行緒。"""
from __future__ import annotations

import os
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from contextlib import nullcontext
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable

from . import REPO_URL, __version__, core, pages, theme, updates
from .mods_ui import ModsPage
from .settings_ui import SettingsPage, readable

WIDTH, HEIGHT, SIDEBAR = 1000, 640, 196  # 100% 縮放時的大小
NAV = (("home", "主控台", "layout-dashboard", pages.HomePage), ("settings", "伺服器設定", "sliders-horizontal", SettingsPage),
       ("backup", "備份", "archive", pages.BackupPage), ("invite", "邀請朋友", "user-plus", pages.InvitePage),
       ("mods", "模組", "puzzle", ModsPage), ("tools", "工具", "wrench", pages.ToolsPage))


class App:
    def __init__(self, title: str, log_error: Callable[[str], None]) -> None:
        self.title, self.log_error = title, log_error
        if os.name == "nt":  # 高解析度螢幕不要糊
            try:
                import ctypes

                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except (AttributeError, OSError):
                pass
        self.server = core.Server(core.load_base())
        self.busy = False
        self.running = False
        self.address = self.public_ip = self.net_note = ""
        self.net_ok = True
        self.outdated: bool | None = None  # 帕魯伺服器有沒有新版；None 是還不知道
        self.release: updates.Release | None = None  # 本工具的新版
        self.steam = threading.Lock()  # SteamCMD 一次只能跑一個
        self.checked: tuple[float, bool | updates.Unknown] | None = None  # 上次問 Steam 的時間與結果
        self.root = root = tk.Tk()
        root.report_callback_exception = lambda *e: log_error("".join(traceback.format_exception(*e)))
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96)  # Windows 的顯示縮放；字會自己放大，寬度要跟著算
        root.title(title)
        root.resizable(False, False)
        try:
            root.iconbitmap(default=str(core.ROOT / "packaging" / "app.ico"))
        except tk.TclError:
            pass
        self.theme = theme.Theme(root, self.px)
        height = min(self.px(HEIGHT), root.winfo_screenheight() - self.px(80))  # 小螢幕：扣掉工作列與標題列
        root.geometry(f"{self.px(WIDTH)}x{height}")
        self.hero_height = 232 if height >= self.px(600) else 200
        self.lines: list[tuple[str, str]] = []  # 活動記錄；換頁面後要能重畫
        self.log: tk.Text | None = None
        self.buttons: list = []  # 執行工作時要停用的按鈕
        self.side = tk.Frame(root, background=theme.SIDE, width=self.px(SIDEBAR))
        self.side.pack_propagate(False)
        self.nav: dict[str, ttk.Button] = {}
        self.body = ttk.Frame(root)
        self.page: pages.Page | None = None
        self.home: pages.HomePage | None = None
        self.progress = ttk.Progressbar(root, mode="indeterminate")
        self.build_side()
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.start()
        theme.dark_title(root)

    # ---- 版面
    def build_side(self) -> None:
        px, side = self.px, self.side
        top = tk.Frame(side, background=theme.SIDE)
        top.pack(fill="x", padx=px(16), pady=(px(20), px(18)))
        logo = theme.ico_png(core.ROOT / "packaging" / "app.ico", px(32))
        if logo:
            ttk.Label(top, image=self.theme.photo("logo", lambda: logo), style="Side.TLabel").pack(side="left", padx=(0, px(10)))
        ttk.Label(top, text="帕魯私人\n伺服器", style="Side.Head.TLabel").pack(side="left")
        for name, text, icon, _ in NAV:
            b = ttk.Button(side, text=f"   {text}", style="Nav.TButton", compound="left", command=lambda n=name: self.go(n),
                           image=(self.theme.icon(icon, 18, theme.GREY), "selected", self.theme.icon(icon, 18, theme.ACCENT)))
            b.pack(fill="x", padx=px(10), pady=px(1))
            self.nav[name] = b
        ttk.Label(side, text=f"v{__version__}", style="Side.Dim.TLabel").pack(side="bottom", anchor="w", padx=px(24), pady=(0, px(16)))
        self.upgrade = ttk.Button(side, style="Accent.TButton", command=self.self_update)  # 有新版才顯示
        self.side_state = ttk.Label(side, style="Side.Dim.TLabel")
        self.side_state.pack(side="bottom", anchor="w", padx=px(24), pady=(0, px(2)))

    def start(self) -> None:
        """依照有沒有安裝，顯示安裝頁或主控台。"""
        for w in (self.home, self.page):
            if w:
                w.destroy()
        self.home = self.page = None
        self.buttons = [self.upgrade]
        self.side.pack_forget()
        self.body.pack_forget()
        if self.server.installed:
            self.side.pack(side="left", fill="y")
        self.body.pack(side="left", fill="both", expand=True)
        if self.server.installed:
            self.home = pages.HomePage(self)  # 一直留著，記錄與狀態才不會消失
            self.go("home")
        else:
            self.page = pages.SetupPage(self)
            self.page.pack(fill="both", expand=True)

    def go(self, name: str) -> None:
        if self.page and not self.page.leave():
            return
        if name == "settings" and not readable(self):
            return
        if self.page:
            self.page.pack_forget()
            if self.page is not self.home:
                self.page.destroy()
        self.buttons = [b for b in self.buttons if b.winfo_exists()]
        self.page = self.home if name == "home" else next(cls for n, _, _, cls in NAV if n == name)(self)
        self.page.pack(fill="both", expand=True)
        for n, b in self.nav.items():
            b.state(["selected" if n == name else "!selected"])
        self.set_enabled()
        self.refresh()

    def use_log(self, text: tk.Text, hint: str) -> None:
        self.log = text
        if not self.lines:
            self.write(hint, "hint")
        for line, tag in self.lines:
            self.write(line, tag)

    def write(self, line: str, tag: str) -> None:
        if self.log and self.log.winfo_exists():
            self.log.configure(state="normal")
            if self.log.tag_ranges("hint"):
                self.log.delete("1.0", "end")
            self.log.insert("end", ("\n" if self.log.index("end-1c") != "1.0" else "") + line, tag)
            self.log.see("end")
            self.log.configure(state="disabled")

    # ---- 共用
    def run(self, selftest: str | None = None) -> None:
        if selftest:
            def finish() -> None:
                core.write_json(Path(selftest), {"version": __version__, "installed": self.server.installed,
                                                 "size": [self.root.winfo_width(), self.root.winfo_height()]})
                self.root.destroy()
            self.root.after(1500, finish)
        else:
            self.root.after(100, self.poll)
            self.root.after(1500, self.watch_updates)
        self.root.mainloop()

    def px(self, n: int) -> int:
        return round(n * self.scale)

    def ui(self, fn: Callable, *a) -> None:
        self.root.after(0, lambda: fn(*a))

    def say(self, line: str) -> None:
        tag = "step" if line.startswith("==>") else "warn" if line.startswith("!!") else ""
        if tag == "step":
            line = time.strftime("%H:%M  ") + line[3:].strip()
        self.lines = [*self.lines[-500:], (line, tag)]
        self.write(line, tag)

    def button(self, parent: tk.Misc, text: str, command: Callable, **kw) -> ttk.Button:
        b = ttk.Button(parent, text=text, command=command, **kw)
        self.buttons.append(b)
        return b

    def copy(self, text: str, what: str) -> None:
        if text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.say(f"已複製{what}。")

    def open_folder(self, path: Path) -> None:
        try:
            path.mkdir(parents=True, exist_ok=True)
            os.startfile(str(path))  # type: ignore[attr-defined]
        except OSError as e:
            messagebox.showerror(self.title, f"打不開資料夾：{path}\n{e}", parent=self.root)

    def set_enabled(self) -> None:
        for b in self.buttons:
            if b.winfo_exists():
                b.state(["disabled" if self.busy else "!disabled"])

    def set_busy(self, on: bool) -> None:
        self.busy = on
        self.set_enabled()
        if on:
            self.progress.place(x=0, y=0, relwidth=1)
            self.progress.lift()
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.place_forget()
        self.refresh()

    def job(self, steps: list, done: Callable[[bool], None] | None = None, show_download: bool = False) -> None:
        """依序執行（每一步是 [腳本, 參數…] 或一個函式），前一步失敗就停；結束後重新整理畫面。"""
        if self.busy:
            return
        if self.home and self.page is not self.home:
            self.go("home")  # 過程顯示在主控台的活動記錄
        self.set_busy(True)
        if os.name == "nt":  # 讓腳本叫出的系統管理員確認視窗可以跳到最前面
            import ctypes

            ctypes.windll.user32.AllowSetForegroundWindow(-1)
        base = str(self.server.base)
        stop = threading.Event()

        def watch_download() -> None:
            last = self.server.download_size()
            while not stop.wait(10):
                now = self.server.download_size()
                if now != last:
                    self.ui(self.say, f"   已下載到磁碟：{now / 1e9:.1f} GB")
                last = now

        def work() -> None:
            ok = True
            try:
                for step in steps:
                    if callable(step):
                        step()
                        continue
                    name, *args = step
                    steam = name == "setup.ps1" or "update" in args
                    with self.steam if steam else nullcontext():
                        if steam:
                            self.checked = None
                        if core.run_command(core.script_command(name, base, *args), lambda s: self.ui(self.say, s)):
                            ok = False
                            break
            except (OSError, ValueError, updates.Unknown) as e:
                ok = False
                self.log_error(traceback.format_exc())
                self.ui(self.say, f"!! 沒有完成：{e}")
            stop.set()
            running = core.server_running()
            self.ui(finish, ok, running)

        def finish(ok: bool, running: bool) -> None:
            self.running = running
            self.set_busy(False)
            if done:
                done(ok)

        if show_download:
            threading.Thread(target=watch_download, daemon=True).start()
        threading.Thread(target=work, daemon=True).start()

    def refresh(self) -> None:
        """只讀檔案與已知狀態，不執行外部程式。"""
        if self.home:
            self.home.update_state()
        if self.page and self.page is not self.home:
            self.page.update_state()
        self.side_state.configure(text="●  伺服器執行中" if self.running else "●  伺服器已關閉", foreground=theme.GREEN if self.running else theme.GREY)
        if self.release and not self.upgrade.winfo_manager():
            self.upgrade.configure(text=f"更新到 {self.release.version}")
            self.upgrade.pack(side="bottom", fill="x", padx=self.px(16), pady=(0, self.px(12)))
        elif not self.release:
            self.upgrade.pack_forget()

    def poll(self) -> None:
        """每 5 秒查一次伺服器與網路狀態。"""
        server = self.server

        def work() -> None:
            conf = server.conf()
            running = core.server_running()
            if conf["Mode"] == "tailscale":
                ip = core.tailscale_ip()
                note = "Tailscale 已連線" if ip else ("Tailscale 沒有連線：請按「工具 → 登入 Tailscale」" if core.tailscale_exe()
                                                   else "沒有安裝 Tailscale：https://tailscale.com/download")
            else:
                ip = self.public_ip = self.public_ip or core.public_ip()
                note = "公開 port：路由器要把 UDP " + str(conf["Port"]) + " 轉到這台電腦"
            self.ui(show, running, f"{ip}:{conf['Port']}" if ip else "", note, bool(ip))

        def show(running: bool, address: str, note: str, ok: bool) -> None:
            if not self.busy and server is self.server and server.installed:
                self.running, self.address = running, address
                self.net_note, self.net_ok = note, ok
                self.refresh()
            self.root.after(5000, self.poll)

        threading.Thread(target=work, daemon=True).start()

    # ---- 新版本
    def server_outdated(self, server: core.Server) -> bool:
        """問 Steam 伺服器有沒有新版（在背景執行緒呼叫）；兩分鐘內問過就用上次的結果，沒有網路時才不會一直等。"""
        with self.steam:
            if not self.checked or time.monotonic() - self.checked[0] > 120:
                try:
                    result: bool | updates.Unknown = updates.server_outdated(server)
                except updates.Unknown as e:
                    result = e
                self.checked = time.monotonic(), result
            result = self.checked[1]
        if isinstance(result, updates.Unknown):
            raise result
        return result

    def watch_updates(self) -> None:
        """每小時看一次有沒有新版本；只提醒，不會自己更新或關服。"""
        server = self.server

        def work() -> None:
            try:
                release = updates.new_release()
            except updates.Unknown:
                release = self.release  # 沒有網路：維持原樣
            outdated = None
            if server.installed:
                try:
                    outdated = self.server_outdated(server)
                except updates.Unknown:
                    pass
            self.ui(show, release, outdated)

        def show(release: updates.Release | None, outdated: bool | None) -> None:
            self.release = release
            if outdated is not None and not self.busy and server is self.server:
                if outdated and not self.outdated:
                    self.say("!! 帕魯伺服器有新版。朋友的遊戲更新後會連不進來，方便時請按「有新版，請更新」。")
                self.outdated = outdated
            self.refresh()
            self.root.after(3600_000, self.watch_updates)

        threading.Thread(target=work, daemon=True).start()

    def self_update(self) -> None:
        """更新本工具：下載、核對、執行安裝檔，裝完會重新開啟。"""
        release = self.release
        if not release or self.busy:
            return
        if not updates.can_self_update():
            webbrowser.open(REPO_URL + "/releases/latest")
            return
        if not messagebox.askokcancel(self.title, f"要更新到 {release.version} 嗎？（目前是 {__version__}）\n\n"
                                      "下載後這個視窗會關閉，請在 Windows 的確認視窗按「是」，裝完會自動重新開啟。\n\n"
                                      "伺服器、世界、設定與備份都不受影響；開著的伺服器也不會關。", parent=self.root):
            return
        found: list[Path] = []
        last = [0]

        def progress(percent: int) -> None:
            if percent >= last[0] + 25:
                last[0] = percent
                self.ui(self.say, f"   {percent}%")

        def finish(ok: bool) -> None:
            if ok and found:
                try:
                    updates.install(found[0])
                except OSError as e:
                    self.say(f"!! 安裝檔沒有執行：{e}")
                    return
                self.root.destroy()

        self.job([lambda: self.ui(self.say, f"==> 下載 {release.version} 版"), lambda: found.append(updates.download(release, progress))], finish)

    def check_self(self) -> None:
        """工具頁的「檢查新版本」。"""
        def look() -> None:
            self.release = updates.new_release()

        def finish(ok: bool) -> None:
            if not ok:
                self.say(f"   也可以自己到這裡看：{REPO_URL}/releases")
            elif self.release:
                self.self_update()
            else:
                self.say(f"已經是最新版（{__version__}）。")

        self.job([lambda: self.ui(self.say, "==> 檢查這個程式的新版本"), look], finish)

    # ---- 按鈕
    def toggle(self) -> None:
        if not self.running:
            self.start_server()
            return
        if messagebox.askokcancel(self.title, "要關服嗎？線上的玩家會斷線。\n\n"
                                  "伺服器會定時自動存檔。想確定存到最新進度，可以先在遊戲聊天欄輸入：\n"
                                  "/AdminPassword 管理員密碼\n/Save", parent=self.root):
            steps = [["palctl.ps1", "stop"]]
            if self.server.conf()["BackupOnStop"]:
                steps.append(["backup.ps1"])
            self.job(steps)

    def start_server(self) -> None:
        """開服前先和 Steam 比對版本，免得朋友因為版本不符連不進來。"""
        found: list[bool] = []

        def look() -> None:
            try:
                found.append(self.server_outdated(self.server))
            except updates.Unknown as e:  # 查不到不能擋住開服
                self.ui(self.say, f"   查不到最新版（{e}），直接開服。")

        def finish(_: bool) -> None:
            steps = [["palctl.ps1", "start"]]
            if found:
                self.outdated = found[0]
                if not found[0]:
                    self.say("   已經是最新版。")
                else:
                    answer = messagebox.askyesnocancel(
                        self.title, "帕魯伺服器有新版，要先更新再開服嗎？\n\n遊戲會自動更新，版本不同就連不進來，所以建議更新。"
                        "\n\n「是」：備份世界 → 更新 → 開服\n「否」：先用目前的版本開服", parent=self.root)
                    if answer is None:
                        self.say("   還沒有開服。")
                        self.refresh()
                        return
                    if answer:
                        self.update_steps(steps)
                        return
            self.job(steps)

        self.job([lambda: self.ui(self.say, "==> 檢查伺服器版本"), look], finish)

    def update_steps(self, then: list) -> None:
        def updated() -> None:
            self.outdated = False

        self.job([["palctl.ps1", "update"], updated, *then], show_download=True)

    def backup(self) -> None:
        self.job([["backup.ps1"]])

    def update_server(self) -> None:
        note = "伺服器會先關閉，線上的玩家會斷線；更新完自動重新開服。\n" if self.running else ""
        if self.outdated is False:
            note = "上次檢查時已經是最新版，再更新一次會檢查並修復檔案。\n\n" + note
        if messagebox.askokcancel(self.title, f"{note}更新前會先備份，再從 Steam 下載最新版伺服器。要開始嗎？", parent=self.root):
            self.update_steps([["palctl.ps1", "start"]] if self.running else [])

    def open_tailscale(self) -> None:
        exe = core.tailscale_exe()
        gui = Path(exe).with_name("tailscale-ipn.exe") if exe else None
        if gui and gui.is_file():
            os.startfile(str(gui))  # type: ignore[attr-defined]
            self.say("已開啟 Tailscale：在右下角的圖示按 Log in，用瀏覽器登入。")
        else:
            webbrowser.open("https://tailscale.com/download/windows")

    def remove(self) -> None:
        if messagebox.askokcancel(self.title, "要移除伺服器嗎？\n\n會先關服並備份世界，再刪除伺服器檔案與防火牆規則。"
                                  f"\n備份會保留在：\n{self.server.backup_dir()}", icon="warning", default="cancel", parent=self.root):
            self.job([["remove-server.ps1"]], lambda ok: self.start() if ok else None)

    def close(self) -> None:
        if self.busy:
            if not messagebox.askokcancel(self.title, "還有工作在進行，現在關閉視窗會看不到結果。要關閉嗎？",
                                          icon="warning", default="cancel", parent=self.root):
                return
        elif self.running and not messagebox.askokcancel(
                self.title, "伺服器還開著。關閉這個視窗不會關服，朋友可以繼續玩。\n\n要關閉視窗嗎？", parent=self.root):
            return
        self.root.destroy()
