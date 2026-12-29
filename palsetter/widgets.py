"""共用元件：主視覺（狀態＋大按鈕）、可以點的卡片、頁首。"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable

from . import theme
from .theme import FONT, LATIN, Theme

# 大按鈕：正常、滑過的漸層，文字顏色
KINDS = {"go": ("#5ff0a0>#2fbf77", "#86ffbd>#3fd98a", "#052413"), "stop": ("#e0645c>#b23a35", "#f27a71>#c7453f", "#ffffff"),
         "busy": ("#33475a>#263747", "#33475a>#263747", "#b8c7d4")}


class Hero(tk.Canvas):
    """最上面的主視覺：狀態標籤、標題、說明、大按鈕。"""

    def __init__(self, parent: tk.Misc, th: Theme, height: int, command: Callable[[], None]) -> None:
        super().__init__(parent, height=th.px(height), width=1, highlightthickness=0, background=theme.BG, takefocus=1)
        self.th, self.command = th, command
        self.state = {"pill": "", "pill_color": theme.GREY, "title": "", "note": "", "note_color": "#c9d8e2",
                      "label": "", "icon": "play", "kind": "go"}
        self.hot = False
        self.bind("<Configure>", lambda _: self.draw())
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda _: self.press())
        for event in ("<FocusIn>", "<FocusOut>"):
            self.bind(event, lambda _: self.draw())
        self.tag_bind("button", "<Enter>", lambda _: self.hover(True))
        self.tag_bind("button", "<Leave>", lambda _: self.hover(False))
        self.tag_bind("button", "<ButtonRelease-1>", lambda _: self.press())

    def show(self, **changes: str) -> None:
        if any(self.state[k] != v for k, v in changes.items()):
            self.state.update(changes)
            self.draw()

    def hover(self, on: bool) -> None:
        self.hot = on
        self.configure(cursor="hand2" if on and self.state["kind"] != "busy" else "")
        self.draw()

    def press(self) -> None:
        if self.state["kind"] != "busy":
            self.command()

    def draw(self) -> None:
        w, h, s, th, px = self.winfo_width(), self.winfo_height(), self.state, self.th, self.th.px
        if w < 2:
            return
        self.delete("all")
        self.create_image(w, h, anchor="se", image=th.hero())
        x = px(28)
        # 由下往上排：按鈕貼著下緣，高度不夠時上面的東西也不會被切掉
        bh, y = 46, h - px(24)
        normal, hot, color = KINDS[s["kind"]]
        font = tkfont.Font(root=self, family=FONT, size=14, weight="bold")
        logical = max(150, round((font.measure(s["label"]) + px(24 + 9 + 2 * 26)) / px(100) * 100))
        r = 12
        self.create_image(x, y, anchor="sw", tags="button", image=th.shape(
            2 * r + 2, bh, None, (0, 0, 2 * r + 2, bh, r, hot if self.hot else normal), wide=logical - 2 * r - 2))
        width = px(2 * r + 2) + px(logical - 2 * r - 2)
        inner = px(20 + 9) + font.measure(s["label"])
        left = x + (width - inner) // 2
        self.create_image(left, y - px(bh) // 2, anchor="w", tags="button", image=th.icon(s["icon"], 20, color))
        self.create_text(left + px(29), y - px(bh) // 2, anchor="w", tags="button", text=s["label"], fill=color, font=font)
        if self.focus_get() is self and s["kind"] != "busy":
            self.create_line(x + px(12), y + px(6), x + width - px(12), y + px(6), fill=theme.ACCENT, width=px(2))
        y -= px(bh + 16)
        self.create_text(x, y, anchor="sw", text=s["note"], fill=s["note_color"], font=(FONT, 10), width=w * 6 // 10)
        y = self.bbox("all" if not s["note"] else self.find_all()[-1])[1] - px(4)
        self.create_text(x - px(1), y, anchor="sw", text=s["title"], fill="#ffffff", font=(FONT, 24, "bold"))
        if s["pill"]:
            small = tkfont.Font(root=self, family=LATIN, size=9, weight="bold")
            y = px(20)
            wide = max(0, round((small.measure(s["pill"]) + px(36)) / px(100) * 100) - 26)
            self.create_image(x, y, anchor="nw", image=th.shape(26, 26, None, (0, 0, 26, 26, 13, s["pill_color"]), (1, 1, 25, 25, 12, "#0c1822"), wide=wide))
            self.create_image(x + px(12), y + px(13), anchor="w", image=th.shape(8, 8, None, (0, 0, 8, 8, 4, s["pill_color"])))
            self.create_text(x + px(26), y + px(13), anchor="w", text=s["pill"], fill=s["pill_color"], font=small)


class Tile(ttk.Frame):
    """整張都可以點的卡片：圖示、標題、一行說明。"""

    def __init__(self, parent: tk.Misc, th: Theme, icon: str, title: str, note: str, command: Callable[[], None], color: str = theme.ACCENT) -> None:
        super().__init__(parent, style="Card.TFrame", padding=(th.px(16), th.px(13)), takefocus=1, cursor="hand2")
        self.command, self.on = command, True
        self.columnconfigure(1, weight=1)
        self.parts = [(ttk.Label(self, image=th.icon(icon, 22, color), style="Card.TLabel"), ""),
                      (ttk.Label(self, text=title, style="Card.Head.TLabel"), "Head."),
                      (ttk.Label(self, text=th.wrap(note, 285), style="Card.Dim.TLabel", justify="left"), "Dim.")]
        self.parts[0][0].grid(row=0, column=0, rowspan=2, padx=(0, th.px(14)))
        self.parts[1][0].grid(row=0, column=1, sticky="w")
        self.parts[2][0].grid(row=1, column=1, sticky="w")
        for w in (self, *(p for p, _ in self.parts)):
            w.bind("<ButtonRelease-1>", lambda _: self.press())
        self.bind("<Enter>", lambda _: self.paint(True))
        self.bind("<Leave>", lambda _: self.paint(False))
        self.bind("<FocusIn>", lambda _: self.paint(True))
        self.bind("<FocusOut>", lambda _: self.paint(False))
        self.bind("<Return>", lambda _: self.press())
        self.bind("<space>", lambda _: self.press())

    def paint(self, hot: bool) -> None:
        name = "Hot." if hot and self.on else "Card."
        self.configure(style=f"{name}TFrame")
        for w, kind in self.parts:
            w.configure(style=f"{name}{kind}TLabel")

    def press(self) -> None:
        if self.on:
            self.command()

    def state(self, spec: list[str]) -> None:  # 和按鈕用同一種方式停用
        self.on = "disabled" not in spec
        self.configure(cursor="hand2" if self.on else "")
        self.parts[1][0].configure(foreground=theme.TEXT if self.on else theme.FAINT)


def heading(parent: tk.Misc, title: str, note: str = "") -> ttk.Frame:
    """頁首；回傳右邊可以放按鈕的位置。"""
    f = ttk.Frame(parent)
    f.columnconfigure(0, weight=1)
    ttk.Label(f, text=title, style="Title.TLabel").grid(row=0, column=0, sticky="w")
    if note:
        ttk.Label(f, text=note, style="Dim.TLabel").grid(row=1, column=0, sticky="w")
    right = ttk.Frame(f)
    right.grid(row=0, column=1, rowspan=2, sticky="e")
    f.pack(fill="x")
    return right
