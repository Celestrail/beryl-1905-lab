"""Diagnose oui-rpc.lua:16 'bad argument to open (nil)' after validator fix.
Read-only: read the failing code + the inputs it opens + my piped support files on-box.
ROLLBACK still: rm -rf /www && tar xzf /overlay/www-op25-backup.tar.gz -C / && nginx reload
"""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def sh(c, t=60):
    return b.run(c, timeout=t)

rc, out, err = sh("echo '## oui-rpc.lua lines 1-40 (where line 16 lives) ##'; sed -n '1,40p' /usr/share/gl-ngx/oui-rpc.lua")
print(out)

rc, out, err = sh("echo '## menu.d/mesh.json ON BOX (did my text pipe keep it valid?) ##'; cat /usr/share/oui/menu.d/mesh.json; echo; echo '## websocket/mesh.lua ON BOX (first line) ##'; head -1 /usr/share/gl-ngx/websocket/mesh.lua; echo '## does oui build menu by opening menu.d/*.json and a per-view socket lua? search ##'; grep -n 'menu.d\\|websocket\\|io.open\\|open(' /usr/share/gl-ngx/oui-rpc.lua 2>/dev/null | head -20")
print(out)

rc, out, err = sh("echo '## all menu.d files - is there one with a nil/empty view path? list ##'; ls /usr/share/oui/menu.d/ | wc -l; echo '## validate each menu.d json is parseable (lua json if avail, else just non-empty) ##'; for f in /usr/share/oui/menu.d/*.json; do s=$(wc -c < $f); echo \"$s  $f\"; done | sort -n | head -8")
print(out)
b.close()
