"""193 is now green on Beryl (MAC :65, lease .199). Decisive read: is it green UNDER Beryl
(adopted: in conn_map w/ radios on 'Jim' + i1905d two-way + GL wpslist 3rd) or green-but-self-ROOT
(absent from Beryl mesh, own SSID)? Check Beryl side + 193's own UI at .199 (workMode/root_info/rgw)."""
import os, sys, json
sys.path.insert(0, os.getcwd())

# ---- Beryl side ----
from beryl_ssh import BerylSSH
b = BerylSSH()
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c conn_map 2>/dev/null | grep -A12 'MAC_18'", timeout=30)
print("==== conn_map for 193(:65) ====")
print(out.strip() or "(ABSENT from Beryl conn_map -> not adopted, self-ROOT)")
rc, out, err = b.run("tail -40 /var/log/i1905d.log | grep -E '82:65|ac:8f:a9' | tail -12", timeout=20)
print("==== i1905d lines about 193(:65) ====")
print(out.strip() or "(no i1905d activity for :65 -> not on the 1905 channel)")
rc, out, err = b.run("/opt/prplmesh/bin/prplmesh_cli -c status -o json 2>/dev/null | grep -iE 'Agents connected'", timeout=25)
print("==== i1905d agents ====", out.strip() or "(none)")
rc, out, err = b.run("logread -e 0 | grep -i 'MAC_18' | grep -i dhcp | tail -3", timeout=20)
print("==== 193(:65) DHCP ===="); print(out.strip() or "(none)")
b.close()

# GL wpslist
try:
    import gl_router as G, hashlib
    b2 = BerylSSH(); G.login("root", os.environ.get("GLPW","__GLPW__"))
    ch = G.rpc("challenge", {"username":"root"})["result"]
    crypt = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
    hh = hashlib.sha256(("root:%s:%s"%(crypt,ch["nonce"])).encode()).hexdigest()
    sid = G.rpc("login", {"username":"root","hash":hh})["result"]["sid"]
    r = G.rpc("call", [sid,"mesh","get_wps_status",{}])
    print("==== GL wpslist ====")
    print(" ", [(e.get("mac"),e.get("status")) for e in r.get("result",{}).get("wpslist",[])])
    b2.close()
except Exception as ex:
    print("GL err:", str(ex)[:80])

# ---- 193's own UI (reachable now via Beryl br-lan at .199) ----
from nokia_beacon2 import Beacon2
PASS = os.environ.get("NOKIA_PASS","__NOKIA_UI_PASS__")
for host in ["192.168.8.199","192.168.8.193"]:
    try:
        n = Beacon2(host,"admin",PASS)
        if n.login():
            wm = n.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")
            ms = n.get("mesh_status_web_app.cgi")
            print("\n==== 193 UI @%s ====" % host)
            print("workMode:", wm)
            print("root_info:", ms.get("root_info"))
            print("is_rgwSerialNo:", ms.get("is_rgwSerialNo"))
            print("beacons:", ms.get("beacon_detail"), "entries:", ms.get("beaconEntries"))
        else:
            print("%s : UI up, admin login FAILED" % host)
    except Exception as ex:
        print("%s : unreachable (%s)" % (host, str(ex)[:40]))
print("\nVERDICT: adopted-under-Beryl iff (:65 in conn_map w/ radios on 'Jim') AND (i1905d two-way) "
      "AND (root_info points at Beryl 94:83:c4 or OnboardStatus not ROOT-own). "
      "Self-ROOT iff absent from conn_map + root_info OnboardStatus=ROOT/HostName=Router/Bridge.")
print("DONE")


