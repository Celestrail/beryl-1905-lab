"""Two ground-truth reads before re-blasting 195:
[1] 193 SUCCESS log: how the PC01 entry actually flipped NotDetected->Detected->Connected,
    what gmode=start returned at the moment of demote, and the i1905d/Beryl lines that followed.
[2] L2 delivery proof: is Beryl's i1905d RX-logging our blast source MAC_22
    (from the 239-frame burst)? If yes, frames cross the segment; if no, the blast isn't
    reaching i1905d's monitored iface.
[3] 195 PC01 entry detail: dump the full zerotouch status from 18.1 (not just poll null).
Read-only except the 195 status read."""
import os, sys, json, glob
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import requests, urllib3
urllib3.disable_warnings()

print("== [1] 193 success log (the proven flip) ==")
cands = glob.glob("beryl_193_*.log") + glob.glob("*pc01*.log")
print("log files:", cands or "(none - check workspace)")
for f in cands:
    print("\n----- %s -----" % f)
    try:
        txt = open(f, encoding="utf-8", errors="replace").read()
        lines = txt.splitlines()
        # show lines around flip: PC entry states + gmode + demote + Beryl 1905
        for i, ln in enumerate(lines):
            if any(k in ln for k in ["PC=", "PC entry", "gmode=start", "gmode=poll", "root cede",
                                     "LATCHED", "Beryl i1905d", "0x0007", "0x0008", "add_node",
                                     "topology", "adopted", "DEMOTE", "root_info", "is_rgw"]):
                print(ln[:160])
    except Exception as e:
        print("  read err:", str(e)[:60])

print("\n== [2] L2 delivery proof on Beryl (did blast frames reach i1905d?) ==")
b = BerylSSH()
def q(c, t=40):
    rc, o, e = b.run(c, timeout=t); return (o or "").strip()
print("Beryl i1905d RX from blast src bc:fd:0c:", q("grep -ac 'RX src: bc:fd:0c' /var/log/i1905d.log 2>/dev/null"))
print("last 3:", q("grep -a 'RX src: bc:fd:0c' /var/log/i1905d.log 2>/dev/null | tail -3 | cut -c1-150") or "(none - blast frames NOT logged)")
print("Beryl i1905d RX any (last 3):", q("grep -a 'RX src:' /var/log/i1905d.log 2>/dev/null | tail -3 | cut -c1-150"))
print("i1905d monitored ifaces:", q("grep -aoE 'ifname: [a-z0-9]+' /var/log/i1905d.log | sort | uniq -c"))
b.close()

print("\n== [3] 195 @18.1 PC01 entry full status ==")
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
s = requests.Session(); s.verify = False
s.headers.update({"User-Agent": "Dalvik/2.1.0 (Android 16)", "Content-Type": "application/x-www-form-urlencoded"})
try:
    s.get("https://192.168.18.1/login_app.cgi?chk", timeout=10)
    r = s.post("https://192.168.18.1/login_app.cgi", data="name=admin&pswd=%s&srip=" % PW, timeout=10)
    sc = r.headers.get("Set-Cookie", "")
    pairs = [p.split(";")[0].strip() for p in sc.split(",") if "=" in p.split(";")[0]]
    s.headers["Cookie"] = "; ".join(p for p in pairs if not p.startswith("err="))
    st = s.get("https://192.168.18.1/whw_zerotouchonb_status_app.cgi?gmode=get", timeout=10).text
    print("zt gmode=get:", st.split("\r\n\r\n",1)[-1][:400])
    mesh = s.get("https://192.168.18.1/mesh_status_web_app.cgi", timeout=10).text
    j = json.loads(mesh.split("\r\n\r\n",1)[-1])
    print("beacon_detail:", json.dumps(j.get("beacon_detail"))[:300])
    print("workMode:", j.get("workMode"), "| is_rgw:", json.dumps(j.get("is_rgwSerialNo"))[:90])
except Exception as e:
    print("195 18.1 read err:", str(e)[:80])
print("DONE-TRUTH")


