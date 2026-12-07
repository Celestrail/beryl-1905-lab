"""Diagnose i1905d nft-broute fatal + native-vs-island binary truth (honor 'route to what's existing').
READ/experiment only; Beryl calm.
[1] opkg: does open base ship native gl-mesh / i1905d / gl-sdk packages? (opkg list + files + cache)
[2] current binary truth: /usr/sbin/gl-mesh + i1905d symlink->island? any .orig/native copies?
[3] nft bridge ieee1905 current state (full) + i1905d EXACT rule add (manual) -> exact error
[4] kernel broute-nftables support probe (scratch chain, then remove)
[5] i1905d strings: broute/nft/offload skip flag? any i1905d UCI on open base? which 'nft' binary does i1905d call?
[6] health
Decision (next turn) = restore native gl-mesh/i1905d from opkg if available, else keep island + fix nft broute / skip flag."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
I = "/opt/mtkmesh/island"

def run(c, t=150, retry=2):
    for a in range(retry + 1):
        try:
            b = BerylSSH(); rc, o, e = b.run(c, timeout=t); b.close(); return (o or "").strip()
        except Exception as ex:
            if a == retry: return "CONNFAIL:" + str(ex)[:50]
            time.sleep(8)

print("== [1] opkg native mesh packages on open base ==")
print("opkg list (mesh/gl/i1905/sdk):", run("opkg list 2>/dev/null | grep -aiE 'gl-mesh|i1905|gl-sdk|prplmesh|gl-wifi|gl-utils|beerocks' | head -20", t=60)[:900] or "(none in opkg)")
print("opkg files gl-mesh:", run("opkg files gl-mesh 2>/dev/null | head -30", t=40)[:800] or "(gl-mesh not an opkg pkg)")
print("opkg cache *.ipk:", run("ls -la /var/cache/opkg/*.ipk 2>/dev/null | head; ls /usr/share/opkg 2>/dev/null | head", t=40)[:500] or "(no cached ipk)")
print("opkg feed:", run("cat /etc/opkg.conf 2>/dev/null; opkg update 2>&1 | head -3", t=60)[:400])

print("\n== [2] current binary truth ==")
cmd = ("for f in /usr/sbin/gl-mesh /usr/sbin/i1905d; do printf '%s : ' $f; "
       "if [ -L $f ]; then echo SYMLINK -> $(readlink $f); elif [ -f $f ]; then echo REAL ($(stat -c%s $f 2>/dev/null) bytes); fi; done; "
       "echo --any-native-copies--; ls -la /usr/sbin/gl-mesh* /usr/sbin/i1905d* 2>/dev/null; "
       "echo --island-binaries--; ls -la " + I + "/usr/sbin/gl-mesh " + I + "/usr/sbin/i1905d 2>/dev/null")
print(run(cmd, t=40)[:1100])

print("\n== [3] nft bridge ieee1905 current + i1905d exact rule (manual) ==")
print("current table:", run("nft -j list table bridge ieee1905 2>&1 | head -60", t=40)[:1000])
print("MANUAL i1905d-rule add (open-base nft):",
      run("nft add rule bridge ieee1905 broute ether daddr MAC_03 ether type 35130 counter meta broute set 1 accept 2>&1; echo EXIT=$?", t=40)[:600])
print("which nft:", run("command -v nft; nft --version 2>&1 | head -1", t=30)[:200])

print("\n== [4] kernel broute-nftables support probe (scratch chain) ==")
print(run("nft add chain bridge ieee1905 _probe '{ type broute; hook broute; priority 0; policy accept; }' 2>&1; echo PROBE-EXIT=$?; "
          "nft delete chain bridge ieee1905 _probe 2>/dev/null; echo cleaned; "
          "echo --br_netfilter--; lsmod 2>/dev/null | grep -a br_netfilter || cat /proc/net/netfilter/nf_tables 2>/dev/null | head -1 || echo 'no lsmod'", t=40)[:500])

print("\n== [5] i1905d nft/broute skip flag + which-nft + i1905d UCI on open base ==")
print("i1905d strings (broute/nft/offload/enable):",
      run("strings " + I + "/usr/sbin/i1905d 2>/dev/null | grep -aiE 'broute|nft|offload|br_netfilter|ieee1905|/usr/sbin/nft|/usr/bin/nft|enable' | sort -u | head -20", t=40)[:900])
print("i1905d.lua source (island, for the nft+flag logic):",
      run("grep -aniE 'broute|nft|offload|ieee1905|skip|enable' " + I + "/usr/local/lib/lua/5.4/gl/mesh/i1905d.lua 2>/dev/null | head -20; "
          "echo --also-check-mesh_shared--; ls " + I + "/files/mesh_shared/ 2>/dev/null | head; "
          "grep -aniE 'broute|nft add|ieee1905' " + I + "/files/mesh_shared/i1905d.lua 2>/dev/null | head -15", t=40)[:1200])
print("i1905d UCI on open base:", run("ls /etc/config/ | grep -aiE 'i1905|ieee1905' ; ubus list 2>/dev/null | grep -ai i1905 || echo 'no i1905d UCI/ubus'", t=40)[:300])

print("\n== [6] health ==")
print(run("uptime | cut -d' ' -f3-; free | head -2 | cut -c1-56; echo eco=$(ps | grep -ac eco)", t=30)[:240])
print("\nDONE-DIAG (answers: native binaries available? nft-broute kernel-supported? exact i1905d failure -> pick fix)")

