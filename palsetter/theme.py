"""外觀：深色的遊戲伺服器風格。顏色、字型與 ttk 樣式都在這裡，其他檔案只用樣式名稱。

圓角按鈕、卡片、開關是啟動時依螢幕縮放畫出來的底圖（只用標準函式庫），所以不需要另外附圖檔。
"""
from __future__ import annotations

import os
import struct
import tkinter as tk
import zlib
from pathlib import Path
from tkinter import ttk
from tkinter.font import nametofont
from typing import Callable

FONT = "Microsoft JhengHei UI"
MONO = "Consolas"
BG, CARD, FIELD, LINE = "#0e151d", "#172230", "#0b1118", "#2b3b4d"
TEXT, GREY, ACCENT = "#e6edf3", "#93a4b5", "#3ec6e0"
GREEN, RED, AMBER = "#3ddc84", "#ff7b72", "#ffb84d"
SELECT = "#1d4a5c"


def _rgb(color: str) -> tuple[int, ...]:
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _png(w: int, h: int, behind: str, layers: list[tuple], wide: int = 0, tall: int = 0) -> bytes:
    """在底色上由下往上疊圓角矩形 (x0, y0, x1, y1, 半徑, 顏色)，輸出去鋸齒的 PNG。

    wide、tall 把正中間的一行一列再重複幾次：ttk 用拼貼的方式鋪滿元件，底圖大一點、不透明，重畫才快。
    """
    boxes = [((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - r, (y1 - y0) / 2 - r, r, _rgb(c)) for x0, y0, x1, y1, r, c in layers]
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            color: tuple[float, ...] = _rgb(behind)
            for cx, cy, hx, hy, r, fill in boxes:
                dx, dy = abs(x + .5 - cx) - hx, abs(y + .5 - cy) - hy
                d = (max(dx, 0) ** 2 + max(dy, 0) ** 2) ** .5 + min(max(dx, dy), 0) - r
                a = min(max(.5 - d, 0), 1)  # 這個圖形蓋住這一點的比例
                color = tuple(n * a + o * (1 - a) for n, o in zip(fill, color))
            row.append(bytes(round(c) for c in color))
        m = w // 2
        rows.append(b"\0" + b"".join(row[:m]) + row[m] * wide + b"".join(row[m:]))
    rows[h // 2:h // 2] = [rows[h // 2]] * tall

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w + wide, h + tall, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows))) + chunk(b"IEND", b""))


def icon(path: Path, size: int) -> bytes | None:
    """從 .ico 取出最接近 size 的 PNG。"""
    try:
        data = path.read_bytes()
        entries = [struct.unpack_from("<BBBBHHII", data, 6 + 16 * i) for i in range(struct.unpack_from("<H", data, 4)[0])]
    except (OSError, struct.error):
        return None
    best = min(entries, key=lambda e: abs((e[0] or 256) - size), default=None)
    return data[best[7]:best[7] + best[6]] if best else None


def apply(root: tk.Tk, px: Callable[[int], int]) -> None:
    """設定整個程式的樣式；要在建立任何元件之前呼叫。"""
    root.configure(background=BG)
    for name in ("TkDefaultFont", "TkTextFont"):  # 輸入欄不吃 Style 的字型
        nametofont(name).configure(family=FONT, size=10)
    for option, value in (("*TCombobox*Listbox.background", FIELD), ("*TCombobox*Listbox.foreground", TEXT),
                          ("*TCombobox*Listbox.selectBackground", SELECT), ("*TCombobox*Listbox.selectForeground", TEXT),
                          ("*Menu.background", CARD), ("*Menu.foreground", TEXT), ("*Menu.activeBackground", SELECT),
                          ("*Menu.activeForeground", TEXT), ("*Menu.borderWidth", 0), ("*Toplevel.background", BG)):
        root.option_add(option, value)

    st = ttk.Style(root)
    st.theme_use("clam")
    images = root.theme_images = []  # 沒有人留著就會被回收

    def image(w: int, h: int, behind: str, *layers: tuple, wide: int = 0, tall: int = 0) -> tk.PhotoImage:
        data = _png(px(w), px(h), behind, [(*(px(n) for n in x[:5]), x[5]) for x in layers], px(wide), px(tall))
        images.append(tk.PhotoImage(master=root, data=data))
        return images[-1]

    def box(behind: str, fill: str, line: str, r: int = 6, wide: int = 120, tall: int = 8) -> tk.PhotoImage:
        n = 2 * r + 2
        return image(n, n, behind, (0, 0, n, n, r, line), (1, 1, n - 1, n - 1, r - 1, fill), wide=wide, tall=tall)

    def element(name: str, normal: tk.PhotoImage, *states: tuple, border: int = 6, padding: tuple = (0,)) -> None:
        st.element_create(name, "image", normal, *states, border=px(border), padding=[px(n) for n in padding], width=px(2 * border), height=px(2 * border),
                          sticky="nswe")

    st.configure(".", font=(FONT, 10), background=BG, foreground=TEXT, bordercolor=LINE, lightcolor=BG, darkcolor=BG,
                 troughcolor=FIELD, fieldbackground=FIELD, insertcolor=TEXT, selectbackground=SELECT, selectforeground=TEXT,
                 arrowcolor=GREY, focuscolor=ACCENT)
    st.map(".", foreground=[("disabled", "#5d6c7b")])

    # 文字
    for name, options in (("Dim", {"foreground": GREY, "font": (FONT, 9)}), ("State", {"font": (FONT, 14, "bold")}),
                          ("Link", {"foreground": ACCENT, "font": (FONT, 9, "underline")})):
        st.configure(f"{name}.TLabel", **options)
    for name in ("Card.TLabel", "Card.Dim.TLabel", "Card.State.TLabel", "Card.TRadiobutton", "Inner.TFrame"):
        st.configure(name, background=CARD)

    # 卡片與狀態標籤
    element("Card.box", box(BG, CARD, LINE, 10, 300, 100), border=10)
    st.layout("Card.TFrame", [("Card.box", {"sticky": "nswe"})])
    for name, fill, text in (("On", "#12402a", GREEN), ("Off", "#263442", GREY)):
        element(f"{name}.pill", image(22, 22, CARD, (0, 0, 22, 22, 11, fill), wide=40), border=10)
        st.layout(f"{name}.Pill.TLabel", [(f"{name}.pill", {"sticky": "nswe", "children": [
            ("Label.padding", {"sticky": "nswe", "children": [("Label.label", {"sticky": "nswe"})]})]})])
        st.configure(f"{name}.Pill.TLabel", background=CARD, foreground=text, font=("Segoe UI", 9, "bold"), padding=(px(12), px(3)))

    # 按鈕：一般、卡片上、主要（儲存）、開服、關服
    for name, on, fill, hover, line, text in (
            ("", BG, "#1e2c3b", "#29405a", LINE, TEXT), ("Card.", CARD, "#22334a", "#2d4663", "#34485e", TEXT),
            ("Accent.", BG, "#17647a", "#1d7d98", "#2590ad", "#ffffff"), ("Go.", BG, "#2fbf71", "#45d687", "#45d687", "#04210f"),
            ("Stop.", BG, "#b93a36", "#d14b46", "#d9605b", "#ffffff")):
        element(f"{name}Btn", box(on, fill, line), ("disabled", box(on, "#151e28", "#212d3a")), ("pressed", box(on, fill, ACCENT)),
                ("active", box(on, hover, line)), ("focus", box(on, fill, ACCENT)))
        st.layout(f"{name}TButton", [(f"{name}Btn", {"sticky": "nswe", "children": [
            ("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})])
        big = name in ("Go.", "Stop.")
        st.configure(f"{name}TButton", foreground=text, anchor="center", font=(FONT, 14 if big else 10, "bold" if big else "normal"),
                     padding=(px(12), px(8 if big else 5)))
        st.map(f"{name}TButton", foreground=[("disabled", "#5d6c7b")])

    # 輸入欄
    for name, on in (("", BG), ("Card.", CARD)):
        element(f"{name}Fld", box(on, FIELD, LINE, 5), ("focus", box(on, FIELD, ACCENT, 5)), border=5)
        st.layout(f"{name}TEntry", [(f"{name}Fld", {"sticky": "nswe", "children": [
            ("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})]})])
        element(f"{name}PickFld", box(on, FIELD, LINE, 5), ("focus", box(on, FIELD, ACCENT, 5)), border=5, padding=(0, 1, 7, 1))
        st.layout(f"{name}TCombobox", [(f"{name}PickFld", {"sticky": "nswe", "children": [
            ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
            ("Combobox.padding", {"expand": "1", "sticky": "nswe", "children": [("Combobox.textarea", {"sticky": "nswe"})]})]})])
        st.layout(f"{name}TSpinbox", [(f"{name}PickFld", {"sticky": "nswe", "children": [
            ("null", {"side": "right", "sticky": "", "children": [("Spinbox.uparrow", {"side": "top", "sticky": "e"}),
                                                                  ("Spinbox.downarrow", {"side": "bottom", "sticky": "e"})]}),
            ("Spinbox.padding", {"expand": "1", "sticky": "nswe", "children": [("Spinbox.textarea", {"sticky": "nswe"})]})]})])
    for name in ("TEntry", "TCombobox", "TSpinbox"):
        st.configure(name, padding=(px(8), px(5)), background=FIELD, bordercolor=FIELD, lightcolor=FIELD, darkcolor=FIELD,
                     arrowsize=px(12 if name == "TCombobox" else 9))
        st.map(name, background=[], foreground=[("disabled", "#5d6c7b")], arrowcolor=[("active", ACCENT)],
               fieldbackground=[("readonly", FIELD)], selectbackground=[("!focus", FIELD)] if name == "TCombobox" else [])

    # 開關與單選
    def switch(track: str, knob: str, on: bool) -> tk.PhotoImage:
        x = 17 if on else 3
        return image(38, 20, BG, (0, 1, 32, 19, 9, track), (x, 4, x + 12, 16, 6, knob))  # 右邊留 6 當作和文字的間隔

    st.element_create("Switch", "image", switch("#33465a", "#b7c4d0", False), ("selected", switch(ACCENT, "#06222b", True)), sticky="")
    dot = ((0, 1, 18, 19, 9, "#4a6078"), (2, 3, 16, 17, 7, FIELD))
    st.element_create("Dot", "image", image(24, 20, CARD, *dot),
                      ("selected", image(24, 20, CARD, (0, 1, 18, 19, 9, ACCENT), dot[1], (5, 6, 13, 14, 4, ACCENT))), sticky="")
    for name, mark in (("TCheckbutton", "Switch"), ("TRadiobutton", "Dot")):
        st.layout(name, [("Checkbutton.padding", {"sticky": "nswe", "children": [
            (mark, {"side": "left", "sticky": ""}), ("Checkbutton.label", {"side": "left", "sticky": "nswe"})]})])
        st.configure(name, padding=(0, px(2)))
        st.map(name, background=[], foreground=[("focus", "#ffffff"), ("active", ACCENT)])
    st.configure("Warn.TCheckbutton", foreground=AMBER)

    # 清單、捲軸、進度
    st.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TEXT, bordercolor=LINE, rowheight=px(30))
    st.map("Treeview", background=[("selected", SELECT)], foreground=[])
    st.configure("Treeview.Heading", background=CARD, foreground=GREY, relief="flat", padding=(px(6), px(4)))
    st.map("Treeview.Heading", background=[("active", CARD)])
    st.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    st.configure("Vertical.TScrollbar", background="#33465a", troughcolor=BG, bordercolor=BG, lightcolor="#33465a",
                 darkcolor="#33465a", gripcount=0, arrowsize=px(10))
    st.map("Vertical.TScrollbar", background=[("active", ACCENT), ("disabled", BG)], lightcolor=[("disabled", BG)],
           darkcolor=[("disabled", BG)])
    st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=FIELD, bordercolor=FIELD, lightcolor=ACCENT,
                 darkcolor=ACCENT, thickness=px(4))


def plain(widget: tk.Widget, **kw) -> tk.Widget:
    """替不吃 ttk 樣式的 Text、Listbox 上色。"""
    options = {"background": FIELD, "foreground": TEXT, "relief": "flat", "borderwidth": 0, "highlightthickness": 1,
               "highlightbackground": LINE, "highlightcolor": LINE, "selectbackground": SELECT, "selectforeground": TEXT, **kw}
    widget.configure(options)
    if isinstance(widget, tk.Text):
        widget.configure(insertbackground=TEXT)
    return widget


def dark_title(window: tk.Misc) -> None:
    """Windows 的標題列也改成深色；舊版 Windows 沒有這個功能，會維持原樣。"""
    if os.name != "nt":
        return
    import ctypes

    window.update_idletasks()
    hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
    r, g, b = _rgb(BG)
    for attribute, value in ((20, 1), (35, r | g << 8 | b << 16)):  # 深色標題列（Windows 10 20H1 起）、標題列顏色（Windows 11）
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(ctypes.c_int(value)), 4)
        except (AttributeError, OSError):
            return


class Header(tk.Canvas):
    """最上面的橫幅：漸層底、圖示、標題、版本。"""

    def __init__(self, root: tk.Tk, px: Callable[[int], int], title: str, version: str, ico: Path) -> None:
        super().__init__(root, height=px(58), width=1, highlightthickness=0, background=BG)
        self.px, self.title, self.version = px, title, version
        data = icon(ico, px(32))
        self.logo = tk.PhotoImage(master=root, data=data) if data else None
        self.bind("<Configure>", self.draw)

    def draw(self, e: tk.Event) -> None:
        self.delete("all")
        px, w, h = self.px, e.width, e.height
        left, right = _rgb("#17647a"), _rgb(BG)
        step = max(1, w // 120)
        for x in range(0, w, step):
            t = min(1.0, x / (w * .85))
            self.create_rectangle(x, 0, x + step, h, width=0, fill="#%02x%02x%02x" % tuple(round(a + (b - a) * t) for a, b in zip(left, right)))
        self.create_rectangle(0, h - px(2), w, h, width=0, fill=ACCENT)
        x = px(18)
        if self.logo:
            self.create_image(x, h // 2, anchor="w", image=self.logo)
            x += self.logo.width() + px(12)
        self.create_text(x, h // 2 - px(9), anchor="w", text=self.title, fill="#ffffff", font=(FONT, 15, "bold"))
        self.create_text(x, h // 2 + px(15), anchor="w", text="PALWORLD  DEDICATED  SERVER", fill="#a9dbe8", font=("Segoe UI", 8, "bold"))
        self.create_text(w - px(18), h // 2, anchor="e", text=f"v{self.version}", fill=GREY, font=("Segoe UI", 9))
