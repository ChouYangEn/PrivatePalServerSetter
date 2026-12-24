"""帕魯官方模組載入器的設定（Windows 專用伺服器，遊戲 v0.7 起）。不碰 tkinter（可單獨測試）。

官方格式：每個模組是一個有 Info.json 的資料夾，放在 server\\Mods\\Workshop 底下。
資料夾名稱一定要是數字（Steam 工作坊編號），其他名稱會被載入器直接忽略（文件沒寫，實測如此，見 tests/e2e.py）；
要啟用哪些寫在 server\\Mods\\PalModSettings.ini（用 Info.json 裡的 PackageName，不是資料夾名稱）。
載入器在開服時把啟用的模組複製進遊戲，並在 Mods\\ManagedMods\\<PackageName>\\InstallManifest.json 記下複製了哪些檔案；
但它不會移除停用的模組，所以這裡照那份紀錄清掉。說明：https://github.com/pocketpairjp/PalworldModUploader/tree/main/docs
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

from . import core

STEAM_GAME = "1623730"  # Palworld 遊戲本體；工作坊模組放在 steamapps\workshop\content\1623730


@dataclass
class Mod:
    folder: Path
    package: str
    name: str
    version: str = ""
    server: bool = False  # Info.json 有 IsServer 的安裝規則，才會裝到伺服器上
    needs: list[str] = field(default_factory=list)


def read_mod(folder: Path) -> Mod | None:
    info = core.read_json(folder / "Info.json")
    package = info.get("PackageName")
    if not isinstance(package, str) or not package.strip():
        return None
    rules = [r for r in info.get("InstallRule") or [] if isinstance(r, dict)]
    return Mod(folder, package.strip(), str(info.get("ModName") or package), str(info.get("Version") or ""),
               any(r.get("IsServer") is True for r in rules),
               [d for d in info.get("Dependencies") or [] if isinstance(d, str)])


def find_mods(folder: Path, depth: int = 3) -> list[Mod]:
    """資料夾本身或往下幾層裡的模組。"""
    m = read_mod(folder)
    if m:
        return [m]
    try:
        subs = sorted(p for p in folder.iterdir() if p.is_dir()) if depth else []
    except OSError:
        return []
    return [m for p in subs for m in find_mods(p, depth - 1)]


def folder_name(m: Mod) -> str:
    """載入器認得的資料夾名稱：原本就是工作坊編號就沿用，不然從 PackageName 算一個固定的（9 開頭共 11 位，不會撞到真的編號）。"""
    return m.folder.name if m.folder.name.isdecimal() else f"9{zlib.crc32(m.package.encode()):010d}"


class Mods:
    def __init__(self, server: core.Server) -> None:
        self.game = server.root
        self.ini = server.root / "Mods" / "PalModSettings.ini"
        self.changed: set[str] = set()  # 這次換過新版或移除的模組，儲存時要清掉舊的
        self.enabled = False
        self.active: list[str] = []
        self.root = self.default_root = server.root / "Mods" / "Workshop"
        self.extra: list[str] = []  # 其他欄位（例如 ConfigVersion）原樣保留
        for line in core.read_text(self.ini).splitlines():
            key, sep, value = (x.strip() for x in line.partition("="))
            if key.lower() == "bglobalenablemod":
                self.enabled = value.lower() == "true"
            elif key.lower() == "activemodlist":
                self.active += [value] if value and value not in self.active else []
            elif key.lower() == "workshoprootdir":
                if value.strip('"') and Path(value.strip('"')).is_dir():  # 自己指定過別的位置就照用
                    self.root = Path(value.strip('"'))
            elif sep:
                self.extra.append(line.strip())

    def installed(self) -> list[Mod]:
        """放在 Workshop 底下第一層的模組（載入器也只看這一層）。"""
        try:
            found = [m for p in self.root.iterdir() if p.is_dir() and (m := read_mod(p))]
        except OSError:
            return []
        return sorted(found, key=lambda m: m.name.lower())

    def save(self, enabled: bool, active: list[str]) -> list[str]:
        """寫入設定，並清掉不再使用的模組（要先關服）；下次開服生效。回傳沒辦法清掉的模組。"""
        kept = []
        managed = self.game / "Mods" / "ManagedMods"
        for d in list(managed.iterdir()) if managed.is_dir() else []:
            if not enabled or d.name not in active or d.name in self.changed:
                kept += [] if self.uninstall(d) else [d.name]
        self.enabled, self.active = enabled, active
        self.changed.clear()
        self.root.mkdir(parents=True, exist_ok=True)
        for m in self.installed():  # 自己手動放進來、名稱不是數字的，幫忙改好
            if not m.folder.name.isdecimal() and not (self.root / folder_name(m)).exists():
                m.folder.rename(self.root / folder_name(m))
        root = "" if self.root == self.default_root else self.root
        core.write_text(self.ini, "\r\n".join(["[PalModSettings]", f"bGlobalEnableMod={enabled}", f"WorkshopRootDir={root}",
                                               *(f"ActiveModList={p}" for p in active), *self.extra]) + "\r\n")
        return kept

    def uninstall(self, managed: Path) -> bool:
        """刪掉載入器為這個模組複製進遊戲的檔案（只刪紀錄裡列出的）。"""
        game = self.game.resolve()
        info = core.read_json(managed / "InstallManifest.json")
        if info.get("Backups"):  # 取代過原本的檔案：刪掉會讓原本的檔案也不見，不要動
            return False
        files = [(game / f).resolve() for f in info.get("Files") or [] if isinstance(f, str)]
        for f in [f for f in files if f.is_relative_to(game)] + [managed / "InstallManifest.json"]:
            f.unlink(missing_ok=True)
            for d in f.parents:  # 順便收掉空資料夾
                if d == game or not d.is_dir() or any(d.iterdir()):
                    break
                d.rmdir()
        return True

    def add(self, mods: list[Mod]) -> None:
        """複製進伺服器；同一個 PackageName 已經有的話就換成新的。"""
        self.root.mkdir(parents=True, exist_ok=True)
        for m in mods:
            old = [x for x in self.installed() if x.package == m.package]
            if any(x.folder.resolve() == m.folder.resolve() for x in old):
                continue  # 選到伺服器裡原本那一份
            dest = self.root / folder_name(m)
            tmp = self.root.parent / f"{dest.name}.new"
            shutil.rmtree(tmp, ignore_errors=True)
            shutil.copytree(m.folder, tmp)
            for x in old:
                shutil.rmtree(x.folder)
                self.changed.add(x.package)
            while dest.exists():  # 剛好同編號、但是另一個模組
                dest = dest.with_name(dest.name + "0")
            tmp.rename(dest)

    def add_zip(self, path: Path) -> list[Mod]:
        with tempfile.TemporaryDirectory() as d:
            with zipfile.ZipFile(path) as z:
                z.extractall(d)  # zipfile 會擋掉 ..\ 之類跑出資料夾的路徑
            mods = find_mods(Path(d))
            self.add(mods)
        return mods

    def remove(self, m: Mod) -> None:
        """從伺服器刪掉這個模組；已經裝進遊戲的部分，儲存時才清（那時伺服器已經關了）。"""
        shutil.rmtree(m.folder)
        self.changed.add(m.package)


def with_needs(package: str, mods: list[Mod]) -> tuple[list[str], list[str]]:
    """啟用一個模組時要一起啟用的（含自己、包含相依的相依），以及還沒安裝、缺少的。"""
    have = {m.package: m for m in mods}
    want, missing, todo = [], [], [package]
    while todo:
        p = todo.pop()
        if p in want or p in missing:
            continue
        if p in have:
            want.append(p)
            todo += have[p].needs
        else:
            missing.append(p)
    return want, missing


def steam_workshop() -> Path | None:
    """這台電腦的 Steam 工作坊裡，帕魯模組的資料夾（有訂閱過才會有）。"""
    if os.name != "nt":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            steam = Path(winreg.QueryValueEx(k, "SteamPath")[0])
    except OSError:
        return None
    libs = [steam] + [Path(p.replace("\\\\", "\\")) for p in
                      re.findall(r'"path"\s+"([^"]+)"', core.read_text(steam / "steamapps" / "libraryfolders.vdf"))]
    return next((d for d in (p / "steamapps" / "workshop" / "content" / STEAM_GAME for p in libs) if d.is_dir()), None)
