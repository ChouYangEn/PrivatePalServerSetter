"""scripts\\*.ps1 的整合測試：用假的伺服器程式真的開服、關服、備份、還原，並檢查 Windows 防火牆規則。

只在 Windows 而且有系統管理員權限時執行（GitHub Actions 的 Windows 主機符合）。
伺服器放在 C:\\PalServerTest、用 UDP 18211，不會碰到真正的 C:\\PalServer；但防火牆規則群組是共用的，
所以已經有 PalworldGuard 規則的電腦會跳過，避免弄掉正在用的規則。
"""
import ctypes
import os
import shutil
import subprocess
import unittest
import zipfile
from pathlib import Path

from palsetter import core

BASE = "C:\\PalServerTest"
PORT = 18211
GROUP = "PalworldGuard"
CSC = Path("C:/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe")
INI = ('[/Script/Pal.PalGameWorldSettings]\r\n'
       'OptionSettings=(Difficulty=None,ExpRate=1.000000,DeathPenalty=Item,ServerPlayerMaxNum=32,ServerName="My Palworld",'
       'AdminPassword="adm",ServerPassword="pw1",PublicPort=8211,CrossplayPlatforms=(Steam,Xbox,PS5,Mac),DenyTechnologyList=,'
       'RCONEnabled=False,RESTAPIEnabled=False)\r\n')


def ps(command: str) -> str:
    r = subprocess.run(["powershell", "-NoProfile", "-Command", command], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return r.stdout.strip()


def can_run() -> bool:
    return (os.name == "nt" and bool(ctypes.windll.shell32.IsUserAnAdmin()) and CSC.is_file()
            and ps(f"(Get-NetFirewallRule -Group {GROUP} -ErrorAction SilentlyContinue | Measure-Object).Count") == "0")


@unittest.skipUnless(can_run(), "需要 Windows、系統管理員權限，而且沒有使用中的 PalworldGuard 規則")
class ScriptsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shutil.rmtree(BASE, ignore_errors=True)
        cls.server = s = core.Server(BASE)
        exe = s.root / "Pal" / "Binaries" / "Win64" / "PalServer-Win64-Shipping-Cmd.exe"
        exe.parent.mkdir(parents=True)
        subprocess.run([str(CSC), "/nologo", f"/out:{s.root / 'PalServer.exe'}", str(Path(__file__).with_name("fake_server.cs"))], check=True)
        shutil.copy(s.root / "PalServer.exe", exe)
        s.cfg_dir.mkdir(parents=True)
        s.ini.write_text(INI, encoding="utf-8", newline="")
        cls.exe = exe
        cls.backups = Path(os.environ["TEMP"]) / "pal 備份"  # 故意有空格和中文
        shutil.rmtree(cls.backups, ignore_errors=True)
        s.save_conf(Mode="public", Port=PORT, BackupDir=str(cls.backups))

    @classmethod
    def tearDownClass(cls):
        ps("Get-Process PalServer* | Stop-Process -Force")
        ps(f"Get-NetFirewallRule -Group {GROUP} | Remove-NetFirewallRule")
        shutil.rmtree(BASE, ignore_errors=True)
        shutil.rmtree(cls.backups, ignore_errors=True)

    def script(self, name: str, *args: str, ok: bool = True) -> str:
        lines: list[str] = []
        code = core.run_command(core.script_command(name, BASE, *args), lines.append)
        out = "\n".join(lines)
        self.assertEqual(code == 0, ok, f"{name} {args} 結束碼 {code}\n{out}")
        return out

    def rules(self) -> list[str]:
        out = ps(f"Get-NetFirewallRule -Group {GROUP} -ErrorAction SilentlyContinue | % {{ $_.DisplayName + '|' + $_.Action }}")
        return sorted(out.splitlines())

    def world(self, name: str, text: str) -> None:
        d = self.server.worlds / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "Level.sav").write_text(text)

    def test_1_start_status_stop(self):
        # 模擬使用者在 Windows 彈窗按了「取消」：開服要把這條封鎖規則清掉
        ps(f"New-NetFirewallRule -DisplayName PalPopup -Direction Inbound -Action Block -Program '{self.exe}'")
        out = self.script("palctl.ps1", "start")
        self.assertIn("伺服器已經開好了", out)
        self.assertTrue(core.server_running())
        self.assertEqual(self.rules(), ["Palworld public UDP|Allow"])
        self.assertEqual(ps("(Get-NetFirewallRule -DisplayName PalPopup -ErrorAction SilentlyContinue | Measure-Object).Count"), "0")
        out = self.script("palctl.ps1", "status")
        self.assertIn("執行中", out)
        self.assertIn(f"接受連線（UDP {PORT}）：是", out)
        self.assertIn("防火牆規則：正常", out)
        self.assertIn("pw1", self.script("palctl.ps1", "info"))
        self.assertIn("已經開著", self.script("palctl.ps1", "start"))
        self.script("palctl.ps1", "stop")
        self.assertFalse(core.server_running())
        self.assertEqual(self.rules(), ["Palworld public UDP|Allow"])  # 規則留著，下次開服不必再要權限

    def test_2_tailscale_rules(self):
        self.script("admin.ps1", "-Action", "firewall", "-Mode", "tailscale", "-Port", str(PORT))
        self.assertEqual(self.rules(), ["Palworld allow Tailscale|Allow", "Palworld block non-Tailscale|Block"])
        allow = ps(f"(Get-NetFirewallRule -Group {GROUP} | ? Action -eq Allow | Get-NetFirewallAddressFilter).RemoteAddress -join ','")
        self.assertIn("100.64.0.0", allow)
        self.script("admin.ps1", "-Action", "firewall-off")
        self.assertEqual(self.rules(), [])

    def test_3_backup_and_restore(self):
        self.assertIn("還沒有世界", self.script("backup.ps1", ok=False))
        self.world("OLD", "old")
        self.world("NOW", "v1")
        gus = self.server.cfg_dir / "GameUserSettings.ini"
        gus.write_text("[/Script/Pal.PalGameLocalSettings]\r\nDedicatedServerName=NOW\r\n", newline="")
        self.script("backup.ps1")
        [z] = self.server.backups()
        names = [n.replace("\\", "/") for n in zipfile.ZipFile(z).namelist()]
        self.assertIn("SaveGames/0/NOW/Level.sav", names)
        self.assertNotIn("SaveGames/0/OLD/Level.sav", names)
        self.assertIn("Config/PalWorldSettings.ini", names)

        self.world("NOW", "v2")
        self.server.ini.write_text(INI.replace("pw1", "pw2"), encoding="utf-8", newline="")
        gus.write_text("[/Script/Pal.PalGameLocalSettings]\r\nDedicatedServerName=OLD\r\n", newline="")
        self.script("restore.ps1", "-Zip", str(z))
        self.assertEqual((self.server.worlds / "NOW" / "Level.sav").read_text(), "v1")
        self.assertIn("DedicatedServerName=NOW", gus.read_text())
        self.assertEqual(self.server.quoted("ServerPassword"), "pw2")  # 沒選「連同設定」就不動密碼
        self.assertTrue(any(p.name.startswith("before-restore") for p in self.server.backups()))
        self.script("restore.ps1", "-Zip", str(z), "-WithSettings")
        self.assertEqual(self.server.quoted("ServerPassword"), "pw1")

        bad = self.backups / "bad.zip"
        with zipfile.ZipFile(bad, "w") as f:
            f.writestr("a.txt", "x")
        self.assertIn("不是本工具做的備份", self.script("restore.ps1", "-Zip", str(bad), ok=False))
        self.assertEqual((self.server.worlds / "NOW" / "Level.sav").read_text(), "v1")

    def test_4_palconfig(self):
        f = Path(BASE) / "list.txt"
        f.write_text("# 註解\nExpRate=2.0   # 兩倍\nDeathPenalty=None\nServerName=New Name\nServerPlayerMaxNum=6\nNoSuchKey=1\n", encoding="utf-8")
        out = self.script("palconfig.ps1", "apply", "-File", str(f))
        self.assertIn("略過 NoSuchKey", out)
        t = self.server.ini_text()
        for part in ("ExpRate=2.0,", "DeathPenalty=None,", 'ServerName="New Name",', "CrossplayPlatforms=(Steam,Xbox,PS5,Mac),"):
            self.assertIn(part, t)
        self.assertEqual(self.server.conf()["Players"], 6)
        self.assertIn("ExpRate", self.script("palconfig.ps1", "show", "-Filter", "Exp"))

    def test_5_setup_refuses_other_folders(self):
        d = Path("C:\\PalServerTestOther")
        d.mkdir(exist_ok=True)
        self.addCleanup(shutil.rmtree, d, True)
        (d / "photo.jpg").write_text("x")
        code = core.run_command(core.script_command("setup.ps1", str(d)), lambda _: None)
        self.assertNotEqual(code, 0)
        self.assertEqual([p.name for p in d.iterdir()], ["photo.jpg"])
        self.assertNotEqual(core.run_command(core.script_command("setup.ps1", "C:\\Pal Server"), lambda _: None), 0)

    def test_6_remove_keeps_other_files_and_backups(self):
        self.world("NOW", "last")
        keep = Path(BASE) / "mine.txt"
        keep.write_text("x")
        before = len(self.server.backups())
        self.script("remove-server.ps1")
        self.assertFalse(self.server.root.exists())
        self.assertTrue(keep.is_file())
        self.assertEqual(self.rules(), [])
        self.assertTrue(self.backups.is_dir())
        self.assertGreater(len(list(self.backups.glob("palworld-*.zip"))), 0)
        self.assertGreaterEqual(before, 1)


if __name__ == "__main__":
    unittest.main()
