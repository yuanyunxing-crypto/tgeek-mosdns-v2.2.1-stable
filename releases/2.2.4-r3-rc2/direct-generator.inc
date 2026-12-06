    # TGEEK-DIRECT-DNS-R1
    if [ "$(uci -q get mosdns.config.tgeek_direct_dns || echo 0)" = 1 ]; then
        json_add_object
        json_add_string "tag" "tgeek_direct_local"
        json_add_string "type" "sequence"
        json_add_array "args"
        json_add_object
        json_add_string "exec" '$forward_local'
        json_close_object
        json_close_array
        json_close_object
        local tgeek_transport
        for tgeek_transport in udp tcp; do
            json_add_object
            json_add_string "tag" "tgeek_direct_${tgeek_transport}"
            json_add_string "type" "${tgeek_transport}_server"
            json_add_object "args"
            json_add_string "entry" "tgeek_direct_local"
            json_add_string "listen" "127.0.0.1:5335"
            json_close_object
            json_close_object
        done
    fi
