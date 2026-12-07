
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
LOG = os.path.join(os.getcwd(), "beryl_195_wsc_watch.log")
def wlog(m):
    line = time.strftime("%H:%M:%S ") + m
    print(line)
    open(LOG, "a").write(line + "\n")
b = BerylSSH()
def bsh(cmd, t=30):
    for k in range(3):
        try:
            rc, out, err = b.run(cmd, timeout=t); return (out or "").strip()
        except Exception as e:
            time.sleep(2)
    return ""
mk_i = int(bsh("wc -l < /var/log/i1905d.log") or 0)
mk_g = int(bsh("wc -l < /var/log/gl-mesh") or 0)
for i in range(18):
    time.sleep(10)
    wsc = bsh("awk 'NR>+%d' /var/log/i1905d.log 2>/dev/null | grep -aE '0x0009|0x000c|WSC' | tail -4" % mk_i, t=14)
    gl  = bsh("awk 'NR>+%d' /var/log/gl-mesh 2>/dev/null | grep -aiE 'add nodes|on_pairing|PRECONFIG|candidate|SUCCESS' | tail -4" % mk_g, t=14)
    line = "[%2ds]" % (10*(i+1))
    if wsc: line += " WSC: " + wsc.replace(chr(10), " | ")[:240]; wlog("WSC ACTIVE")
    if gl:  line += " GL: "  + gl.replace(chr(10), " | ")[:200]
    if wsc or gl: wlog(line)
    else: print(line)
    mk_i = int(bsh("wc -l < /var/log/i1905d.log") or mk_i)
    mk_g = int(bsh("wc -l < /var/log/gl-mesh") or mk_g)
    if "add nodes success" in gl:
        wlog(">>> GL LAYER COMPLETED - 195 should be ONLINE in the web view"); break
print("WATCHER DONE")
