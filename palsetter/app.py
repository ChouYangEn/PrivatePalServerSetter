"""主視窗（tkinter）。耗時的事都在背景執行緒跑，介面更新一律用 self.ui() 排回主執行緒。"""
from __future__ import annotations

import json
import os
import threading
import tkinter as tk
import traceback
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable

from . import REPO_URL, __version__, core, theme
from .mods_ui import ModsWindow
from .settings_ui import open_settings
from .theme import ACCENT, AMBER, FONT, GREEN, GREY, MONO, RED, TEXT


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
        self.address = ""
        self.public_ip = ""
        self.font = (FONT, 10)
        self.root = root = tk.Tk()
        root.report_callback_exception = lambda *e: log_error("".join(traceback.format_exception(*e)))
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96)  # Windows 的顯示縮放；字會自己放大，寬度要跟著算
        root.title(title)
        root.resizable(False, False)
        try:
            root.iconbitmap(default=str(core.ROOT / "packaging" / "app.ico"))
        except tk.TclError:
            pass
        theme.apply(root, self.px)
        theme.Header(root, self.px, title, __version__, core.ROOT / "packaging" / "app.ico").grid(row=0, sticky="we")
        outer = ttk.Frame(root, padding=self.px(16))
        outer.grid(row=1, sticky="nsew")
        self.page = ttk.Frame(outer)
        self.page.grid(row=1, sticky="we")
        self.page.columnconfigure(0, weight=1)
        self.progress = ttk.Progressbar(outer, mode="indeterminate")
        self.progress.grid(row=2, sticky="we", pady=(12, 0))
        self.progress.grid_remove()  # 有工作在跑才出現
        self.log = theme.plain(tk.Text(outer, width=62, height=5, wrap="word", state="disabled", font=(FONT, 9),
                                       padx=self.px(10), pady=self.px(8)), foreground="#b9c7d4")
        self.log.grid(row=3, sticky="we", pady=(12, 0))
        self.log.tag_configure("step", foreground=ACCENT, font=(FONT, 9, "bold"))
        self.log.tag_configure("warn", foreground=RED)
        self.buttons: list[ttk.Button] = []  # 執行工作時要停用的按鈕
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.show_page()
        theme.dark_title(root)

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
        self.root.mainloop()

    def px(self, n: int) -> int:
        return round(n * self.scale)

    def ui(self, fn: Callable, *a) -> None:
        self.root.after(0, lambda: fn(*a))

    def say(self, line: str) -> None:
        tag = "step" if line.startswith("==>") else "warn" if line.startswith("!!") else ""
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n", tag)
        self.log.see("end")
        self.log.configure(state="disabled")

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

    def set_busy(self, on: bool) -> None:
        self.busy = on
        for b in self.buttons:
            b.state(["disabled" if on else "!disabled"])
        if on:
            self.progress.grid()
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.grid_remove()

    def job(self, steps: list, done: Callable[[bool], None] | None = None, show_download: bool = False) -> None:
        """依序執行（每一步是 [腳本, 參數…] 或一個函式），前一步失敗就停；結束後重新整理畫面。"""
        if self.busy:
            return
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
                    if core.run_command(core.script_command(name, base, *args), lambda s: self.ui(self.say, s)):
                        ok = False
                        break
            except (OSError, ValueError) as e:
                ok = False
                self.log_error(traceback.format_exc())
                self.ui(self.say, f"!! 沒有完成：{e}")
            stop.set()
            running = core.server_running()
            self.ui(finish, ok, running)

        def finish(ok: bool, running: bool) -> None:
            self.set_busy(False)
            self.running = running
            if done:
                done(ok)
            self.refresh()

        if show_download:
            threading.Thread(target=watch_download, daemon=True).start()
        threading.Thread(target=work, daemon=True).start()

    def show_page(self) -> None:
        for w in self.page.winfo_children():
            w.destroy()
        self.buttons.clear()
        if self.server.installed:
            self.build_main()
            self.refresh()
        else:
            self.build_setup()

    # ---- 還沒安裝：設定環境
    def build_setup(self) -> None:
        page = self.page
        f = self.card(page)
        ttk.Label(f, text="第一次使用：設定伺服器環境", style="Card.State.TLabel").grid(row=0, sticky="w")
        ttk.Label(f, style="Card.Dim.TLabel", wraplength=self.px(430), justify="left",
                  text="會從 Steam 下載官方的帕魯專用伺服器（數 GB），不需要 Steam 帳號，這台電腦也不需要有遊戲。"
                  ).grid(row=1, sticky="w", pady=(2, 10))
        form = ttk.Frame(f, style="Inner.TFrame")
        form.grid(row=2, sticky="we")
        form.columnconfigure(1, weight=1)
        conf = self.server.conf()
        name = tk.StringVar(value="My Palworld")
        players = tk.StringVar(value=str(conf["Players"]))
        base = tk.StringVar(value=str(self.server.base))
        mode = tk.StringVar(value=conf["Mode"])
        ttk.Label(form, text="伺服器名稱", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=3)
        ttk.Entry(form, textvariable=name, style="Card.TEntry").grid(row=0, column=1, columnspan=2, sticky="we", padx=(10, 0), pady=self.px(2))
        ttk.Label(form, text="最多幾人", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=3)
        ttk.Spinbox(form, style="Card.TSpinbox", from_=1, to=32, textvariable=players, width=6).grid(row=1, column=1, sticky="w", padx=(10, 0), pady=self.px(2))
        ttk.Label(form, text="安裝位置", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=3)
        ttk.Entry(form, textvariable=base, style="Card.TEntry").grid(row=2, column=1, sticky="we", padx=(10, 6))

        def pick() -> None:
            d = filedialog.askdirectory(parent=self.root, title="選擇要放伺服器的資料夾")
            if d:
                d = os.path.normpath(d)
                base.set(d if d.lower().endswith("palserver") else os.path.join(d, "PalServer"))

        self.button(form, "選擇…", pick, style="Card.TButton").grid(row=2, column=2)
        ttk.Label(form, text="連線方式", style="Card.TLabel").grid(row=3, column=0, sticky="nw", pady=3)
        modes = ttk.Frame(form, style="Inner.TFrame")
        modes.grid(row=3, column=1, columnspan=2, sticky="w", padx=(10, 0))
        ttk.Radiobutton(modes, text="Tailscale（推薦）：不用設定路由器，只有你邀請的人連得到",
                        variable=mode, value="tailscale", style="Card.TRadiobutton").grid(sticky="w")
        ttk.Radiobutton(modes, text="公開 port（進階）：要自己在路由器設定 port forwarding",
                        variable=mode, value="public", style="Card.TRadiobutton").grid(sticky="w")

        def install() -> None:
            b = base.get().strip().rstrip("\\")
            problem = core.base_problem(b)
            if not problem and not (players.get().isdigit() and 1 <= int(players.get()) <= 32):
                problem = "人數請填 1 到 32。"
            if problem:
                messagebox.showwarning(self.title, problem, parent=self.root)
                return
            core.save_base(b)
            self.server = core.Server(b)
            self.say("安裝途中 Windows 會跳出一次系統管理員確認，用來安裝執行元件、Tailscale 與防火牆規則。")
            self.job([["setup.ps1", "-ServerName", name.get(), "-Players", players.get(), "-Mode", mode.get(),
                       "-Port", str(self.server.conf()["Port"])]], installed, show_download=True)

        def installed(ok: bool) -> None:
            if ok and self.server.installed:
                self.show_page()

        self.button(page, "開始安裝", install, style="Go.TButton").grid(row=1, sticky="we", pady=(12, 0))
        ttk.Label(page, text="已經用腳本裝過？把「安裝位置」改成原本的資料夾，再按開始安裝；世界與密碼都會保留。",
                  style="Dim.TLabel", wraplength=self.px(460), justify="left").grid(row=2, sticky="w", pady=(8, 0))

    # ---- 已安裝：開關服
    def build_main(self) -> None:
        f = self.page
        card = self.card(f)
        self.state_lbl = ttk.Label(card, style="Card.State.TLabel")
        self.state_lbl.grid(row=0, sticky="w")
        self.pill = ttk.Label(card)
        self.pill.grid(row=0, sticky="e")
        self.net_lbl = ttk.Label(card, style="Card.Dim.TLabel")
        self.net_lbl.grid(row=1, sticky="w")

        info = ttk.Frame(card, style="Inner.TFrame")
        info.grid(row=2, sticky="we", pady=(10, 0))
        info.columnconfigure(1, weight=1)
        self.addr_var = tk.StringVar()
        self.pw_var, self.admin_var = tk.StringVar(), tk.StringVar()
        rows = (("連線位址", self.addr_var, False), ("遊戲密碼", self.pw_var, True), ("管理員密碼", self.admin_var, True))
        for r, (label, var, secret) in enumerate(rows):
            ttk.Label(info, text=label, style="Card.TLabel").grid(row=r, column=0, sticky="w", pady=self.px(3))
            e = ttk.Entry(info, style="Card.TEntry", textvariable=var, state="readonly", show="●" if secret else "",
                          foreground=TEXT if secret else ACCENT, font=(FONT, 10) if secret else (MONO, 12, "bold"))
            e.grid(row=r, column=1, columnspan=1 if secret else 2, sticky="we", padx=self.px(8), pady=self.px(2))
            if secret:
                b = ttk.Button(info, text="顯示", width=5, style="Card.TButton")
                b.configure(command=lambda e=e, b=b: (e.configure(show="" if e.cget("show") else "●"),
                                                      b.configure(text="顯示" if e.cget("show") else "隱藏")))
                b.grid(row=r, column=2, pady=self.px(2))
            ttk.Button(info, text="複製", width=5, style="Card.TButton",
                       command=lambda v=var, n=label: self.copy(v.get(), n)).grid(row=r, column=3, padx=(self.px(4), 0), pady=self.px(2))

        self.power = self.button(f, "開服", self.toggle, style="Go.TButton")
        self.power.grid(row=3, sticky="we", pady=(12, 0))

        grid = ttk.Frame(f)
        grid.grid(row=4, sticky="we", pady=(8, 0))
        self.fill_buttons(grid, [
            ("伺服器設定…", self.settings), ("模組（測試）…", self.mods),
            ("備份", self.backup), ("開啟備份資料夾", lambda: self.open_folder(self.server.backup_dir())),
            ("還原備份…", self.restore), ("變更備份位置…", self.pick_backup_dir),
            ("邀請朋友…", self.invite), ("更新伺服器", self.update_server),
        ])
        self.auto_var = tk.BooleanVar(value=bool(self.server.conf()["BackupOnStop"]))
        ttk.Checkbutton(f, text="關服時順便備份", variable=self.auto_var,
                        command=lambda: self.server.save_conf(BackupOnStop=self.auto_var.get())
                        ).grid(row=5, sticky="w", pady=(8, 0))
        self.backup_lbl = ttk.Label(f, style="Dim.TLabel", wraplength=self.px(440), justify="left")
        self.backup_lbl.grid(row=6, sticky="w")

        menu = tk.Menu(self.root, tearoff=False, font=(FONT, 10))
        for label, command in (
            ("使用說明", lambda: webbrowser.open(REPO_URL + "#readme")),
            ("檢查新版本", lambda: webbrowser.open(REPO_URL + "/releases")),
            (None, None),
            ("登入 Tailscale", self.open_tailscale),
            ("伺服器狀態", lambda: self.job([["palctl.ps1", "status"]])),
            ("檢查這台電腦的環境", lambda: self.job([["check.ps1"]])),
            ("開啟伺服器資料夾", lambda: self.open_folder(self.server.base)),
            (None, None),
            ("移除伺服器…", self.remove),
        ):
            menu.add_command(label=label, command=command) if label else menu.add_separator()
        more = self.button(f, "更多 ▾", lambda: menu.tk_popup(more.winfo_rootx(), more.winfo_rooty() + more.winfo_height()))
        more.grid(row=5, sticky="e", pady=(8, 0))

    def card(self, parent: ttk.Frame) -> ttk.Frame:
        c = ttk.Frame(parent, style="Card.TFrame", padding=self.px(14))
        c.grid(row=0, sticky="we")
        c.columnconfigure(0, weight=1)
        return c

    def fill_buttons(self, grid: ttk.Frame, items: list[tuple[str, Callable]]) -> None:
        for c in (0, 1):
            grid.columnconfigure(c, weight=1, uniform="b")
        for i, (text, command) in enumerate(items):
            alone = i % 2 == 0 and i == len(items) - 1  # 最後落單的按鈕佔滿整列
            self.button(grid, text, command).grid(row=i // 2, column=i % 2, columnspan=2 if alone else 1, sticky="we",
                                                  pady=self.px(3), padx=0 if alone else (0, self.px(3)) if i % 2 == 0 else (self.px(3), 0))

    def refresh(self) -> None:
        """只讀檔案與已知狀態，不執行外部程式。"""
        if not self.server.installed or not hasattr(self, "state_lbl") or not self.state_lbl.winfo_exists():
            return
        self.state_lbl.configure(text="● 伺服器執行中" if self.running else "● 伺服器已關閉",
                                 foreground=GREEN if self.running else GREY)
        self.pill.configure(text="ONLINE" if self.running else "OFFLINE", style=f"{'On' if self.running else 'Off'}.Pill.TLabel")
        self.power.configure(text="■  關服" if self.running else "▶  開服", style=f"{'Stop' if self.running else 'Go'}.TButton")
        if self.address:
            self.addr_var.set(self.address)
        elif self.server.conf()["Mode"] == "tailscale":
            self.addr_var.set("（Tailscale 登入後才會有）")
        self.pw_var.set(self.server.quoted("ServerPassword"))
        self.admin_var.set(self.server.quoted("AdminPassword"))
        files = self.server.backups()
        last = f"最近備份：{core.backup_label(files[0])}（共 {len(files)} 份）" if files else "還沒有備份"
        self.backup_lbl.configure(text=f"{last}\n備份位置：{self.server.backup_dir()}")

    def poll(self) -> None:
        """每 5 秒查一次伺服器與網路狀態。"""
        server = self.server

        def work() -> None:
            conf = server.conf()
            running = core.server_running()
            if conf["Mode"] == "tailscale":
                ip = core.tailscale_ip()
                note = "Tailscale 已連線" if ip else ("Tailscale 沒有連線：請按「更多 → 登入 Tailscale」" if core.tailscale_exe()
                                                   else "沒有安裝 Tailscale：https://tailscale.com/download")
            else:
                ip = self.public_ip = self.public_ip or core.public_ip()
                note = "公開 port：路由器要把 UDP " + str(conf["Port"]) + " 轉到這台電腦"
            self.ui(show, running, f"{ip}:{conf['Port']}" if ip else "", note, bool(ip))

        def show(running: bool, address: str, note: str, ok: bool) -> None:
            if not self.busy and server is self.server and server.installed:
                self.running, self.address = running, address
                if hasattr(self, "net_lbl") and self.net_lbl.winfo_exists():
                    self.net_lbl.configure(text=note, foreground=GREY if ok else AMBER)
                self.refresh()
            self.root.after(5000, self.poll)

        threading.Thread(target=work, daemon=True).start()

    # ---- 按鈕
    def toggle(self) -> None:
        if not self.running:
            self.job([["palctl.ps1", "start"]])
            return
        if messagebox.askokcancel(self.title, "要關服嗎？線上的玩家會斷線。\n\n"
                                  "伺服器會定時自動存檔。想確定存到最新進度，可以先在遊戲聊天欄輸入：\n"
                                  "/AdminPassword 管理員密碼\n/Save", parent=self.root):
            steps = [["palctl.ps1", "stop"]]
            if self.server.conf()["BackupOnStop"]:
                steps.append(["backup.ps1"])
            self.job(steps)

    def settings(self) -> None:
        open_settings(self)

    def mods(self) -> None:
        ModsWindow(self)

    def backup(self) -> None:
        self.job([["backup.ps1"]])

    def pick_backup_dir(self) -> None:
        d = filedialog.askdirectory(parent=self.root, initialdir=str(self.server.backup_dir()),
                                    title="選擇備份位置（選 OneDrive、Google Drive 等同步資料夾，備份就會自動上傳雲端）")
        if d:
            self.server.save_conf(BackupDir=os.path.normpath(d))
            self.say(f"之後的備份會放在 {os.path.normpath(d)}。原本的備份還在舊位置，需要的話請自己搬過去。")
            self.refresh()

    def update_server(self) -> None:
        note = "會先關服，線上的玩家會斷線。\n" if self.running else ""
        if messagebox.askokcancel(self.title, f"{note}更新前會先備份，再從 Steam 下載最新版伺服器。要開始嗎？", parent=self.root):
            self.job([["palctl.ps1", "update"]], show_download=True)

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
            self.job([["remove-server.ps1"]], lambda ok: self.show_page() if ok else None)

    def dialog(self, title: str) -> tuple[tk.Toplevel, ttk.Frame]:
        w = tk.Toplevel(self.root, background=theme.BG)
        w.title(title)
        w.transient(self.root)
        w.resizable(False, False)
        f = ttk.Frame(w, padding=self.px(16))
        f.grid(sticky="nsew")
        f.columnconfigure(0, weight=1)
        w.bind("<Escape>", lambda _: w.destroy())

        def ready() -> None:
            w.update_idletasks()  # 內容放好才知道大小；不要超出螢幕
            x = min(self.root.winfo_rootx() + 30, w.winfo_screenwidth() - w.winfo_reqwidth() - 20)
            y = min(self.root.winfo_rooty() + 40, w.winfo_screenheight() - w.winfo_reqheight() - 90)
            w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
            theme.dark_title(w)
            w.grab_set()

        w.after(50, ready)
        return w, f

    def restore(self) -> None:
        files = self.server.backups()
        w, f = self.dialog("還原備份")
        ttk.Label(f, text="選一份備份，世界會回到那個時候。還原前會先關服，並把目前的世界另外備份一份。",
                  wraplength=self.px(400), justify="left").grid(row=0, columnspan=2, sticky="w")
        box = theme.plain(tk.Listbox(f, width=54, height=10, font=(FONT, 10), activestyle="none", exportselection=False))
        box.grid(row=1, columnspan=2, sticky="we", pady=8)
        for p in files:
            box.insert("end", "  " + core.backup_label(p))
        if files:
            box.selection_set(0)
        with_settings = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="連同伺服器設定與密碼一起還原", variable=with_settings).grid(row=2, columnspan=2, sticky="w")

        def go(path: str) -> None:
            w.destroy()
            self.job([["restore.ps1", "-Zip", path] + (["-WithSettings"] if with_settings.get() else [])])

        def other() -> None:
            path = filedialog.askopenfilename(parent=w, title="選擇備份檔", filetypes=[("備份檔", "*.zip")])
            if path:
                go(os.path.normpath(path))

        ttk.Button(f, text="選其他檔案…", command=other).grid(row=3, column=0, sticky="w", pady=(12, 0))
        b = ttk.Button(f, text="還原選取的備份", style="Accent.TButton", command=lambda: box.curselection() and go(str(files[box.curselection()[0]])))
        b.grid(row=3, column=1, sticky="e", pady=(12, 0))
        b.state(["!disabled" if files else "disabled"])

    def invite(self) -> None:
        conf = self.server.conf()
        text = core.invite_text(self.address or "（伺服器位址）", self.server.quoted("ServerPassword"), conf["Mode"])
        w, f = self.dialog("邀請朋友")
        r = 0
        if conf["Mode"] == "tailscale":
            for step, label, command in (
                ("1. 只需要做一次：限制朋友只能連到遊戲。把規則貼到 Tailscale 後台的 Access controls 再儲存。\n"
                 "　（新帳號可以整段取代；自己改過規則的話，請只加入第二行。）", "複製規則並開啟後台",
                 lambda: (self.copy(core.tailscale_policy(conf["Port"]), "存取規則"),
                          webbrowser.open("https://login.tailscale.com/admin/acls"))),
                ("2. 每位朋友一次：在 Machines 找到這台電腦 → ⋯ → Share，複製分享連結。", "開啟 Machines 頁",
                 lambda: webbrowser.open("https://login.tailscale.com/admin/machines")),
            ):
                ttk.Label(f, text=step, wraplength=self.px(430), justify="left").grid(row=r, sticky="w")
                ttk.Button(f, text=label, command=command).grid(row=r + 1, sticky="w", pady=(4, 12))
                r += 2
            ttk.Label(f, text="3. 把下面的訊息傳給朋友（記得換上分享連結）：").grid(row=r, sticky="w")
        else:
            ttk.Label(f, text=f"先在路由器把 UDP {conf['Port']} 轉到這台電腦，再把下面的訊息傳給朋友：",
                      wraplength=self.px(430), justify="left").grid(row=r, sticky="w")
        t = theme.plain(tk.Text(f, width=56, height=9, wrap="word", font=(FONT, 10), padx=self.px(10), pady=self.px(8)))
        t.grid(row=r + 1, sticky="we", pady=6)
        t.insert("1.0", text)
        ttk.Button(f, text="複製訊息", style="Accent.TButton", command=lambda: self.copy(t.get("1.0", "end").strip(), "邀請訊息")).grid(row=r + 2, sticky="e")

    def close(self) -> None:
        if self.busy:
            if not messagebox.askokcancel(self.title, "還有工作在進行，現在關閉視窗會看不到結果。要關閉嗎？",
                                          icon="warning", default="cancel", parent=self.root):
                return
        elif self.running and not messagebox.askokcancel(
                self.title, "伺服器還開著。關閉這個視窗不會關服，朋友可以繼續玩。\n\n要關閉視窗嗎？", parent=self.root):
            return
        self.root.destroy()
