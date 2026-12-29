"""「伺服器設定」視窗：左邊分類、右邊選項，按儲存才會寫入。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from . import gameconf, theme

if TYPE_CHECKING:
    from .app import App


WIDTH = 650  # 右邊選項區的寬度


class SettingsWindow:
    def __init__(self, app: App) -> None:
        self.app, px = app, app.px
        self.conf = conf = gameconf.Settings(app.server)
        self.vars = {k: tk.StringVar(value=gameconf.display(v)) for k, v in conf.raw.items()}
        self.win, f = app.dialog("伺服器設定")
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        self.win.bind("<Escape>", lambda _: self.cancel())

        top = ttk.Frame(f)
        top.grid(row=0, columnspan=2, sticky="we", pady=(0, 10))
        top.columnconfigure(1, weight=1)
        ttk.Label(top, text="搜尋").grid(row=0, column=0)
        self.query = tk.StringVar()
        ttk.Entry(top, textvariable=self.query, width=24).grid(row=0, column=1, sticky="w", padx=8)
        self.query.trace_add("write", lambda *_: self.show())
        menu = tk.Menu(self.win, tearoff=False, font=app.font)
        for p in conf.presets:
            menu.add_command(label=f"{p['name']}：{p['help']}", command=lambda p=p: self.fill(p["values"]))
        if conf.defaults:
            menu.add_command(label="全部恢復預設值（名稱、密碼、人數、連線方式不變）", command=lambda: self.fill(
                {k: gameconf.display(v) for k, v in conf.defaults.items() if k not in gameconf.KEEP}))
        b = ttk.Button(top, text="快速套用 ▾", command=lambda: menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height()))
        b.grid(row=0, column=2)

        self.world_option = tk.BooleanVar(value=False)
        if gameconf.world_option(app.server):
            self.world_option.set(True)
            ttk.Checkbutton(f, variable=self.world_option, style="Warn.TCheckbutton",
                            text="這個世界帶有自己的設定（WorldOption.sav），會蓋過下面大部分的選項。儲存時停用它（改名保留）"
                            ).grid(row=1, columnspan=2, sticky="w", pady=(0, 8))

        names = [n for n, _ in conf.groups]
        self.groups = theme.plain(tk.Listbox(f, font=(theme.FONT, 11), width=14, activestyle="none", exportselection=False),
                                  background=theme.CARD)
        self.groups.insert("end", *(f"  {n}" for n in names))
        self.groups.selection_set(0)
        self.groups.grid(row=2, column=0, sticky="ns")
        self.groups.bind("<<ListboxSelect>>", lambda _: self.query.set("") if self.query.get() else self.show())

        right = ttk.Frame(f)
        right.grid(row=2, column=1, padx=(12, 0))
        self.canvas = tk.Canvas(right, width=px(WIDTH), height=px(430), highlightthickness=0,
                                background=ttk.Style().lookup("TFrame", "background"))
        self.canvas.grid(row=0, column=0)
        bar = ttk.Scrollbar(right, command=self.canvas.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=bar.set)
        self.win.bind("<MouseWheel>", self.wheel)

        bottom = ttk.Frame(f)
        bottom.grid(row=3, columnspan=2, sticky="we", pady=(14, 0))
        bottom.columnconfigure(0, weight=1)
        self.count = ttk.Label(bottom, style="Dim.TLabel")
        self.count.grid(row=0, column=0, sticky="w")
        ttk.Button(bottom, text="取消", command=self.cancel).grid(row=0, column=1, padx=8)
        ttk.Button(bottom, text="儲存", style="Accent.TButton", command=self.save).grid(row=0, column=2)
        for v in self.vars.values():
            v.trace_add("write", lambda *_: self.update_count())
        self.update_count()
        self.show()

    # ---- 畫面
    def wheel(self, e: tk.Event) -> str:
        if self.canvas.bbox("all")[3] > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"  # 在下拉選單、數字欄上捲動時，只捲畫面，不改到值

    def show(self) -> None:
        q = self.query.get().strip().lower()
        note = ""
        if q:
            self.groups.selection_clear(0, "end")
            items = [i for i in self.conf.items.values() if q in f"{i['label']}{i['key']}{i.get('help', '')}".lower()]
        else:
            if not self.groups.curselection():
                self.groups.selection_set(0)
            group, items = self.conf.groups[self.groups.curselection()[0]]
            if group == gameconf.OTHER:
                note = "很少用到，或遊戲更新後新增的選項，名稱和設定檔裡相同。不確定用途的話，請保持原樣。"
        self.canvas.delete("all")
        for w in self.canvas.winfo_children():
            w.destroy()
        px = self.app.px
        f = ttk.Frame(self.canvas)
        f.columnconfigure(0, weight=1, minsize=px(310))
        f.columnconfigure(1, minsize=px(230))
        f.columnconfigure(2, minsize=px(90))
        if note or not items:
            ttk.Label(f, text=note or "找不到符合的設定。", style="Dim.TLabel").grid(row=0, columnspan=3, sticky="w", pady=(0, 6))
        for r, item in enumerate(items, 1):
            self.row(f, r, item)
        self.canvas.create_window(0, 0, anchor="nw", window=f, width=px(WIDTH))
        f.update_idletasks()
        self.canvas.configure(scrollregion=(0, 0, px(WIDTH), max(f.winfo_reqheight(), px(430))), yscrollincrement=px(24))
        self.canvas.yview_moveto(0)

    def row(self, f: ttk.Frame, r: int, item: dict) -> None:
        key, var = item["key"], self.vars[item["key"]]
        text = ttk.Frame(f)
        text.grid(row=r, column=0, sticky="w", pady=5)
        ttk.Label(text, text=item["label"], wraplength=self.app.px(300), justify="left").grid(sticky="w")
        if item.get("help"):
            ttk.Label(text, text=item["help"], style="Dim.TLabel", wraplength=self.app.px(300), justify="left").grid(sticky="w")
        self.field(f, item, var).grid(row=r, column=1, sticky="w", padx=(8, 0), pady=self.app.px(2))

        default = gameconf.display(self.conf.defaults[key]) if key in self.conf.defaults else None
        if default is None or key in gameconf.KEEP or len(default) > 16:
            return
        shown = {"True": "開", "False": "關"}.get(default) or dict(item.get("choices", ())).get(default, default)
        shown = shown.split("（")[0] or "空白"
        back = ttk.Label(f)
        back.grid(row=r, column=2, sticky="w", padx=(8, 0))
        back.bind("<Button-1>", lambda _: var.set(default))

        def mark(*_: object) -> None:
            if back.winfo_exists():
                same = var.get().strip() == default
                back.configure(text=f"預設 {shown}" if same else "改回預設", style="Dim.TLabel" if same else "Link.TLabel",
                               cursor="" if same else "hand2")

        trace = var.trace_add("write", mark)
        back.bind("<Destroy>", lambda _: var.trace_remove("write", trace))
        mark()

    def field(self, f: ttk.Frame, item: dict, var: tk.StringVar) -> tk.Widget:
        key, like = item["key"], self.conf.like[item["key"]]
        if like in ("True", "False"):
            return ttk.Checkbutton(f, text="開啟", variable=var, onvalue="True", offvalue="False")
        if "choices" in item:
            names = dict(item["choices"])
            box = ttk.Combobox(f, values=list(names.values()), state="readonly", width=24)
            box.set(names.get(var.get(), var.get()))
            box.bind("<<ComboboxSelected>>", lambda _: var.set(item["choices"][box.current()][0]))
            box.bind("<MouseWheel>", self.wheel)
            trace = var.trace_add("write", lambda *_: box.set(names.get(var.get(), var.get())))
            box.bind("<Destroy>", lambda _: var.trace_remove("write", trace))
            return box
        if "flags" in item:
            box = ttk.Frame(f)
            on = [x.strip() for x in var.get().strip("()").split(",") if x.strip()]
            extra = [x for x in on if x not in item["flags"]]  # 遊戲以後新增的平台照樣保留
            ticks = {x: tk.BooleanVar(value=x in on) for x in item["flags"]}
            for c, (x, t) in enumerate(ticks.items()):
                ttk.Checkbutton(box, text=x, variable=t, command=lambda: var.set(
                    "(" + ",".join([k for k, v in ticks.items() if v.get()] + extra) + ")")).grid(row=c // 2, column=c % 2, sticky="w", padx=(0, self.app.px(10)))
            box.ticks = ticks  # 變數沒有人留著就會被回收
            return box
        if "min" in item:
            step = 0.1 if "." in like and item["max"] <= 20 else 1
            box = ttk.Spinbox(f, textvariable=var, from_=item["min"], to=item["max"], increment=step, width=10,
                              format="%.1f" if step < 1 else "")
            box.bind("<MouseWheel>", self.wheel)
            return box
        box = ttk.Entry(f, textvariable=var, width=26)
        if key.endswith("Password"):  # 平常遮住，點進去編輯才顯示
            box.configure(show="●")
            box.bind("<FocusIn>", lambda _: box.configure(show=""))
            box.bind("<FocusOut>", lambda _: box.configure(show="●"))
        return box

    def update_count(self) -> None:
        n = sum(v.get().strip() != gameconf.display(self.conf.raw[k]) for k, v in self.vars.items())
        self.count.configure(text=f"改了 {n} 項，還沒儲存" if n else "倍率類的 1 是原版；要復原單一項目，按「改回預設」。")

    # ---- 動作
    def fill(self, values: dict[str, str]) -> None:
        for k, v in values.items():
            if k in self.vars:
                self.vars[k].set(v)
        self.show()

    def cancel(self) -> None:
        if any(v.get().strip() != gameconf.display(self.conf.raw[k]) for k, v in self.vars.items()) and not messagebox.askokcancel(
                "伺服器設定", "改過的設定還沒儲存，要放棄嗎？", parent=self.win):
            return
        self.win.destroy()

    def save(self) -> None:
        app, conf = self.app, self.conf
        try:
            changes = conf.changes({k: v.get() for k, v in self.vars.items()})
        except ValueError as e:
            key, why = e.args
            messagebox.showwarning("伺服器設定", f"「{conf.items[key]['label']}」{why}。", parent=self.win)
            return
        if not changes and not self.world_option.get():
            self.win.destroy()
            return
        mode = changes.get("@Mode", conf.raw["@Mode"])
        if mode == "public" and changes.get("ServerPassword", conf.raw.get("ServerPassword")) == '""' and not messagebox.askokcancel(
                "伺服器設定", "公開 port 又沒有遊戲密碼，網路上任何人都能進來。確定要這樣設定嗎？",
                icon="warning", default="cancel", parent=self.win):
            return
        running = app.running
        if running and not messagebox.askokcancel(
                "伺服器設定", "設定要重新開服才會生效。\n要現在關服、套用設定、再重新開服嗎？線上的玩家會斷線。", parent=self.win):
            return
        off = self.world_option.get()

        def apply() -> None:
            backup = conf.save(changes)
            for k, v in changes.items():
                new = "（已更改）" if k.endswith("Password") else f"：{self.name(k, conf.raw[k])} → {self.name(k, v)}"
                app.ui(app.say, f"   {conf.items[k]['label']}{new}")
            if off and gameconf.disable_world_option(app.server):
                app.ui(app.say, "   已停用 WorldOption.sav（改名為 WorldOption.sav.old）")
            app.ui(app.say, f"設定已儲存。原本的設定檔備份在 {backup}")
            if not running:
                app.ui(app.say, "下次開服生效。")

        self.win.destroy()
        app.address = ""
        app.job([["palctl.ps1", "stop"], apply, ["palctl.ps1", "start"]] if running else [apply])

    def name(self, key: str, raw: str) -> str:
        v = gameconf.display(raw)
        return {"True": "開", "False": "關"}.get(v) or dict(self.conf.items[key].get("choices", ())).get(v, v) or "（空白）"


def open_settings(app: App) -> None:
    if gameconf.parse(app.server.ini_text()):
        SettingsWindow(app)
    else:
        messagebox.showerror(app.title, f"看不懂設定檔的格式：\n{app.server.ini}\n\n可以從備份還原設定，或把它換成伺服器資料夾裡的 DefaultPalWorldSettings.ini。",
                             parent=app.root)
        if os.name == "nt":
            app.open_folder(app.server.cfg_dir)
