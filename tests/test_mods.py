import json
import os
import tempfile
import tkinter as tk
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from palsetter import core, mods
from tests.test_gameconf import make_server


def package(folder: Path, name: str, server: bool = True, version: str = "1.0", needs: tuple = ()) -> Path:
    folder.mkdir(parents=True)
    rule = {"Type": "Lua", "Targets": ["./Scripts"], **({"IsServer": True} if server else {})}
    info = {"ModName": name + " 模組", "PackageName": name, "Version": version, "Dependencies": list(needs), "InstallRule": [rule]}
    (folder / "Info.json").write_text(json.dumps(info), encoding="utf-8-sig")
    (folder / "Scripts").mkdir()
    (folder / "Scripts" / "main.lua").write_text("-- " + version)
    return folder


class ModsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.server = make_server(self.tmp / "PalServer")
        self.ini = self.server.root / "Mods" / "PalModSettings.ini"

    def test_settings_file(self):
        c = mods.Mods(self.server)
        self.assertEqual((c.enabled, c.active, c.installed()), (False, [], []))
        self.ini.parent.mkdir()
        self.ini.write_text("[PalModSettings]\nbGlobalEnableMod=true\nActiveModList=A\nActiveModList=B\nConfigVersion=1.0\n")
        c = mods.Mods(self.server)
        self.assertEqual((c.enabled, c.active), (True, ["A", "B"]))
        c.save(True, ["B", "C"])
        self.assertEqual(self.ini.read_text().splitlines(), [
            "[PalModSettings]", "bGlobalEnableMod=True", f"WorkshopRootDir={self.server.root / 'Mods' / 'Workshop'}",
            "ConfigVersion=1.0", "ActiveModList=B", "ActiveModList=C"])
        other = self.tmp / "other"
        other.mkdir()
        self.ini.write_text(f"[PalModSettings]\nWorkshopRootDir={other}\n")
        self.assertEqual(mods.Mods(self.server).root, other)

    def test_add_update_remove(self):
        c = mods.Mods(self.server)
        src = self.tmp / "1623730"
        package(src / "111", "One", needs=("Two", "Gone"))
        package(src / "222", "Two")
        package(src / "333", "ClientOnly", server=False)
        found = mods.find_mods(src)
        self.assertEqual([(m.package, m.server) for m in found], [("One", True), ("Two", True), ("ClientOnly", False)])
        c.add(found)
        self.assertEqual({m.folder.name for m in c.installed()}, {"One", "Two", "ClientOnly"})
        want, missing = mods.with_needs("One", c.installed())
        self.assertEqual((sorted(want), missing), (["One", "Two"], ["Gone"]))

        z = self.tmp / "new.zip"
        new = package(self.tmp / "x" / "One-main", "One", version="2.0")
        with zipfile.ZipFile(z, "w") as f:
            for p in new.rglob("*"):
                f.write(p, p.relative_to(self.tmp / "x"))
        self.assertEqual([m.version for m in c.add_zip(z)], ["2.0"])
        one = next(m for m in c.installed() if m.package == "One")
        self.assertEqual((one.version, len(c.installed())), ("2.0", 3))
        self.assertEqual((one.folder / "Scripts" / "main.lua").read_text(), "-- 2.0")
        c.add([one])  # 選到伺服器裡原本那一份：不能把自己刪掉
        self.assertTrue((one.folder / "Info.json").is_file())

        c.save(True, ["One", "Two"])
        c.remove(one)
        self.assertEqual(mods.Mods(self.server).active, ["Two"])
        self.assertFalse(one.folder.exists())
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("readme.txt", "x")
        self.assertEqual(c.add_zip(z), [])

    def test_window(self):
        from palsetter import app as app_module, mods_ui

        errors: list[str] = []
        src = package(self.tmp / "src", "One", needs=("Two",))
        two = package(self.tmp / "src2", "Two")
        with mock.patch.dict(os.environ, PALSETTER_LOCAL=str(self.tmp / "local")), \
                mock.patch.object(core, "server_running", return_value=False):
            core.save_base(str(self.server.base))
            try:
                a = app_module.App("test", errors.append)
            except tk.TclError as e:
                self.skipTest(f"沒有畫面：{e}")

            def use() -> None:
                w = mods_ui.ModsWindow(a)
                w.conf.add(mods.find_mods(two))
                with mock.patch.object(mods_ui.filedialog, "askdirectory", return_value=str(src)):
                    w.add_folder()
                w.save()
                a.root.after(1000, a.root.destroy)

            a.root.after(200, use)
            a.root.after(15000, a.root.destroy)
            a.root.mainloop()
        self.assertEqual(errors, [])
        c = mods.Mods(self.server)
        self.assertEqual((c.enabled, c.active), (True, ["One", "Two"]))  # 需要的模組一起啟用


if __name__ == "__main__":
    unittest.main()
