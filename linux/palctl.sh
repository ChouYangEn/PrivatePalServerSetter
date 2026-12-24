#!/usr/bin/env bash
# palctl — 帕魯伺服器開關。start 時才開防火牆規則，stop 時全部收回。
# 用法: sudo palctl start | stop | status | update | backup
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "請用 sudo"; exit 1; }
source /etc/palworld.conf   # MODE, PORT
BASE=/opt/palworld
SRV=$BASE/PalServer
TAG=palworld-guard
ufw_on() { command -v ufw >/dev/null && grep -q "Status: active" <<<"$(ufw status)"; }

guard_on() {
  guard_off quiet
  if [[ "$MODE" == "tailscale" ]]; then
    # 只允許從 tailscale0 介面進來的 UDP $PORT；其他介面（真正的網際網路）一律丟掉
    for ipt in iptables ip6tables; do
      command -v $ipt >/dev/null || continue
      $ipt -I INPUT 1 -p udp --dport "$PORT" ! -i tailscale0 -m comment --comment $TAG -j DROP
    done
    if ufw_on; then ufw allow in on tailscale0 to any port "$PORT" proto udp comment $TAG >/dev/null; fi
  else
    # public 模式：只開 UDP $PORT 一個 port
    if ufw_on; then
      ufw allow "$PORT"/udp comment $TAG >/dev/null
    else
      for ipt in iptables ip6tables; do
        command -v $ipt >/dev/null || continue
        $ipt -I INPUT 1 -p udp --dport "$PORT" -m comment --comment $TAG -j ACCEPT
      done
    fi
  fi
}

guard_off() {
  for ipt in iptables ip6tables; do
    command -v $ipt >/dev/null || continue
    # 刪掉所有帶 palworld-guard 註解的規則
    while rule=$($ipt -S INPUT | grep -- "--comment $TAG" | head -1) && [[ -n "$rule" ]]; do
      eval "$ipt ${rule/-A INPUT/-D INPUT}"
    done
  done
  if ufw_on; then
    ufw delete allow in on tailscale0 to any port "$PORT" proto udp >/dev/null 2>&1 || true
    ufw delete allow "$PORT"/udp >/dev/null 2>&1 || true
  fi
  [[ "${1:-}" == quiet ]] || echo "防火牆規則已收回。"
}

case "${1:-}" in
  start)
    if [[ "$MODE" == "tailscale" ]] && ! tailscale status >/dev/null 2>&1; then
      echo "Tailscale 沒有連線，先執行: sudo tailscale up"; exit 1
    fi
    guard_on
    systemctl start palworld
    sleep 20
    systemctl --no-pager --lines=5 status palworld || true
    echo
    if [[ "$MODE" == "tailscale" ]]; then
      echo "朋友在遊戲裡輸入:  $(tailscale ip -4 | head -1):$PORT"
    else
      echo "朋友在遊戲裡輸入:  $(curl -4 -s --max-time 6 https://api.ipify.org):$PORT"
    fi
    ;;
  stop)
    systemctl stop palworld || true
    guard_off
    if [[ "$MODE" == "tailscale" ]]; then echo "（Tailscale 仍連線中；若要完全斷開: sudo tailscale down）"; fi
    ;;
  status)
    echo "服務: $(systemctl is-active palworld || true)"
    echo "監聽中的 port:"; ss -lunp | grep -E ":$PORT\b" || echo "  (沒有在監聽)"
    echo "防火牆規則:"; { iptables -S INPUT; ip6tables -S INPUT; } 2>/dev/null | grep $TAG || echo "  (沒有 palworld 規則)"
    if ufw_on; then ufw status | grep -E "$PORT" || true; fi
    if command -v tailscale >/dev/null; then echo "Tailscale IP: $(tailscale ip -4 2>/dev/null || echo '未連線')"; fi
    ;;
  update)
    systemctl stop palworld || true
    sudo -u palworld -H "$BASE/steamcmd/steamcmd.sh" +force_install_dir "$SRV" +login anonymous +app_update 2394010 validate +quit
    echo "更新完成（伺服器維持關閉，要開請 sudo palctl start）"
    ;;
  backup)
    mkdir -p "$BASE/backups"
    f="$BASE/backups/save-$(date +%Y%m%d-%H%M%S).tgz"
    tar czf "$f" -C "$SRV/Pal" Saved
    echo "備份: $f"
    ;;
  *) echo "用法: sudo palctl start|stop|status|update|backup"; exit 1;;
esac
