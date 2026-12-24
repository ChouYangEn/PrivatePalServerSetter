# Linux 開服（Ubuntu／Debian，x86_64）

> 回到 [README](../README.md)

Linux 版是指令腳本，沒有視窗。伺服器用低權限帳號 `palworld` 執行，裝在 `/opt/palworld`，不會開機自動啟動。

```bash
git clone https://github.com/ChouYangEn/PrivatePalServerSetter.git
```

```bash
cd PrivatePalServerSetter && sudo bash linux/setup.sh tailscale
```

安裝途中會印出 Tailscale 的登入網址，用瀏覽器打開登入。名稱、人數、port 可以用環境變數指定，例如 `sudo SERVER_NAME="My Pal" PLAYERS=8 bash linux/setup.sh tailscale`。

| 要做的事 | 指令 |
|---|---|
| 開服 | `sudo palctl start` |
| 關服（同時收回防火牆規則） | `sudo palctl stop` |
| 狀態 | `sudo palctl status` |
| 備份（放在 `/opt/palworld/backups`） | `sudo palctl backup` |
| 更新伺服器 | `sudo palctl update` |
| 查密碼 | `sudo cat /opt/palworld/CREDENTIALS.txt` |
| 檢查環境（只讀） | `bash linux/check.sh` |
| 全部移除（先備份到 `/root`） | `sudo bash linux/uninstall.sh`，加 `--remove-tailscale` 連 Tailscale 一起移除 |

朋友的加入方式和 Windows 版相同，見 [朋友加入教學](join.md)。Tailscale 的分享與存取規則見 [開服完整教學](guide.md#3-邀請朋友)。
