# 開發與發佈

> 回到 [README](../README.md)

## 結構

| 路徑 | 內容 |
|---|---|
| `launcher.pyw` | 主程式入口（記錄檔、只開一份） |
| `palsetter/app.py` | 主視窗（tkinter）：側邊選單、頁面切換、背景工作 |
| `palsetter/pages.py` | 安裝、主控台、備份、邀請朋友、工具這幾頁 |
| `palsetter/widgets.py` | 共用元件：主視覺、可以點的卡片、頁首 |
| `palsetter/theme.py` | 外觀：顏色、字型、圖示、ttk 樣式 |
| `palsetter/core.py` | 視窗背後的邏輯：路徑、狀態、呼叫腳本；不碰介面，可單獨測試 |
| `palsetter/updates.py` | 檢查新版本：伺服器問 Steam，本工具問 GitHub；不碰介面 |
| `palsetter/settings_ui.py` | 「伺服器設定」頁 |
| `palsetter/mods_ui.py`、`mods.py` | 「模組」頁，以及讀寫 `PalModSettings.ini`、`Info.json` |
| `palsetter/gameconf.py` | 讀寫 `PalWorldSettings.ini`；不碰介面，可單獨測試 |
| `palsetter/settings.json` | 設定的分類、中文名稱、說明、範圍與「快速套用」的內容 |
| `scripts/*.ps1` | 真正動到系統的事：安裝、開關服、備份、還原、防火牆。可以脫離視窗單獨使用 |
| `scripts/admin.ps1` | 唯一需要系統管理員的腳本 |
| `linux/` | Linux 版指令腳本 |
| `packaging/` | 安裝檔：`build.ps1`（建置）、`app.iss`（Inno Setup）、`smoke_test.ps1`（試裝） |
| `packaging/art/` | 主視覺（`scene.html`，程式畫的）與 [Lucide](https://lucide.dev) 圖示；`make_art.js` 產生 `palsetter/assets/` |
| `tests/` | `python -m unittest` |

只用 Python 標準函式庫，不需要安裝套件。`.ps1` 必須存成 **UTF-8 with BOM**，否則 Windows PowerShell 5.1 會把中文讀成亂碼（有測試檢查）。

伺服器資料夾（預設 `C:\PalServer`）的內容：`server\`（帕魯伺服器）、`steamcmd\`、`palctl.json`（連線方式、port、人數、備份位置）。本工具自己只在 `%LOCALAPPDATA%\PrivatePalServerSetter\config.json` 記住這個資料夾在哪裡。

## 遊戲更新後新增了設定

不改程式也能用：新選項會自動出現在「伺服器設定 → 其他」，型別與預設值來自伺服器附的 `DefaultPalWorldSettings.ini`。想加上中文名稱與說明，在 `palsetter/settings.json` 對應的分類加一項：

```json
{ "key": "ExpRate", "label": "經驗值倍率", "help": "越大升級越快。", "min": 0, "max": 20 }
```

有固定選項的用 `choices`（`[["值", "顯示文字"], …]`），開關不用寫範圍。

## 測試與建置

```powershell
python -m unittest
```

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

- `tests/test_scripts.py` 會用假的伺服器程式真的開關服並改防火牆，只在 Windows＋系統管理員時執行。
- 安裝檔在 `packaging\dist\`。內附可攜式 CPython 3.11，使用者不用裝 Python；所有下載都固定版本並核對 SHA-256。

推送到 GitHub 後，Actions 會在 Windows 上跑測試、建置、試裝。commit 訊息含 `[e2e]`、手動執行或推送 tag 時，還會真的從 Steam 下載伺服器、開服、備份、還原，並用 `tests/e2e.py` 改設定、裝一個測試模組，再確認伺服器真的有套用。

## 發新版

1. 改 `palsetter/__init__.py` 的 `__version__`，在 `CHANGELOG.md` 加一段 `## 版本`。
2. commit 並推送 `main`，等 Actions 通過。
3. 在 GitHub 網頁按 **Releases → Draft a new release**：
   - **Choose a tag**：輸入 `v` 加版本號（例如 `v2.1`），選 *Create new tag on publish*；Target 選 `main`。
   - 標題 `PrivatePalServerSetter 2.1`，說明貼上 `CHANGELOG.md` 裡這一版的內容。
   - 按 **Publish release**。

Actions 會重新測試、建置，全部通過後把安裝檔放進這個 Release（約 10 分鐘）。也可以改成用 `git push origin v2.1` 推送 tag，Release 會自動建立。tag 必須和 `__version__` 相同，否則會停下來。

README 的下載連結（`releases/latest/download/PrivatePalServerSetter-Setup.exe`）要一直有效，需要：repo 是公開的；最新的 Release 不是草稿或預發行（版本不帶 `-alpha`、`-beta`）；而且裡面有這個固定檔名的安裝檔（建置時會自動產生）。
