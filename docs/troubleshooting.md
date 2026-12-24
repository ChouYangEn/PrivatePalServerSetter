# 疑難排解

> 回到 [README](../README.md)

先按主視窗的 **更多 → 伺服器狀態**，看伺服器有沒有在執行、有沒有接受連線、防火牆規則是否正常。

## 朋友連不上

依序檢查：

1. 主視窗顯示「伺服器執行中」與「Tailscale 已連線」。
2. 朋友執行 `tailscale ping 伺服器IP` 有看到 `pong`。沒有的話，是朋友還沒登入 Tailscale 或還沒接受分享。
3. 有 `pong` 卻連線逾時：關服再開服，會重新檢查防火牆。Windows 的「允許存取」彈窗如果按了「取消」，會建立封鎖規則，連 Tailscale 也擋掉；開服時會自動清掉這種規則。
4. 改過 Tailscale 的 Access controls：確認規則允許 `autogroup:shared` 連到 `*:8211`。

## 版本不符

遊戲更新後伺服器也要更新：按 **更新伺服器**，再開服。

## 跳出「DirectX Runtime required」，或等 90 秒伺服器還沒起來

伺服器需要舊版 DirectX 的 `xinput1_3.dll`，Windows 11 沒有內建。安裝時會自動補；沒補成功的話：

1. 到 [微軟下載頁](https://www.microsoft.com/download/details.aspx?id=35) 下載 `dxwebsetup.exe` 並執行。
2. 再按開服。

電腦比較慢或第一次開服時，90 秒可能不夠。過一會兒看「伺服器狀態」的「接受連線」是不是變成「是」。

## 下載伺服器失敗

再按一次 **開始安裝**，會接著下載。一直失敗的話，檢查磁碟空間、防毒軟體有沒有擋住 `steamcmd.exe`，以及這個網路能不能連到 Steam。

## 改了設定卻沒有生效

- 要先關服再改。伺服器關閉時會把記憶體裡的設定寫回檔案，開著改會被蓋掉。
- 世界資料夾裡有 `WorldOption.sav` 時，遊戲會優先用它，`PalWorldSettings.ini` 的世界設定就不生效。這個檔案通常來自單機或 co-op 的存檔。先備份，再把 `伺服器資料夾\server\Pal\Saved\SaveGames\0\世界ID\WorldOption.sav` 改名成 `WorldOption.sav.old`，然後重新開服。

## 關服後少了一點進度

伺服器會定時自動存檔，關服時最後一次存檔之後的進度會不見。關服前在遊戲聊天欄輸入 `/AdminPassword 管理員密碼`，再輸入 `/Save`。

## 主視窗打不開

看 `%LOCALAPPDATA%\PrivatePalServerSetter\launcher.log`，把最後一段貼到 [Issues](https://github.com/ChouYangEn/PrivatePalServerSetter/issues)。
