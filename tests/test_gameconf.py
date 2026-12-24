import os
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

from palsetter import core, gameconf

LINE = ('Difficulty=None,DayTimeSpeedRate=1.000000,ExpRate=1.000000,DeathPenalty=All,bIsPvP=False,BaseCampWorkerMaxNum=15,'
        'ServerPlayerMaxNum=32,ServerName="My, (Pal) World=1",ServerPassword="",AdminPassword="adm",PublicPort=8211,'
        'CrossplayPlatforms=(Steam,Xbox,PS5,Mac),DenyTechnologyList=,RCONEnabled=False')
INI = f"; 註解\r\n[/Script/Pal.PalGameWorldSettings]\r\nOptionSettings=({LINE})\r\n"


def make_server(base: Path, ini: str = INI, default: str = INI) -> core.Server:
    s = core.Server(str(base))
    s.cfg_dir.mkdir(parents=True)
    s.ini.write_bytes(ini.encode())
    (s.root / "PalServer.exe").write_bytes(b"")
    (s.root / "DefaultPalWorldSettings.ini").write_bytes(default.encode())
    s.save_conf(Port=8300, Players=6)
    return s


class IniTest(unittest.TestCase):
    def test_parse(self):
        v = gameconf.parse(INI)
        self.assertEqual(len(v), 14)
        self.assertEqual(v["ServerName"], '"My, (Pal) World=1"')
        self.assertEqual(v["CrossplayPlatforms"], "(Steam,Xbox,PS5,Mac)")
        self.assertEqual(v["DenyTechnologyList"], "")
        self.assertEqual(gameconf.parse("[x]\r\n"), {})

    def test_replace_touches_only_given_keys(self):
        self.assertEqual(gameconf.replace(INI, {}), INI)
        new = gameconf.replace(INI, {"ExpRate": "2.000000", "DenyTechnologyList": "(A,B)", "NewKey": "5"})
        want = INI.replace("ExpRate=1.000000", "ExpRate=2.000000").replace("DenyTechnologyList=", "DenyTechnologyList=(A,B)")
        self.assertEqual(new, want.replace("RCONEnabled=False", "RCONEnabled=False,NewKey=5"))
        self.assertEqual(gameconf.replace("OptionSettings=()", {"A": "1"}), "OptionSettings=(A=1)")
        with self.assertRaises(ValueError):
            gameconf.replace("", {"A": "1"})

    def test_value_conversion(self):
        self.assertEqual([gameconf.display(x) for x in ("1.000000", "0.500000", "10", "100", '"a"', "True")],
                         ["1", "0.5", "10", "100", "a", "True"])
        self.assertEqual(gameconf.to_raw("2", "1.000000"), "2.000000")
        self.assertEqual(gameconf.to_raw("20", "15", {"min": 1, "max": 50}), "20")
        self.assertEqual(gameconf.to_raw("帕魯 1", '"x"'), '"帕魯 1"')
        for value, like, item in (("51", "15", {"min": 1, "max": 50}), ("1.5", "15", {}), ("abc", "1.000000", {}), ("", "15", {}),
                                  ('a"b', '"x"', {}), ("A,B=1", "", {}), ("(A),X=(B)", "", {})):
            with self.assertRaises(ValueError, msg=value):
                gameconf.to_raw(value, like, item)

    def test_catalogue(self):
        data = gameconf.catalogue()
        items = [i for g in data["groups"] for i in g["items"]]
        self.assertEqual(len({i["key"] for i in items}), len(items))
        for i in items:
            self.assertTrue(i["label"], i)
            self.assertLess(i.get("min", 0), i.get("max", 1), i)
        for p in data["presets"]:
            for k, v in p["values"].items():
                item = next(i for i in items if i["key"] == k)
                self.assertTrue(item["min"] <= float(v) <= item["max"], k)


class SettingsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def test_save(self):
        s = make_server(self.base, default=INI.replace("RCONEnabled", "NewOption=3,RCONEnabled"))
        c = gameconf.Settings(s)
        self.assertEqual(c.raw["PublicPort"], "8300")  # 以開服參數為準
        other = dict(c.groups)[gameconf.OTHER]
        self.assertIn("NewOption", [i["key"] for i in other])  # 這個工具還不認識的選項也看得到
        values = {k: gameconf.display(v) for k, v in c.raw.items()}
        self.assertEqual(c.changes(values), {})
        values.update(ExpRate="2.5", ServerName="朋友服", ServerPlayerMaxNum="12", NewOption="4", bIsPvP="True")
        values["@Mode"] = "public"
        changes = c.changes(values)
        self.assertEqual(set(changes), {"ExpRate", "ServerName", "ServerPlayerMaxNum", "NewOption", "bIsPvP", "@Mode"})
        backup = c.save(changes)
        self.assertEqual(backup.read_bytes().decode(), INI)
        got = gameconf.parse(s.ini_text())
        self.assertEqual(got["ExpRate"], "2.500000")
        self.assertEqual(got["ServerName"], '"朋友服"')
        self.assertEqual((got["ServerPlayerMaxNum"], got["PublicPort"], got["NewOption"]), ("12", "8300", "4"))
        self.assertNotIn("@Mode", s.ini_text())
        self.assertEqual({k: s.conf()[k] for k in ("Players", "Port", "Mode")}, {"Players": 12, "Port": 8300, "Mode": "public"})
        values["ServerPlayerMaxNum"] = "33"
        with self.assertRaises(ValueError) as e:
            c.changes(values)
        self.assertEqual(e.exception.args[0], "ServerPlayerMaxNum")

    def test_world_option(self):
        s = make_server(self.base)
        self.assertIsNone(gameconf.world_option(s))
        for w in ("A", "B"):
            (s.worlds / w).mkdir(parents=True)
        (s.worlds / "A" / "WorldOption.sav").write_bytes(b"x")
        (s.cfg_dir / "GameUserSettings.ini").write_text("[x]\nDedicatedServerName=B\n")
        self.assertIsNone(gameconf.world_option(s))
        (s.cfg_dir / "GameUserSettings.ini").write_text("[x]\nDedicatedServerName=A\n")
        self.assertIsNotNone(gameconf.world_option(s))
        gameconf.disable_world_option(s)
        self.assertEqual([p.name for p in (s.worlds / "A").iterdir()], ["WorldOption.sav.old"])

    def test_window(self):
        """真的打開視窗：每個分類都畫得出來，改值後按儲存會寫進設定檔。"""
        from palsetter import app as app_module, settings_ui

        s = make_server(self.base)
        errors: list[str] = []
        with mock.patch.dict(os.environ, PALSETTER_LOCAL=str(self.base / "local")), \
                mock.patch.object(core, "server_running", return_value=False):
            core.save_base(str(self.base))
            try:
                a = app_module.App("test", errors.append)
            except tk.TclError as e:
                self.skipTest(f"沒有畫面：{e}")

            def use() -> None:
                w = settings_ui.SettingsWindow(a)
                for i in range(w.groups.size()):
                    w.groups.selection_clear(0, "end")
                    w.groups.selection_set(i)
                    w.show()
                w.query.set("經驗")
                w.fill(w.conf.presets[0]["values"])
                w.vars["DeathPenalty"].set("None")
                w.save()
                a.root.after(1500, a.root.destroy)

            a.root.after(200, use)
            a.root.after(15000, a.root.destroy)
            a.root.mainloop()
        self.assertEqual(errors, [])
        got = gameconf.parse(s.ini_text())
        self.assertEqual((got["ExpRate"], got["DeathPenalty"]), ("2.000000", "None"))


if __name__ == "__main__":
    unittest.main()
