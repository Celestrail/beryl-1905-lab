#!/system/bin/sh
# Live test: put the phone Ethernet (pc0) on the switch subnet 192.168.8.0/24
IP_IF=pc0
PHONE_IP=192.168.8.182/24
GW=192.168.8.1
echo "== before =="
ip -4 -o addr show dev "$IP_IF"
echo "== configure =="
ip link set "$IP_IF" up
# drop old /30 address if present
ip -4 -o addr show dev "$IP_IF" | grep -q 'inet 10\.253\.94\.2/30 ' && ip -4 addr del 10.253.94.2/30 dev "$IP_IF"
# add switch-subnet address
ip -4 -o addr show dev "$IP_IF" | grep -q "inet $PHONE_IP " || ip -4 addr add "$PHONE_IP" dev "$IP_IF"
# default route + local rule so it can reach internet when wifi is off
ip route show | grep -q "default via $GW dev $IP_IF" || ip route add default via "$GW" dev "$IP_IF" metric 100
# drop the old /30 scope rule if present
ip rule show | grep -q "12000:.*to 10\.253\.94\.0/30" && ip rule del pref 12000
echo "== after =="
ip -4 -o addr show dev "$IP_IF"
ip route
ip rule
