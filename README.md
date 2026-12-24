# 帕魯私人伺服器 PrivatePalServerSetter

**把自己的 Windows 電腦變成帕魯（Palworld）私人伺服器：安裝、開服、改設定、備份，都在一個小視窗。**

不用租伺服器、不用設定路由器、不用打指令。伺服器只有你邀請的人連得到。

<img src="docs/img/main.png" alt="主視窗" width="430">

## 三步開始

1. **[下載安裝檔](https://github.com/ChouYangEn/PrivatePalServerSetter/releases/latest/download/PrivatePalServerSetter-Setup.exe)**，執行後從開始功能表開啟「帕魯私人伺服器」。
2. 按 **開始安裝**：自動下載官方伺服器、安裝需要的元件、設定防火牆，並產生密碼。裝完在右下角登入 Tailscale。
3. 按 **開服**，再按 **邀請朋友**，把訊息傳給朋友。

安裝檔沒有數位簽章，Windows 會顯示「Windows 已保護您的電腦」：按「其他資訊」→「仍要執行」。想先確認檔案沒被改過，可以比對 [Releases](https://github.com/ChouYangEn/PrivatePalServerSetter/releases) 裡的 `.sha256`。

## 需要什麼

| | |
|---|---|
| 開服的電腦 | Windows 10／11 64 位元；記憶體建議 16 GB 以上，磁碟留 15 GB 以上（[官方需求](https://docs.palworldgame.com/getting-started/requirements/)） |
| 帳號 | 一個免費的 [Tailscale](https://tailscale.com) 帳號。開服的電腦不需要 Steam 帳號，也不需要有遊戲 |
| 朋友 | Steam 版帕魯，加上自己的免費 Tailscale 帳號 |

Linux（Ubuntu／Debian）也能用，走指令：見 [docs/linux.md](docs/linux.md)。

## 平常怎麼用

| 按鈕 | 做什麼 |
|---|---|
| **開服／關服** | 開服後會顯示連線位址。關掉視窗不會關服，朋友可以繼續玩 |
| **伺服器設定…** | 經驗值、掉落、死亡懲罰、據點、人數、密碼……有中文說明，不用自己改設定檔 |
| **模組（測試）…** | 加入、啟用、移除伺服器模組。測試版 2.1-alpha1 才有，到 [Releases](https://github.com/ChouYangEn/PrivatePalServerSetter/releases) 下載 |
| **備份** | 把世界、玩家與設定打包成一個 zip |
| **開啟備份資料夾** | 直接看到所有備份，要複製到哪裡都可以 |
| **變更備份位置…** | 選 OneDrive、Google Drive 等同步資料夾，之後的備份就會自動上傳雲端 |
| **還原備份…** | 回到某一份備份的進度；目前的世界會先另外備份 |
| **更新伺服器** | 遊戲更新後按一次，先備份再更新 |

勾選「關服時順便備份」，每次玩完就會自動留一份。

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
