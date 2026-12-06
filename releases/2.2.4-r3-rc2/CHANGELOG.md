# 2.2.4-r3-rc2 / LuCI Rules 兼容修复候选版

- 修复 RC1 对 MosDNS LuCI Rules 页面格式的假设：兼容 sbwml luci-app-mosdns 1.7.14-r1 的压缩/单行 JavaScript，不依赖缩进与空格。
- 保留现有 MosDNS → Rules 页面，只增加「自定义国内域名」标签；不新增菜单、控制器或路由。
- 以结构锚点唯一匹配 rules 数组、保存逻辑和删除逻辑；任何一处无法唯一识别都在写入前停止。
- 修复自定义域名页面调用链：主程序增加 `custom-local` dispatcher，统一持有原有 MosDNS 更新锁，再调用事务 helper；与 CLI 文档一致。
- ACL 仅补充 TGEEK 主程序执行权限及固定暂存文件写权限；保留现有 `/etc/mosdns/rule/*` 读写授权，不扩大到整个 `/tmp`。
- 保存失败会将错误继续抛给 LuCI，避免页面误判保存成功；自动事务失败仍由 helper 恢复自定义文件和运行配置。
- 增加压缩版 Rules 页面、原格式页面、ACL 通配权限、核心 dispatcher、JS 语法及幂等回退测试。
- 仍为 RC 候选版；未在真实浏览器执行 LuCI 保存/回退，也未完成设备重启与 LAN 客户端验收。

---

# 2.2.4-r3-rc1 / 自定义国内域名管理候选修复版

基于现有 2.2.4-r2 源码，保留既有 DNS 接入模式与主分流逻辑。

- 在现有 sbwml MosDNS「Rules」页面增加 TGEEK Custom China DNS 标签页；不新增 LuCI 菜单、控制器或独立插件。
- 继续使用 `/etc/mosdns/rule/tgeek-force-local-custom.txt`，支持 `domain:`、`full:` 和纯域名默认 domain 匹配。
- 自定义规则与 geodata 管理区块分离；官方规则更新不覆盖用户文件，删除自定义规则后不在旧 whitelist 管理区块中残留。
- 移除 RC2 生成器对 `epsonconnect.com` 的硬编码追加；保留设备现有自定义文件中的该域名，用户可自行删除。
- 增加自定义规则格式/数量预检、原子写入、MosDNS 重启验证、上游与主流程一致性检查、Nikki/DHCP/MosDNS 配置哈希保护、DNS 接入预检及原广告拦截样本复核。
- 自动验证失败回退；增加独立自定义域名备份目录、CLI status/rollback 和 LuCI 手动回退按钮。
- 对现有 MosDNS Rules JS 与 ACL 做受控、幂等的最小补丁；备份原文件并校验哈希后才允许回退。
- 保留 r2 已有的 TGEEK DNS 接入状态页（如已安装），不新增菜单也不主动删除既有页面。
- 不修改 Nikki 1053/Fake-IP/代理 DNS、MosDNS 国内外上游、DHCP、防火墙或 OpenWrt 网络配置。
- 状态：Linux 模拟测试通过；尚未在真实 OpenWrt 24.10.x / 25.x 与 LuCI 页面实机验收，仍为 RC 候选。
