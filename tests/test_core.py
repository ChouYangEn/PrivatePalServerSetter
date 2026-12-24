"""主視窗背後的邏輯（任何系統都能跑）：python -m unittest"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from palsetter import core

INI = ('[/Script/Pal.PalGameWorldSettings]\n'
       'OptionSettings=(ExpRate=1.000000,ServerName="My Palworld",AdminPassword="adm",ServerPassword="pw1",PublicPort=8211)\n')


def make_server(root: Path) -> core.Server:
    s = core.Server(str(root / "PalServer"))
    s.cfg_dir.mkdir(parents=True)
    (s.root / "PalServer.exe").write_bytes(b"")
    s.ini.write_text(INI, encoding="utf-8")
    return s


class CoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def test_base_folder_rules(self):
        for bad in ("", "C:", "PalServer", "C:\\Pal Server", "C:\\帕魯", "\\\\nas\\pal"):
            self.assertIsNotNone(core.base_problem(bad), bad)
        self.assertIsNone(core.base_problem("D:\\Games\\PalServer"))

    def test_server_state_and_passwords(self):
        s = make_server(self.tmp)
        self.assertTrue(s.installed)
        self.assertEqual((s.quoted("ServerPassword"), s.quoted("AdminPassword")), ("pw1", "adm"))
        s.ini.write_text("", encoding="utf-8")  # 伺服器自己先產生的空檔不算裝好
        self.assertFalse(s.installed)

    def test_conf_keeps_unknown_keys_and_reads_bom(self):
        s = make_server(self.tmp)
        self.assertEqual(s.conf()["Port"], 8211)
        s.conf_file.write_text(json.dumps({"Mode": "public", "Port": 9000, "Extra": 1}), encoding="utf-8-sig")
        s.save_conf(BackupDir="C:\\Users\\小明\\OneDrive")
        c = core.read_json(s.conf_file)
        self.assertEqual((c["Mode"], c["Port"], c["Extra"], c["BackupDir"]), ("public", 9000, 1, "C:\\Users\\小明\\OneDrive"))

    def test_backups_newest_first_and_only_ours(self):
        s = make_server(self.tmp)
        d = self.tmp / "bk"
        d.mkdir()
        s.save_conf(BackupDir=str(d))
        for n in ("palworld-20260101-090000.zip", "before-restore-20260301-090000.zip", "palworld-20260201-090000.zip", "photo.zip"):
            (d / n).write_bytes(b"x")
        self.assertEqual([p.name[-19:-4] for p in s.backups()], ["20260301-090000", "20260201-090000", "20260101-090000"])
        self.assertIn("還原前自動備份", core.backup_label(s.backups()[0]))

    def test_status_parsers(self):
        self.assertTrue(core.parse_tasklist('"explorer.exe","1"\r\n"PalServer-Win64-Shipping-Cmd.exe","22","Console","1","9 K"\r\n'))
        self.assertFalse(core.parse_tasklist('"PrivatePalServerSetter.exe","1"\r\n'))
        self.assertEqual(core.parse_tailscale('{"BackendState":"Running","Self":{"TailscaleIPs":["fd7a::1","100.64.1.2"]}}'), "100.64.1.2")
        for off in ('{"BackendState":"Stopped","Self":{"TailscaleIPs":["100.64.1.2"]}}', "", "null", '{"BackendState":"Running","Self":null}'):
            self.assertEqual(core.parse_tailscale(off), "")

    def test_invite_text(self):
        t = core.invite_text("100.64.1.2:8211", "pw1", "tailscale")
        self.assertIn("100.64.1.2:8211", t)
        self.assertIn("Tailscale", t)
        self.assertNotIn("Tailscale", core.invite_text("1.2.3.4:8211", "pw1", "public"))
        self.assertIn('"*:9000"', core.tailscale_policy(9000))
        json.loads(core.tailscale_policy(8211))

    def test_base_is_remembered(self):
        with mock.patch.dict("os.environ", {"PALSETTER_LOCAL": str(self.tmp / "local")}):
            core.save_base("D:\\PalServer")
            self.assertEqual(core.load_base(), "D:\\PalServer")


class ScriptFilesTest(unittest.TestCase):
    def test_scripts_have_bom(self):
        """Windows PowerShell 5.1 沒有 BOM 就會把中文讀成亂碼。"""
        for f in (core.ROOT / "scripts").glob("*.ps1"):
            self.assertTrue(f.read_bytes().startswith(b"\xef\xbb\xbf"), f.name)


if __name__ == "__main__":
    unittest.main()
