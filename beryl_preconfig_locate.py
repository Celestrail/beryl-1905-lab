"""Locate gl.mesh.preconfig on Beryl + where the pre-provisioned node list persists.
 [1] find preconfig.lua anywhere; [2] wld.lua preconfig/factory_mac context (readable source);
 [3] features.lua + onbd.lua magic (source vs bytecode); [4] any /etc/glinet or json store;
 [5] retry require with the REAL error printed."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=60):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [1] find preconfig module + any preconfig data files ==")
print(bsh("find /usr/lib/lua /usr/local/lib/lua /etc /rom/usr/lib 2>/dev/null -name '*preconfig*' | head; "
          "echo '---'; find / -maxdepth 6 -name 'preconfig*.lua' 2>/dev/null | grep -v proc | head; "
          "echo '--- preconfig-ish data ---'; find /etc /var/lib /tmp -iname '*preconf*' -o -iname '*onbd*' 2>/dev/null | grep -viE 'log|i1905' | head", t=80))

print("== [2] wld.lua: preconfig/factory_mac context ==")
print(bsh("grep -an -B2 -A6 'preconfig\\|factory_mac' /etc/amx/wld/wld.lua 2>/dev/null | head -60", t=30))

print("== [3] magic check: which mesh modules are readable source ==")
print(bsh("for f in /usr/local/lib/lua/5.4/gl/mesh/features.lua /usr/local/lib/lua/5.4/gl/mesh/onbd.lua "
          "/usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua /usr/local/lib/lua/5.4/gl/mesh/i1905.lua; do "
          "  m=$(head -c 4 \"$f\" 2>/dev/null | od -An -tx1 | tr -d ' '); echo \"$f -> ${m:0:8}\"; done; "
          "echo '--- features.lua full (789B, likely source) ---'; cat /usr/local/lib/lua/5.4/gl/mesh/features.lua 2>/dev/null | head -40", t=40))

print("== [4] /etc/glinet + json stores ==")
print(bsh("ls -la /etc/glinet/ 2>/dev/null | head -20; echo '--- find json under /etc referencing mesh ---'; "
          "find /etc -name '*.json' 2>/dev/null | head -20; echo '--- uci: any preconfig-related configs ---'; "
          "ls /etc/config/ | grep -aiE 'mesh|preconf|onbd|glinet'", t=30))

print("== [5] real preconfig require error ==")
print(bsh("cat > /tmp/_pre5.lua <<'LX'\n"
          "local ok, res = pcall(require, 'gl.mesh.preconfig')\n"
          "io.write('ok='..tostring(ok)..'\n')\n"
          "if not ok then io.write('ERR='..tostring(res)..'\n') end\n"
          "if ok then\n"
          "  local ks = {} for k,_ in pairs(res) do ks[#ks+1]=k end table.sort(ks)\n"
          "  io.write('KEYS='..table.concat(ks,',')..'\n')\n"
          "end\n"
          "io.write('END5\n')\n"
          "LX\n/usr/bin/eco /tmp/_pre5.lua 2>&1 | head -15; rm -f /tmp/_pre5.lua", t=45))

b.close()
print("DONE")
