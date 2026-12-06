local sys = require "luci.sys"
local m = SimpleForm("tgeek_dns_ports", "TGEEK MosDNS - DNS 接入模式", "自动识别仅检测，不改变端口；切换模式须单独运行 CLI 事务。")
m.submit = false
m.reset = false
local s=m:section(SimpleSection)
local st=s:option(DummyValue,"_status","实际监听及模式")
st.rawhtml=false
st.cfgvalue=function() return sys.exec("/usr/bin/tgeek-mosdns-ports status 2>&1") end
local opt=s:option(DummyValue,"_modes","可选模式")
opt.rawhtml=false
opt.cfgvalue=function() return "A：dnsmasq 53 → MosDNS 5335 主分流；B：MosDNS 53、dnsmasq 0、独立 DIRECT 上游；C：MosDNS 53 + 5335 国内专用、dnsmasq 0。" end
local how=s:option(DummyValue,"_apply","切换命令（LAN SSH）")
how.rawhtml=false
how.cfgvalue=function() return "先执行 tgeek-mosdns-ports preflight；再执行 tgeek-mosdns-ports apply A|B|C。Nikki 联动默认关闭；详见 README。" end
return m
