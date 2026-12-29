import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from palsetter import mods, mods_ui
from tests import window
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
            "[PalModSettings]", "bGlobalEnableMod=True", "WorkshopRootDir=", "ActiveModList=B", "ActiveModList=C", "ConfigVersion=1.0"])
        other = self.tmp / "other"
        other.mkdir()
        self.ini.write_text(f"[PalModSettings]\nWorkshopRootDir={other}\n")
        c = mods.Mods(self.server)
        self.assertEqual(c.root, other)
        c.save(True, [])
        self.assertIn(f"WorkshopRootDir={other}", self.ini.read_text())

    def test_add_update_remove(self):
        c = mods.Mods(self.server)
        src = self.tmp / "1623730"
        package(src / "111", "One", needs=("Two", "Gone"))
        package(src / "222", "Two")
        package(src / "ClientOnly", "ClientOnly", server=False)
        found = mods.find_mods(src)
        self.assertEqual([(m.package, m.server) for m in found], [("One", True), ("Two", True), ("ClientOnly", False)])
        c.add(found)
        folders = {m.package: m.folder.name for m in c.installed()}
        self.assertEqual((folders["One"], folders["Two"]), ("111", "222"))
        self.assertTrue(all(n.isdecimal() for n in folders.values()), folders)  # 其他名稱載入器不認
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

        package(c.root / "ByHand", "Hand")
        c.save(True, ["One", "Two"])
        self.assertEqual(c.changed, set())
        self.assertTrue(all(m.folder.name.isdecimal() for m in c.installed()))
        self.assertIn("Hand", [m.package for m in c.installed()])
        one = next(m for m in c.installed() if m.package == "One")
        c.remove(one)
        self.assertFalse(one.folder.exists())
        self.assertEqual(c.changed, {"One"})
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("readme.txt", "x")
        self.assertEqual(c.add_zip(z), [])

    def test_disabled_mods_are_cleaned_from_the_game(self):
        """載入器只會安裝、不會移除（真伺服器實測），所以要由我們照安裝紀錄清掉。"""
        c = mods.Mods(self.server)
        game = self.server.root
        outside = self.tmp / "keep.txt"
        outside.write_text("x")

        def install(name: str, *extra: str) -> Path:
            """模擬載入器裝好一個模組。"""
            pak = game / "Pal" / "Content" / "Paks" / "~WorkshopMods" / name / f"{name}.pak"
            for f in (pak, game / "Mods" / "ManagedMods" / name / "Info.json"):
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("x")
            (game / "Mods" / "ManagedMods" / name / "InstallManifest.json").write_text(json.dumps({"Files": [
                f"Pal/Content/Paks/~WorkshopMods/{name}/{name}.pak", f"Mods/ManagedMods/{name}/Info.json", *extra]}))
            return pak

        (game / "Pal" / "Content" / "Paks").mkdir(parents=True)
        (game / "Pal" / "Content" / "Paks" / "Pal-WindowsServer.pak").write_text("game")
        a, b = install("A", "../../keep.txt", str(outside)), install("B")
        (b.parent / "config.json").write_text("自己產生的設定")
        c.save(True, ["A", "B"])
        self.assertTrue(a.is_file() and b.is_file())
        c.save(True, ["B"])
        self.assertFalse(a.parent.exists())
        self.assertFalse((game / "Mods" / "ManagedMods" / "A").exists())
        self.assertTrue(b.is_file() and outside.is_file())  # 伺服器資料夾外面的檔案絕對不碰
        c.save(False, ["B"])
        self.assertEqual([p.name for p in b.parent.iterdir()], ["config.json"])
        self.assertTrue((game / "Pal" / "Content" / "Paks" / "Pal-WindowsServer.pak").is_file())
        b = install("B")
        c.changed.add("B")  # 換成新版：清掉舊的，讓載入器重新安裝
        self.assertEqual(c.save(True, ["B"]), [])
        self.assertFalse(b.exists())
        b = install("B")
        manifest = game / "Mods" / "ManagedMods" / "B" / "InstallManifest.json"
        manifest.write_text(json.dumps({**json.loads(manifest.read_text()), "Backups": ["x"]}))
        self.assertEqual(c.save(True, []), ["B"])
        self.assertTrue(b.is_file())

    def test_window(self):
        src = package(self.tmp / "src", "One", needs=("Two",))
        two = package(self.tmp / "src2", "Two")

        def use(a) -> None:
            a.go("mods")
            w = a.page
            w.conf.add(mods.find_mods(two))
            with mock.patch.object(mods_ui.filedialog, "askdirectory", return_value=str(src)):
                w.add_folder()
            w.save()

        self.assertEqual(window.run(self.server, use), [])
        c = mods.Mods(self.server)
        self.assertEqual((c.enabled, c.active), (True, ["One", "Two"]))  # 需要的模組一起啟用


if __name__ == "__main__":
    unittest.main()
