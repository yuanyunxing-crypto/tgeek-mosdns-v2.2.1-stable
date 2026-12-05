#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
sha256sum -c SHA256SUMS
[ "$(id -u)" = 0 ] || { echo '需要 root'; exit 1; }
. /etc/openwrt_release
case "${DISTRIB_RELEASE:-}" in 24.10.*|25.*) :;; *) echo '未列入目标版本，停止'; exit 1;; esac
command -v python3 >/dev/null || { echo '缺少 Python 3；请先在网络正常时安装 python3，补丁不自动装依赖'; exit 1; }
case "${1:-install}" in
 preflight) exec python3 ./tgeek-mosdns-ports preflight;;
 install|upgrade) :;;
 *) echo 'setup.sh [preflight|install|upgrade]'; exit 2;;
esac
python3 ./tgeek-mosdns-ports preflight
BIN=/usr/bin/tgeek-mosdns
MODE=install
if [ -L "$BIN" ] || { [ -e "$BIN" ] && [ ! -f "$BIN" ]; }; then echo '未知主程序类型，停止'; exit 1; fi
if [ -f "$BIN" ]; then
 if [ -s "$BIN" ] && ! { head -n 1 "$BIN" | grep -Eq '^#!.*(ba)?sh([[:space:]]|$)' && grep -Eiq 'TGEEK[^[:alnum:]]+MosDNS|TGEEK-MOSDNS-MANAGED|TGEEK-ADFIX' "$BIN"; }; then echo '未知同名程序，停止'; exit 1; fi
 MODE=upgrade
fi
if grep -Eq 'TGEEK-ADFIX|TGEEK-DIRECT-DNS-R1|TGEEK-APPLE-LOCAL-R1' /etc/init.d/mosdns; then MODE=upgrade; fi
CORE=./tgeek-mosdns-v2.2.4-r2.sh
sh "$CORE" dry-run
# New manager is installed before the core so future updates use its read-only guard.
# Save existing copies and restore them if core installation fails.
for path in /usr/bin/tgeek-mosdns-ports /usr/share/tgeek-mosdns/direct-generator.inc; do
 [ ! -L "$path" ] && { [ ! -e "$path" ] || [ -f "$path" ]; } || { echo "未知文件类型：$path"; exit 1; }
done
if [ -f /usr/bin/tgeek-mosdns-ports ] && ! grep -Fq 'TGEEK DNS layout manager' /usr/bin/tgeek-mosdns-ports; then echo '同名端口管理器归属未知，停止'; exit 1; fi
mkdir -p /usr/share/tgeek-mosdns
TMP=$(mktemp -d /tmp/tgeek-r2-setup.XXXXXX)
OK=0
save(){ if [ -f "$1" ]; then cp -p "$1" "$TMP/$2"; fi; }
restore(){ if [ -f "$TMP/$2" ]; then cp -p "$TMP/$2" "$1"; else rm -f "$1"; fi; }
cleanup(){ code=$?; trap - EXIT HUP INT TERM; if [ "$OK" != 1 ]; then restore /usr/bin/tgeek-mosdns-ports manager; restore /usr/share/tgeek-mosdns/direct-generator.inc generator; fi; rm -rf "$TMP"; exit "$code"; }
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
save /usr/bin/tgeek-mosdns-ports manager
save /usr/share/tgeek-mosdns/direct-generator.inc generator
cp ./tgeek-mosdns-ports /usr/bin/tgeek-mosdns-ports
chmod 755 /usr/bin/tgeek-mosdns-ports
cp ./direct-generator.inc /usr/share/tgeek-mosdns/direct-generator.inc
sh "$CORE" "$MODE"
OK=1
/usr/bin/tgeek-mosdns-ports preflight
# Companion updater is intentionally opt-in for first update, preserves prior rule set.
sh ./update-awa-mosdns-rule-v2.0.6.sh install || echo 'WARN: 广告更新器安装未通过；核心安装已完成，单独重试。'
# Replace the known legacy CBI page only when LuCI Lua compatibility is installed.
if [ -d /usr/lib/lua/luci/controller ] && [ -d /usr/lib/lua/luci/model/cbi ]; then
 mkdir -p /usr/lib/lua/luci/model/cbi/tgeek_mosdns
 cp ./luci/tgeek_mosdns.lua /usr/lib/lua/luci/controller/tgeek_mosdns.lua
 cp ./luci/ports.lua /usr/lib/lua/luci/model/cbi/tgeek_mosdns/ports.lua
 rm -f /tmp/luci-indexcache
else echo 'WARN: 未检测到 LuCI Lua 兼容目录，使用 CLI；不会自动安装 LuCI 依赖。'; fi
# Keep service enablement state and existing scheduler policy; new installation may enable these explicitly per README.
echo '安装/升级完成；DNS 接入模式未被强制改变。请完成 LAN 客户端和重启验收。'
