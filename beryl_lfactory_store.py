"""Read-only: where does lfactory's encrypted-mac store live?
devicetree node vs MTD vs nvmem vs file. Each command bounded."""
import sys, os
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
def bsh(cmd, t=25):
    try:
        rc, out, err = b.run(cmd, timeout=t)
        return (out or "").strip()
    except Exception as e:
        return "(timeout/err: %s)" % str(e)[:40]

print("== [A] devicetree gl-hw node ==")
print(bsh("ls -la /sys/firmware/devicetree/base/gl-hw/ 2>/dev/null"))
print("-- factory_data content (hexdump head) --")
print(bsh("od -A x -t x1z /sys/firmware/devicetree/base/gl-hw/factory_data 2>/dev/null | head -12"))
print("-- size --")
print(bsh("ls -la /sys/firmware/devicetree/base/gl-hw/factory_data 2>/dev/null; wc -c < /sys/firmware/devicetree/base/gl-hw/factory_data 2>/dev/null"))

print("\n== [B] MTD partitions ==")
print(bsh("cat /proc/mtd 2>/dev/null"))
print(bsh("ls -la /dev/mtd* /dev/mtdblock* 2>/dev/null | head -20"))

print("\n== [C] nvmem devices ==")
print(bsh("ls /sys/bus/nvmem/devices/ 2>/dev/null; for d in /sys/bus/nvmem/devices/*; do echo \"$d:\"; ls $d 2>/dev/null | head -5; done"))

print("\n== [D] lfactory.so FULL strings (paths/keys) ==")
print(bsh("strings /usr/local/lib/lua/5.4/lfactory.so 2>/dev/null | head -120"))

print("\n== [E] gl-mesh / i1905d open files (store fd?) ==")
print(bsh("ls -la /proc/$(pidof gl-mesh | tr ' ' '\\n' | head -1)/fd 2>/dev/null | grep -aiE 'factory|mtd|nvmem|dt' | head -10"))
print(bsh("cat /proc/$(pidof gl-mesh | tr ' ' '\\n' | head -1)/maps 2>/dev/null | grep -aiE 'factory|gl-hw' | head -5"))

b.close()
print("\nDONE")
