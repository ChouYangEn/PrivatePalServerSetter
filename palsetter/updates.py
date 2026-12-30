"""檢查新版本：帕魯伺服器問 Steam，本工具問 GitHub。只用標準函式庫，不碰 tkinter。

查不到時一律丟出 Unknown，由介面決定怎麼說；沒有網路也不能影響開服。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path
from typing import Callable, NamedTuple

from . import APP_NAME, REPO_URL, __version__, core

STEAM_APP = "2394010"  # Palworld Dedicated Server，和 scripts\\common.ps1 相同
API = REPO_URL.replace("https://github.com/", "https://api.github.com/repos/") + "/releases/latest"
SETUP = f"{APP_NAME}-Setup.exe"
MAX_SIZE = 200_000_000


class Unknown(Exception):
    """查不到版本；內容是給人看的原因。"""


# ---- 帕魯伺服器
def local_build(server: core.Server) -> str:
    """裝在這台電腦的伺服器的組建編號；不知道就是空字串。"""
    m = re.search(r'"buildid"\s+"(\d+)"', core.read_text(server.root / "steamapps" / f"appmanifest_{STEAM_APP}.acf"))
    return m.group(1) if m else ""


def parse_app_info(text: str) -> str:
    """steamcmd app_info_print 輸出裡，正式版（public）的組建編號。"""
    m = re.search(r'"public"\s*\{[^{}]*?"buildid"\s+"(\d+)"', text)
    return m.group(1) if m else ""


def steam_build(server: core.Server, timeout: float = 30) -> str:
    """Steam 上最新的組建編號。"""
    exe = server.base / "steamcmd" / "steamcmd.exe"
    if not exe.is_file():
        raise Unknown("找不到 SteamCMD")
    args = [str(exe), "+login", "anonymous", "+app_info_update", "1", "+app_info_print", STEAM_APP, "+quit"]
    build = parse_app_info(core.output(args, timeout))  # 不看結束碼：SteamCMD 自我更新後會回傳 7，但結果是對的
    if not build:
        raise Unknown("連不上 Steam")
    return build


def server_outdated(server: core.Server) -> bool:
    """伺服器和 Steam 上的正式版不同。用「不同」而不是「比較舊」：官方退版時，玩家的遊戲也會跟著退。"""
    mine = local_build(server)
    if not mine:
        raise Unknown("不知道目前伺服器的版本")
    return steam_build(server) != mine


# ---- 本工具
class Release(NamedTuple):
    version: str
    url: str
    sha256: str
    size: int


def number(version: str) -> tuple[int, ...]:
    """2.10 → (2, 10)；測試版 2.1-alpha1 當成比 2.1 舊。"""
    main, _, pre = version.lstrip("v").partition("-")
    parts = [int(n) for n in re.findall(r"\d+", main)]
    return (*parts, *[0] * (4 - len(parts)), 0 if pre else 1)


def _open(url: str, timeout: float):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": APP_NAME}), timeout=timeout)


def new_release(current: str = __version__) -> Release | None:
    """比目前新的正式版；已經是最新就回傳 None。"""
    try:
        with _open(API, 10) as r:
            data = json.loads(r.read(2_000_000))
        version = data["tag_name"].lstrip("v")
        if number(version) <= number(current):
            return None
        for a in data["assets"]:
            if a["name"] == SETUP:
                return Release(version, a["browser_download_url"], (a.get("digest") or "").removeprefix("sha256:"), a["size"])
    except OSError as e:
        raise Unknown("連不上 GitHub，或還沒有發佈過版本") from e
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise Unknown("看不懂 GitHub 的回應") from e
    raise Unknown(f"{version} 版沒有附上安裝檔")


def can_self_update() -> bool:
    """用安裝檔裝的才能自己更新；用 start.bat 執行原始碼的要自己下載。"""
    return os.name == "nt" and (core.ROOT.parent / "unins000.exe").is_file()


def download(release: Release, on_progress: Callable[[int], None] = lambda percent: None) -> Path:
    """下載安裝檔並核對 SHA-256；內容不對就刪掉並丟出 Unknown。"""
    if not re.fullmatch(r"[0-9a-f]{64}", release.sha256) or not release.url.startswith(REPO_URL + "/releases/download/"):
        raise Unknown("沒有可以核對的檢查碼")
    folder = core.local_dir() / "update"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.exe"):
        old.unlink(missing_ok=True)
    path = folder / SETUP
    part, digest, done = path.with_suffix(".part"), hashlib.sha256(), 0
    try:
        with _open(release.url, 30) as r, open(part, "wb") as f:
            while block := r.read(1 << 16):
                f.write(block)
                digest.update(block)
                done += len(block)
                if done > MAX_SIZE:
                    raise Unknown("檔案大小不對")
                on_progress(min(99, done * 100 // max(release.size, 1)))
        if digest.hexdigest() != release.sha256:
            raise Unknown("下載的檔案和 GitHub 公布的檢查碼不同")
        os.replace(part, path)
    except OSError as e:
        raise Unknown(f"下載沒有完成（{e}）") from e
    finally:
        part.unlink(missing_ok=True)
    return path


def install(path: Path) -> None:
    """執行安裝檔：Windows 會要求系統管理員確認，裝完自動重新開啟主視窗。呼叫後要馬上關掉主視窗。"""
    os.startfile(str(path), arguments="/SILENT /NORESTART /RELAUNCH=1")  # type: ignore[attr-defined]
