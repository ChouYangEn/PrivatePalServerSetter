"""「伺服器設定」頁：左邊分類、右邊選項，按儲存才會寫入。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from . import gameconf, theme
from .pages import Page
from .widgets import heading

if TYPE_CHECKING:
    from .app import App

WIDTH = 596  # 右邊選項區的寬度


class SettingsPage(Page):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        px = self.px
        self.conf = conf = gameconf.Settings(app.server)
        self.vars = {k: tk.StringVar(value=gameconf.display(v)) for k, v in conf.raw.items()}
        self.bad: dict[str, str] = {}  # 按儲存時發現填錯的 {名稱: 原因}；改對了就拿掉
        self.boxes: dict[str, tuple[tk.Widget, ttk.Label]] = {}  # 畫面上的欄位，以及下面寫原因的地方
        self.shown: tuple = ()  # 目前畫的是哪個分類

        top = heading(self, "伺服器設定")
        ttk.Label(top, text="搜尋", style="Dim.TLabel").pack(side="left", padx=(0, px(8)))
        self.query = tk.StringVar()
        ttk.Entry(top, textvariable=self.query, width=18).pack(side="left", padx=(0, px(8)))
        self.query.trace_add("write", lambda *_: self.show())
        menu = tk.Menu(self, tearoff=False, font=(theme.FONT, 10))
        for p in conf.presets:
            menu.add_command(label=f"{p['name']}：{p['help']}", command=lambda p=p: self.fill(p["values"]))
        if conf.defaults:
            menu.add_command(label="全部恢復預設值（名稱、密碼、人數、連線方式不變）", command=lambda: self.fill(
                {k: gameconf.display(v) for k, v in conf.defaults.items() if k not in gameconf.KEEP}))
        b = ttk.Button(top, text="快速套用 ▾", command=lambda: menu.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height()))
        b.pack(side="left")

        self.world_option = tk.BooleanVar(value=False)
        if gameconf.world_option(app.server):
            self.world_option.set(True)
            ttk.Checkbutton(self, variable=self.world_option, style="Warn.TCheckbutton",
                            text="這個世界帶有自己的設定（WorldOption.sav），會蓋過下面大部分的選項。儲存時停用它（改名保留）"
                            ).pack(anchor="w", pady=(px(10), 0))

        bottom = ttk.Frame(self)
        bottom.pack(side="bottom", fill="x", pady=(px(12), 0))
        self.count = ttk.Label(bottom, style="Dim.TLabel")
        self.count.pack(side="left")
        app.button(bottom, "儲存", self.save, style="Accent.TButton").pack(side="right")
        self.reset = ttk.Button(bottom, text="放棄變更", command=lambda: self.fill({k: gameconf.display(v) for k, v in conf.raw.items()}))
        self.reset.pack(side="right", padx=px(8))

        middle = ttk.Frame(self)
        middle.pack(fill="both", expand=True, pady=(px(14), 0))
        middle.rowconfigure(0, weight=1)
        self.groups = ttk.Treeview(middle, show="tree", style="Side.Treeview", selectmode="browse", height=1)
        self.groups.column("#0", width=px(134), stretch=False)
        for i, (name, _) in enumerate(conf.groups):
            self.groups.insert("", "end", iid=str(i), text=name)
        self.groups.selection_set("0")
        self.groups.grid(row=0, column=0, sticky="ns")
        self.groups.tag_configure("bad", foreground=theme.RED)
        self.groups.bind("<<TreeviewSelect>>", lambda _: self.pick())

        self.canvas = tk.Canvas(middle, width=px(WIDTH), height=1, highlightthickness=0, background=theme.BG)
        self.canvas.grid(row=0, column=1, sticky="ns", padx=(px(12), 0))
        bar = ttk.Scrollbar(middle, command=self.canvas.yview)
        bar.grid(row=0, column=2, sticky="ns")
        self.canvas.configure(yscrollcommand=bar.set)
        self.canvas.bind("<Configure>", lambda _: self.region())
        app.root.bind("<MouseWheel>", self.wheel)
        self.bind("<Destroy>", lambda e: e.widget is self and app.root.unbind("<MouseWheel>"))
        for k, v in self.vars.items():
            v.trace_add("write", lambda *_, k=k: self.edited(k))
        self.update_count()
        self.show()

    # ---- 畫面
    def region(self) -> None:
        box = self.canvas.bbox("all")
        self.canvas.configure(scrollregion=(0, 0, self.px(WIDTH), max(box[3] if box else 0, self.canvas.winfo_height())),
                              yscrollincrement=self.px(24))

    def wheel(self, e: tk.Event) -> str:
        if self.canvas.bbox("all")[3] > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"  # 在下拉選單、數字欄上捲動時，只捲畫面，不改到值

    def pick(self) -> None:
        """選了左邊的分類；程式自己選的已經畫好了，不用再畫一次。"""
        if self.groups.selection() and self.groups.selection() != self.shown:
            if self.query.get():
                self.query.set("")
            else:
                self.show()

    def show(self) -> None:
        q = self.query.get().strip().lower()
        note = ""
        if q:
            self.groups.selection_set(())
            items = [i for i in self.conf.items.values() if q in f"{i['label']}{i['key']}{i.get('help', '')}".lower()]
        else:
            if not self.groups.selection():
                self.groups.selection_set("0")
            group, items = self.conf.groups[int(self.groups.selection()[0])]
            if group == gameconf.OTHER:
                note = "很少用到，或遊戲更新後新增的選項，名稱和設定檔裡相同。不確定用途的話，請保持原樣。"
        self.shown = self.groups.selection()
        self.boxes.clear()
        self.canvas.delete("all")
        for w in self.canvas.winfo_children():
            w.destroy()
        px = self.px
        f = ttk.Frame(self.canvas)
        f.columnconfigure(0, weight=1, minsize=px(280))
        f.columnconfigure(1, minsize=px(214))
        f.columnconfigure(2, minsize=px(84))
        if note or not items:
            ttk.Label(f, text=self.th.wrap(note or "找不到符合的設定。", 570), style="Dim.TLabel", justify="left"
                      ).grid(row=0, columnspan=3, sticky="w", pady=(0, px(8)))
        for r, item in enumerate(items):
            self.row(f, 2 * r + 1, item)
            if r < len(items) - 1:
                ttk.Frame(f, style="Line.TFrame", height=1).grid(row=2 * r + 2, columnspan=3, sticky="we", pady=px(3))
        self.canvas.create_window(0, 0, anchor="nw", window=f, width=px(WIDTH - 12))
        f.update_idletasks()
        self.region()
        self.canvas.yview_moveto(0)

    def row(self, f: ttk.Frame, r: int, item: dict) -> None:
        key, var = item["key"], self.vars[item["key"]]
        text = ttk.Frame(f)
        text.grid(row=r, column=0, sticky="w", pady=self.px(4))
        ttk.Label(text, text=self.th.wrap(item["label"], 276, 10), justify="left").grid(sticky="w")
        if item.get("help"):
            ttk.Label(text, text=self.th.wrap(item["help"], 276), style="Dim.TLabel", justify="left").grid(sticky="w")
        cell = ttk.Frame(f)
        cell.grid(row=r, column=1, sticky="w", padx=(8, 0), pady=self.px(2))
        box = self.field(cell, item, var)
        box.grid(row=0, column=0, sticky="w")
        self.boxes[key] = box, ttk.Label(cell, style="Bad.TLabel")
        if key in self.bad:
            self.mark(key)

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
            box = ttk.Combobox(f, values=list(names.values()), state="readonly", width=20)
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
                    "(" + ",".join([k for k, v in ticks.items() if v.get()] + extra) + ")")).grid(row=c // 2, column=c % 2, sticky="w", padx=(0, self.px(10)))
            box.ticks = ticks  # 變數沒有人留著就會被回收
            return box
        if "min" in item:
            step = 0.1 if "." in like and item["max"] <= 20 else 1
            box = ttk.Spinbox(f, textvariable=var, from_=item["min"], to=item["max"], increment=step, width=10,
                              format="%.1f" if step < 1 else "")
            box.bind("<MouseWheel>", self.wheel)
            return box
        box = ttk.Entry(f, textvariable=var, width=23)
        if key.endswith("Password"):  # 平常遮住，點進去編輯才顯示
            box.configure(show="●")
            box.bind("<FocusIn>", lambda _: box.configure(show=""))
            box.bind("<FocusOut>", lambda _: box.configure(show="●"))
        return box

    saved = False

    def dirty(self) -> int:
        return sum(v.get().strip() != gameconf.display(self.conf.raw[k]) for k, v in self.vars.items())

    def update_count(self) -> None:
        n = self.dirty()
        self.reset.state(["!disabled" if n else "disabled"])
        if self.bad:
            self.count.configure(text=f"還沒儲存：有 {len(self.bad)} 項要修正，已經標成紅色。", style="Bad.TLabel")
        else:
            self.count.configure(text=f"改了 {n} 項，還沒儲存" if n else "倍率類的 1 是原版；要復原單一項目，按「改回預設」。", style="Dim.TLabel")

    # ---- 填錯的欄位
    def edited(self, key: str) -> None:
        if key in self.bad:  # 標成紅色之後，邊改邊檢查
            self.bad[key] = self.conf.problem(key, self.vars[key].get())
            if not self.bad[key]:
                del self.bad[key]
            self.mark(key)
            self.mark_groups()
        self.update_count()

    def mark(self, key: str) -> None:
        """依照 self.bad 把一個欄位標成紅色並寫出原因，或恢復原樣。"""
        if key not in self.boxes:
            return
        box, label = self.boxes[key]
        why = self.bad.get(key, "")
        if isinstance(box, ttk.Entry):  # Spinbox 也是
            box.configure(style=("Bad." if why else "") + box.winfo_class())
        label.configure(text=why)
        if why:
            label.grid(row=1, column=0, sticky="w")
        else:
            label.grid_forget()
        self.after_idle(self.region)

    def mark_groups(self) -> None:
        for i, (_, items) in enumerate(self.conf.groups):
            self.groups.item(str(i), tags=("bad",) if any(x["key"] in self.bad for x in items) else ())

    def show_problems(self) -> None:
        """跳到第一個填錯的欄位（眼前就有的優先），捲到看得見的地方，選取內容讓人直接改。"""
        for key in self.boxes:
            self.mark(key)
        self.mark_groups()
        self.update_count()
        order = [(str(i), x["key"]) for i, (_, items) in enumerate(self.conf.groups) for x in items if x["key"] in self.bad]
        group, key = next((o for o in order if o[1] in self.boxes), order[0])
        if key not in self.boxes:
            self.groups.selection_set(group)
            if self.query.get():
                self.query.set("")  # 清掉搜尋就會重畫
            else:
                self.show()
        self.update_idletasks()
        self.region()
        box = self.boxes[key][0]
        content = self.canvas.winfo_children()[0]
        top = box.winfo_rooty() - content.winfo_rooty()
        self.canvas.yview_moveto(max(0, top - self.canvas.winfo_height() // 3) / max(1, content.winfo_height()))
        box.focus_set()
        if isinstance(box, ttk.Entry):
            box.selection_range(0, "end")
            box.icursor("end")

    # ---- 動作
    def fill(self, values: dict[str, str]) -> None:
        for k, v in values.items():
            if k in self.vars:
                self.vars[k].set(v)
        self.show()

    def leave(self) -> bool:
        return self.saved or not self.dirty() or messagebox.askokcancel("伺服器設定", "改過的設定還沒儲存，要放棄嗎？", parent=self.app.root)

    def save(self) -> None:
        app, conf = self.app, self.conf
        values = {k: v.get() for k, v in self.vars.items()}
        self.bad = {k: why for k, v in values.items() if (why := conf.problem(k, v))}
        if self.bad:
            self.show_problems()
            return
        changes = conf.changes(values)
        if not changes and not self.world_option.get():
            return
        mode = changes.get("@Mode", conf.raw["@Mode"])
        if mode == "public" and changes.get("ServerPassword", conf.raw.get("ServerPassword")) == '""' and not messagebox.askokcancel(
                "伺服器設定", "公開 port 又沒有遊戲密碼，網路上任何人都能進來。確定要這樣設定嗎？",
                icon="warning", default="cancel", parent=self.app.root):
            return
        running = app.running
        if running and not messagebox.askokcancel(
                "伺服器設定", "設定要重新開服才會生效。\n要現在關服、套用設定、再重新開服嗎？線上的玩家會斷線。", parent=self.app.root):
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

        self.saved = True
        app.address = ""
        app.job([["palctl.ps1", "stop"], apply, ["palctl.ps1", "start"]] if running else [apply])

    def name(self, key: str, raw: str) -> str:
        v = gameconf.display(raw)
        return {"True": "開", "False": "關"}.get(v) or dict(self.conf.items[key].get("choices", ())).get(v, v) or "（空白）"


def readable(app: App) -> bool:
    if gameconf.parse(app.server.ini_text()):
        return True
    messagebox.showerror(app.title, f"看不懂設定檔的格式：\n{app.server.ini}\n\n可以從備份還原設定，或把它換成伺服器資料夾裡的 DefaultPalWorldSettings.ini。",
                         parent=app.root)
    if os.name == "nt":
        app.open_folder(app.server.cfg_dir)
    return False
