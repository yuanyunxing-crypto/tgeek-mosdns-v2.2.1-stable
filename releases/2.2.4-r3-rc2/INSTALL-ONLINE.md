# TGEEK MosDNS 2.2.4-r3-rc2 在线安装

**RC 候选版，待 OpenWrt 实机验收。** 适用于已正常运行 sbwml MosDNS v5 的 OpenWrt 24.10.x / 25.x。先在备用设备上通过 LAN SSH 验证。依赖、A/B/C 模式与备份细节见[原包 README](README.md)。

## 下载、完整性校验和只读预检

在 OpenWrt 的 root shell 中执行。下载及解包使用新的临时目录，任何一步失败都会停止这组命令。

```sh
pkg=TGEEK-MosDNS-2.2.4-r3-rc2
base='https://raw.githubusercontent.com/yuanyunxing-crypto/tgeek-mosdns-v2.2.1-stable/main/releases/2.2.4-r3-rc2'
workdir="$(mktemp -d /tmp/tgeek-mosdns-rc2.XXXXXX)" &&
cd "$workdir" &&
wget -O "$pkg.tar.gz" "$base/$pkg.tar.gz" &&
wget -O "$pkg.tar.gz.sha256" "$base/$pkg.tar.gz.sha256" &&
sha256sum -c "$pkg.tar.gz.sha256" &&
tar -xzf "$pkg.tar.gz" &&
cd "$pkg" &&
sha256sum -c SHA256SUMS &&
sh setup.sh preflight
```

发布包 SHA256 为 `1f382ae5db7dd0c18d22bd43b17bf3982003a0225a3b7e1a25755c814a0b604a`，由原始压缩包重新计算；包内文件另用原包的 `SHA256SUMS` 校验。若已安装 LuCI MosDNS，确认预检输出 Rules 页面和 ACL 结构兼容。现有 TGEEK B 模式应显示 MosDNS 53、dnsmasq 0，Nikki DNS 1053 的 TCP/UDP 查询通过。若预检报错、LuCI 兼容检查缺失或现有模式与预期不符，先停止。

## 单独执行安装或升级

预检通过后，先从 LuCI 系统备份页导出备份并保存到电脑。在同一个 root shell 和已经校验的解包目录中，单独运行以下命令。

```sh
cd "$workdir/$pkg" && sh setup.sh
```

## 安装后验收

```sh
grep '^VERSION=' /usr/bin/tgeek-mosdns
/usr/bin/tgeek-mosdns-ports status
/usr/bin/tgeek-mosdns-ports preflight
/usr/bin/tgeek-mosdns verify
/usr/bin/tgeek-mosdns custom-local status
/etc/init.d/dnsmasq status
```

- 在现有 MosDNS → Rules 打开「自定义国内域名」，在备用机验证保存、应用和恢复上一版，并核对运行规则确实命中 `forward_local`。
- 从 LAN 客户端查询路由器 DNS 53。以 TGEEK 的 B 模式 LAN 地址为例，执行 `dig @192.168.2.1 www.baidu.com A` 和 `dig @192.168.2.1 www.google.com A +tcp`，再交换 UDP/TCP 验证。按部署继续检查 AAAA、IPv6 DNS、Apple、DDNS 和广告样本。
- 在 LAN 客户端续租 DHCP 并验证网络访问和内网名称解析。开启 Nikki 时检查 Fake-IP、DIRECT 和代理连接，核对实际上游和出站接口。备用机重启后重复关键检查。

## 回退

按故障范围选择一个对应快照，核对备份时间后执行对应命令。

| 回退范围 | 命令 |
|---|---|
| 仅恢复上一版自定义域名 | `/usr/bin/tgeek-mosdns custom-local rollback` |
| 仅恢复原 LuCI Rules 页面和 ACL | `python3 /usr/libexec/tgeek-mosdns-luci-integration.py rollback` |
| 恢复上次核心安装或升级快照 | `/usr/bin/tgeek-mosdns rollback last` |

回退后检查 MosDNS、dnsmasq、Nikki 服务状态，并从 LAN 重跑 DNS 与 DHCP 验收。完整功能、模式回退和备份路径见[原包 README](README.md)。
