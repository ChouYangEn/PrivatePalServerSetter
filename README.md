<p align="center"><img src="docs/img/banner.png" alt="帕魯私人伺服器：用自己的電腦開服，朋友一起玩" width="100%"></p>

<p align="center">
  <b>把自己的 Windows 電腦變成帕魯（Palworld）私人伺服器。</b><br>
  不用租伺服器、不用設定路由器、不用打指令，只有你邀請的人連得到。
</p>

<p align="center">
  <a href="https://github.com/ChouYangEn/PrivatePalServerSetter/releases/latest/download/PrivatePalServerSetter-Setup.exe"><img src="docs/img/download.png" alt="下載 Windows 安裝檔" width="270"></a><br>
  <a href="docs/guide.md">完整教學</a>　·　<a href="docs/join.md">朋友怎麼加入</a>　·　<a href="docs/troubleshooting.md">疑難排解</a>　·　<a href="CHANGELOG.md">更新紀錄</a>
</p>

<p align="center"><img src="docs/img/main.png" alt="主控台：狀態、連線位址、密碼與活動記錄" width="860"></p>

## 三步開始

1. **下載安裝檔並執行**，從開始功能表開啟「帕魯私人伺服器」。
2. 按 **開始安裝**：自動下載官方伺服器、安裝需要的元件、設定防火牆，並產生密碼。裝完在右下角登入 Tailscale。
3. 按 **開服**，再到 **邀請朋友**，把訊息傳給朋友。

安裝檔沒有數位簽章，Windows 會顯示「Windows 已保護您的電腦」：按「其他資訊」→「仍要執行」。想先確認檔案沒被改過，可以比對 [Releases](https://github.com/ChouYangEn/PrivatePalServerSetter/releases) 裡的 `.sha256`。

## 需要什麼

| | |
|---|---|
| 開服的電腦 | Windows 10／11 64 位元；記憶體建議 16 GB 以上，磁碟留 15 GB 以上（[官方需求](https://docs.palworldgame.com/getting-started/requirements/)） |
| 帳號 | 一個免費的 [Tailscale](https://tailscale.com) 帳號。開服的電腦不需要 Steam 帳號，也不需要有遊戲 |
| 朋友 | Steam 版帕魯，加上自己的免費 Tailscale 帳號 |

Linux（Ubuntu／Debian）也能用，走指令：見 [docs/linux.md](docs/linux.md)。

## 平常怎麼用

| 頁面 | 做什麼 |
|---|---|
| **主控台** | 開服、關服，複製位址與密碼。開服前自動檢查有沒有新版。關掉視窗不會關服，朋友可以繼續玩 |
| **伺服器設定** | 經驗值、掉落、死亡懲罰、據點、人數、密碼……有中文說明，不用自己改設定檔 |
| **備份** | 把世界、玩家與設定打包成一個 zip，也可以回到某一份備份。位置選 OneDrive、Google Drive 等同步資料夾，就會自動上傳雲端 |
| **邀請朋友** | 產生可以直接傳出去的加入步驟 |
| **模組** | 加入、啟用、移除伺服器模組。測試功能，使用前請先備份 |
| **工具** | 更新伺服器與這個程式、檢查環境、查看狀態、移除伺服器 |

<table>
  <tr>
    <td width="50%"><img src="docs/img/settings.png" alt="伺服器設定頁"></td>
    <td width="50%"><img src="docs/img/backup.png" alt="備份頁"></td>
  </tr>
  <tr>
    <td align="center">每個選項都有中文說明與預設值</td>
    <td align="center">選一份備份，就能回到那個時候</td>
  </tr>
</table>

在備份頁打開「關服時順便備份」，每次玩完就會自動留一份。

## 說明文件

- [開服完整教學](docs/guide.md)：安裝、邀請朋友、備份、換電腦、移除
- [伺服器設定](docs/settings.md)：每一類可以改什麼、建議值、改了沒生效怎麼辦
- [模組](docs/mods.md)：加入與啟用伺服器模組（測試功能）
- [朋友加入教學](docs/join.md)：直接把這頁傳給朋友
- [疑難排解](docs/troubleshooting.md)：連不上、伺服器沒起來、版本不符
- [安全設計](docs/security.md)：開了什麼、沒開什麼、會連到哪些網站
- [開發與發佈](docs/development.md)：專案結構、建置安裝檔、發新版

## 使用前請知道

- 這是玩家自製的工具，和 Pocketpair、Valve、Tailscale 都沒有關係。伺服器程式由你的電腦直接從 Steam 下載，本專案不包含任何遊戲檔案。
- 在學校、公司的電腦或網路上開服前，請先確認規定允許。
- 有問題請到 [Issues](https://github.com/ChouYangEn/PrivatePalServerSetter/issues) 回報；貼記錄之前，先遮掉密碼與 IP。
- 授權：[PolyForm Noncommercial 1.0.0](LICENSE.md)。個人與非商業用途可以免費使用、修改、分享。
