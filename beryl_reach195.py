"""Fast 195 reachability recon (PC side + Beryl side). No arm, no watch - just WHERE is 195 now.
- PC: ping 18.1 (OOB) + probe 443 on 18.1; list our 18.4 presence
- PC: probe 8.195/.199/.227/.212 :443 (Beryl br-lan leases)
- Beryl: ARP+leases for e0:1f:2b (root .81 / fronthaul .85), route to 18.0/24, i1905d 195 line total + last line,
  gl-mesh up/crash/preconfig
Then: whichever IP answers :443 with serial ALCLB2A55934 -> that's where I can log in next.
~40s max."""
import os, sys, socket
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
from nokia_beacon2 import Beacon2
PW = os.environ.get("NOKIA_PASS", "__PSK_CANDIDATE__")
SRN = "ALCLB2A55934"

def tcp(ip, port=443, t=2.5):
    try:
        s=socket.socket(); s.settimeout(t); s.connect((ip,port)); s.close(); return True
    except Exception: return False

print("== PC side ==")
print("18.1 (OOB root):", "443 OPEN" if tcp("192.168.18.1") else "443 closed/timeout")
# quick serial test on 18.1 if open
if tcp("192.168.18.1", 2.5):
    try:
        w=Beacon2("192.168.18.1","admin",PW); d=w.login()
        if isinstance(d,dict) and "sid" in d:
            print("   18.1 login serial=%s onboard=%s workMode=%s" % (
                w.get("login_app.cgi?chk").get("gwsnum"),
                w.get("login_app.cgi?chk").get("onboard"),
                w.get("whw_beacon_mode_app_status_web_app.cgi?getWorkMode").get("workMode")))
        else:
            print("   18.1 no session:", str(d)[:90])
    except Exception as e:
        print("   18.1 err:", str(e)[:80])
for ip in ["192.168.8.195","192.168.8.199","192.168.8.227","192.168.8.212"]:
    o = tcp(ip)
    tag=""
    if o:
        try:
            w=Beacon2(ip,"admin",PW); d=w.login()
            if isinstance(d,dict) and "sid" in d:
                sn=w.get("login_app.cgi?chk").get("gwsnum")
                tag = ("  <<< 195" if sn==SRN else "  serial=%s"%sn)
            else:
                tag=" (challenge-only/no-session)"
        except Exception: tag=" (open but not login)"
    print("%s :443 %s%s" % (ip, "OPEN" if o else "closed", tag))

print("\n== Beryl side ==")
b=BerylSSH()
def q(c,t=60):
    rc,o,e=b.run(c,timeout=t); return (o or "").strip()
print(q("echo UP=$(ubus list 2>/dev/null|grep -ac gl-mesh) CRASH=$(grep -ac 'bad argument #2' /var/log/gl-mesh) "
        "PRECFG=$(grep -ac LOADED /tmp/preconfig.log 2>/dev/null) GUARD=$(grep -ac INSTALLED /tmp/ffi_guard.log 2>/dev/null)"))
print("route to 18.0/24:", q("ip route 2>/dev/null | grep -a '18\\.0' || echo '(none)'"))
print("ARP e0:1f:2b:", q("ip neigh 2>/dev/null | grep -ai 'e0:1f:2b' | head -4") or "(none)")
print("leases e0:1f:2b:", q("grep -ai 'e0:1f:2b' /tmp/.leases/dnsmasq.leases 2>/dev/null | tail -3") or "(none)")
print("i1905d 195 total lines:", q("grep -ac 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null"))
print("i1905d last 195 line:", q("grep -a 'e0:1f:2b' /var/log/i1905d.log 2>/dev/null | tail -1 | cut -c1-150") or "(none)")
b.close()
print("\nDONE-REACH")

