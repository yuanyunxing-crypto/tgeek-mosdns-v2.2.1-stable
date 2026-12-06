#!/bin/sh
set -eu
refs=$(jsonfilter -i /var/etc/mosdns.json -e '@.plugins[@.tag="adlist"].args.files[*]')
rc=0
for f in awavenue.txt youtubelist.txt; do
    path=/etc/mosdns/rule/$f
    if [ -s "$path" ] && printf '%s\n' "$refs" | grep -Fxq "$path"; then wc -l "$path"; else echo "ERROR: 缺少或未引用 $path"; rc=1; fi
done
[ "${1:-}" != --refs ] || exit "$rc"
/usr/bin/update-awa-mosdns-rule.sh --version
/usr/bin/tgeek-mosdns verify || { echo '广告样本或基础 DNS 检查未全部通过'; rc=1; }
/usr/bin/tgeek-mosdns dns-guard status
if nft list chain inet fw4 tgeek_dns_guard >/dev/null 2>&1; then /usr/bin/tgeek-mosdns dns-guard verify || rc=1; fi
exit "$rc"
