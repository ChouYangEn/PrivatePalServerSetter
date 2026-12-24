"""主視窗背後的邏輯：路徑、狀態查詢、呼叫 scripts\\*.ps1。只用標準函式庫，不碰 tkinter（可單獨測試）。

真正動到系統的事（安裝、開關服、備份、防火牆）都在 scripts\\ 的 PowerShell 裡；這裡只讀檔、查狀態與轉送輸出。
"""
from __future__ import annotations

import csv
import io
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import APP_NAME

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
DEFAULT_BASE = "C:\\PalServer"
CONF_DEFAULTS = {"Mode": "tailscale", "Port": 8211, "Players": 8, "BackupDir": "", "BackupOnStop": False}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# ---- 本工具自己的設定（只記伺服器裝在哪裡）
def local_dir() -> Path:
    p = os.environ.get("PALSETTER_LOCAL")
    if p:
        return Path(p)
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share") / APP_NAME


def read_json(path: Path) -> dict:
    try:
        v = json.loads(path.read_text(encoding="utf-8-sig"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def read_text(path: Path) -> str:
    """整個檔案的文字，換行保持原樣；讀不到就是空字串。"""
    try:
        b = path.read_bytes()
    except OSError:
        return ""
    return b.decode("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")


def write_text(path: Path, text: str) -> None:
    """先寫暫存檔再換上去，寫到一半斷電也不會留下壞檔。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.encode("utf-8"))
    os.replace(tmp, path)


def write_json(path: Path, data: dict) -> None:
    write_text(path, json.dumps(data, ensure_ascii=False, indent=2))


def load_base() -> str:
    return read_json(local_dir() / "config.json").get("base") or os.environ.get("PALSERVER_BASE") or DEFAULT_BASE


def save_base(base: str) -> None:
    write_json(local_dir() / "config.json", {"base": base})


def base_problem(base: str) -> str | None:
    """伺服器資料夾不能用的原因；可以用就回傳 None（規則和 scripts\\common.ps1 相同）。"""
    if not re.fullmatch(r"[A-Za-z]:\\[A-Za-z0-9_.\\-]+", base):
        return "伺服器資料夾只能用英文、數字、- _ .，不能有空格或中文（SteamCMD 的限制）。例如 D:\\PalServer"
    p = Path(base)
    if p.is_dir() and any(p.iterdir()) and not (p / "palctl.json").is_file() and not (p / "steamcmd").is_dir():
        return f"{base} 裡已經有其他檔案，請選空的資料夾，例如 {base}\\PalServer"
    return None


def desktop_dir() -> Path:
    """「桌面」的實際位置（可能被 OneDrive 移走）。"""
    if os.name == "nt":
        import ctypes

        buf = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0:  # CSIDL_DESKTOPDIRECTORY
            return Path(buf.value)
    return Path.home() / "Desktop"


# ---- 伺服器
class Server:
    def __init__(self, base: str) -> None:
        self.base = Path(base)
        self.root = self.base / "server"
        self.conf_file = self.base / "palctl.json"
        self.saved = self.root / "Pal" / "Saved"
        self.cfg_dir = self.saved / "Config" / "WindowsServer"
        self.ini = self.cfg_dir / "PalWorldSettings.ini"
        self.worlds = self.saved / "SaveGames" / "0"

    @property
    def installed(self) -> bool:
        try:
            return (self.root / "PalServer.exe").is_file() and self.ini.stat().st_size > 100
        except OSError:
            return False

    def conf(self) -> dict:
        return {**CONF_DEFAULTS, **read_json(self.conf_file)}

    def save_conf(self, **changes) -> None:
        write_json(self.conf_file, {**self.conf(), **changes})

    def ini_text(self) -> str:
        return read_text(self.ini)

    def quoted(self, key: str) -> str:
        """設定檔裡加引號的值，例如 ServerPassword。"""
        m = re.search(rf'\b{key}="([^"]*)"', self.ini_text())
        return m.group(1) if m else ""

    def backup_dir(self) -> Path:
        d = self.conf()["BackupDir"]
        return Path(d) if d else desktop_dir() / "Palworld-backups"

    def backups(self) -> list[Path]:
        """備份檔，新的在前。"""
        try:
            files = [p for p in self.backup_dir().glob("*.zip") if re.match(r"(palworld|before-restore)-\d{8}-\d{6}", p.name)]
        except OSError:
            return []
        return sorted(files, key=lambda p: p.stem[-15:], reverse=True)

    def world(self) -> Path | None:
        """目前載入的世界資料夾（規則和 scripts\\common.ps1 的 Get-WorldId 相同）。"""
        m = re.search(r"DedicatedServerName=([^\r\n]+)", read_text(self.cfg_dir / "GameUserSettings.ini"))
        if m and (self.worlds / m.group(1).strip()).is_dir():
            return self.worlds / m.group(1).strip()
        try:
            return max((p for p in self.worlds.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, default=None)
        except OSError:
            return None

    def download_size(self) -> int:
        """已下載的位元組數（SteamCMD 不會即時回報進度，所以直接看資料夾）。"""
        total = 0
        for d, _, files in os.walk(self.root):
            for f in files:
                try:
                    total += os.path.getsize(os.path.join(d, f))
                except OSError:
                    pass
        return total


def backup_label(p: Path) -> str:
    """列表上的名稱：時間、大小；還原前自動做的那份另外標出來。"""
    when = datetime.strptime(p.stem[-15:], "%Y%m%d-%H%M%S").strftime("%Y-%m-%d %H:%M")
    note = "　還原前自動備份" if p.name.startswith("before-restore") else ""
    return f"{when}　{p.stat().st_size / 1048576:.1f} MB{note}"


# ---- 狀態
def _output(args: list[str], timeout: float = 10) -> str:
    try:
        r = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        return r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


def parse_tasklist(text: str) -> bool:
    return any(row and row[0].lower().startswith("palserver") for row in csv.reader(io.StringIO(text)))


def server_running() -> bool:
    return parse_tasklist(_output(["tasklist", "/NH", "/FO", "CSV"]))


def tailscale_exe() -> str | None:
    import shutil

    p = Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Tailscale" / "tailscale.exe"
    return str(p) if p.is_file() else shutil.which("tailscale")


def parse_tailscale(text: str) -> str:
    """tailscale status --json 裡這台的 IPv4；沒連線時是空字串。"""
    try:
        s = json.loads(text)
    except ValueError:
        return ""
    if not isinstance(s, dict) or s.get("BackendState") != "Running":
        return ""
    ips = (s.get("Self") or {}).get("TailscaleIPs") or []
    return next((ip for ip in ips if "." in ip), "")


def tailscale_ip() -> str:
    exe = tailscale_exe()
    return parse_tailscale(_output([exe, "status", "--json"])) if exe else ""


def public_ip() -> str:
    import urllib.request

    try:
        with urllib.request.urlopen("https://api.ipify.org", timeout=6) as r:
            return r.read(64).decode("ascii", "replace").strip()
    except (OSError, ValueError):
        return ""


# ---- 執行腳本
def script_command(name: str, base: str, *args: str) -> list[str]:
    exe = Path(os.environ.get("SystemRoot", "C:\\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return [str(exe), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPTS / name), *args, "-Base", base]


def run_command(cmd: list[str], on_line: Callable[[str], None]) -> int:
    """執行並逐行轉送輸出，回傳結束碼。"""
    env = dict(os.environ, PALSETTER_GUI="1")
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                          env=env, creationflags=NO_WINDOW) as p:
        assert p.stdout is not None
        for raw in p.stdout:
            line = raw.decode("utf-8", "replace").rstrip()
            if line:
                on_line(line)
    return p.returncode


# ---- 給朋友的訊息
def invite_text(address: str, password: str, mode: str) -> str:
    steps = []
    if mode == "tailscale":
        steps += ["安裝 Tailscale（免費），用你自己的帳號登入：https://tailscale.com/download",
                  "打開我的分享連結，按接受：（把 Tailscale 分享連結貼在這裡）"]
    steps += [f"開帕魯 → 加入多人遊戲（專用伺服器）→ 在最下方的輸入框填 {address} → 連線"]
    if password:
        steps += [f"輸入密碼：{password}"]
    return "來玩帕魯！加入我的伺服器：\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))


def tailscale_policy(port: int) -> str:
    """Tailscale 存取規則：自己的裝置互通，被分享的朋友只能連遊戲 port。"""
    return ('{\n  "acls": [\n'
            '    {"action": "accept", "src": ["autogroup:member"], "dst": ["*:*"]},\n'
            f'    {{"action": "accept", "src": ["autogroup:shared"], "dst": ["*:{port}"]}}\n'
            '  ]\n}\n')
