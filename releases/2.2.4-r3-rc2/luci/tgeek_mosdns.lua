module("luci.controller.tgeek_mosdns", package.seeall)

local fs = require "nixio.fs"

function index()
    if not fs.access("/usr/bin/tgeek-mosdns") then
        return
    end

    local page = entry({"admin", "services", "tgeek-mosdns"}, cbi("tgeek_mosdns/ports"), _("TGEEK MosDNS"), 88)
    page.dependent = false
end
