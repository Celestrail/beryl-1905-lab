"""Stabilize Beryl: prove 195-event-triggered gl-mesh crash loop, silence 195 at L2,
verify gl-mesh comes up clean + its onboarding/WPS methods return.
[1] loop confirmation: gl-mesh 'version 1.0.1' restart lines since 22:40 + last crash ctx
[2] open prplmesh origin: opkg info + /opt/prplmesh + /etc/init.d (GL-shipped vs my install)
[3] reversible L2 silence of 195: nftables MAC drop on e0:1f:2b:* (save undo to /tmp/_undo195.sh)
[4] wait 2.5 min: new restarts? if none -> loop was 195-triggered
[5] clean gl-mesh restart + method surface (trigger_onbd_scan / enable_wps / get_wps_status)
     + i1905d up + gate flags + wps field
Undo: sh /tmp/_undo195.sh (documented at the end of the output)"""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=90):
    last = "(err)"
    for k in range(3):
        try:
            rc, out, err = b.run(cmd, timeout=t)
            last = (out or "").strip()
            break
        except Exception as e:
            last = "(ssh: %s)" % str(e)[:40]
            time.sleep(3)
    return last

print("== [1] crash-loop confirmation ==")
print("-- gl-mesh restart lines since 22:40 (daemon 'version 1.0.1') --")
print(bsh("logread -e 0 2>/dev/null | grep -a 'gl-mesh\\[.*\\]: (stdin: 5[78]) gl-mesh version' | tail -12") or
      bsh("grep -aE 'gl-mesh version: 1.0.1' /var/log/gl-mesh | tail -12"))
print("-- last crash context (25 lines before the most recent 'bad argument #2') --")
print(bsh("n=$(grep -an 'bad argument #2' /var/log/gl-mesh 2>/dev/null | tail -1 | cut -d: -f1); "
          "test -n \"$n\" && sed -n \"$((n-25)),$n p\" /var/log/gl-mesh | grep -aviE 'CALL|RETURN|wait' | tail -25 || echo '(no more bad-arg lines)'"))

print("\n== [2] open prplmesh origin ==")
print("opkg info prplmesh:", bsh("opkg info prplmesh 2>&1 | head -8") or "(not an opkg)")
print("opkg list beerocks-ish:", bsh("opkg list 2>/dev/null | grep -aiE 'prpl|beerock' | head -5"))
print("/opt/prplmesh mtime:", bsh("stat -c '%y %n' /opt/prplmesh 2>/dev/null"))
print("init scripts:", bsh("ls /etc/init.d/ | grep -aiE 'prpl|beerock|mesh'"))

print("\n== [3] silence 195 at L2 (reversible nft block) ==")
undo = bsh("cat > /tmp/_undo195.sh <<'UNDOEOF'\n#!/bin/sh\n# undo: remove 195 mac block from Beryl\ngrep -aiE 'e01f2b|195mac' /tmp/_nft195 2>/dev/null >/dev/null && echo 'save found'\n# nft rules added inline by gl-mesh firewall: remove both chains\nnft delete table inet gl_195block 2>/dev/null; echo undone\nUNDOEOF\necho saved") or ""
print("undo script staged:", undo)
r = bsh("nft add table inet gl_195block 2>/dev/null; nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 '}"
        " 2>/dev/null; nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 '}"
        " 2>/dev/null; nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
        "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop 2>/dev/null; "
        "nft list ruleset inet gl_195block 2>/dev/null | head -12", t=60)
print("nft block state:\n" + (r or "(check nft output)"))

print("\n== [4] 2.5 min: new restarts? ==")
mk = int(bsh("grep -ac 'gl-mesh version: 1.0.1' /var/log/gl-mesh 2>/dev/null") or 0)
for i in range(15):
    time.sleep(10)
    cur = int(bsh("grep -ac 'gl-mesh version: 1.0.1' /var/log/gl-mesh 2>/dev/null") or 0)
    if i in (0, 4, 9, 14):
        pid = bsh("ps -A 2>/dev/null | grep -a 'eco /usr/sbin/gl-mesh' | grep -av grep | awk '{print $1}'")
        print("  [%2ds] restarts=%d (was %d) | gl-mesh pid: %s" % (10 * (i + 1), cur, mk, pid or "EMPTY"))
    if cur > mk:
        print("  >>> NEW RESTART WHILE BLOCKED - loop NOT 195-triggered (reconsider)")
        break
    mk = cur
else:
    print("  >>> 2.5 min with ZERO new restarts while 195 blocked - loop IS 195-event-triggered")

print("\n== [5] clean gl-mesh restart + method surface ==")
print(bsh("/etc/init.d/gl-mesh restart 2>&1 | head -3", t=120))
time.sleep(25)
print("procs:", bsh("ps -A 2>/dev/null | grep -aE 'gl-mesh|i1905d' | grep -av grep | awk '{print $1,$NF}'"))
print("-- gate flags --")
print(bsh("grep -aE \"onboard|new_join\" /etc/config/gl-mesh 2>/dev/null"))
print("-- method surface --")
for m in ("status", "trigger_onbd_scan", "onbd_scan_status", "enable_wps", "get_wps_status"):
    r = bsh("ubus call gl-mesh %s '{}' 2>&1 | head -c 200" % m, t=20)
    ok = "Not found" not in r and "Method not found" not in r
    print("  %-18s: %s" % (m, "OK" if ok else r[:80]))
print("-- wps field --")
print(bsh("ubus call gl-mesh status 2>/dev/null | grep -aA10 '\"wps\"' | head -12"))
print("-- i1905d up + 195 silenced? (no new e0:1f:2b RX for 60s) --")
mk_i = int(bsh("wc -l < /var/log/i1905d.log 2>/dev/null") or 0)
time.sleep(30)
new195 = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -ac 'e0:1f:2b'" % mk_i)
print("new 195 frames while blocked:", new195 or 0)
print("-- gl-mesh stable? (2 reads) --")
p1 = bsh("ps -A 2>/dev/null | grep -a 'eco /usr/sbin/gl-mesh' | grep -av grep | awk '{print $1}'")
time.sleep(20)
p2 = bsh("ps -A 2>/dev/null | grep -a 'eco /usr/sbin/gl-mesh' | grep -av grep | awk '{print $1}'")
print("pid %s -> %s : %s" % (p1 or "EMPTY", p2 or "EMPTY", "STABLE" if p1 == p2 and p1 else "STILL RESTARTING/DEAD"))
b.close()
print("""
UNDO (when we want 195 back):
  ssh Beryl: sh /tmp/_undo195.sh   (removes nft table inet gl_195block)
STATUS: if gl-mesh is now stable WITH 195 blocked, the plan becomes:
  1) clear the open controller's stale .85 agent DB (clean beerocks restart with 195 blocked)
  2) unblock 195, arm Beryl registrar (enable_wps) + 195 OOB agent search, PBC handoff
  3) verify GL topology holds 195 (web online, stable >5 min)
""")

