"""讀寫帕魯伺服器的設定檔 PalWorldSettings.ini。不碰 tkinter（可單獨測試）。

整個設定檔其實是一行：OptionSettings=(名稱=值,名稱="文字",名稱=(清單),…)
中文名稱、說明與範圍寫在 settings.json；那裡沒有的選項（例如遊戲更新後新增的）會自動歸到「其他」。
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from . import core

_LINE = re.compile(r"(OptionSettings=\()(.*)(\)[ \t]*\r?$)", re.M)
_ITEM = re.compile(r'(\w+)=("[^"]*"|\([^)]*\)|[^,)]*)')
_NUMBER = re.compile(r"-?\d+(\.\d+)?")
OTHER = "其他"
# 這幾項由開服參數或防火牆決定，實際的值記在 palctl.json；存檔時兩邊一起改
CONF_KEYS = {"@Mode": "Mode", "PublicPort": "Port", "ServerPlayerMaxNum": "Players"}
# 「全部恢復預設值」不動的項目
KEEP = {"ServerName", "ServerDescription", "ServerPassword", "AdminPassword", *CONF_KEYS}


def catalogue() -> dict:
    return json.loads(Path(__file__).with_name("settings.json").read_text(encoding="utf-8"))


def parse(text: str) -> dict[str, str]:
    """{名稱: 原始值}；文字的引號、清單的括號都保留。"""
    m = _LINE.search(text)
    return dict(_ITEM.findall(m.group(2))) if m else {}


def replace(text: str, changes: dict[str, str]) -> str:
    """只換指定的項目，其他字一個都不動；原本沒有的項目加在最後面。"""
    m = _LINE.search(text)
    if not m:
        raise ValueError("PalWorldSettings.ini 的格式和預期不同（找不到 OptionSettings）")
    left = dict(changes)
    body = _ITEM.sub(lambda i: f"{i.group(1)}={left.pop(i.group(1))}" if i.group(1) in left else i.group(0), m.group(2))
    body = ",".join([body.rstrip(",")] * bool(body) + [f"{k}={v}" for k, v in left.items()])
    return text[:m.start(2)] + body + text[m.end(2):]


def display(raw: str) -> str:
    """給人看的值：拿掉引號與多餘的小數 0。"""
    if raw.startswith('"'):
        return raw[1:-1]
    if _NUMBER.fullmatch(raw) and "." in raw:
        return raw.rstrip("0").rstrip(".")
    return raw


def to_raw(value: str, like: str, item: dict | None = None) -> str:
    """把輸入的值轉回設定檔的寫法（like 是同一項原本的值，用來判斷型別）。不合理就丟 ValueError。"""
    value = value.strip()
    item = item or {}
    if like.startswith('"'):
        if '"' in value or "\n" in value:
            raise ValueError("不能包含雙引號或換行")
        return f'"{value}"'
    if _NUMBER.fullmatch(like):
        if not _NUMBER.fullmatch(value):
            raise ValueError("請填數字")
        n = float(value)
        low, high = item.get("min"), item.get("max")
        if low is not None and not low <= n <= high:
            raise ValueError(f"請填 {low} 到 {high}")
        if "." in like:
            return f"{n:.6f}"
        if n != int(n):
            raise ValueError("請填整數")
        return str(int(n))
    if not re.fullmatch(r"\([^()]*\)|[^,()\"\s]*", value):
        raise ValueError("格式不對，清單請寫成 (A,B,C)")
    return value


class Settings:
    """一台伺服器目前的設定。raw 是原始值；like 是判斷型別用的值（以遊戲的預設檔為準）。"""

    def __init__(self, server: core.Server) -> None:
        self.server = server
        try:
            self.defaults = parse((server.root / "DefaultPalWorldSettings.ini").read_text(encoding="utf-8-sig"))
        except OSError:
            self.defaults = {}
        conf = server.conf()
        self.raw = {**self.defaults, **parse(server.ini_text())}
        self.raw.update({k: str(conf[c]) for k, c in CONF_KEYS.items()})
        self.defaults.update({"@Mode": core.CONF_DEFAULTS["Mode"]})
        self.like = {**self.raw, **self.defaults}
        data = catalogue()
        self.presets = data["presets"]
        self.groups = [(g["name"], [i for i in g["items"] if i["key"] in self.raw]) for g in data["groups"]]
        known = {i["key"] for _, items in self.groups for i in items}
        other = [{"key": k, "label": k} for k in self.raw if k not in known]
        if other:
            self.groups.append((OTHER, other))
        self.items = {i["key"]: i for _, items in self.groups for i in items}

    def problem(self, key: str, value: str) -> str:
        """這個值不能用的原因；可以用（或沒有改過）就是空字串。"""
        if value.strip() != display(self.raw[key]):
            try:
                to_raw(value, self.like[key], self.items[key])
            except ValueError as e:
                return str(e)
        return ""

    def changes(self, values: dict[str, str]) -> dict[str, str]:
        """畫面上的值和目前設定不同的部分 {名稱: 原始值}。有不合理的值就丟 ValueError(名稱, 原因)。"""
        out = {}
        for key, value in values.items():
            if value.strip() == display(self.raw[key]):
                continue
            try:
                new = to_raw(value, self.like[key], self.items[key])
            except ValueError as e:
                raise ValueError(key, str(e)) from None
            if display(new) != display(self.raw[key]):
                out[key] = new
        return out

    def save(self, changes: dict[str, str]) -> Path:
        """寫入設定檔（要先關服），回傳原本設定檔的備份。"""
        s = self.server
        text = s.ini_text()
        merged = {k: v for k, v in changes.items() if not k.startswith("@")}
        for k in CONF_KEYS:  # 開服參數和設定檔寫的不一樣時，一起對齊
            if not k.startswith("@"):
                merged.setdefault(k, self.raw[k])
        new = replace(text, merged)
        backup = s.base / "backups" / f"PalWorldSettings-{datetime.now():%Y%m%d-%H%M%S}.ini"
        backup.parent.mkdir(exist_ok=True)
        shutil.copy2(s.ini, backup)
        core.write_text(s.ini, new)
        conf = {c: changes[k] for k, c in CONF_KEYS.items() if k in changes}
        if conf:
            s.save_conf(**{c: v if c == "Mode" else int(v) for c, v in conf.items()})
        return backup


def world_option(server: core.Server) -> Path | None:
    """目前世界的 WorldOption.sav；有這個檔案時，遊戲會用它而不是 PalWorldSettings.ini。"""
    world = server.world()
    p = world / "WorldOption.sav" if world else None
    return p if p and p.is_file() else None


def disable_world_option(server: core.Server) -> Path | None:
    p = world_option(server)
    if not p:
        return None
    new = p.with_name("WorldOption.sav.old")
    p.replace(new)
    return new
