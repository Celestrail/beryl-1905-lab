"""Retry SSH; if up, run the mesh-UI read-only recon inline; report :22 state."""
import time, sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

RECON = [
    ("packages", "opkg list 2>/dev/null | grep -iE 'mesh|prpl'"),
    ("pkg UI files", "for p in $(opkg list 2>/dev/null | grep -iE 'mesh|prpl' | awk '{print $1}'); do echo \"-- pkg $p --\"; opkg files \"$p\" 2>/dev/null | grep -iE 'www|\\.html|\\.js|\\.css|ui|http|cgi|lua' | head -25; done"),
    ("ubus objects", "ubus list 2>/dev/null"),
    ("gl-mesh uci", "cat /etc/config/gl-mesh 2>/dev/null | head -60"),
    ("daemons/sockets", "ps w | grep -iE 'mesh|prpl|dropbear' | grep -v grep; echo '--- /var/run mesh ---'; ls /var/run 2>/dev/null | grep -iE 'mesh|prpl'; echo '--- :22 listener ---'; (netstat -tlnp 2>/dev/null | grep -E ':22' || ss -tlnp 2>/dev/null | grep ':22' || echo 'NO :22 LISTENER')"),
    ("web roots", "ls /www 2>/dev/null; echo '--- /www/www ---'; ls /www/www 2>/dev/null | head -20"),
    ("uhttpd", "cat /etc/config/uhttpd 2>/dev/null | head -30"),
    ("mesh page in web?", "grep -rlsiE 'mesh' /www /usr/lib/lua/luci/model 2>/dev/null | head -8; echo '--- gl mesh lua? ---'; ls /usr/lib/lua/luci/controller 2>/dev/null | head"),
]

for i in range(3):
    try:
        b = BerylSSH()
        rc, out, err = b.run("echo ALIVE-SSH; echo -n ':22 listener: '; (netstat -tln 2>/dev/null | grep -q ':22 ' && echo YES || echo NO); echo -n 'dropbear proc: '; (ps w | grep -F dropbear | grep -v grep | awk '{print $1}' | head -1 || echo none)", timeout=40)
        print(out)
        for label, cmd in RECON:
            rc, out, err = b.run("echo '## %s ##'; %s" % (label, cmd), timeout=90)
            print(out if out.strip() else "(empty)")
            if err.strip(): print("STDERR:", err[:200])
        b.close()
        break
    except Exception as e:
        print("SSH attempt %d failed: %s" % (i+1, e)); time.sleep(5)
