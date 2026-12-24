#!/usr/bin/env bash
# check.sh — 檢查這台電腦適不適合開服。只讀取資訊，不改任何設定。
# 用法: bash check.sh   (不需要 sudo；有 sudo 會多看到防火牆資訊)
# 回報問題時可以附上輸出，但請先把對外 IPv4 與本機位址遮掉。

echo "===== 1. 系統 ====="
. /etc/os-release 2>/dev/null && echo "OS: $PRETTY_NAME"
echo "Kernel/Arch: $(uname -r) / $(uname -m)"
echo "CPU cores: $(nproc)"
free -h | awk 'NR<=2'
echo "Disk free on /opt:"; df -h /opt 2>/dev/null | tail -1

echo; echo "===== 2. 網路位址 ====="
echo "本機介面上的 IPv4:"
ip -4 -o addr show scope global 2>/dev/null | awk '{print "  " $2 "  " $4}'
echo "本機介面上的 IPv6 (global):"
ip -6 -o addr show scope global 2>/dev/null | awk '{print "  " $2 "  " $4}'
PUB=$(curl -4 -s --max-time 6 https://api.ipify.org || true)
echo "外界看到的 IPv4: ${PUB:-<查不到>}"
if [ -n "$PUB" ] && ip -4 -o addr show | grep -q " $PUB/"; then
  echo "=> 結論: 這台電腦『直接』拿到公網 IP ($PUB)，不需要路由器 port forwarding。"
else
  echo "=> 結論: 這台電腦在 NAT 後面 (本機 IP 跟外界看到的不同)。直接開 port 需要在路由器設定 port forwarding；用 Tailscale 就不需要。"
fi

echo; echo "===== 3. 防火牆 ====="
if command -v ufw >/dev/null; then sudo -n ufw status verbose 2>/dev/null || echo "ufw 已安裝 (需要 sudo 才看得到狀態)"; else echo "沒有 ufw"; fi
if command -v firewall-cmd >/dev/null; then echo "firewalld: $(firewall-cmd --state 2>&1)"; fi
sudo -n iptables -S INPUT 2>/dev/null | head -20 || echo "(iptables 需要 sudo)"

echo; echo "===== 4. 目前有程式在用 8211 / 27015 嗎 ====="
ss -lun 2>/dev/null | grep -E ':(8211|27015)\b' || echo "沒有 (正常)"

echo; echo "===== 5. 對外監聽中的服務 (了解目前曝露面) ====="
ss -tuln 2>/dev/null | grep -vE '127\.0\.0\.|\[::1\]' | head -30

echo; echo "===== 6. 既有工具 ====="
for c in tailscale steamcmd curl iptables systemctl; do
  printf "  %-10s %s\n" "$c" "$(command -v $c || echo '-')"
done
command -v tailscale >/dev/null && tailscale status 2>&1 | head -5

echo; echo "===== 7. 對外連線測試 (下載伺服器要用) ====="
for u in https://steamcdn-a.akamaihd.net https://tailscale.com https://login.tailscale.com; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 6 "$u" || echo ERR)
  echo "  $u -> $code"
done
echo; echo "檢查完成。"
