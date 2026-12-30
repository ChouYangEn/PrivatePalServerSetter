"""外觀：顏色、字型、圖示與 ttk 樣式都在這裡，其他檔案只用樣式名稱。

圓角的按鈕、卡片、開關是啟動時依螢幕縮放畫出來的底圖；圖示存成 120x120 的透明度，用到時才縮成需要的大小並上色。
主視覺與圖示由 packaging/art/make_art.js 產生。
"""
from __future__ import annotations

import base64
import json
import os
import re
import struct
import tkinter as tk
import zlib
from functools import lru_cache
from pathlib import Path
from tkinter import font as tkfont
from tkinter import ttk
from typing import Callable

FONT, MONO, LATIN = "Microsoft JhengHei UI", "Consolas", "Segoe UI"
BG, SIDE, CARD, HOVER, FIELD, LINE = "#0d141d", "#090f16", "#151f2b", "#1d2a39", "#0a1119", "#253445"
TEXT, GREY, FAINT, ACCENT = "#eaf1f6", "#8fa1b2", "#566576", "#4fd8c4"
GREEN, RED, AMBER = "#4fe08f", "#ff7f76", "#ffc46b"
SELECT = "#1b4149"
WRONG = "#2c161b"  # 填錯的欄位
ASSETS = Path(__file__).resolve().parent / "assets"


# ---- 畫圖
def rgb(color: str) -> tuple[int, ...]:
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def _encode(w: int, rows: list[bytes], alpha: bool) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", w, len(rows), 8, 6 if alpha else 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(b"".join(b"\0" + r for r in rows))) + chunk(b"IEND", b"")


def rounded(w: int, h: int, behind: str | None, layers: list[tuple], wide: int = 0, tall: int = 0) -> bytes:
    """由下往上疊圓角矩形 (x0, y0, x1, y1, 半徑, 顏色)，輸出去鋸齒的 PNG；behind 是底色，None 表示透明。

    顏色寫成 "#上>#下" 是漸層。wide、tall 把正中間的一行一列再重複幾次：ttk 用拼貼的方式鋪滿元件，底圖大一點重畫才快。
    """
    boxes = []
    for x0, y0, x1, y1, r, c in layers:
        top, _, bottom = c.partition(">")
        boxes.append(((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - r, (y1 - y0) / 2 - r, r, rgb(top), rgb(bottom or top)))
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            color: tuple[float, ...] = rgb(behind) if behind else (0, 0, 0)
            alpha = 1.0 if behind else 0.0
            for cx, cy, hx, hy, r, top_c, bottom_c in boxes:
                dx, dy = abs(x + .5 - cx) - hx, abs(y + .5 - cy) - hy
                a = min(max(.5 - ((max(dx, 0) ** 2 + max(dy, 0) ** 2) ** .5 + min(max(dx, dy), 0) - r), 0), 1)  # 蓋住這一點的比例
                if a:
                    t, out = y / h, a + alpha * (1 - a)
                    color = tuple(((p + (q - p) * t) * a + o * alpha * (1 - a)) / out for p, q, o in zip(top_c, bottom_c, color))
                    alpha = out
            row.append(bytes(round(c) for c in color) + (b"" if behind else bytes((round(alpha * 255),))))
        m = w // 2
        rows.append(b"".join(row[:m]) + row[m] * wide + b"".join(row[m:]))
    rows[h // 2:h // 2] = [rows[h // 2]] * tall
    return _encode(w + wide, rows, not behind)


@lru_cache(maxsize=1)
def _icons() -> tuple[int, dict[str, str]]:
    data = json.loads((ASSETS / "icons.json").read_text(encoding="utf-8"))
    return data["size"], data["icons"]


@lru_cache(maxsize=None)
def _icon_png(name: str, n: int, color: str) -> bytes:
    size, icons = _icons()
    mask = zlib.decompress(base64.b64decode(icons[name]))
    edge = [round(i * size / n) for i in range(n + 1)]
    fill = bytes(rgb(color))
    rows = []
    for y0, y1 in zip(edge, edge[1:]):
        lines = [mask[y * size:(y + 1) * size] for y in range(y0, y1)]
        rows.append(b"".join(fill + bytes((sum(sum(line[x0:x1]) for line in lines) // ((x1 - x0) * (y1 - y0)),)) for x0, x1 in zip(edge, edge[1:])))
    return _encode(n, rows, True)


def ico_png(path: Path, size: int) -> bytes | None:
    """從 .ico 取出最接近 size 的 PNG。"""
    try:
        data = path.read_bytes()
        entries = [struct.unpack_from("<BBBBHHII", data, 6 + 16 * i) for i in range(struct.unpack_from("<H", data, 4)[0])]
    except (OSError, struct.error):
        return None
    best = min(entries, key=lambda e: abs((e[0] or 256) - size), default=None)
    return data[best[7]:best[7] + best[6]] if best else None


# ---- 樣式
class Theme:
    """每個主視窗一份；圖片要有人留著，否則會被回收。"""

    def __init__(self, root: tk.Tk, px: Callable[[int], int]) -> None:
        self.root, self.px = root, px
        self.images: dict[object, tk.PhotoImage] = {}
        self.fonts: dict[int, tkfont.Font] = {}
        root.configure(background=BG)
        for name in ("TkDefaultFont", "TkTextFont"):  # 輸入欄不吃 Style 的字型
            tkfont.nametofont(name).configure(family=FONT, size=10)
        for option, value in (("*TCombobox*Listbox.background", FIELD), ("*TCombobox*Listbox.foreground", TEXT),
                              ("*TCombobox*Listbox.selectBackground", SELECT), ("*TCombobox*Listbox.selectForeground", TEXT),
                              ("*Menu.background", CARD), ("*Menu.foreground", TEXT), ("*Menu.activeBackground", SELECT),
                              ("*Menu.activeForeground", TEXT), ("*Menu.borderWidth", 0)):
            root.option_add(option, value)
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self._styles()

    def photo(self, key: object, data: Callable[[], bytes]) -> tk.PhotoImage:
        if key not in self.images:
            self.images[key] = tk.PhotoImage(master=self.root, data=data())
        return self.images[key]

    def icon(self, name: str, size: int = 18, color: str = TEXT) -> tk.PhotoImage:
        n = self.px(size)
        return self.photo(("icon", name, n, color), lambda: _icon_png(name, n, color))

    def shape(self, w: int, h: int, behind: str | None, *layers: tuple, wide: int = 0, tall: int = 0) -> tk.PhotoImage:
        px = self.px
        return self.photo(("shape", w, h, behind, layers, wide, tall), lambda: rounded(
            px(w), px(h), behind, [(*(px(n) for n in x[:5]), x[5]) for x in layers], px(wide), px(tall)))

    def box(self, behind: str | None, fill: str, line: str, r: int = 7, wide: int = 120, tall: int = 8) -> tk.PhotoImage:
        n = 2 * r + 2
        return self.shape(n, n, behind, (0, 0, n, n, r, line), (1, 1, n - 1, n - 1, r - 1, fill), wide=wide, tall=tall)

    def wrap(self, text: str, width: int, size: int = 9) -> str:
        """自己斷行：Tk 只會在空白處斷，中英混排會斷得很難看。英文單字不拆開，標點不放在行首。"""
        font = self.fonts.setdefault(size, tkfont.Font(root=self.root, family=FONT, size=size))
        lines, limit = [""], self.px(width)
        for token in re.findall(r"\n|(?:[!-~]+ ?|.)[，。、；：？！）」…]*", text):
            if token == "\n":
                lines.append("")
            elif font.measure((lines[-1] + token).rstrip()) <= limit or not lines[-1]:
                lines[-1] += token
            else:
                lines.append(token.lstrip())
        return "\n".join(line.rstrip() for line in lines)

    def hero(self) -> tk.PhotoImage:
        """主視覺：挑不小於目前縮放的那一張。"""
        sizes = sorted(int(p.stem.split("-")[1]) for p in ASSETS.glob("hero-*.png"))
        size = next((s for s in sizes if s >= self.px(100)), sizes[-1])
        return self.photo("hero", (ASSETS / f"hero-{size}.png").read_bytes)

    def _element(self, name: str, normal: tk.PhotoImage, *states: tuple, border: int = 7, padding: tuple = (0,)) -> None:
        px = self.px
        self.style.element_create(name, "image", normal, *states, border=px(border), padding=[px(n) for n in padding],
                                  width=px(2 * border), height=px(2 * border), sticky="nswe")

    def _styles(self) -> None:
        st, px, box = self.style, self.px, self.box
        fill = {"sticky": "nswe"}
        grow = {"expand": "1", "sticky": "nswe"}
        st.configure(".", font=(FONT, 10), background=BG, foreground=TEXT, bordercolor=LINE, lightcolor=BG, darkcolor=BG,
                     troughcolor=FIELD, fieldbackground=FIELD, insertcolor=TEXT, selectbackground=SELECT, selectforeground=TEXT,
                     arrowcolor=GREY, focuscolor=ACCENT)
        st.map(".", foreground=[("disabled", FAINT)])

        # 文字：前面加 Card.、Side. 就是放在卡片、側邊欄上的版本
        for name, options in (("Dim", {"foreground": GREY, "font": (FONT, 9)}), ("Title", {"font": (FONT, 18, "bold")}),
                              ("Head", {"font": (FONT, 11, "bold")}), ("Link", {"foreground": ACCENT, "font": (FONT, 9)}),
                              ("Value", {"font": (MONO, 12, "bold")}), ("Badge", {"foreground": ACCENT, "font": (LATIN, 13, "bold")})):
            for on, color in (("", BG), ("Card.", CARD), ("Side.", SIDE), ("Hot.", HOVER)):
                st.configure(f"{on}{name}.TLabel", background=color, **options)
        for on, color in (("Card.", CARD), ("Side.", SIDE), ("Hot.", HOVER)):
            st.configure(f"{on}TLabel", background=color)
            st.configure(f"{on}Flat.TFrame", background=color)
        st.configure("Line.TFrame", background="#17222e")

        # 卡片
        self._element("Card.box", box(BG, CARD, LINE, 10, 300, 100), border=10)
        self._element("Hot.box", box(BG, HOVER, ACCENT, 10, 300, 100), border=10)
        for name in ("Card", "Hot"):
            st.layout(f"{name}.TFrame", [(f"{name}.box", fill)])

        # 按鈕：一般、卡片上、主要
        for name, on, normal, hover, line, text in (
                ("", BG, "#1a2634", "#243447", LINE, TEXT), ("Card.", CARD, "#1f2d3d", "#2a3c50", "#2c3e51", TEXT),
                ("Accent.", BG, "#1f8f83", "#27a99b", "#36b9aa", "#ffffff"), ("CardAccent.", CARD, "#1f8f83", "#27a99b", "#36b9aa", "#ffffff")):
            self._element(f"{name}Btn", box(on, normal, line), ("disabled", box(on, "#131c26", "#1c2835")), ("pressed", box(on, normal, ACCENT)),
                          ("active", box(on, hover, line)), ("focus", box(on, normal, ACCENT)))
            st.layout(f"{name}TButton", [(f"{name}Btn", {**fill, "children": [("Button.padding", {**fill, "children": [("Button.label", fill)]})]})])
            st.configure(f"{name}TButton", foreground=text, background=normal, anchor="center", padding=(px(14), px(6)))
            st.map(f"{name}TButton", foreground=[("disabled", FAINT)], background=[])
        st.configure("Tile.TButton", padding=(px(8), px(10)))
        st.layout("Tile.TButton", st.layout("TButton"))
        st.configure("New.Tile.TButton", foreground=AMBER)

        # 圖示按鈕與側邊選單
        n = 30
        self._element("Icon.btn", box(CARD, CARD, CARD), ("active", box(CARD, "#26374a", "#26374a")), ("focus", box(CARD, CARD, LINE)))
        side = self.shape(n, n, SIDE, (0, 0, n, n, 8, SIDE), wide=100, tall=4)
        chosen = self.shape(n, n, SIDE, (0, 0, n, n, 8, "#152a33"), (0, 7, 3, n - 7, 1, ACCENT), wide=100, tall=4)
        self._element("Nav.btn", side, ("selected", chosen), ("active", self.shape(n, n, SIDE, (0, 0, n, n, 8, "#131d28"), wide=100, tall=4)), border=9)
        for name, pad in (("Icon", (px(5), px(5))), ("Nav", (px(14), px(9)))):
            st.layout(f"{name}.TButton", [(f"{name}.btn", {**fill, "children": [("Button.padding", {**fill, "children": [("Button.label", fill)]})]})])
            st.configure(f"{name}.TButton", padding=pad)
        st.configure("Nav.TButton", anchor="w", foreground=GREY, font=(FONT, 11))
        st.map("Nav.TButton", foreground=[("selected", "#ffffff"), ("active", TEXT)])

        # 輸入欄
        for name, on in (("", BG), ("Card.", CARD), ("Bad.", BG)):  # Bad.：填錯的欄位
            states = (box(on, WRONG, RED, 6),) if name == "Bad." else (box(on, FIELD, LINE, 6), ("focus", box(on, FIELD, ACCENT, 6)))
            self._element(f"{name}Fld", *states, border=6)
            self._element(f"{name}Pick", *states, border=6, padding=(0, 1, 8, 1))
            st.layout(f"{name}TEntry", [(f"{name}Fld", {**fill, "children": [("Entry.padding", {**fill, "children": [("Entry.textarea", fill)]})]})])
            st.layout(f"{name}TCombobox", [(f"{name}Pick", {**fill, "children": [
                ("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
                ("Combobox.padding", {**grow, "children": [("Combobox.textarea", fill)]})]})])
            st.layout(f"{name}TSpinbox", [(f"{name}Pick", {**fill, "children": [
                ("null", {"side": "right", "sticky": "", "children": [("Spinbox.uparrow", {"side": "top", "sticky": "e"}),
                                                                      ("Spinbox.downarrow", {"side": "bottom", "sticky": "e"})]}),
                ("Spinbox.padding", {**grow, "children": [("Spinbox.textarea", fill)]})]})])
        for name in ("TEntry", "TCombobox", "TSpinbox"):
            st.configure(name, padding=(px(9), px(5)), background=FIELD, bordercolor=FIELD, lightcolor=FIELD, darkcolor=FIELD,
                         arrowsize=px(12 if name == "TCombobox" else 11))
            st.map(name, background=[], foreground=[("disabled", FAINT)], arrowcolor=[("active", ACCENT)],
                   fieldbackground=[("readonly", FIELD)], selectbackground=[("!focus", FIELD)] if name == "TCombobox" else [])

        for name in ("Bad.TEntry", "Bad.TSpinbox"):
            st.configure(name, background=WRONG, fieldbackground=WRONG, bordercolor=WRONG, lightcolor=WRONG, darkcolor=WRONG)
        st.configure("Bad.TLabel", foreground=RED, font=(FONT, 9))

        # 開關、二選一的大選項
        def switch(on: str, track: str, knob: str, x: int) -> tk.PhotoImage:
            return self.shape(44, 20, on, (0, 1, 34, 19, 9, track), (x, 4, x + 12, 16, 6, knob))  # 右邊的空白是和文字的間隔

        for name, on in (("", BG), ("Card.", CARD)):
            st.element_create(f"{name}Switch", "image", switch(on, "#304254", "#a9b8c6", 3), ("selected", switch(on, ACCENT, "#06231f", 19)), sticky="")
            st.layout(f"{name}TCheckbutton", [("Checkbutton.padding", {**fill, "children": [
                (f"{name}Switch", {"side": "left", "sticky": ""}), ("Checkbutton.label", {"side": "left", "sticky": "nswe"})]})])
            st.configure(f"{name}TCheckbutton", padding=(0, px(2)), background=on)
            st.map(f"{name}TCheckbutton", background=[], foreground=[("disabled", FAINT), ("active", ACCENT)])
        st.configure("Warn.TCheckbutton", foreground=AMBER)
        self._element("Choice.box", box(CARD, FIELD, LINE, 8), ("selected", box(CARD, "#12302f", ACCENT, 8)), ("active", box(CARD, "#0f1924", "#3a5068", 8)), border=8)
        st.layout("Choice.TRadiobutton", [("Choice.box", {**fill, "children": [("Radiobutton.padding", {**fill, "children": [("Radiobutton.label", fill)]})]})])
        st.configure("Choice.TRadiobutton", padding=(px(14), px(8)), anchor="w")
        st.map("Choice.TRadiobutton", background=[], foreground=[("selected", "#ffffff"), ("!selected", GREY)])

        # 清單、捲軸、進度
        for name, on in (("Treeview", CARD), ("Side.Treeview", BG)):
            st.layout(name, [("Treeview.padding", {**fill, "children": [("Treeview.treearea", fill)]})])
            st.configure(name, background=on, fieldbackground=on, foreground=TEXT, borderwidth=0, padding=0, rowheight=px(34))
            st.map(name, background=[("selected", "#1c3a42" if on == CARD else "#152a33")], foreground=[])
        st.configure("Side.Treeview", foreground=GREY, indent=0)
        st.map("Side.Treeview", foreground=[("selected", "#ffffff")])
        st.layout("Side.Treeview.Item", [("Treeitem.padding", {**fill, "children": [("Treeitem.text", {"side": "left", "sticky": "w"})]})])
        st.configure("Side.Treeview.Item", padding=(px(12), 0))
        st.configure("Treeview.Heading", background=CARD, foreground=GREY, relief="flat", borderwidth=0, font=(FONT, 9), padding=(px(8), px(5)))
        st.configure("Treeview.Cell", padding=(px(8), 0))
        st.map("Treeview.Heading", background=[("active", CARD)])
        st.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [("Vertical.Scrollbar.thumb", grow)]})])
        st.configure("Vertical.TScrollbar", background="#2b3b4c", troughcolor=BG, bordercolor=BG, lightcolor="#2b3b4c",
                     darkcolor="#2b3b4c", gripcount=0, arrowsize=px(8))
        off = [("disabled", BG)]
        st.map("Vertical.TScrollbar", background=[*off, ("active", "#3f566d")], lightcolor=off, darkcolor=off)
        st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=SIDE, bordercolor=SIDE, lightcolor=ACCENT,
                     darkcolor=ACCENT, thickness=px(3))


def plain(widget: tk.Widget, **kw) -> tk.Widget:
    """替不吃 ttk 樣式的 Text 上色。"""
    widget.configure({"background": CARD, "foreground": TEXT, "relief": "flat", "borderwidth": 0, "highlightthickness": 0,
                      "selectbackground": SELECT, "selectforeground": TEXT, "insertbackground": TEXT, **kw})
    return widget


def dark_title(window: tk.Misc) -> None:
    """Windows 的標題列也改成深色；舊版 Windows 沒有這個功能，會維持原樣。"""
    if os.name != "nt":
        return
    import ctypes

    window.update_idletasks()
    hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
    r, g, b = rgb(SIDE)
    for attribute, value in ((20, 1), (35, r | g << 8 | b << 16)):  # 深色標題列（Windows 10 20H1 起）、標題列顏色（Windows 11）
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(ctypes.c_int(value)), 4)
        except (AttributeError, OSError):
            return
