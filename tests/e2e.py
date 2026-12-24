"""用真正的帕魯伺服器驗證設定（GitHub Actions 的 e2e 用）。

  python -m tests.e2e save     用本工具改幾項設定並打開 REST API（要先關服）
  python -m tests.e2e verify   開服後問伺服器現在生效的設定，確認和存的一樣
"""
import base64
import json
import sys
import time
import urllib.request

from palsetter import core, gameconf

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
    sys.exit(bool(bad))


if __name__ == "__main__":
    {"save": save, "verify": verify}[sys.argv[1]]()
