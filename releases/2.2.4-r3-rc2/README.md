# TGEEK MosDNS 2.2.4-r3-rc2（自定义国内域名管理候选修复版）

**候选版：不要直接在生产设备上升级。先运行只读预检，并在备用设备验证。** 本包以仓库现有 2.2.4-r2 代码为基础，保留 A/B/C DNS 接入模式，只增加现有 MosDNS Rules 页内的自定义国内域名管理，并补齐规则事务和 LuCI 覆盖回退。已在 Linux 模拟环境进行语法、结构、自动回滚和单元测试；未在真实 OpenWrt 24.10.x / 25.x、真实 LuCI 页面或生产 DNS 上游进行安装验收。正式稳定版须待实机验证后发布。

## 1. 三种模式

| 模式 | MosDNS | dnsmasq | Nikki DIRECT | 普通终端 |
|---|---|---|---|---|
| A 传统转发 | 5335 main_sequence | 53，唯一普通上游 127.0.0.1#5335，noresolv=1 | 保留，或明确选择国内外部 DNS | 路由器 LAN IP:53 |
| B 独立上游 | 53 main_sequence | 0，保留 DHCP | 独立运营商、阿里、腾讯 DNS | 同上 |
| C 国内专用入口 | 53 main_sequence + 127.0.0.1:5335 仅 forward_local | 0，保留 DHCP | 可手动或明确授权自动指向 127.0.0.1:5335 | 同上 |

新设备建议 A；已运行设备保持检测到的健康模式。Auto **不改变配置**，不会将 B/C 强制变为 A。已有不一致配置不自动猜测修复；仅显式指定模式并使用 `--repair` 才尝试迁移。非标准主端口、自定义生成器、多个 dnsmasq 实例、未知端口占用均停止。没有安装 Nikki 不自动安装；其 1053（或用户已有端口）、Fake-IP、代理 DNS、代理节点保持原样。

B 模式的 DIRECT 不走 MosDNS 广告/Apple 规则；C 的 5335 也仅走 `forward_local`，不执行完整主流程。C 的 5335 **不能**作为 A 的普通终端上游。普通终端永远使用路由器 DNS 53。`dnsmasq port=0` 不关闭 DHCP。A 保留 dnsmasq 本地名称解析；B/C 不保证 DHCP 主机名可由 MosDNS 解析，需另行确认 hosts 等机制。

## 2. 前置条件与备份

- OpenWrt 24.10.x / 25.x 目标版本，已正确安装并启动 sbwml MosDNS v5，UCI 自动生成 `/var/etc/mosdns.json`。本包不是 MosDNS 核心安装包。
- 需要 Python 3（标准库 socket/ipaddress/json 等）、BusyBox、uci、jsonfilter、netstat、ubus、nslookup、curl 或 wget、sha256sum。Nikki 运行时需 Mike Farah yq v4，用于结构化检查 DNS；不自动安装依赖。先在网络正常时通过 LuCI 安装适配的依赖。
- 使用本地 LAN SSH，不通过 WAN 或正在修改的代理链路。先在 LuCI 系统备份页面下载全量备份；本包备份可能含凭据，不公开分享。
- 未提交的 UCI 变化须先保存或撤销。不要并行执行 LuCI 修改、规则更新、模式迁移或其他服务配置。
- A 模式要求无额外 dnsmasq 外部上游/未知 include；不覆盖自定义转发。原生本地 DNS 劫持和 TGEEK DNS Guard（旧版仅支持 MosDNS 53）可能绕过 A 的 dnsmasq，预检会拒绝不兼容状态；需要先按原有文档人工调整。补丁不主动增加、删除 WAN 防火墙、OAF、VLAN 或 DNS Guard 规则。MosDNS 原生服务重启可能按现有开关重建其自身的 DNS 劫持规则。

## 3. 全新安装 / 旧版统一升级

上传本压缩包到 `/tmp`，执行：

```sh
cd /tmp
tar -xzf TGEEK-MosDNS-2.2.4-r3-rc2.tar.gz
cd TGEEK-MosDNS-2.2.4-r3-rc2
sha256sum -c SHA256SUMS
sh setup.sh preflight
```

只有预检通过、模式符合预期时才执行：

```sh
sh setup.sh
```

`install.sh`、`upgrade.sh` 均转入同一安装入口。可识别的旧 TGEEK 主程序或生成器标记统一升级，不要求逐版本升级；未知同名文件拒绝覆盖。新装需已配置健康的 A/B/C 模式。安装默认不切换端口、不改 Nikki DIRECT 配置。基础规则更新沿用 2.2.3-r1 的可信名单、Apple 开关集成和规则事务；可能需要联网下载规则及重启 MosDNS。安装后广告更新器独立安装，扩展广告文件准备/规则引用仍按第 7 节处理。已有运行配置不一致时，安装器停止，不自动安装到未知状态。

**TGEEK 当前已恢复正常的 B 模式**，应首先确认 MosDNS 53、dnsmasq 0、Mihomo 1053，旧 5335 不被占用，DIRECT 为独立 DNS。升级不应改变这些端口。

## 4. 只读检查与显式切换

尚未安装管理器也可在解压目录调用：

```sh
python3 ./tgeek-mosdns-ports status
python3 ./tgeek-mosdns-ports preflight
```

安装后使用：

```sh
tgeek-mosdns-ports status
tgeek-mosdns-ports preflight
tgeek-mosdns-ports apply auto
```

`apply auto` 只执行检测；不写端口。模式切换是独立的事务，以下为互斥示例，**只选一条符合目标的命令**：

```sh
# A：dnsmasq 53 转发到 MosDNS 5335 完整主流程
tgeek-mosdns-ports apply A
# B：MosDNS 53，dnsmasq 0，原 DIRECT 不变
tgeek-mosdns-ports apply B
# C：增加 MosDNS 5335 国内专用入口；原 DIRECT 不变
tgeek-mosdns-ports apply C
```

如果在尚未安装时需要修复已知模式，可以把上述命令替换为 `python3 ./tgeek-mosdns-ports apply ...`。前提仍是 MosDNS 主入口正常、生成器可识别、目标端口没有未知进程。若当前健康检查不通过但主 DNS 仍可查询，显式 `apply B --repair`（或 A/C）可尝试处理旧 RC1 的 dnsmasq 5335、失配的 DIRECT 监听及原生 redirect 残留。**它不是所有未知损坏情况的万能修复**，失败则恢复开始前的状态；开始前若已坏，回滚不能保证恢复到更早的健康状态。请优先使用已知健康的系统备份恢复。

### 可选 Nikki 联动

默认不写 Nikki。仅在用户明确指定时修改 DIRECT 与 follow-policy；如果 Nikki 配置由 UCI 管理，要求唯一启用的 DIRECT nameserver 段；如果采用文件，要求本地 profile 且无未知 YAML 混入，其他情况请手工配置。使用 yq v4 读取实际运行 DNS，并比较除 DIRECT 和 follow-policy 之外的 DNS 字段是否保持一致。切换 B 或从 C 移除 5335 时，如仍指向本机旧 5335，必须先修改 DIRECT 或显式授权联动。

```sh
# B：国内独立上游（用户选定后才覆盖 DIRECT）
tgeek-mosdns-ports apply B --direct external --dns 202.101.172.35 --dns 223.5.5.5 --dns 119.29.29.29
# C：国内专用入口
tgeek-mosdns-ports apply C --direct local
```

联动将 `nikki.mixin.dns_direct_nameserver_follow_policy=0`，使运行中的 `direct-nameserver-follow-policy=false`。不会启用 Nameserver Override，不会覆盖其他 DNS 段。运行时地址不一致则失败回滚。如果不需要自动联动，LuCI Nikki → 混入选项 → DNS 配置 → Direct Nameserver 跟随查询策略，选择禁用；DIRECT 地址按实际 profile / UCI 配置来源调整。

### LuCI

本版不新增菜单项，也不改动 MosDNS 原有菜单结构。安装器只在检测到兼容的 sbwml MosDNS v5 时，对现有 **服务 → MosDNS → Rules** 页面增加一个「自定义国内域名」标签页；不会创建新的控制器、菜单 JSON 或独立 LuCI 插件。已针对你实机提供的 sbwml luci-app-mosdns 1.7.14-r1 压缩版 rules.js（3121 字节、17 行）增加兼容匹配；仍会先做结构唯一性检查，若页面结构不同则预检停止，不会强行覆盖。

若此前 2.2.4-r2 已安装「TGEEK MosDNS」DNS 接入状态页，本版保留该既有页面，不新建也不删除它。原 Rules 页面 JS 和现有 ACL 文件在安装前备份到 `/etc/mosdns/tgeek-luci-backup/`；回退前会检查文件哈希，避免覆盖后续手工修改。该改动只涉及现有 MosDNS LuCI 前端页面及其访问权限，不修改 OpenWrt 网络、DHCP、防火墙或 Nikki 配置。

## 5. 自定义国内域名管理

进入 **服务 → MosDNS → Rules → 自定义国内域名**，在文本框中每行维护一条规则，保存并应用后由 TGEEK 管理器执行事务，不会直接覆盖运行配置。

| 写法 | 匹配范围 |
|---|---|
| `domain:example.com` | example.com 及其子域名 |
| `full:host.example.com` | 仅完整匹配该域名 |
| `example.com` | 等同于 `domain:example.com` |
| `# 注释` | 注释行，不参与匹配 |

用户规则持久保存在 `/etc/mosdns/rule/tgeek-force-local-custom.txt`。原有规则（例如你当前文件里的 `epsonconnect.com`）会保留；新装时不会再硬编码写入 Epson。官方 geosite/白名单更新不会覆盖该文件。升级时 TGEEK 管理的 geodata 区块会与自定义列表分离，用户原有 whitelist 管理区块以外的内容保持不变，避免删除自定义域名后仍残留在 geodata 白名单中。

**规则优先级提醒：** 当前 `query_is_tgeek_trusted` 在 Reject/广告规则之前执行。加入此列表的域名会优先走 `forward_local`，也可能优先于 Reject/广告拦截规则。只添加确实需要强制国内解析且应信任的域名；需要拦截的域名不要加入。

保存应用流程：

1. 校验每行的 `domain:` / `full:` 格式、重复项、域名长度及数量；拒绝通配符、URL、IP 和非法域名。
2. 只读预检当前 MosDNS 主流程、国内外上游、Apple 分支、DNS 接入模式及 Nikki 配置状态。
3. 备份自定义规则、合并规则文件和运行 JSON，原子写入用户文件。
4. 仅重启 MosDNS，检查自定义规则确实进入 `tgeek_trusted` 并调用 `forward_local`。
5. 比较重启前后的国内外上游、主流程、Apple 分支、MosDNS/DHCP/Nikki UCI、Nikki profile、init 脚本和现有白名单；再次运行 DNS 接入预检，并复核原本已拦截的广告样本。
6. 任一验证失败，自动恢复原自定义文件并重新生成旧运行配置；回退快照保留供手动恢复。

每次成功应用前的快照保存在 `/etc/mosdns/tgeek-custom-local-backup/`。LuCI 页面提供「Restore previous version」按钮；也可从 LAN SSH 执行：

```sh
/usr/bin/tgeek-mosdns custom-local status
/usr/bin/tgeek-mosdns custom-local rollback
```

如需命令行添加规则：

```sh
cat > /tmp/tgeek-mosdns-custom-local.stage <<'EOF'
domain:example.com
full:host.example.net
EOF
/usr/bin/tgeek-mosdns custom-local apply /tmp/tgeek-mosdns-custom-local.stage
```

`apply` 会自动删除暂存文件。LuCI 页面扩展自身如需回退，可执行：

```sh
python3 /usr/libexec/tgeek-mosdns-luci-integration.py rollback
```

整个 2.2.4-r3-rc2 核心升级如需回退，使用 `/usr/bin/tgeek-mosdns rollback last`；这与自定义域名回退是两套独立快照。不要混用。

## 6. 事务、校验与回滚

模式管理器检查真实 TCP/UDP 监听归属、UCI、运行 JSON 的 main_sequence / forward_local 入口、国内外上游、A 的 dnsmasq 生成配置及本机 LAN IP 查询。C 验证 5335 精确为一对 TCP/UDP 本机监听器。B/C 不允许 dnsmasq 占用 5335。Nikki 运行时检查实际 DNS 监听及 TCP/UDP 查询；不安装 Nikki 时跳过。DNS 返回正常 IP 仅说明解析成功，不能证明实际上游和 WAN 流向。

显式迁移先备份 MosDNS init、UCI、运行 JSON、dnsmasq UCI、Nikki UCI（联动本地 profile 时也备份 profile）、原生 redirect.lock、cron 及缓存。保存至 `/etc/mosdns/tgeek-layout-backup/时间-PID`，并使用与旧规则更新器相同的锁。预检后先写入临时事务配置，再重启服务验证。OpenWrt 服务必须读取新的持久 UCI 才能重启，因此实际 UCI commit 是**临时提交**，通过验证后才标记事务成功；失败、可捕获信号时恢复备份及原服务状态。断电、SIGKILL、并发外部写入等不能保证自动回滚。备份目录保留用于手动恢复。

```sh
# 指定自己的完整备份路径，不能照抄占位符
# tgeek-mosdns-ports rollback --backup /etc/mosdns/tgeek-layout-backup/<时间-PID>
```

规则更新与模式迁移使用不同备份，旧主程序的 `rollback last`/`initial` 是规则事务回退，不等同于模式回滚。先核对对应目录和创建日期，避免覆盖近期用户改动。旧备份可能缺少三方文件，不能作为完整模式回滚。

## 7. 规则、启动与维护

保留 2.2.3-r1 规则模块：可信域名、白名单、黑名单、灰名单、DDNS、广告拦截、Apple 优化、基础每周更新、AWA/YouTube 广告更新 2.0.6。当前 TGEEK 已知主流程为统计/hosts → 缓存（排除 DDNS/拒绝/广告/local_ptr）→ redirect → DDNS → TGEEK Trusted → Reject → Apple（失败 reject 2）→ whitelist → greylist → 国内 → 国外 → fallback；以当前生成配置为准，具体子序列需要核对。基础增强保留用户上游，不改为写死的阿里/腾讯 DNS；规则更新不会主动切换模式。广告更新器的 Nikki 广告联动是独立功能，不等于 DIRECT 联动。

```sh
/usr/bin/tgeek-mosdns status
/usr/bin/tgeek-mosdns audit
/usr/bin/tgeek-mosdns verify
/usr/bin/tgeek-mosdns apple-status
/usr/bin/tgeek-mosdns update
sh verify.sh --refs
```

缺少扩展广告文件时先执行 `sh prepare-ads-rules.sh`，按旧版 README 核对 LuCI 自定义广告源的 `file://` 引用，再执行 `/usr/bin/update-awa-mosdns-rule.sh update`。不确定广告规则优先级时以生成 JSON 的 `main_sequence` 和子序列为依据。包内 `README-2.2.3-reference.md` 是历史说明，**其端口/安装步骤已由本文替代**；可参考规则准备、维护、DNS Guard 的具体使用约束。

LuCI 系统 → 启动项：已有正常服务保持原有开机启动策略；新设备根据需要启用 `mosdns`、`dnsmasq`、`cron`，使用 Nikki 时才启用 Nikki。`dnsmasq` 必须保持运行以提供 DHCP，即使 port=0。检查计划任务避免重复：

```sh
/etc/init.d/mosdns status
/etc/init.d/dnsmasq status
/etc/init.d/nikki status
crontab -l | grep -Ei 'mosdns|awa|nikki'
```

基础规则更新与广告规则更新共享互斥锁。不要同时运行。广告更新时间沿用原更新器，不强制修改用户现有任务。

## 8. 实机验收（必做）

1. 本机：`tgeek-mosdns-ports preflight`；检查每种模式监听归属和主/专用入口结构。
2. LAN 客户端：查询路由器 IPv4 DNS 53，验证百度、Google、Apple、DDNS、广告，检查 IPv6 RA/DNS 与 AAAA；Mac 可用 `dig @<路由器IP> www.baidu.com A` 等，TCP 使用 `+tcp`。
3. 测试 DHCP 续租与普通终端访问；A 同时检查本地域名解析。B/C 需验证内网名称是否需要 hosts 适配。
4. Nikki：检查 DIRECT 真实连接和代理连接，核对实际出站接口/上游。直连 IP 的 SSH 失败不等同 DNS 问题；OAF 应用过滤需独立检查，本补丁不修改 OAF。
5. 检查开机重启、规则更新后端口是否仍正确；在备用机验证故障注入与回滚。
6. 全部通过后才考虑将候选版本作为生产稳定版。

## 9. 当前限制

未进行真实 OpenWrt 或 LuCI 网页运行测试；不证明三个模式在所有固件都能切换，也不证明所有旧版残留能自动清理。检测复杂 dnsmasq 多实例、未知生成器、非标准端口时停止。IPv6 传输、AAAA、真实 WAN 上游与 DHCP 客户端必须实机验收。Python3/yq 依赖需预先安装。本包不自动安装原版 MosDNS 或修复 OAF/防火墙。r2 已有的 DNS 接入模式状态页仍为只读；本版新增的自定义域名标签页提供保存应用与上一版回退，不提供 A/B/C 模式的网页切换。
