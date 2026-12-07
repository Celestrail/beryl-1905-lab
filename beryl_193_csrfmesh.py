"""Two-pronged ground truth on 193:
1) writer csrf-requirement probe: no-param no-csrf vs no-param WITH csrf_token -> does
   reason code differ? Both = 6 means operator-gated writer, not a param-shape problem.
2) FULL mesh_status dump from 193 (is_rgwSerialNo, root_info, serial).
3) Beryl-side root identity: what serial/GL MAC Beryl reports as root (from prplmesh_cli
   status) - the value 193 would need to be pointed at if repointing were possible."""
import os, sys, json, time
sys.path.insert(0, os.getcwd())
from nokia_beacon2 import Beacon2
host, user, pw = "192.168.18.1", "admin", os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")

def fresh():
    for _ in range(3):
        n = Beacon2(host, user, pw)
        try:
            if n.login():
                return n
        except Exception:
            pass
        time.sleep(3)
    return None

n = fresh()
if not n:
    print("no session"); sys.exit(1)

for label, data, hdrs in [
    ("no-param no-csrf", "", None),
    ("no-param +csrf", "csrf_token=%s" % n.token, None),
    ("empty-json +csrf", json.dumps({"csrf_token": n.token}), {"Content-Type":"application/json"}),
    ("json {} +csrf hdr", "{}", {"Content-Type":"application/json"}),
]:
    try:
        r = n.s.post(n.base + "/whw_beacon_mode_app_web_app.cgi", data=data, headers=hdrs, timeout=15)
        print("%-18s -> %s : %s" % (label, r.status_code, r.text.strip()[:120]))
    except Exception as ex:
        print("%-18s ERR %s" % (label, str(ex)[:60]))
    time.sleep(2)

ms = None
for _ in range(6):
    m = fresh()
    if not m:
        time.sleep(3); continue
    try:
        ms = m.get("mesh_status_web_app.cgi")
        if ms:
            break
    except Exception:
        time.sleep(4)
if ms:
    print("\n==== 193 mesh_status (full) ====")
    print(json.dumps(ms, indent=1)[:3000])
else:
    print("mesh_status unreachable")

print("\n==== Beryl-side root identity ====")
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | head -c 1500", timeout=30)
print(out.strip() or "(no status)")
rc, out, err = b.run("grep -aiE 'serial|rgw|root' /etc/config/gl-mesh /etc/config/prplmesh 2>/dev/null | head", timeout=20)
print("UCI serial/root lines:", out.strip() or "(none)")
b.close()
print("DONE")

