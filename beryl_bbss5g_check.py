"""Check Beryl's 5GHz backhaul BSS (bbss5g/rax3) state after the earlier 'blacklist' delete.
If the section is gone -> restore from wireless.bak.bbss5g.20261205. Do NOT reload wifi unless required
(a wifid reload would drop the PC's Wi-Fi2 uplink to Beryl and kill SSH/RPC mid-task)."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

def run(name, cmd, t=30):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:300])
    print()

# 1) is the bbss5g section present in uci now?
run("[1] uci bbss5g section", "uci show wireless | grep bbss5g; echo '---full-section---'; uci get wireless.bbss5g 2>/dev/null && for o in ssid disabled hwmode channel wmm country; do v=$(uci -q get wireless.bbss5g.$o); [ -n \"$v\" ] && echo \"  bbss5g.$o=$v\"; done")

# 2) is rax3 up & carrying the backhaul BSS?
run("[2] rax3 / backhaul BSS state", "ip -br link show rax3; iw dev rax3 2>/dev/null | head -8; iw rax3 info 2>/dev/null")

# 3) is the error loop still firing (and since when)?
run("[3] backhaul-BSS error loop status",
    "logread -e 0 | grep -i 'backhaul BSS' | tail -5; "
    "echo '--- i1905d log:'; grep -i 'restore backhaul' /var/log/i1905d.log | tail -3; "
    "echo '--- gl-mesh log:'; ls -t /var/log/gl-mesh* 2>/dev/null | head -3")

# 4) the backup I made when I deleted it
run("[4] backup file", "ls -la /etc/config/wireless.bak.bbss5g.* 2>/dev/null; head -c 400 /etc/config/wireless.bak.bbss5g.20261205 2>/dev/null")

# 5) i1905d actually transmitting on rax3 right now (WiFi half of the hunt)?
import time
run("[5] i1905d TX on rax3 (last 60s of log)", "tail -60 /var/log/i1905d.log | grep -c 'ifname: rax3'; tail -60 /var/log/i1905d.log | grep 'ifname: rax3' | tail -3")

# 6) if bbss5g is MISSING: restore it (section-only, no wifid reload yet)
run("[6] bbss5g present?", "uci -q get wireless.bbss5g.disabled >/dev/null && echo PRESENT || echo MISSING")
rc, out, _ = b.run("uci -q get wireless.bbss5g.disabled >/dev/null && echo PRESENT || echo MISSING", timeout=20)
verdict = out.strip()
if verdict == "MISSING":
    print(">>> bbss5g MISSING -> restoring section from backup (no wifid reload; wifid may re-adopt on next cycle)")
    run("[7] restore bbss5g from backup",
        "awk '/^config (wifi-iface|wifi-device) .*\"(bbss5g|bss5g|wlan0)\"/,/^$/' /etc/config/wireless.bak.bbss5g.20261205 2>/dev/null; "
        "echo '--- try direct section import ---'; "
        "sed -n '/bbss5g/,/^$/p' /etc/config/wireless.bak.bbss5g.20261205 | head -20; "
        "cp /etc/config/wireless /etc/config/wireless.pre_restore.$(date +%H%M%S); "
        "grep -q 'bbss5g' /etc/config/wireless.bak.bbss5g.20261205 && "
        "python3 -c \"import re,sys;bak=open('/etc/config/wireless.bak.bbss5g.20261205').read();cur=open('/etc/config/wireless').read();m=re.search(r'(?s)^config .*\\n(?:.*\\n)*?(?=^config |\\Z)',bak);print('bbss section in backup:',bool(m))\" 2>/dev/null || echo 'restore manual next'")
else:
    print(">>> bbss5g PRESENT - no restore needed; just verify it's enabled and i1905d uses rax3")

b.close()
print("DONE")
