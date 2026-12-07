"""debug4: where did island daemons actually log (messages/gl-mesh file), nft presence,
eth_ports_config_map state, ubus service registration. Then re-launch foreground w/ real rc.
Read-mostly; keeps Beryl calm."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def run(c, t=60, retry=1):
    for a in range(retry+1):
        try:
            b=BerylSSH(); rc,o,e=b.run(c,timeout=t); b.close()
            return (("OUT:"+(o or "").strip())+(" ERR:"+e.strip()[:150] if e and e.strip() else ""))
        except Exception as ex:
            if a==retry: return "CONNFAIL:"+str(ex)[:50]
            time.sleep(5)

print("== [1] /var/log + syslog for i1905d/gl-mesh ==")
print(run("ls /var/log/ | tr '\\n' ' ' | head -c 400; echo; "
          "grep -aiE 'i1905d|gl-mesh' /var/log/messages 2>/dev/null | tail -8", t=40)[:1200])

print("\n== [2] /var/log/gl-mesh (the UCI log_path, AFTER our launches) ==")
print(run("ls -la /var/log/gl-mesh* 2>/dev/null; tail -20 /var/log/gl-mesh 2>/dev/null", t=40)[:900] or "(absent - gl-mesh never logged there = died before log init)")

print("\n== [3] nftables (i1905d relay mechanism) ==")
print(run("command -v nft; nft list tables 2>&1 | head -4; ls /usr/sbin/nft* /usr/bin/nft* 2>/dev/null", t=40)[:300])

print("\n== [4] eth_ports_config_map (i1905d iface source) ==")
print(run("uci show eth_ports_config_map 2>/dev/null | head -12; echo ---; cat /etc/config/eth_ports_config_map 2>/dev/null | head -20", t=40)[:600])

print("\n== [5] i1905d foreground 12s + post-state ==")
run("pkill -f 'mtkmesh/island' 2>/dev/null; sleep 1", t=30)
print(run("timeout 12 /usr/local/bin/i1905d-i; echo I1905D_RC=$?", t=40)[:200])
print("ubus i1905d svc:", run("ubus list 2>/dev/null | grep -aiE 'i1905d' | tr '\\n' ' '", t=40)[:200] or "(none)")
print("uci i1905d (self-add?):", run("uci show i1905d 2>/dev/null | head -6", t=30)[:300] or "(none)")

print("\n== [6] gl-mesh foreground 15s + post-state ==")
print(run("timeout 15 /usr/local/bin/gl-mesh-i; echo GLMESH_RC=$?", t=45)[:200])
print("gl-mesh log now:", run("tail -14 /var/log/gl-mesh 2>/dev/null; ls -la /var/log/gl-mesh 2>/dev/null", t=40)[:700] or "(still none)")
print("ubus gl-mesh:", run("ubus call gl-mesh status 2>&1 | head -4", t=60)[:200])

print("\n== [7] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-DEBUG4")
