#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")"
sha256sum -c SHA256SUMS
[ "$(id -u)" = 0 ] || { echo '需要 root'; exit 1; }
. /etc/openwrt_release
case "${DISTRIB_RELEASE:-}" in 24.10.*|25.*) :;; *) echo '未列入目标版本，停止'; exit 1;; esac
command -v python3 >/dev/null || { echo '缺少 Python 3；请先在网络正常时安装 python3，补丁不自动装依赖'; exit 1; }
CORE=./tgeek-mosdns-v2.2.4-r3-rc2.sh
case "${1:-install}" in
 preflight)
   python3 ./tgeek-mosdns-ports preflight
   if [ -f /usr/bin/tgeek-mosdns ]; then sh "$CORE" dry-run; fi
   if [ -f /usr/share/luci/menu.d/luci-app-mosdns.json ] || [ -f /www/luci-static/resources/view/mosdns/rules.js ]; then
     python3 ./luci/tgeek-mosdns-luci-integration.py check
   fi
   exit 0;;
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
sh "$CORE" dry-run

# Only patch the existing sbwml MosDNS Rules view. Never create a new LuCI menu.
HAS_LUCI=0
if [ -f /usr/share/luci/menu.d/luci-app-mosdns.json ] || [ -f /www/luci-static/resources/view/mosdns/rules.js ]; then
    python3 ./luci/tgeek-mosdns-luci-integration.py check
    HAS_LUCI=1
fi

for path in \
 /usr/bin/tgeek-mosdns-ports \
 /usr/bin/tgeek-mosdns-custom-local \
 /usr/libexec/tgeek-mosdns-luci-integration.py \
 /usr/share/tgeek-mosdns/direct-generator.inc; do
 [ ! -L "$path" ] && { [ ! -e "$path" ] || [ -f "$path" ]; } || { echo "未知文件类型：$path"; exit 1; }
done
if [ -f /usr/bin/tgeek-mosdns-ports ] && ! grep -Fq 'TGEEK DNS layout manager' /usr/bin/tgeek-mosdns-ports; then echo '同名端口管理器归属未知，停止'; exit 1; fi
mkdir -p /usr/share/tgeek-mosdns /usr/libexec
TMP=$(mktemp -d /tmp/tgeek-r3-setup.XXXXXX)
OK=0
CORE_OK=0
LUCI_OK=0
save(){ if [ -f "$1" ]; then cp -p "$1" "$TMP/$2"; fi; }
restore(){ if [ -f "$TMP/$2" ]; then mkdir -p "$(dirname "$1")"; cp -p "$TMP/$2" "$1"; else rm -f "$1"; fi; }
cleanup(){
 code=$?
 trap - EXIT HUP INT TERM
 if [ "$OK" != 1 ]; then
   if [ "$LUCI_OK" = 1 ]; then python3 /usr/libexec/tgeek-mosdns-luci-integration.py rollback --force >/tmp/tgeek-r3-luci-rollback.log 2>&1 || echo 'WARN: LuCI 自动回退失败，请检查 /tmp/tgeek-r3-luci-rollback.log'; fi
   if [ "$CORE_OK" = 1 ]; then /usr/bin/tgeek-mosdns rollback last >/tmp/tgeek-r3-core-rollback.log 2>&1 || echo 'WARN: 核心自动回退失败，请检查 /tmp/tgeek-r3-core-rollback.log'; fi
   restore /usr/bin/tgeek-mosdns-ports manager
   restore /usr/bin/tgeek-mosdns-custom-local custom
   restore /usr/libexec/tgeek-mosdns-luci-integration.py luci-helper
   restore /usr/share/tgeek-mosdns/direct-generator.inc generator
 fi
 rm -rf "$TMP"
 exit "$code"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
save /usr/bin/tgeek-mosdns-ports manager
save /usr/bin/tgeek-mosdns-custom-local custom
save /usr/libexec/tgeek-mosdns-luci-integration.py luci-helper
save /usr/share/tgeek-mosdns/direct-generator.inc generator

# The core transaction snapshots all previous helper, manager, generator and LuCI files.
# Install the companion files only after the core update has committed successfully.
sh "$CORE" "$MODE"
CORE_OK=1
cp ./tgeek-mosdns-ports /usr/bin/tgeek-mosdns-ports
chmod 755 /usr/bin/tgeek-mosdns-ports
cp ./direct-generator.inc /usr/share/tgeek-mosdns/direct-generator.inc
/usr/bin/tgeek-mosdns-ports preflight
cp ./tgeek-mosdns-custom-local /usr/bin/tgeek-mosdns-custom-local
chmod 755 /usr/bin/tgeek-mosdns-custom-local
cp ./luci/tgeek-mosdns-luci-integration.py /usr/libexec/tgeek-mosdns-luci-integration.py
chmod 755 /usr/libexec/tgeek-mosdns-luci-integration.py

# Install the managed overlay into the existing Rules page; no new menu/controller is created.
if [ "$HAS_LUCI" = 1 ]; then
 if grep -Eq 'TGEEK-MOSDNS-CUSTOM-LOCAL-R[12]' /www/luci-static/resources/view/mosdns/rules.js; then
   python3 /usr/libexec/tgeek-mosdns-luci-integration.py check
 else
   python3 /usr/libexec/tgeek-mosdns-luci-integration.py install
   LUCI_OK=1
 fi
else
 echo 'WARN: 未检测到 sbwml MosDNS LuCI；核心 CLI 已安装，图形管理页暂不可用。'
fi

# Keep any existing TGEEK DNS-access page unchanged; this feature adds no menu entry.
rm -f /tmp/luci-indexcache

# Companion updater remains independent and is not allowed to roll back the core install.
sh ./update-awa-mosdns-rule-v2.0.6.sh install || echo 'WARN: 广告更新器安装未通过；核心安装已完成，单独重试。'
OK=1

echo 'TGEEK MosDNS 2.2.4-r3-rc2 安装/升级完成。自定义国内域名位于现有 MosDNS → Rules 页面；没有新增菜单。请完成 LAN 客户端、重启和回退验收。'
