"""「模組」頁：加入、啟用、移除帕魯伺服器模組。"""
from __future__ import annotations

import tkinter as tk
import webbrowser
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING

from . import REPO_URL, mods, theme
from .pages import Page
from .widgets import heading

if TYPE_CHECKING:
    from .app import App

TITLE = "模組（測試功能）"


class ModsPage(Page):
    def __init__(self, app: App) -> None:
        super().__init__(app)
        px = self.px
        self.conf = mods.Mods(app.server)
        self.enabled = tk.BooleanVar(value=self.conf.enabled)
        self.ticked = set(self.conf.active)
        self.saved = False
        right = heading(self, TITLE, "點一下模組可以啟用或停用，儲存後開服生效。模組可能讓伺服器當掉或弄壞存檔，加入前請先備份。")
        ttk.Checkbutton(right, text="使用模組", variable=self.enabled, command=self.show).pack()

        bottom = ttk.Frame(self)
        bottom.pack(side="bottom", fill="x", pady=(px(12), 0))
        for icon, text, command in (("folder-open", "加入資料夾…", self.add_folder), ("file-archive", "加入 zip…", self.add_zip),
                                    ("trash-2", "移除", self.remove)):
            ttk.Button(bottom, text=f"  {text}", command=command, image=self.th.icon(icon, 16, theme.GREY), compound="left").pack(side="left", padx=(0, px(8)))
        app.button(bottom, "儲存", self.save, style="Accent.TButton").pack(side="right")
        for text, command in (("說明", lambda: webbrowser.open(REPO_URL + "/blob/main/docs/mods.md")),
                              ("開啟資料夾", lambda: app.open_folder(self.conf.root))):
            ttk.Button(bottom, text=text, command=command).pack(side="right", padx=(0, px(8)))

        c = self.card(self, 8)
        c.pack(fill="both", expand=True, pady=(px(14), 0))
        self.tree = t = ttk.Treeview(c, columns=("on", "name", "version", "note"), show="headings", height=1, selectmode="browse")
        for name, text, width in (("on", "啟用", 60), ("name", "模組", 270), ("version", "版本", 90), ("note", "狀態", 310)):
            t.heading(name, text=text, anchor="center" if name == "on" else "w")
            t.column(name, width=px(width), anchor="center" if name == "on" else "w", stretch=name == "note")
        t.tag_configure("off", foreground=theme.GREY)
        t.tag_configure("bad", foreground=theme.RED)
        t.pack(fill="both", expand=True)
        t.bind("<ButtonRelease-1>", self.click)
        t.bind("<space>", lambda _: self.toggle(self.selected()))
        self.show()

    def wanted(self) -> tuple[bool, list[str]]:
        return self.enabled.get(), [p for p in self.conf.active if p in self.ticked] + sorted(self.ticked - set(self.conf.active))

    def dirty(self) -> bool:
        return self.wanted() != (self.conf.enabled, self.conf.active) or bool(self.conf.changed)

    def leave(self) -> bool:
        return self.saved or not self.dirty() or messagebox.askokcancel(TITLE, "模組的變更還沒儲存，要放棄嗎？", parent=self.app.root)

    # ---- 畫面
    def show(self) -> None:
        self.mods = self.conf.installed()
        t = self.tree
        keep = self.selected()
        t.delete(*t.get_children())
        for i, m in enumerate(self.mods):
            on = m.package in self.ticked
            missing = [p for p in m.needs if p not in {x.package for x in self.mods}]
            off = [p for p in m.needs if p not in self.ticked and p not in missing]
            note = ("缺少需要的模組：" + "、".join(missing) if missing else "作者沒有標示支援伺服器，不會生效" if not m.server
                    else "需要的模組沒有啟用：" + "、".join(off) if on and off else "可以用在伺服器")
            tag = "bad" if on and (missing or off or not m.server) else "" if on and self.enabled.get() else "off"
            t.insert("", "end", iid=str(i), values=("✓" if on else "", m.name, m.version, note), tags=(tag,))
            if keep and keep.folder == m.folder:
                t.selection_set(str(i))
        if not self.mods:
            t.insert("", "end", iid="none", values=("", "還沒有模組", "", "按左下角的「加入資料夾」或「加入 zip」"), tags=("off",))

    def selected(self) -> mods.Mod | None:
        s = self.tree.selection()
        return self.mods[int(s[0])] if s and s[0] != "none" else None

    def click(self, e: tk.Event) -> None:
        if self.tree.identify_row(e.y):
            self.toggle(self.selected())

    # ---- 動作
    def toggle(self, m: mods.Mod | None) -> None:
        if not m:
            return
        if m.package in self.ticked:
            self.ticked.discard(m.package)
        else:
            self.turn_on(m)
        self.show()

    def turn_on(self, m: mods.Mod) -> None:
        self.ticked |= set(mods.with_needs(m.package, self.conf.installed())[0])
        self.enabled.set(True)

    def added(self, found: list[mods.Mod], skipped: int = 0) -> None:
        for m in found:
            if m.server:
                self.turn_on(m)
        self.show()
        if skipped:
            messagebox.showinfo(TITLE, f"加入了 {len(found)} 個模組，略過 {skipped} 個沒有標示支援伺服器的模組。", parent=self.app.root)

    def not_found(self) -> None:
        messagebox.showwarning(TITLE, "裡面沒有帕魯官方格式的模組（找不到 Info.json）。\n\n"
                               "舊式的模組（單獨的 .pak、UE4SS Lua）要由作者重新包裝成官方格式，這裡才能管理。", parent=self.app.root)

    def add_folder(self) -> None:
        start = mods.steam_workshop()
        d = filedialog.askdirectory(parent=self.app.root, initialdir=str(start) if start else None,
                                    title="選擇模組資料夾（在 Steam 工作坊訂閱的模組會在 1623730 裡面）")
        if not d:
            return
        found = mods.find_mods(Path(d))
        good = [m for m in found if m.server] if len(found) > 1 else found
        if not found:
            self.not_found()
            return
        try:
            self.conf.add(good)
        except OSError as e:
            messagebox.showerror(TITLE, f"沒有加入：{e}", parent=self.app.root)
        self.added(good, len(found) - len(good))

    def add_zip(self) -> None:
        path = filedialog.askopenfilename(parent=self.app.root, title="選擇模組的 zip", filetypes=[("zip", "*.zip")])
        if not path:
            return
        try:
            found = self.conf.add_zip(Path(path))
        except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:  # 後兩個：有密碼、不支援的壓縮法
            messagebox.showerror(TITLE, f"沒有加入：{e}", parent=self.app.root)
            return
        self.added(found) if found else self.not_found()

    def remove(self) -> None:
        m = self.selected()
        if m and messagebox.askokcancel(TITLE, f"要從伺服器移除「{m.name}」嗎？\n\n{m.folder}\n這個資料夾會被刪除，按「儲存」後完全移除。",
                                        icon="warning", default="cancel", parent=self.app.root):
            try:
                self.conf.remove(m)
            except OSError as e:
                messagebox.showerror(TITLE, f"沒有刪乾淨：{e}", parent=self.app.root)
            self.ticked.discard(m.package)
            self.show()

    def save(self) -> None:
        app, conf = self.app, self.conf
        enabled, active = self.wanted()
        if not self.dirty():
            return
        running = app.running
        if running and not messagebox.askokcancel(
                TITLE, "模組要重新開服才會生效。\n要現在關服、套用、再重新開服嗎？線上的玩家會斷線。", parent=self.app.root):
            return

        def apply() -> None:
            kept = conf.save(enabled, active)
            app.ui(app.say, f"模組設定已儲存：{'啟用 ' + str(len(active)) + ' 個模組' if enabled else '不使用模組'}。")
            if kept:
                app.ui(app.say, f"!! {'、'.join(kept)} 取代過遊戲原本的檔案，沒有自動清除，可能還會生效。做法見模組說明。")
            if not running:
                app.ui(app.say, "下次開服生效。")

        self.saved = True
        app.job([["palctl.ps1", "stop"], apply, ["palctl.ps1", "start"]] if running else [apply])
