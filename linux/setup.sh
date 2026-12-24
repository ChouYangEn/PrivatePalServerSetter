#!/usr/bin/env bash
# setup.sh — 在 Ubuntu / Debian (x86_64) 安裝帕魯專用伺服器
#   * 不需要 Steam 帳號、不需要買遊戲、不需要 Palworld.exe（SteamCMD 匿名下載 App 2394010）
#   * 用獨立的低權限帳號 palworld 執行，裝在 /opt/palworld
#   * 不會開機自動啟動；用 palctl start / stop 手動開關，stop 時會把防火牆規則收回
#
# 用法:
#   sudo bash setup.sh tailscale     # 推薦：完全不對網際網路開 port
#   sudo bash setup.sh public        # 這台有公網 IP，直接開 UDP 8211（只在 palctl start 期間）
# 可選環境變數: SERVER_NAME="My Pal"  PLAYERS=8  PORT=8211
set -euo pipefail

MODE="${1:-tailscale}"
case "$MODE" in tailscale|public) ;; *) echo "用法: sudo bash $0 [tailscale|public]"; exit 1;; esac
[[ $EUID -eq 0 ]] || { echo "請用 sudo 執行"; exit 1; }
[[ "$(uname -m)" == "x86_64" ]] || { echo "只支援 x86_64"; exit 1; }
. /etc/os-release
[[ "$ID" == "ubuntu" || "$ID" == "debian" || "${ID_LIKE:-}" == *debian* ]] || { echo "這支腳本只寫給 Ubuntu/Debian"; exit 1; }

HERE="$(cd "$(dirname "$0")" && pwd)"
BASE=/opt/palworld
SRV=$BASE/PalServer
PORT="${PORT:-8211}"
PLAYERS="${PLAYERS:-8}"
SERVER_NAME="$(printf '%s' "${SERVER_NAME:-My Palworld}" | tr -cd 'A-Za-z0-9 _-')"

echo "==> 1/6 安裝相依套件"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y curl ca-certificates tar iptables
apt-get install -y lib32gcc-s1 || apt-get install -y lib32gcc1

echo "==> 2/6 建立低權限帳號 palworld (無法登入)"
id palworld >/dev/null 2>&1 || useradd --system --create-home --home-dir "$BASE" --shell /usr/sbin/nologin palworld
chmod 750 "$BASE"

echo "==> 3/6 下載 SteamCMD 與帕魯伺服器 (匿名，約數 GB)"
sudo -u palworld -H bash -c "mkdir -p '$BASE/steamcmd' && cd '$BASE/steamcmd' && curl -fsSL https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz | tar zxf -"
ok=0
for i in 1 2 3; do
  if sudo -u palworld -H "$BASE/steamcmd/steamcmd.sh" +force_install_dir "$SRV" +login anonymous +app_update 2394010 validate +quit \
     && [[ -x "$SRV/PalServer.sh" ]]; then ok=1; break; fi
  echo "   SteamCMD 第 $i 次沒成功（第一次自我更新常見），重試…"; sleep 5
done
[[ $ok == 1 ]] || { echo "下載沒有完成，請確認網路與磁碟空間後再執行一次"; exit 1; }
# 常見錯誤 steamclient.so 找不到 的修正
sudo -u palworld -H bash -c "mkdir -p ~/.steam/sdk64 && cp '$BASE/steamcmd/linux64/steamclient.so' ~/.steam/sdk64/"

echo "==> 4/6 產生設定檔（遊戲密碼 / 管理員密碼 / 關閉 RCON 與 REST API）"
CFG_DIR="$SRV/Pal/Saved/Config/LinuxServer"
CFG="$CFG_DIR/PalWorldSettings.ini"
sudo -u palworld mkdir -p "$CFG_DIR"
[[ -s "$CFG" ]] || sudo -u palworld cp "$SRV/DefaultPalWorldSettings.ini" "$CFG"
# 已經有密碼就保留，重跑安裝不會讓朋友突然連不進來
old_value() { sed -nE "s/.*[(,]$1=\"([^\"]*)\".*/\1/p" "$CFG" | head -1; }
new_password() { LC_ALL=C tr -dc 'A-HJ-NP-Za-km-z2-9' </dev/urandom | head -c "$1" || true; }
GAME_PW="$(old_value ServerPassword)"; [[ -n "$GAME_PW" ]] || GAME_PW="$(new_password 10)"
ADMIN_PW="$(old_value AdminPassword)"; [[ -n "$ADMIN_PW" ]] || ADMIN_PW="$(new_password 16)"
sed -i -E \
  -e "s/ServerName=\"[^\"]*\"/ServerName=\"$SERVER_NAME\"/" \
  -e "s/ServerPassword=\"\"/ServerPassword=\"$GAME_PW\"/" \
  -e "s/AdminPassword=\"\"/AdminPassword=\"$ADMIN_PW\"/" \
  -e "s/RCONEnabled=[A-Za-z]+/RCONEnabled=False/" \
  -e "s/RESTAPIEnabled=[A-Za-z]+/RESTAPIEnabled=False/" \
  -e "s/PublicPort=[0-9]+/PublicPort=$PORT/" \
  "$CFG"
grep -qF "ServerPassword=\"$GAME_PW\"" "$CFG" || { echo "設定檔格式和預期不同：$CFG"; exit 1; }
CRED=$BASE/CREDENTIALS.txt
printf 'ServerName: %s\nPort: UDP %s\n遊戲密碼 (給朋友): %s\n管理員密碼 (只給自己): %s\n' "$SERVER_NAME" "$PORT" "$GAME_PW" "$ADMIN_PW" > "$CRED"
chown root:root "$CRED"; chmod 600 "$CRED"

echo "==> 5/6 建立 systemd 服務（不設開機自動啟動）與 palctl 指令"
cat > /etc/systemd/system/palworld.service <<EOF
[Unit]
Description=Palworld Dedicated Server
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=palworld
Group=palworld
WorkingDirectory=$SRV
ExecStart=$SRV/PalServer.sh -port=$PORT -players=$PLAYERS
Restart=on-failure
RestartSec=15
TimeoutStopSec=60
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true
EOF
systemctl daemon-reload
printf 'MODE=%s\nPORT=%s\n' "$MODE" "$PORT" > /etc/palworld.conf
install -m 755 "$HERE/palctl.sh" /usr/local/sbin/palctl

echo "==> 6/6 網路模式: $MODE"
if [[ "$MODE" == "tailscale" ]]; then
  if ! command -v tailscale >/dev/null; then
    curl -fsSL https://tailscale.com/install.sh | sh
  fi
  # 不要開機自動連進 tailnet 以外的東西；這裡只是登入。會印出一個網址，用瀏覽器開啟登入即可。
  tailscale status >/dev/null 2>&1 || tailscale up
  echo "   這台的 Tailscale IP: $(tailscale ip -4 2>/dev/null || echo '尚未登入')"
fi

echo
echo "================ 安裝完成 ================"
cat "$CRED"
echo "（密碼存在 $CRED，只有 root 能讀: sudo cat $CRED）"
echo
echo "開服:  sudo palctl start"
echo "關服:  sudo palctl stop     (同時收回防火牆規則)"
echo "狀態:  sudo palctl status"
