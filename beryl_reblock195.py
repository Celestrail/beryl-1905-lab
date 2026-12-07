"""Re-assert the 195 L2 block with real drop rules (empty table was observed) + confirm."""
import os, sys, time
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

def bsh1(cmd, t=45):
    for k in range(3):
        try:
            b = BerylSSH(); rc,o,e=b.run(cmd,timeout=t); b.close(); return (o or "").strip()
        except Exception: time.sleep(2)
    return "(ssh x3)"

# idempotent full (re)create of the block
print(bsh1(
  "nft delete table inet gl_195block 2>/dev/null; "
  "nft add table inet gl_195block; "
  "nft add chain inet gl_195block filter_input '{ type filter hook input priority 0 ; }'; "
  "nft add rule inet gl_195block filter_input ether saddr { MAC_24, MAC_26 } drop; "
  "nft add chain inet gl_195block filter_fwd '{ type filter hook forward priority 0 ; }'; "
  "nft add rule inet gl_195block filter_fwd ether saddr { MAC_24, MAC_26 } drop; "
  "echo '--- now: ---'; nft list table inet gl_195block 2>&1"))
print("gl-mesh alive (ubus):", "gl-mesh" in bsh1("ubus list 2>/dev/null"))
print("DONE")

