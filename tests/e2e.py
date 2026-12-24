"""用真正的帕魯伺服器驗證設定（GitHub Actions 的 e2e 用）。

  python -m tests.e2e save     用本工具改幾項設定並打開 REST API（要先關服）
  python -m tests.e2e verify   開服後問伺服器現在生效的設定，確認和存的一樣；再確認啟用的測試模組（而且只有它）有被裝進去
  python -m tests.e2e swap     停用原本的測試模組、改啟用另一個（要先關服）；再開服並 verify，確認舊的有被清掉
"""
import base64
import json
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from palsetter import core, gameconf, mods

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
        for name, kind, sub, for_server in (("E2ELua", "Lua", "Scripts", True), ("E2EPaks", "Paks", "Paks", True),
                                            ("E2ELogic", "LogicMods", "LogicMods", True), ("UE4SS", "UE4SS", "UE4SS", True),
                                            ("E2EOff", "Paks", "Paks", True), ("E2EClient", "Paks", "Paks", False)):
            p = Path(d) / name / sub
            p.mkdir(parents=True)
            (p / f"{name}.txt").write_text("e2e")
            (p.parent / "thumbnail.png").write_bytes(b"")
            (p.parent / "Info.json").write_text(json.dumps({
                "ModName": name, "PackageName": name, "Thumbnail": "thumbnail.png", "Version": "1.0.0", "DebugMode": False,
                "MinRevision": 82182, "Author": "e2e", "Dependencies": [], "Tags": [],
                "InstallRule": [{"Type": kind, "IsServer": for_server, "Targets": [f"./{sub}"]}]}, indent=2))
        m.add(mods.find_mods(Path(d)))
    m.save(True, ["E2ELua", "E2EPaks", "E2ELogic", "UE4SS", "E2EClient"])


def swap() -> None:
    mods.Mods(server).save(True, ["E2EOff"])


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
    tree()
    sys.exit(bool(bad))


def files() -> list[str]:
    return sorted(str(p.relative_to(server.root)) for p in server.root.rglob("*") if p.is_file() and "Saved" not in p.parts)


BASE = Path(tempfile.gettempdir()) / "e2e-base.json"


def base() -> None:
    BASE.write_text(json.dumps(files()))


def tree() -> None:
    new = sorted(set(files()) - set(json.loads(BASE.read_text())))
    inis = "%0A".join(f"[{p.relative_to(server.root)}]%0A" + core.read_text(p).replace("\r", "").replace("\n", "%0A")
                      for p in server.root.rglob("PalModSettings.ini"))
    say("notice", "%0A".join(new[:70]) + "%0A----%0A" + inis)


def variants() -> None:
    """從遊戲自己產生的設定檔改起，一次放進多種寫法的模組。"""
    top = server.root / "Mods"
    shutil.rmtree(top / "Workshop", ignore_errors=True)
    names = []

    def make(folder: str, name: str, kind: str, both: bool = True, target: str = "", debug: bool = False, full: bool = True) -> None:
        sub = {"Lua": "Scripts", "Paks": "Paks", "LogicMods": "LogicMods"}[kind]
        d = top / "Workshop" / folder / sub
        d.mkdir(parents=True)
        if kind == "Lua":
            (d / "main.lua").write_text("print('e2e')\n")
        else:
            (d / f"{name}.pak").write_bytes(b"\0" * 512)
        (d.parent / "thumbnail.png").write_bytes(base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="))
        rule = {"Type": kind, "Targets": [target or f"./{sub}"]}
        info = {"ModName": name, "PackageName": name, "Thumbnail": "thumbnail.png", "Version": "1.0.0", "DebugMode": debug,
                "MinRevision": 82182, "Author": "e2e", "Dependencies": [], "Tags": [],
                "InstallRule": [rule] * both + [{**rule, "IsServer": True}]}
        if not full:
            for k in ("Thumbnail", "DebugMode", "MinRevision", "Tags"):
                del info[k]
        (d.parent / "Info.json").write_text(json.dumps(info, indent=2))
        names.append(name)

    make("3000000001", "E2ENumPak", "Paks")
    make("E2ENamePak", "E2ENamePak", "Paks")
    make("E2EOnlyServer", "E2EOnlyServer", "Paks", both=False)
    make("E2ESlash", "E2ESlash", "Paks", target="Paks/")
    make("E2EDebug", "E2EDebug", "Paks", debug=True)
    make("E2EShort", "E2EShort", "Paks", full=False)
    make("3000000002", "E2ENumLua", "Lua")
    make("3000000003", "E2ENumLogic", "LogicMods")
    core.write_text(top / "PalModSettings.ini", "[PalModSettings]\r\nbGlobalEnableMod=True\r\nWorkshopRootDir=\r\n"
                    + "".join(f"ActiveModList={n}\r\n" for n in names) + "ConfigVersion=1.0\r\n")


if __name__ == "__main__":
    {"save": save, "swap": swap, "verify": verify, "tree": tree, "base": base, "variants": variants}[sys.argv[1]]()
