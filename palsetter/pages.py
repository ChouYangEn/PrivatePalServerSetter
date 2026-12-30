"""主視窗裡的各個頁面：安裝、主控台、備份、邀請朋友、工具。設定與模組在 settings_ui.py、mods_ui.py。

每個頁面都是一個 ttk.Frame；可以有 update_state()（狀態改變時重畫）與 leave()（回傳 False 表示先不要離開）。
"""
from __future__ import annotations

import os
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Callable

from . import REPO_URL, core, theme
from .theme import FONT
from .widgets import Hero, Tile, heading

if TYPE_CHECKING:
    from .app import App


class Page(ttk.Frame):
    def __init__(self, app: App, padded: bool = True) -> None:
        super().__init__(app.body, padding=(app.px(24), app.px(20)) if padded else 0)
        self.app, self.px, self.th = app, app.px, app.theme

    def update_state(self) -> None:
        pass

    def leave(self) -> bool:
        return True

    def card(self, parent: tk.Misc, pad: int = 14) -> ttk.Frame:
        return ttk.Frame(parent, style="Card.TFrame", padding=self.px(pad))

    def icon_button(self, parent: tk.Misc, icon: str, command: Callable[[], None]) -> ttk.Button:
        return ttk.Button(parent, style="Icon.TButton", image=self.th.icon(icon, 16, theme.GREY), command=command)

    def log_card(self, parent: tk.Misc, hint: str) -> ttk.Frame:
        """活動記錄：腳本的輸出都顯示在這裡。"""
        c = self.card(parent, 12)
        c.columnconfigure(0, weight=1)
        c.rowconfigure(1, weight=1)
        ttk.Label(c, text="活動記錄", style="Card.Dim.TLabel").grid(row=0, column=0, sticky="w")
        t = theme.plain(tk.Text(c, width=1, height=1, wrap="word", state="disabled", font=(FONT, 9), padx=0, pady=self.px(4),
                                spacing1=self.px(1), spacing3=self.px(1)), foreground="#b6c5d2")
        t.grid(row=1, column=0, columnspan=2, sticky="nsew")
        t.tag_configure("step", foreground=theme.ACCENT, font=(FONT, 9, "bold"))
        t.tag_configure("warn", foreground=theme.RED)
        t.tag_configure("hint", foreground=theme.FAINT)
        self.app.use_log(t, hint)
        return c


class SetupPage(Page):
    """還沒安裝：設定環境。"""

    def __init__(self, app: App) -> None:
        super().__init__(app, padded=False)
        px = self.px
        self.hero = Hero(self, self.th, app.hero_height, self.install)
        self.hero.pack(fill="x")
        self.hero.show(title="把這台電腦變成帕魯伺服器", note="自動從 Steam 下載官方伺服器（數 GB）、裝好需要的元件、設定防火牆並產生密碼。\n不需要 Steam 帳號，這台電腦也不需要有遊戲。")
        f = ttk.Frame(self, padding=(px(24), px(14), px(24), px(18)))
        f.pack(fill="both", expand=True)
        f.columnconfigure(0, weight=3, uniform="s")
        f.columnconfigure(1, weight=2, uniform="s")
        f.rowconfigure(0, weight=1)

        form = self.card(f, 18)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, px(12)))
        form.columnconfigure(1, weight=1)
        conf = app.server.conf()
        self.name = tk.StringVar(value="My Palworld")
        self.players = tk.StringVar(value=str(conf["Players"]))
        self.base = tk.StringVar(value=str(app.server.base))
        self.mode = tk.StringVar(value=conf["Mode"])

        def label(row: int, text: str) -> None:
            ttk.Label(form, text=text, style="Card.TLabel").grid(row=row, column=0, sticky="nw" if row == 3 else "w", padx=(0, px(16)), pady=px(9))

        label(0, "伺服器名稱")
        ttk.Entry(form, style="Card.TEntry", textvariable=self.name).grid(row=0, column=1, columnspan=2, sticky="we", pady=px(4))
        label(1, "最多幾人")
        ttk.Spinbox(form, style="Card.TSpinbox", from_=1, to=32, textvariable=self.players, width=6).grid(row=1, column=1, sticky="w", pady=px(4))
        label(2, "安裝位置")
        ttk.Entry(form, style="Card.TEntry", textvariable=self.base).grid(row=2, column=1, sticky="we", padx=(0, px(8)))
        app.button(form, "選擇…", self.pick, style="Card.TButton").grid(row=2, column=2, pady=px(4))
        label(3, "連線方式")
        modes = ttk.Frame(form, style="Card.Flat.TFrame")
        modes.grid(row=3, column=1, columnspan=2, sticky="we", pady=(px(5), 0))
        for i, (value, text) in enumerate((("tailscale", "Tailscale（推薦）\n不用設定路由器，只有你邀請的人連得到"),
                                           ("public", "公開 port（進階）\n要自己在路由器設定 port forwarding"))):
            modes.columnconfigure(i, weight=1, uniform="m")
            ttk.Radiobutton(modes, style="Choice.TRadiobutton", text=text, variable=self.mode, value=value,
                            ).grid(row=i, column=0, columnspan=2, sticky="we", pady=(0 if i == 0 else px(6), 0))
        ttk.Label(form, text="已經用腳本裝過？把安裝位置改成原本的資料夾就好，世界與密碼都會保留。", style="Card.Dim.TLabel").grid(row=4, column=0, columnspan=3, sticky="w", pady=(px(12), 0))
        self.log_card(f, "按「開始安裝」後，進度會顯示在這裡。\n\n下載需要一段時間，視窗可以縮小，不要關閉。").grid(row=0, column=1, sticky="nsew")
        self.update_state()

    def update_state(self) -> None:
        self.hero.show(**{"label": "安裝中…", "icon": "download", "kind": "busy"} if self.app.busy
                       else {"label": "開始安裝", "icon": "download", "kind": "go"})

    def pick(self) -> None:
        d = filedialog.askdirectory(parent=self.app.root, title="選擇要放伺服器的資料夾")
        if d:
            d = os.path.normpath(d)
            self.base.set(d if d.lower().endswith("palserver") else os.path.join(d, "PalServer"))

    def install(self) -> None:
        app = self.app
        base, players = self.base.get().strip().rstrip("\\"), self.players.get()
        problem = core.base_problem(base)
        if not problem and not (players.isdigit() and 1 <= int(players) <= 32):
            problem = "人數請填 1 到 32。"
        if problem:
            messagebox.showwarning(app.title, problem, parent=app.root)
            return
        core.save_base(base)
        app.server = core.Server(base)
        app.say("安裝途中 Windows 會跳出一次系統管理員確認，用來安裝執行元件、Tailscale 與防火牆規則。")
        app.job([["setup.ps1", "-ServerName", self.name.get(), "-Players", players, "-Mode", self.mode.get(),
                  "-Port", str(app.server.conf()["Port"])]], lambda ok: app.start() if ok and app.server.installed else None, show_download=True)


class HomePage(Page):
    """主控台：狀態、開關服、連線資訊、記錄。"""

    def __init__(self, app: App) -> None:
        super().__init__(app, padded=False)
        px = self.px
        self.hero = Hero(self, self.th, app.hero_height, app.toggle)
        self.hero.pack(fill="x")
        f = ttk.Frame(self, padding=(px(24), px(14), px(24), px(18)))
        f.pack(fill="both", expand=True)
        f.rowconfigure(2, weight=1)
        self.values: dict[str, tk.StringVar] = {}
        self.secret: dict[str, str] = {}
        for i, (key, icon, label) in enumerate((("address", "link", "連線位址"), ("ServerPassword", "key-round", "遊戲密碼"),
                                                ("AdminPassword", "lock", "管理員密碼"))):
            f.columnconfigure(i, weight=1, uniform="c")
            c = self.card(f, 12)
            c.grid(row=0, column=i, sticky="we", padx=(px(4 * i), px(4 * (2 - i))))
            c.columnconfigure(0, weight=1)
            ttk.Label(c, text=f"  {label}", image=self.th.icon(icon, 14, theme.ACCENT), compound="left", style="Card.Dim.TLabel").grid(row=0, column=0, sticky="w")
            var = self.values[key] = tk.StringVar()
            ttk.Label(c, textvariable=var, style="Card.Value.TLabel", width=1).grid(row=1, column=0, columnspan=3, sticky="we", pady=(px(4), 0))
            if key != "address":
                b = self.icon_button(c, "eye", lambda: None)
                b.configure(command=lambda k=key, b=b: self.reveal(k, b))
                b.grid(row=0, column=1)
            self.icon_button(c, "copy", lambda k=key, n=label: app.copy(app.address if k == "address" else app.server.quoted(k), n)
                             ).grid(row=0, column=2)
        self.shown: set[str] = set()

        actions = ttk.Frame(f)
        actions.grid(row=1, column=0, columnspan=3, sticky="we", pady=px(12))
        for i, (icon, text, command) in enumerate((("archive", "立即備份", app.backup),
                                                   ("folder-open", "開啟備份資料夾", lambda: app.open_folder(app.server.backup_dir())),
                                                   ("user-plus", "邀請朋友", lambda: app.go("invite")),
                                                   ("refresh-cw", "更新伺服器", app.update_server))):
            actions.columnconfigure(i, weight=1, uniform="a")
            b = app.button(actions, f"  {text}", command, style="Tile.TButton", image=self.th.icon(icon, 17, theme.ACCENT), compound="left")
            b.grid(row=0, column=i, sticky="we", padx=(px(3 * i), px(3 * (3 - i))))
        self.update_button = b
        log = self.log_card(f, "開服、備份等動作的結果會顯示在這裡。")
        log.grid(row=2, column=0, columnspan=3, sticky="nsew")
        self.last = ttk.Label(log, style="Card.Dim.TLabel")
        self.last.grid(row=0, column=1, sticky="e")

    def reveal(self, key: str, button: ttk.Button) -> None:
        self.shown ^= {key}
        button.configure(image=self.th.icon("eye-off" if key in self.shown else "eye", 16, theme.GREY))
        self.update_state()

    def update_state(self) -> None:
        app = self.app
        conf = app.server.conf()
        run = app.running
        self.hero.show(pill="ONLINE" if run else "OFFLINE", pill_color=theme.GREEN if run else theme.GREY,
                       title=app.server.quoted("ServerName") or app.title,
                       note=("伺服器執行中" if run else "伺服器已關閉") + f"　·　最多 {conf['Players']} 人" + (f"　·　{app.net_note}" if app.net_note else ""),
                       note_color="#c9d8e2" if app.net_ok else theme.AMBER,
                       **{"label": "處理中…", "icon": "activity", "kind": "busy"} if app.busy
                       else {"label": "關服", "icon": "square", "kind": "stop"} if run else {"label": "開服", "icon": "play", "kind": "go"})
        self.values["address"].set(app.address or ("登入 Tailscale 後顯示" if conf["Mode"] == "tailscale" else "查詢中…"))
        for key in ("ServerPassword", "AdminPassword"):
            value = app.server.quoted(key)
            self.values[key].set((value if key in self.shown else "●" * min(len(value), 10)) or "（沒有密碼）")
        self.update_button.configure(text="  有新版，請更新" if app.outdated else "  更新伺服器", style="New.Tile.TButton" if app.outdated else "Tile.TButton",
                                     image=self.th.icon("refresh-cw", 17, theme.AMBER if app.outdated else theme.ACCENT))
        files = app.server.backups()
        self.last.configure(text=f"最近備份　{core.backup_label(files[0])}" if files else "還沒有備份")


class BackupPage(Page):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        px = self.px
        right = heading(self, "備份", "世界、玩家與設定打包成一個 zip。把位置設在 OneDrive、Google Drive 的同步資料夾，就會自動上傳雲端。")
        app.button(right, "  立即備份", app.backup, style="Accent.TButton", image=self.th.icon("archive", 16, "#ffffff"), compound="left").pack()

        place = self.card(self)
        place.pack(fill="x", pady=(px(14), px(12)))
        place.columnconfigure(1, weight=1)
        ttk.Label(place, image=self.th.icon("hard-drive", 22, theme.ACCENT), style="Card.TLabel").grid(row=0, column=0, rowspan=2, padx=(0, px(14)))
        ttk.Label(place, text="備份位置", style="Card.Dim.TLabel").grid(row=0, column=1, sticky="w")
        self.where = ttk.Label(place, style="Card.TLabel", width=1)
        self.where.grid(row=1, column=1, sticky="we")
        app.button(place, "變更…", self.pick, style="Card.TButton").grid(row=0, column=2, rowspan=2, padx=px(8))
        ttk.Button(place, text="開啟資料夾", style="Card.TButton", command=lambda: app.open_folder(app.server.backup_dir())).grid(row=0, column=3, rowspan=2)
        self.auto = tk.BooleanVar(value=bool(app.server.conf()["BackupOnStop"]))
        ttk.Checkbutton(place, text="關服時順便備份", style="Card.TCheckbutton", variable=self.auto,
                        command=lambda: app.server.save_conf(BackupOnStop=self.auto.get())).grid(row=2, column=1, columnspan=3, sticky="w", pady=(px(10), 0))

        bottom = ttk.Frame(self)
        bottom.pack(side="bottom", fill="x", pady=(px(12), 0))
        self.with_settings = tk.BooleanVar(value=False)
        ttk.Checkbutton(bottom, text="連同伺服器設定與密碼一起還原", variable=self.with_settings).pack(side="left")
        self.go = app.button(bottom, "還原選取的備份", self.restore, style="Accent.TButton")
        self.go.pack(side="right")
        app.button(bottom, "選其他檔案…", self.other).pack(side="right", padx=px(8))

        c = self.card(self, 8)
        c.pack(fill="both", expand=True)
        self.tree = t = ttk.Treeview(c, columns=("when", "size", "note"), show="headings", height=1, selectmode="browse")
        for name, text, width in (("when", "時間", 220), ("size", "大小", 120), ("note", "備註", 340)):
            t.heading(name, text=text, anchor="w")
            t.column(name, width=px(width), anchor="w")
        t.pack(fill="both", expand=True)
        self.files: list | None = None
        self.update_state()

    def update_state(self) -> None:
        files = self.app.server.backups()
        self.where.configure(text=str(self.app.server.backup_dir()))
        if files != self.files:
            self.files = files
            self.tree.delete(*self.tree.get_children())
            for i, p in enumerate(files):
                when, size, *note = core.backup_label(p).split("　")
                self.tree.insert("", "end", iid=str(i), values=(when, size, "".join(note)))
            if files:
                self.tree.selection_set("0")
            else:
                self.tree.insert("", "end", iid="none", values=("還沒有備份", "", "按右上角的「立即備份」"))

    def pick(self) -> None:
        app = self.app
        d = filedialog.askdirectory(parent=app.root, initialdir=str(app.server.backup_dir()),
                                    title="選擇備份位置（選 OneDrive、Google Drive 等同步資料夾，備份就會自動上傳雲端）")
        if d:
            old, new = app.server.backup_dir(), os.path.normpath(d)
            app.server.save_conf(BackupDir=new)
            app.say(f"之後的備份會放在 {new}。原本的備份還在 {old}，需要的話請自己搬過去。")
            app.refresh()

    def other(self) -> None:
        path = filedialog.askopenfilename(parent=self.app.root, title="選擇備份檔", filetypes=[("備份檔", "*.zip")])
        if path:
            self.restore(os.path.normpath(path))

    def restore(self, path: str = "") -> None:
        chosen = self.tree.selection()
        if not path and (not chosen or chosen[0] == "none"):
            return
        path = path or str(self.files[int(chosen[0])])
        if messagebox.askokcancel(self.app.title, f"要把世界還原到這份備份嗎？\n\n{os.path.basename(path)}\n\n會先關服，並把目前的世界另外備份一份。",
                                  parent=self.app.root):
            self.app.job([["restore.ps1", "-Zip", path] + (["-WithSettings"] if self.with_settings.get() else [])])


class InvitePage(Page):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        px = self.px
        conf = app.server.conf()
        tailscale = conf["Mode"] == "tailscale"
        heading(self, "邀請朋友", "朋友不需要設定路由器，照著訊息做就能加入。" if tailscale else "朋友直接用位址與密碼加入。")
        f = ttk.Frame(self)
        f.pack(fill="both", expand=True, pady=(px(14), 0))
        f.columnconfigure(0, weight=1, uniform="i")
        f.columnconfigure(1, weight=1, uniform="i")
        f.rowconfigure(0, weight=1)
        left = ttk.Frame(f)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, px(12)))
        steps = [("限制朋友只能連到遊戲", "只需要做一次。把規則貼到 Tailscale 後台的 Access controls，再按 Save。新帳號可以整段取代；自己改過規則的話，只加入第二行。",
                  "複製規則並開啟後台", lambda: (app.copy(core.tailscale_policy(conf["Port"]), "存取規則"), webbrowser.open("https://login.tailscale.com/admin/acls"))),
                 ("分享這台電腦", "每位朋友一次。在 Machines 找到這台電腦 → ⋯ → Share，複製分享連結。",
                  "開啟 Machines 頁", lambda: webbrowser.open("https://login.tailscale.com/admin/machines")),
                 ("把訊息傳給朋友", "右邊的訊息已經有位址與密碼，記得換上分享連結再傳。", "", None)] if tailscale else [
                 ("設定路由器", f"在路由器把 UDP {conf['Port']} 轉到這台電腦（port forwarding）。", "", None),
                 ("把訊息傳給朋友", "右邊的訊息已經有位址與密碼。", "", None)]
        for i, (title, note, label, command) in enumerate(steps, 1):
            c = self.card(left)
            c.pack(fill="x", pady=(0, px(10)))
            c.columnconfigure(1, weight=1)
            ttk.Label(c, text=str(i), style="Card.Badge.TLabel").grid(row=0, column=0, rowspan=3, sticky="n", padx=(0, px(14)))
            ttk.Label(c, text=title, style="Card.Head.TLabel").grid(row=0, column=1, sticky="w")
            ttk.Label(c, text=self.th.wrap(note, 290), style="Card.Dim.TLabel", justify="left").grid(row=1, column=1, sticky="w", pady=(px(2), 0))
            if command:
                ttk.Button(c, text=label, style="Card.TButton", command=command).grid(row=2, column=1, sticky="w", pady=(px(8), 0))
        c = self.card(f, 16)
        c.grid(row=0, column=1, sticky="nsew")
        c.rowconfigure(1, weight=1)
        c.columnconfigure(0, weight=1)
        ttk.Label(c, text="給朋友的訊息", style="Card.Dim.TLabel").grid(row=0, column=0, sticky="w")
        t = theme.plain(tk.Text(c, width=1, height=1, wrap="char", font=(FONT, 10), padx=0, pady=px(6), spacing3=px(4)))
        t.grid(row=1, column=0, sticky="nsew")
        t.insert("1.0", core.invite_text(app.address or "（伺服器位址）", app.server.quoted("ServerPassword"), conf["Mode"]))
        ttk.Button(c, text="  複製訊息", style="CardAccent.TButton", image=self.th.icon("copy", 16, "#ffffff"), compound="left",
                   command=lambda: app.copy(t.get("1.0", "end").strip(), "邀請訊息")).grid(row=2, column=0, sticky="we", pady=(px(8), 0))


class ToolsPage(Page):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        px = self.px
        heading(self, "工具", "檢查、更新與說明。")
        f = ttk.Frame(self)
        f.pack(fill="x", pady=(px(14), 0))
        for i, (icon, title, note, command, color) in enumerate((
                ("refresh-cw", "更新伺服器", "遊戲改版後按一次，會先備份再更新", app.update_server, theme.ACCENT),
                ("activity", "伺服器狀態", "把詳細狀態顯示在活動記錄", lambda: app.job([["palctl.ps1", "status"]]), theme.ACCENT),
                ("shield-check", "檢查這台電腦的環境", "連不上或起不來時，先按這個", lambda: app.job([["check.ps1"]]), theme.ACCENT),
                ("log-in", "登入 Tailscale", "開啟 Tailscale，用瀏覽器登入", app.open_tailscale, theme.ACCENT),
                ("folder-open", "開啟伺服器資料夾", str(app.server.base), lambda: app.open_folder(app.server.base), theme.ACCENT),
                ("book-open", "使用說明", "教學與疑難排解", lambda: webbrowser.open(REPO_URL + "#readme"), theme.ACCENT),
                ("download", "檢查新版本", "這個程式自己的更新", app.check_self, theme.ACCENT),
                ("trash-2", "移除伺服器", "先備份世界，再刪除伺服器與防火牆規則", app.remove, theme.RED))):
            f.columnconfigure(i % 2, weight=1, uniform="t")
            t = Tile(f, self.th, icon, title, note, command, color)
            t.grid(row=i // 2, column=i % 2, sticky="nsew", pady=(0, px(12)), padx=(0, px(6)) if i % 2 == 0 else (px(6), 0))
            app.buttons.append(t)
