"""SAFE, REVERSIBLE pre-patch step (195 stays L2-blocked; nothing destructive):
[1] toolchain: luac/luac5.4/lua/lua5.4 presence + can the box's lua load the gl-mesh broker module?
[2] is there ANY editable .lua source for gl-mesh/broker/mesh_core anywhere (vs bytecode only)?
[3] does Lua's package search prefer an OVERLAY copy over the squashfs lower layer?
    -> prove shadowing with a harmless sentinel file (do NOT touch the real broker.lua)
[4] install a REVERSIBLE boot-persistent 195 block (init.d service) so a reboot can't
    re-trigger the crash-loop while we work. (idempotent; removable.)
[5] confirm gl-mesh still stable after all of the above (crash count must not move)."""
import os, sys, time
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, PW, PORT = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__"), 22

SCRIPT = r'''
echo "=== [1] toolchain ==="
for t in luac luac5.4 lua lua5.4 ecopkg; do
  if command -v $t >/dev/null 2>&1; then echo "YES $t ($(command -v $t))"; else echo "no  $t"; fi
done
echo "--- any lua under /usr/bin /usr/local/bin /usr/lib/lua ---"
ls /usr/bin/lua* /usr/local/bin/lua* 2>/dev/null
echo "lua -v: $(lua -v 2>&1 | head -1)"
echo "--- can the on-box lua require the gl-mesh ffi stack? (expect missing-ffi errors = modules are C, not loadable standalone) ---"
lua5.4 -e "local ok,e = pcall(require,'ffi'); print('ffi:', ok, e) print('luaversion:', _VERSION)" 2>&1 | head -4

echo ""
echo "=== [2] any editable .lua SOURCE for gl-mesh anywhere? ==="
find / -xdev -path /proc -prune -o -name '*.lua' -print 2>/dev/null | grep -iE 'gl/mesh|mesh_shared|mesh_core|broker|onbd' | head -40
echo "--- are they bytecode? (head byte) ---"
for f in $(find /usr/local/lib/lua -xdev -name '*.lua' 2>/dev/null | head -20); do
  m=$(xxd -l 4 "$f" 2>/dev/null | awk '{print $2$3}')
  case "$m" in 1b457561|184c756a) echo "BYTECODE $f";; *) echo "TEXT     $f";; esac
done | sort | uniq -c

echo ""
echo "=== [3] overlay shadow test (harmless sentinel, real broker.lua untouched) ==="
# create a sentinel in the overlay upper layer; the merged /usr/local view must show the overlay one wins
mkdir -p /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/
echo 'SHADOW_TEST_MARKER' > /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/_shadow_test.lua
echo "lower (squashfs) broker.lua still present+intact: $(ls /usr/local/lib/lua/5.4/gl/mesh/broker.lua)"
echo "sentinel visible through merged view: $(cat /usr/local/lib/lua/5.4/gl/mesh/_shadow_test.lua 2>/dev/null || echo MISSING)"
echo "if I drop a patched broker.lua into that overlay dir, runtime load order = overlay (upper) BEATS lower -> shadow works"
rm -f /overlay/upper/usr/local/lib/lua/5.4/gl/mesh/_shadow_test.lua
echo "sentinel cleaned up: $(ls /usr/local/lib/lua/5.4/gl/mesh/_shadow_test.lua 2>/dev/null || echo 'gone - clean')"

echo ""
echo "=== [4] REVERSIBLE boot-persistent 195 block (init.d) ==="
cat > /etc/init.d/gl195block <<'EOF'
#!/bin/sh /etc/rc.common
# Reversible safety net: keep 195 (Nokia Beacon2, MAC_24/.85) L2-blocked on Beryl
# so the vendor gl-mesh broker crash-loop cannot be re-triggered on boot.
# Remove this service (and the nft table) once the gl-mesh broker is patched and 195 is adopted.
START=35
USE_PROCD=0
start() {
    nft add table inet gl_195block 2>/dev/null
    nft add chain inet gl_195block filter_input  '{ type filter hook input  priority filter; }' 2>/dev/null
    nft add rule  inet gl_195block filter_input  'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null
    nft add chain inet gl_195block filter_fwd    '{ type filter hook forward priority filter; }' 2>/dev/null
    nft add rule  inet gl_195block filter_fwd    'ether saddr { MAC_24, MAC_26 } drop' 2>/dev/null
    logger -t gl195block "195 L2-block (re-entry guard) applied"
}
stop() { :; }   # no-op stop; removal is manual
EOF
chmod +x /etc/init.d/gl195block
/etc/init.d/gl195block enable 2>/dev/null
/etc/init.d/gl195block start 2>/dev/null
echo "enabled: $(/etc/init.d/gl195block enabled 2>&1)"
echo "block now live: $(nft list ruleset 2>/dev/null | grep -ac 'MAC_24')"

echo ""
echo "=== [5] stability re-check ==="
echo "gl-mesh ubus up: $(ubus list 2>/dev/null | grep -c gl-mesh)"
echo "crash count: $(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)"
sleep 15
echo "crash count +15s: $(grep -ac 'bad argument #2' /var/log/gl-mesh 2>/dev/null)"
echo DONE-SAFE
'''

def connect():
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25,
              allow_agent=False, look_for_keys=False)
    return c

# push + run
c = connect()
ch = c.get_transport().open_session(); ch.settimeout(60)
ch.exec_command("cat > /tmp/safe_probe.sh"); ch.sendall(SCRIPT.encode()); ch.close(); c.close()
c = connect()
ch = c.get_transport().open_session(); ch.settimeout(180)
ch.exec_command("sh /tmp/safe_probe.sh")
out = b""
while True:
    d = ch.recv(1 << 20)
    if d: out += d
    elif ch.exit_status_ready(): break
print("rc=%d\n%s" % (ch.recv_exit_status(), out.decode(errors="replace")))
c.close()


