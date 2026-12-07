#!/system/bin/sh
# Live config: pc0 reuses the Wi-Fi address 192.168.8.181/24 (on the switch LAN),
# plus a fallback ip rule so Ethernet traffic still routes when Wi-Fi is off.
# Goal: wifi off = ethernet, same address. Everything (ADB 5555, scrcpy,
# Samba) keeps using 192.168.8.181 no matter which radio is live.
E=pc0
IP=192.168.8.181/24
IPQ="inet 192.168.8.181/24 "
GW=192.168.8.1
OLD=192.168.8.182/24

echo "== before =="
ip -4 -o addr show dev $E
ip route | grep default
# drop 192.168.8.182 if present
ip -4 -o addr show dev $E | grep -q "inet $OLD" && ip -4 addr del $OLD dev $E
# ensure shared address
ip -4 -o addr show dev $E | grep -q "$IPQ" || ip -4 addr add $IP dev $E
ip link set $E up
# default route via gw on pc0 (metric 100)
ip route | grep -q "default via $GW dev $E" || ip route add default via $GW dev $E metric 100
# fallback rule: anything that falls past the wlan-enabled tables uses main (pc0+wlan routes)
ip rule | grep -q "^31000:.*lookup main" || ip rule add pref 31000 lookup main
echo "== after =="
ip -4 -o addr show dev $E
ip route | grep default
ip rule | grep 31000
echo "== done =="
