"""FINAL-FIX: entry forensic + restore (write-protected), dedupe, gl-mesh foreground-with-WLD-up, AMX-object naming probe.
[0] forensics: mtime of both entries (who clobbered, when); /opt/mtkmesh manifest/lock; any staged symlink rewriter
[1] restore i1905d+gl-mesh entries from PC (sha MATCH), then chmod 444; re-verify
[2] dedupe: kill ALL boot_i1905d/boot_glmesh/boot_wld + dup amxrt (keep one devinfo amxrt) + amx-cli orphans
[3] restart wld (single, native-eco boot form) -> 30s; capture NEW ubus objects WLD adds (count diff)
[4] gl-mesh FOREGROUND 60s (WLD up): launcher stdout + does sub-err persist? new error class?
[5] AMX naming probe: does ANY 'X_PRPLWARE-COM_*' ubus object exist; what ODL object does wld actually register
     (strings of wld.odl object names; ubus list diff); gl-mesh amx.lua requested path vs available
[6] i1905d 0x0004 TX still flowing? RX? crash guard (195 blocked) + load health
No wifi reload (on uplink)."""
import os, sys, time, re, hashlib
sys.path.insert(0, os.getcwd())
import paramiko
from beryl_ssh import BerylSSH
ROOT = os.getcwd(); I = "/opt/mtkmesh/island"
HOST = "192.168.8.1"; GLPW = os.environ.get("GLPW", "__GLPW__")

def run(c, t=200, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(6)

def ship(path, blob, label):
    want = hashlib.sha256(blob).hexdigest()
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username="root", password=GLPW, port=22, timeout=25, allow_agent=False, look_for_keys=False)
    std, out, err = c.exec_command("cat > %s" % path, timeout=60)
    std.write(blob); std.flush(); std.channel.shutdown_write()
    rc = out.channel.recv_exit_status()
    got = c.exec_command("sha256sum %s | cut -d' ' -f1" % path, timeout=20)[1].read().decode().strip()
    c.close()
    print("%s bytes=%d rc=%s sha=%s %s" % (label, len(blob), rc, got[:16], "MATCH" if got == want else "MISMATCH"))
    return got == want

FULLLD = I + "/lib:" + I + "/usr/lib:" + I + "/usr/local/lib:/usr/lib"

print("== [0] entry forensics ==")
cmd0 = "for f in " + I + "/usr/sbin/i1905d " + I + "/usr/sbin/gl-mesh; do echo -n $f: ; wc -c < $f; done; head -c 12 " + I + "/usr/sbin/gl-mesh | od -c | head -2"
print("entries now:", run(cmd0, t=30)[:500])
print("/opt/mtkmesh top (manifest?):", run("ls -la /opt/mtkmesh/ | head -25; cat /opt/mtkmesh/*.lock /opt/mtkmesh/manifest* 2>/dev/null | head -10", t=30)[:900])
print("any staged 'SYMLINK' rewriter on Beryl:", run("grep -rl 'SYMLINK-' /opt/mtkmesh/ 2>/dev/null | head -5; ps | grep -aiE 'staged|relink|island_' | grep -av grep | head -4 || echo none-running", t=40)[:500])

print("\n== [1] restore + write-protect entries ==")
ok = True
for name in ("i1905d", "gl-mesh"):
    blob = open(os.path.join(ROOT, "mtk4113_fs", "usr", "sbin", name), "rb").read()
    ok = ship(I + "/usr/sbin/" + name, blob, name) and ok
print(run("chmod 444 %s/usr/sbin/i1905d %s/usr/sbin/gl-mesh; ls -la %s/usr/sbin/i1905d %s/usr/sbin/gl-mesh; "
          "head -c 8 %s/usr/sbin/gl-mesh | od -c | head -1" % (I, I, I, I, I), t=30)[:400])
print("restored+protected:", ok)

print("\n== [2] full dedupe ==")
print(run("for p in $(ps | grep -a 'amx-cli' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; "
          "for p in $(ps | grep -aE 'boot_i1905d|boot_glmesh|boot_wld' | grep -av grep | awk '{print $1}'); do kill -9 $p 2>/dev/null; done; "
          "amxtmp=$(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | awk '{print $1}' | head -1); "
          "for p in $(ps | grep -a 'island/usr/bin/amxrt' | grep -av grep | awk '{print $1}'); do [ \"$p\" != \"$amxtmp\" ] && kill -9 $p 2>/dev/null; done; "
          "sleep 2; echo keep-amxrt=$amxtmp; "
          "echo i19=$(ps|grep -ac boot_i1905d) gl=$(ps|grep -ac boot_glmesh) wld=$(ps|grep -ac boot_wld) amxcli=$(ps|grep -ac amx-cli)", t=90)[:500])

print("\n== [3] restart wld single; ubus object diff ==")
cnt0 = int((run("ubus list 2>/dev/null | wc -l", t=30) or "0"))
print(run("setsid sh /opt/mtkmesh/run-wld.sh >/var/log/gl-wld.log 2>&1 </dev/null & sleep 30; "
          "echo --ps--; ps | grep -a 'boot_wld' | grep -av grep | head -2 || echo WLD-DEAD; "
          "echo --log--; tail -12 /var/log/gl-wld.log; echo --uds--; ls -la /var/run/pwhm_usp.sock 2>/dev/null || echo no-usp", t=120)[:1400])
cnt1 = int((run("ubus list 2>/dev/null | wc -l", t=30) or "0"))
print("ubus objects: %d -> %d (WLD adds %d)" % (cnt0, cnt1, cnt1 - cnt0))
print("X_PRPLWARE-COM objects now:", run("ubus list 2>/dev/null | grep -a 'X_PRPLWARE' | tr '\\n' ' '; echo; echo count=$(ubus list 2>/dev/null | grep -ac 'X_PRPLWARE')", t=40)[:500])

print("\n== [4] gl-mesh FOREGROUND 60s (WLD up) ==")
run("echo > /var/log/gl-mesh-fg.log", t=20)
print(run("setsid sh /opt/mtkmesh/run_glmesh.sh >/var/log/gl-mesh-fg.log 2>&1 </dev/null & sleep 60; "
          "echo --launcher-stdout--; cat /var/log/gl-mesh-fg.log; echo --ps--; ps | grep -a 'boot_glmesh' | grep -av grep | head -2 || echo GL-DEAD; "
          "echo --logger-tail--; tail -20 /var/log/gl-mesh", t=180)[:2800])
st = run("ubus call gl-mesh status 2>&1 | head -40", t=60)
ini = re.search(r'"initialized"\s*:\s*(\w+)', st or "")
print("initialized:", ini.group(1) if ini else "(absent/false)")
print("get_topology:", run("ubus call gl-mesh get_topology 2>&1 | head -25", t=60)[:700])

print("\n== [5] AMX object naming probe ==")
print("ODL object/COM names in wld ODLs:", run("grep -aoE 'X_PRPLWARE-[A-Za-z._]+|%persistent|object [A-Za-z._-]+' /etc/amx/wld/*.odl 2>/dev/null | sort -u | head -20", t=30)[:500])
print("gl-mesh requested AMX paths:", run("strings %s/usr/local/lib/lua/5.4/gl/mesh/amx.lua 2>/dev/null | grep -aoE 'X_PRPLWARE-[A-Za-z._]+' | sort -u; "
      "echo --lua-refs--; grep -aoE 'X_PRPLWARE-[A-Za-z._]+' %s/usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | sort -u | head -12" % (I, I), t=40)[:700])
print("does 'X_PRPLWARE-COM_WiFiController' exist on ubus?", run("ubus list 2>/dev/null | grep -ax 'X_PRPLWARE-COM_WiFiController' && echo YES || echo NO; "
      "ubus call X_PRPLWARE-COM_WiFiController list 2>&1 | head -3", t=40)[:300])

print("\n== [6] i1905d + crash guard + health ==")
print("i1905d:", run("ps | grep -a 'boot_i1905d' | grep -av grep | head -1 || echo DEAD", t=20)[:120],
      "| 0x0004 TX last:", run("grep -ac 'type: 0x0004' /var/log/i1905d.log 2>/dev/null || echo 0", t=20)[:10])
ba = int((run("grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null", t=30) or "0"))
print("bad-arg:", ba, "| gl_195block:", run("/usr/sbin/nft.real list tables | grep -a gl_195block || echo MISSING", t=30)[:50])
print(run("cat /proc/loadavg; free | head -2 | cut -c1-56", t=30)[:200])
print("\nDONE-FINALFIX (entries restored+444; single-instance chain; WLD object diff; gl-mesh fg-60s w/ WLD up; X_PRPLWARE naming truth -> if gl-mesh still can't sub, the gap is named precisely; then 195 join window)")

