#!/bin/sh
# First-install rule preparation; never overwrites existing rule files.
set -eu
umask 077
DIR=/etc/mosdns/rule
EXCLUDE="$DIR/tgeek-youtube-exclude.txt"
LOCK=/var/lock/tgeek-mosdns-v21.lock
[ "$(id -u)" = 0 ] || { echo '需要 root'; exit 1; }
[ -d "$DIR" ] || { echo '请先安装 MosDNS'; exit 1; }
command -v curl >/dev/null || { echo "缺少 curl"; exit 1; }
mkdir -p /var/lock
mkdir "$LOCK" || { echo '已有 TGEEK 更新任务'; exit 1; }
WORK=''
trap '[ -z "$WORK" ] || rm -rf "$WORK"; rmdir "$LOCK" 2>/dev/null || true' EXIT
trap 'exit 1' HUP INT TERM
WORK=$(mktemp -d /tmp/tgeek-seed.XXXXXX)
log(){ echo "$*"; }
prepare_exclusions(){
    printf '%s\n' manifest.googlevideo.com > "$WORK/exclude.raw" || return 1
    if [ -e "$EXCLUDE" ]; then
        [ -f "$EXCLUDE" ] && [ -r "$EXCLUDE" ] || return 1
        awk '
          {sub(/\r$/, ""); sub(/[[:space:]]+#.*/, ""); sub(/^[[:space:]]+/, ""); sub(/[[:space:]]+$/, "")}
          /^($|#)/ {next}
          {h=tolower($0); sub(/^full:/,"",h); sub(/\.$/,"",h);
           if(h ~ /^[a-z0-9-]+(\.[a-z0-9-]+)+$/ && h !~ /^[0-9.]+$/ && length(h)<=253) print h;
           else {bad++; printf "无效排除域名，第 %d 行\n", NR > "/dev/stderr"}}
          END{if(bad)exit 1}
        ' "$EXCLUDE" >> "$WORK/exclude.raw" || return 1
    fi
    LC_ALL=C sort -u "$WORK/exclude.raw" > "$WORK/exclude" || return 1
}
filter_youtube(){
    awk 'FNR==NR {skip["full:" $0]=1; next} !($0 in skip)' \
        "$WORK/exclude" "$1" > "$WORK/youtube.filtered" || return 1
    log "YouTube 安全排除：移除 $(($(wc -l < "$1")-$(wc -l < "$WORK/youtube.filtered"))) 条"
    [ "$(wc -l < "$WORK/youtube.filtered")" -ge 100 ] || return 1
    mv -f "$WORK/youtube.filtered" "$1" || return 1
}
manifest_health(){
    nslookup -type=A manifest.googlevideo.com 127.0.0.1 2>/dev/null | awk '
      /^Name:/ {answer=1}
      answer && /^Address([[:space:]]+[0-9]+)?:/ {
        ip=$NF; if(ip ~ /^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$/ && ip!="0.0.0.0" && ip!="127.0.0.1") ok=1
        if(ip=="0.0.0.0") blocked=1
      } END{exit !(ok && !blocked)}'
}
validate(){
    kind="$1"
    src="$2"
    dest="$3"
    [ -s "$src" ] || return 1
    if [ "$kind" = awa ]; then
        if ! awk '
          {sub(/\r$/," "); sub(/^[ \t]+/,""); sub(/[ \t]+$/,"")}
          /^($|#)/ {print; next}
          /^(full|domain):[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)+$/ {n++; print; next}
          /^keyword:[A-Za-z0-9_.-]+$/ {n++; print; next}
          {bad++; if(bad<=10) printf "无效秋风规则，第 %d 行: %s\n", NR, substr($0,1,160) > "/dev/stderr"}
          END{if(n<100 || bad) {printf "秋风校验: 有效=%d 异常=%d\n",n,bad > "/dev/stderr"; exit 1}}
        ' "$src" > "$dest"; then
            log "秋风格式校验失败"
            return 1
        fi
    else
        awk '
          {sub(/\r$/,""); sub(/^[[:space:]]+/,"")}
          /^($|#)/ {next}
          {sub(/[[:space:]]+#.*/,""); n=split($0,a,/[[:space:]]+/);
           h=tolower(a[1]); if(h=="0.0.0.0"||h=="127.0.0.1"||h=="::1") h=tolower(a[2]);
           if(h ~ /^[a-z0-9-]+(\.[a-z0-9-]+)+$/ && h !~ /^[0-9.]+$/ && length(h)<=253) print "full:" h;
           else bad++}
          END{if(bad)exit 1}
        ' "$src" > "$WORK/youtube.unsorted" || return 1
        LC_ALL=C sort -u "$WORK/youtube.unsorted" > "$dest" || return 1
        [ "$(wc -l < "$dest")" -ge 100 ] || return 1
        filter_youtube "$dest" || return 1
    fi
}

prepare_exclusions
fetch(){
  f="$1"; k="$2"; shift 2
  if [ -s "$DIR/$f" ]; then log "保留已有 $f"; return 0; fi
  [ ! -e "$DIR/$f" ] || { log "已有空文件 $f，请人工核实后处理"; return 1; }
  for url in "$@"; do
    log "下载 $f: $url"
    if curl -4 --http1.1 -fsSL --connect-timeout 10 --max-time 90 --retry 1 "$url" -o "$WORK/raw" && validate "$k" "$WORK/raw" "$WORK/$f"; then return 0; fi
  done
  return 1
}
AWA=https://raw.githubusercontent.com/TG-Twilight/AWAvenue-Ads-Rule/main/Filters/AWAvenue-Ads-Rule-Mosdns_v5-No.Unwelcome.txt
YT=https://raw.githubusercontent.com/kboghdady/youTube_ads_4_pi-hole/refs/heads/master/youtubelist.txt
fetch awavenue.txt awa "$AWA" 'https://cdn.jsdelivr.net/gh/TG-Twilight/AWAvenue-Ads-Rule@main/Filters/AWAvenue-Ads-Rule-Mosdns_v5-No.Unwelcome.txt'
fetch youtubelist.txt youtube "$YT" 'https://cdn.jsdelivr.net/gh/kboghdady/youTube_ads_4_pi-hole@master/youtubelist.txt'
for f in awavenue.txt youtubelist.txt; do
  if [ -f "$WORK/$f" ]; then
    # noclobber prevents replacing a file created by another process.
    (set -C; cat "$WORK/$f" > "$DIR/$f")
    chmod 644 "$DIR/$f"
  fi
  wc -l "$DIR/$f"
done
log '准备完成；请在 MosDNS LuCI 广告规则列表引用两个文件，再保存应用。未修改 UCI 或重启服务。'
