#!/usr/bin/env bash
# uninstall.sh — 完整還原
#   預設：關服、收回防火牆、移除服務與 palworld 帳號、刪除 /opt/palworld（存檔會先備份到 /root）
#   --remove-tailscale : 一併登出並移除 Tailscale
#   --no-backup        : 不備份存檔
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "請用 sudo"; exit 1; }
RM_TS=0; BACKUP=1
for a in "$@"; do
  case "$a" in --remove-tailscale) RM_TS=1;; --no-backup) BACKUP=0;; *) echo "未知參數 $a"; exit 1;; esac
done

[[ -x /usr/local/sbin/palctl ]] && /usr/local/sbin/palctl stop || true

if [[ $BACKUP == 1 && -d /opt/palworld/PalServer/Pal/Saved ]]; then
  f=/root/palworld-save-$(date +%Y%m%d-%H%M%S).tgz
  tar czf "$f" -C /opt/palworld/PalServer/Pal Saved && echo "存檔已備份到 $f"
fi

systemctl disable --now palworld 2>/dev/null || true
rm -f /etc/systemd/system/palworld.service /usr/local/sbin/palctl /etc/palworld.conf
systemctl daemon-reload
id palworld >/dev/null 2>&1 && userdel -r palworld 2>/dev/null || true
rm -rf /opt/palworld

if [[ $RM_TS == 1 ]] && command -v tailscale >/dev/null; then
  tailscale logout || true
  apt-get remove -y --purge tailscale || true
  rm -f /etc/apt/sources.list.d/tailscale.list /usr/share/keyrings/tailscale-archive-keyring.gpg
  echo "Tailscale 已移除。記得到 https://login.tailscale.com/admin/machines 把這台機器刪掉。"
fi

echo
echo "== 還原檢查 =="
ss -lun | grep -E ':(8211|27015)\b' && echo "!! 還有程式在聽 8211/27015" || echo "OK: 沒有程式在聽 8211/27015"
grep -q palworld-guard <<<"$( { iptables -S INPUT; ip6tables -S INPUT; } 2>/dev/null )" && echo "!! 還有殘留規則" || echo "OK: 沒有殘留防火牆規則"
id palworld >/dev/null 2>&1 && echo "!! palworld 帳號還在" || echo "OK: palworld 帳號已刪除"
echo "（lib32gcc-s1 / curl 這類一般套件保留未刪，不影響安全）"
