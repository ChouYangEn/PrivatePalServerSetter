# 開服完整教學

> 回到 [README](../README.md)

## 1. 安裝

1. 下載並執行 [PrivatePalServerSetter-Setup.exe](https://github.com/ChouYangEn/PrivatePalServerSetter/releases/latest/download/PrivatePalServerSetter-Setup.exe)，從開始功能表開啟「帕魯私人伺服器」。
2. 填好資料：
   - **伺服器名稱**：英文或數字。
   - **最多幾人**：1 到 32。
   - **安裝位置**：預設 `C:\PalServer`。C 槽空間不夠就改到別的磁碟；路徑不能有中文或空格，這是 SteamCMD 的限制。
   - **連線方式**：一般選 Tailscale。

   除了安裝位置，其他都可以之後在「伺服器設定…」改。
3. 按 **開始安裝**。途中 Windows 會跳出系統管理員確認，請按「是」。伺服器有數 GB，下載時間看網路速度。
4. 裝完後，在右下角的 Tailscale 圖示按 **Log in**，用瀏覽器登入（可以用 Google、Microsoft、GitHub 等帳號）。

安裝中斷了就再按一次 **開始安裝**，會接著下載。

## 2. 開服

按 **開服**，等到訊息出現「伺服器已經開好了」。第一次會建立世界，比較久。

自己要玩的話，在你玩遊戲的電腦也裝 Tailscale，用**同一個帳號**登入。如果就在開服的電腦上玩，位址直接填 `127.0.0.1:8211`。

關掉視窗不會關服。要關服請按 **關服**；電腦關機或睡眠時伺服器也會停。

想調整經驗值、掉落、死亡懲罰、人數等，按 **伺服器設定…**，見[伺服器設定](settings.md)。

## 3. 邀請朋友

按 **邀請朋友…**，照視窗裡的三步做：

1. **限制朋友只能連到遊戲**（只做一次）：按「複製規則並開啟後台」，貼到 Tailscale 的 Access controls 後儲存。這樣被分享的朋友只連得到遊戲的 port，連不到這台電腦的其他東西。
2. **分享這台電腦**（每位朋友一次）：在 Tailscale 的 Machines 頁找到這台 → **⋯** → **Share**，複製連結。
3. **把訊息傳給朋友**：貼上分享連結後傳出去。也可以附上 [朋友加入教學](join.md)。

不想讓某個人再連進來時，到同一個 Share 畫面撤銷分享。

## 4. 備份到雲端

按 **變更備份位置…**，選 OneDrive、Google Drive 桌面版或 Dropbox 的資料夾，之後每份備份都會自動上傳。

- 伺服器開著也能備份，內容是最近一次自動存檔的進度。想要最新進度，先在遊戲聊天欄輸入 `/AdminPassword 你的管理員密碼`，再輸入 `/Save`。
- 備份的 zip 裡有設定檔，**含遊戲密碼與管理員密碼**，不要公開分享。
- 舊備份不會自動刪除，太多時自己刪掉舊的 zip 就好。

## 5. 還原、換電腦

**回到以前的進度**：按 **還原備份…**，選一份備份。目前的世界會先存成 `before-restore-….zip`，選錯了還能再還原回來。

**搬到新電腦**：

1. 舊電腦：關服 → 備份，把 zip 帶到新電腦。
2. 新電腦：安裝本工具並按 **開始安裝**。
3. 按 **還原備份… → 選其他檔案…**，選那個 zip。勾選「連同伺服器設定與密碼一起還原」，密碼就和原本一樣。
4. 開服。連線位址會變成新電腦的位址，要重新分享給朋友。

單機或朋友開房（co-op）的存檔不能直接這樣搬：房主的角色需要另外轉換，本工具沒有這個功能。

## 6. 更新

遊戲更新後，伺服器也要更新，不然會版本不符。按 **更新伺服器**：會關服、備份，再下載新版。

本工具自己的新版本在「更多 → 檢查新版本」：下載新的安裝檔直接執行就會升級，伺服器與世界不受影響。

## 7. 移除

1. 主視窗 **更多 → 移除伺服器…**：先備份世界，再刪除伺服器檔案與防火牆規則。備份會留著。
2. Windows「設定 → 應用程式」解除安裝「帕魯私人伺服器」；不需要的話也解除安裝 Tailscale，並到 [Tailscale 後台](https://login.tailscale.com/admin/machines) 刪掉這台電腦。

## 不用安裝檔，直接用腳本

下載原始碼後，在 `scripts` 資料夾用 PowerShell 執行，效果和按按鈕一樣：

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\palctl.ps1 start
```

`palctl.ps1` 有 `start`、`stop`、`status`、`info`（位址與密碼）、`update`；另外有 `backup.ps1`、`restore.ps1`、`palconfig.ps1`、`check.ps1`、`remove-server.ps1`，用法寫在各檔案開頭。安裝在別的資料夾時加上 `-Base D:\PalServer`。

電腦上有 Python 3 的話，雙擊 `start.bat` 可以不安裝就打開主視窗。

## 進階：公開 port

不想讓朋友裝 Tailscale，而且你能設定自己的路由器時，可以在安裝時或「伺服器設定…」裡選「公開 port」：

1. 在路由器設定 port forwarding：把 **UDP 8211** 轉到開服電腦的區網 IP。
2. 朋友用你的公網 IP 連線，主視窗會顯示。

這種方式任何人都能試著連進來，只靠遊戲密碼保護。很多學校、公司與行動網路不開放外面連入，那就只能用 Tailscale。
