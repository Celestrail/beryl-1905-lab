"""Whitelist attempt (clean) + force active hunt on eth+wifi + leave hanging.
- A) Is the i1905d MAC whitelist (encrypted_macs) writable on this unit? Test empty-set + one-MAC, and look for a separate allowlist file.
- B) Drive onbd_scan_status to SEARCH (active hunt) via gl-mesh ubus, so Beryl actively looks for joiners, not just idle-discover.
- C) Leave everything running - report final TX-on-all-ifaces + scan state."""
import os, sys, time, json, hashlib
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

b = BerylSSH()
def run(name, cmd, t=40):
    rc, out, err = b.run(cmd, timeout=t)
    print("==== %s ====" % name)
    print(out if out.strip() else "(empty)")
    if err.strip(): print("ERR:", err[:250])
    print()
    return out

# A) clean whitelist test: does the C writer accept an empty set (i.e. is it alive at all)?
run("[A1] encrypted_macs: empty-set write + single-MAC write + readback",
    "cat > /tmp/_wl.lua <<'EOF'\n"
    "package.path='/usr/lib/lua/?.lua;'..package.path\n"
    "package.cpath='/usr/lib/lua/?.so;'..package.cpath\n"
    "local lf=require'lfactory'\n"
    "print('get()', tostring(lf.get_encrypted_macs()))\n"
    "print('set_empty', tostring(lf.set_encrypted_macs({})))\n"
    "print('set_1', tostring(lf.set_encrypted_macs({'MAC_19'})))\n"
    "print('readback_count', #(lf.get_encrypted_macs() or {}))\n"
    "EOF\nlua /tmp/_wl.lua 2>&1; rm -f /tmp/_wl.lua")

run("[A2] any separate i1905d/mesh allowlist file on disk?",
    "ls -la /etc/i1905d* /etc/gl-mesh* 2>/dev/null; "
    "find /etc /tmp /overlay -maxdepth 3 -iname '*allow*' -o -iname '*whitelist*' -o -iname '*i1905*' 2>/dev/null | grep -viE 'acl' | head")

# B) force active onboarding scan (SEARCH) so Beryl hunts, not just idle
#    try the gl-mesh ubus trigger methods that exist
run("[B] trigger onbd scan via gl-mesh ubus",
    "export PATH=/usr/sbin:/usr/bin:/sbin:/bin\n"
    "for m in start_onboard onboard start_wps wps start_onbd_scan onbd_start trigger_scan start_scan; do "
    "echo \"-- gl-mesh $m\"; ubus call gl-mesh $m '{}' 2>&1 | head -3; done")

# also the WPS ubus (WiFi controller) - the i1905 onboarding often rides the WPS object
run("[B2] WPS ubus start on all APs",
    "export PATH=/usr/sbin:/usr/bin:/sbin:/bin\n"
    "for s in 'WiFi.EndPoint.WPS' 'X_PRPLWARE-COM_Agent.WPS' WiFi.AccessPoint.1.WPS WiFi.AccessPoint.2.WPS; do "
    "echo \"-- $s\"; ubus call $s start 2>&1 | head -2; done")

time.sleep(12)

# C) final state: is Beryl actively scanning + TXing discovery on every iface?
run("[C1] onbd_scan_status now",
    "export PATH=/usr/sbin:/usr/bin:/sbin:/bin; echo '(see RPC below)'")
try:
    G.login("root", os.environ.get("GLPW", "__GLPW__"))
    ch = G.rpc("challenge", {"username": "root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW", "__GLPW__"), ch["salt"])
    h = hashlib.sha256(("root:%s:%s" % (crypt, ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username": "root", "hash": h})["result"]["sid"]
    st = G.rpc("call", [sid, "mesh", "get_status", {}]).get("result", {}).get("status", {})
    print("==== [C2] mesh.get_status ====")
    print("onbd_scan_status:", st.get("onbd_scan_status"), "| node_add_status:", st.get("node_add_status"),
          "| onbd_code:", json.dumps(st.get("onbd_code")))
except Exception as e:
    print("RPC err:", str(e)[:150])

run("[C3] i1905d discovery TX per iface (last 24) - confirm eth+wifi both hunting",
    "tail -240 /var/log/i1905d.log | grep -E 'TX.*ifname: ' | sed -E 's/.*ifname: //' | sort | uniq -c")
run("[C4] i1905d RX of nokia beacons so far (ac:8f:a9=193 / e0:1f:2b=195)",
    "grep -iE 'RX' /var/log/i1905d.log | grep -iE 'ac:8f:a9|e0:1f:2b' | tail -8; echo 'total RX lines:'; grep -ci RX /var/log/i1905d.log")

b.close()
print("\nLEFT HANGING - i1905d discovery + onboarding scan left running on eth1+ra0+rax0+rax3.")


