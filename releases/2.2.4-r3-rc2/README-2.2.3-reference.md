# TGEEK MosDNS 2.2.3-r1 安装与使用手册

适用于已安装 **sbwml MosDNS v5**、通过 LuCI/UCI 生成 `/var/etc/mosdns.json` 的 OpenWrt。主程序版本为 **2.2.3**，本次集成修订为 **r1**，随包广告更新器为 **2.0.6**。

| 设备现状 | 使用入口 | 安装结果 |
|---|---|---|
| 新设备，原版 MosDNS 已正常运行，尚无 TGEEK 主程序 | `sh install.sh` | 安装主程序和广告更新器，首次打开 Apple 优化 |
| 已安装 TGEEK 2.2.2，包括已应用兼容的 Apple 独立补丁 | `sh upgrade.sh` | 迁移到集成版，首次迁移打开 Apple 优化 |
| 已安装早期 TGEEK 2.2.3 | `sh upgrade.sh` | 安装 r1 修订；用 `apple-status` 确认实际生效 |
| 已安装本修订，仅需更新域名规则 | `/usr/bin/tgeek-mosdns update` | 更新规则，保留之后在 LuCI 选择的 Apple 开关 |

**顺序建议**：先让原版 MosDNS 正常解析，再安装或升级。看到 Apple 验证通过后，需要 Nikki 的设备继续启用本机国内入口。已有广告或 DNS Guard 的设备最后复查原功能。

## 1. 安装前准备与服务自启

**新设备**先在 LuCI 的软件包页面安装适配本机固件的 MosDNS v5 和对应 LuCI 应用。在 MosDNS 页面启用服务，选择 UCI 生成的运行配置，按本地线路设置国内和国外上游并保存应用。已有设备可直接核对当前状态。

在 LuCI「系统 → 启动项」启用 `mosdns` 和 `cron` 的开机启动；仅对当前未运行的服务点「启动」。使用 Nikki 的设备同样检查 `nikki`。SSH 等效操作如下：

```sh
/etc/init.d/mosdns enable
/etc/init.d/mosdns running || /etc/init.d/mosdns start
/etc/init.d/cron enable
/etc/init.d/cron running || /etc/init.d/cron start
/etc/init.d/mosdns status
```

启用启动项后，再检查配置和一次真实查询。下面以 MosDNS 已占用本机 53 端口为例；使用其他端口的设备应按实际端口测试。需要启用 DNS Guard 的设备必须使用 53。

```sh
uci -q get mosdns.config.configfile
uci -q get mosdns.config.listen_port
netstat -lnptu | grep ':53[[:space:]]'
nslookup -type=A baidu.com 127.0.0.1
```

**可以继续的标志**：配置路径为 `/var/etc/mosdns.json`，监听端口由 MosDNS 提供，本机查询能返回正常 IPv4 地址。新设备如已有 dnsmasq 占用 53，先在 LuCI 理顺 DNS 入口并保留 DHCP 服务。基础脚本需要在路由器上联网下载规则。

升级前可在 LuCI「系统 → 备份/升级」下载配置备份。升级过程中会重启 MosDNS，建议从 LAN 操作，并先保存 LuCI 中未提交的更改。

## 2. 上传、解压和安装

将 **TGEEK-MosDNS-2.2.3-r1-installfix.tar.gz** 上传至路由器 `/tmp`，然后执行：

```sh
cd /tmp && tar -xzf TGEEK-MosDNS-2.2.3-r1-installfix.tar.gz &&
cd TGEEK-MosDNS-2.2.3-r1-installfix && sha256sum -c SHA256SUMS
```

校验每项均为 `OK` 后执行统一入口：

```sh
sh setup.sh
```

旧入口 install.sh、upgrade.sh 同样执行自动识别。未安装、零字节残留、已识别的早期 TGEEK 脚本和当前版本分别处理。旧脚本即使没有 VERSION 字段，也会在识别归属后进入结构预检。若提示不兼容，请保留原文件并提供完整预检输出。

- **全新安装**会预检原生生成器、安装基础分流和广告更新器。两套扩展广告文件已引用且非空时会执行广告更新；新设备看到「基础安装成功」并提示补齐广告规则时，按第 5 节继续。
- **覆盖升级**支持识别出的 TGEEK 旧脚本和 2.2.x 至 2.2.3，实际可迁移性由预检和事务验收决定。升级保留已配置的国内外上游，并安装随包的广告更新器。2.2.2 用户直接升级即可。已用过 Apple 独立补丁的设备，升级后使用集成版的管理与回滚命令。
- 现网如果装过另一个「国内默认兜底」补丁，先核对实际主链。本包沿用原机既有普通分流策略；TIJIWrt 原 2.2.2 使用国外兜底。安装器提示生成器结构不匹配时，保留输出并停止。

安装完成后，程序位于 `/usr/bin`，重启设备后仍可使用。需要再次执行包内的 `verify.sh` 或 `prepare-ads-rules.sh` 时，如 `/tmp` 已清空，应重新上传和解压。

## 3. 基础验收与 Apple 优化

```sh
/etc/init.d/mosdns status
/usr/bin/tgeek-mosdns status
/usr/bin/tgeek-mosdns apple-status
/usr/bin/update-awa-mosdns-rule.sh --version
```

首次安装或迁移，应看到 **Apple 集成修订 r1**、**PASS Apple 优化=1** 及更新器版本 **2.0.6**。TGEEK 主程序由命令和 cron 调用，实际提供 DNS 的常驻服务是 `mosdns`。

| LuCI 中的 Apple 优化 | 对客户端查询的影响 |
|---|---|
| 开启 | 经过原有 hosts、缓存、可信规则和广告处理后，命中 `geosite_apple` 的查询进入本机国内上游 `forward_local`。采用国内上游提供的有效回答，国内解析失败时终止该次 Apple 查询 |
| 关闭 | 跳过专用 Apple 分支；普通国内白名单、地理域名规则和原有兜底继续工作 |

在 **LuCI → MosDNS** 切换「Apple 优化」，保存并应用，再运行 `apple-status` 核对运行中的配置。在原先较慢的终端复测 App Store 下载和 Apple 账户中心。`PASS` 表示分支已加载；真实下载速度还取决于 CDN、业务出口及线路。

## 4. 可选：Nikki 的 DIRECT 复用 MosDNS 国内上游

适用于 Nikki 和 MosDNS 在**同一台 OpenWrt** 上运行。LAN 客户端继续使用原 DNS 端口。新入口只监听本机 `127.0.0.1:5335`，支持 UDP/TCP，仅执行 `forward_local`。它适合 Nikki 已判定直连、需要解析真实地址的域名。

**第一步，在路由器启用并测试专用入口。**

```sh
/usr/bin/tgeek-mosdns direct-dns enable &&
/usr/bin/tgeek-mosdns direct-dns status &&
nslookup -type=A baidu.com 127.0.0.1:5335
```

该操作会检查端口占用及国内上游，保存持久开关并重启 MosDNS。看到 **PASS 127.0.0.1:5335** 后再改 Nikki。各设备沿用各自的国内上游；请核对上游不会转回本机 53、5335 或 Nikki 1053。

**第二步，在 Nikki 的 LuCI 持久设置中修改「直连 DNS」。** 先记下原来的直连服务器，将列表替换成一条 `udp://127.0.0.1:5335`，保持「直连 DNS 遵循策略」关闭，然后保存并应用。使用 YAML 的设备合并以下两个字段到已有 `dns` 段：

```yaml
dns:
  direct-nameserver:
    - udp://127.0.0.1:5335
  direct-nameserver-follow-policy: false
```

Nikki 自动生成的 `/etc/nikki/run/config.yaml` 用于核对生效结果。保留已有 `nameserver`、`fallback` 和 `proxy-server-nameserver`。如果 Nikki 尚未启动，确认配置可用后执行：

```sh
/etc/init.d/nikki enable
/etc/init.d/nikki running || /etc/init.d/nikki start
/etc/init.d/nikki status
```

**第三步，用真实连接验收。** 在 Nikki 面板确认测试连接最终命中 `DIRECT`。若路由器已装 tcpdump，执行 `tcpdump -ni lo port 5335`，再打开一个未缓存的直连域名。观察到同一域名的查询，才能确认 Nikki 已实际使用入口。若客户端已经自行解析且 Nikki 手上只有 IP，可能不会产生新的 DNS 查询。代理域名的 DNS 出口还需按实际代理规则单独核验。

**撤销顺序**：先在 Nikki 恢复以前的直连 DNS，保存并应用，再运行 `/usr/bin/tgeek-mosdns direct-dns disable`。日常重启无需再次执行 enable。

## 5. 广告拦截与可选扩展

已有设备先在解压目录执行 `sh verify.sh --refs`。两套文件已引用且非空时可直接更新。全新设备按下面的顺序配置：

1. 在解压目录运行 `sh prepare-ads-rules.sh`，准备缺少的规则文件。
2. 在 LuCI 的 MosDNS 广告过滤设置中启用过滤，保留已有规则，添加下列两条文件路径，保存并应用。
   - `/etc/mosdns/rule/awavenue.txt`
   - `/etc/mosdns/rule/youtubelist.txt`
3. 在解压目录运行以下命令，检查实际引用、更新规则并验收。

```sh
sh verify.sh --refs &&
/usr/bin/update-awa-mosdns-rule.sh update &&
sh verify.sh
```

`verify.sh` 同时检查广告样本和已启用的 Guard。可用 `nslookup -type=A ad.doubleclick.net 127.0.0.1` 与 `nslookup -type=AAAA ad.doubleclick.net 127.0.0.1` 检查广告样本的双栈响应，预期分别为 `0.0.0.0`、`::`。发现特定 Googlevideo 主机误拦时，可把准确主机名加入 `/etc/mosdns/rule/tgeek-youtube-exclude.txt` 后更新规则。

| 可选功能 | 启用与验收 | 边界 |
|---|---|---|
| Nikki 广告规则联动 | 广告规则验证正常后运行 `/usr/bin/update-awa-mosdns-rule.sh nikki-enable`，然后运行同一程序的 `nikki-status` | 需要正在运行的 Nikki、兼容 UCI 混入、yq、timeout 及可用控制接口。首次启用会重启 Nikki。关闭使用 `nikki-disable`。这项功能与 DIRECT 国内入口独立 |
| DNS Guard | 先运行 `/usr/bin/tgeek-mosdns dns-guard status`。需要接管 LAN 转发的传统 DNS 时，运行同一程序的 `dns-guard enable`、`dns-guard verify`，并从 LAN 客户端测试和检查 `dns-guard stats` | 需要 firewall4、MosDNS 监听 TCP/UDP 53、广告基线通过；安装器会检查 MosDNS 原生重定向及 Nikki DNS 劫持冲突。覆盖 LAN 转发的传统 53 流量，不覆盖 DoH/DoT |

## 6. 开机、定时更新与日常维护

在 LuCI「系统 → 启动项」核对 MosDNS、cron，以及实际使用的 Nikki 已设为开机启动。在「系统 → 计划任务」核对时间。**服务开机启动**与**定时下载规则**分别管理。r1 设置每周基础规则更新，未新增开机下载任务；已有自行配置的开机任务按原配置检查。

| 任务 | 安排 | 查看结果 |
|---|---|---|
| 基础域名规则 | 安装器设置每周日 04:17，按路由器本地时间执行 | `cat /tmp/tgeek-mosdns-update.log` |
| 广告规则 | 保留已有任务；需要每天 03:00 自动运行时，在 LuCI 计划任务中添加下面一行 | `tail -n 40 /var/log/awa-mosdns-update.log` |
| Apple / DIRECT | 使用原生 MosDNS 启动流程恢复持久设置 | `/usr/bin/tgeek-mosdns apple-status`、`/usr/bin/tgeek-mosdns direct-dns status` |

可选的广告更新计划任务（先用 `crontab -l` 核对，同一任务保留一条）：

```cron
0 3 * * * /usr/bin/update-awa-mosdns-rule.sh update >>/tmp/awa-mosdns-update.log 2>&1
```

日常命令独立使用：

```sh
/usr/bin/tgeek-mosdns audit
/usr/bin/tgeek-mosdns update
/usr/bin/update-awa-mosdns-rule.sh update
/usr/bin/tgeek-mosdns verify
```

多台部署建议先在一台完成安装、客户端直连与代理测试，并在下次正常重启后复查服务、Apple 开关及已启用的 5335。确认无误后再在其他设备重复对应流程。

## 7. 故障定位与回滚

| 现象 | 先查什么 |
|---|---|
| 预检提示运行模式或生成器不匹配 | 查看 `uci -q get mosdns.config.configfile`、`/etc/init.d/mosdns status` 和终端完整报错。已有 2.2.2 设备可在解压目录单独运行 `sh tgeek-mosdns-v2.2.3-stable.sh dry-run` |
| 5335 被占用、验证未通过 | 运行 `netstat -lnptu | grep ':5335[[:space:]]'`，核对实际占用和 `forward_local`。Nikki 保持原直连 DNS，直到专用入口通过测试 |
| `apple-status` 通过但 App Store 仍慢 | 记录实际下载主机、目标 IP、Nikki 命中规则和最终出口。Apple 域名集可能未覆盖第三方 CDN |
| 广告引用缺失或个别样本失败 | 先运行 `sh verify.sh --refs`，再查看规则文件及白名单。用 `apple-status` 单独核对 Apple，不必因扩展广告未配置重复安装 |
| 更新提示已有任务运行 | 查看 `ps w` 与规则更新日志，等待正在运行的任务完成。升级输出若提示恢复未完成，应保存原始日志和事务备份 |

**回滚前**先解除 Nikki 对 5335 的依赖。如已启用 DNS Guard，先执行 `/usr/bin/tgeek-mosdns dns-guard disable`。备份在 `/etc/mosdns/tgeek-v22-safe-backup/`。回滚可能恢复快照中的 MosDNS 配置、白名单、主程序及计划任务。

| 目的 | 命令 |
|---|---|
| 恢复最近一次基础变更前的快照 | `/usr/bin/tgeek-mosdns rollback last` |
| 恢复最初安装基础增强前的快照 | `/usr/bin/tgeek-mosdns rollback initial` |

选择与目标匹配的一项。最近快照会随后续基础更新变化，`last` 并不固定代表 2.2.2。广告更新器及 Nikki 广告规则单独管理。恢复后重新检查 MosDNS 服务、普通域名解析、Nikki 直连 DNS 和 `crontab -l`。
