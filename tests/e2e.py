"""用真正的帕魯伺服器驗證設定（GitHub Actions 的 e2e 用）。

  python -m tests.e2e save     用本工具改幾項設定並打開 REST API（要先關服）
  python -m tests.e2e verify   開服後問伺服器現在生效的設定，確認和存的一樣；再確認啟用的測試模組（而且只有它）有被裝進去
  python -m tests.e2e swap     停用原本的測試模組、改啟用另一個（要先關服）；再開服並 verify，確認舊的有被清掉
  python -m tests.e2e current  和 Steam 比對版本，應該是最新版
  python -m tests.e2e old      假裝裝的是舊版，確認查得出來；再執行 palctl.ps1 update，然後 current
  python -m tests.e2e off      取消「使用模組」；再開服並 verify，確認全部清掉
"""
import base64
import json
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from palsetter import core, gameconf, mods, updates

WANT = {"ExpRate": "2.5", "DeathPenalty": "None", "BaseCampWorkerMaxNum": "20", "ServerName": "帕魯 e2e", "bEnableFastTravel": "False"}
server = core.Server(core.load_base())


def say(kind: str, text: str) -> None:
    print(f"::{kind} title=settings::{text}", flush=True)


def save() -> None:
    c = gameconf.Settings(server)
    known = {i["key"] for g in gameconf.catalogue()["groups"] for i in g["items"]}
    say("notice", f"預設檔 {len(c.defaults)} 項；settings.json 有但遊戲沒有：{sorted(known - set(c.raw))}；"
                  f"歸到其他：{sorted(set(c.raw) - known)}")
    c.save(c.changes({**{k: gameconf.display(v) for k, v in c.raw.items()}, **WANT, "RESTAPIEnabled": "True"}))
    m = mods.Mods(server)
    with tempfile.TemporaryDirectory() as d:
        for name, kind, for_server in (("E2EPak", "Paks", True), ("E2ELua", "Lua", True), ("E2EOff", "Paks", True), ("E2EClient", "Paks", False)):
            p = Path(d) / name / "Files"
            p.mkdir(parents=True)
            (p / ("main.lua" if kind == "Lua" else f"{name}.pak")).write_bytes(b"-- e2e\n")
            (p.parent / "Info.json").write_text(json.dumps({
                "ModName": name, "PackageName": name, "Version": "1.0.0", "Author": "e2e", "Dependencies": [],
                "InstallRule": [{"Type": kind, "Targets": ["./Files"], **({"IsServer": True} if for_server else {})}]}))
        m.add(mods.find_mods(Path(d)))
    m.save(True, ["E2EPak", "E2ELua", "E2EClient"])


def swap() -> None:
    mods.Mods(server).save(True, ["E2EOff"])


def off() -> None:
    mods.Mods(server).save(False, ["E2EOff"])


def current(want: bool = False) -> None:
    mine, latest, outdated = updates.local_build(server), updates.steam_build(server), updates.server_outdated(server)
    say("notice" if outdated is want else "error", f"組建編號：這台 {mine}，Steam {latest}，需要更新：{outdated}")
    sys.exit(outdated is not want)


def old() -> None:
    f = server.root / "steamapps" / f"appmanifest_{updates.STEAM_APP}.acf"
    f.write_text(f.read_text(encoding="utf-8").replace(f'"{updates.local_build(server)}"', '"1"'), encoding="utf-8")
    current(True)


def verify() -> None:
    auth = base64.b64encode(f"admin:{server.quoted('AdminPassword')}".encode()).decode()
    req = urllib.request.Request("http://127.0.0.1:8212/v1/api/settings", headers={"Authorization": f"Basic {auth}"})
    for i in range(20):
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=5) as r:
                got = json.load(r)
            break
        except OSError as e:
            if i == 19:
                raise
            print(e)
            time.sleep(3)
    bad = {}
    for k, v in WANT.items():
        g = got.get(k)
        same = abs(g - float(v)) < 1e-3 if isinstance(g, (int, float)) and not isinstance(g, bool) else str(g) == v
        if not same:
            bad[k] = (v, g)
    say("error" if bad else "notice", f"伺服器回報 {len(got)} 項，不符：{bad}")
    m = mods.Mods(server)
    want = sorted(x.package for x in m.installed() if m.enabled and x.server and x.package in m.active)
    copied = sorted(p.stem if p.suffix == ".pak" else p.parent.parent.name for d in ("Mods/NativeMods", "Pal/Content/Paks")
                    for p in (server.root / d).rglob("*") if p.is_file() and "Pal-Windows" not in p.name)
    ok = copied == want
    say("notice" if ok else "error", f"模組應該有 {want}；遊戲裡實際有 {copied}")
    sys.exit(bool(bad) or not ok)


if __name__ == "__main__":
    {"save": save, "swap": swap, "off": off, "current": current, "old": old, "verify": verify}[sys.argv[1]]()
