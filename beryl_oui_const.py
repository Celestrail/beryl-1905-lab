"""Definitive: is Beryl's 1905 OUI/serial a UCI-writable knob or a hardcoded constant?
 - find get_gl_mesh_oui + get_device_mac + OUI_INTEL definitions across the compiled lua
   (they're luac-compiled, so use `strings` + targeted grep on the .lua + .so)
 - check if any UCI/env/ubus value feeds the OUI or serial
 - check the i1905c.so C module for the OUI constant + any serial setter"""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
D = "/usr/local/lib/lua/5.4/gl/mesh"
# get_gl_mesh_oui definition (compiled lua -> search string constants near it)
rc,out,_ = b.run("grep -rn 'get_gl_mesh_oui' %s 2>/dev/null | head" % D, timeout=20)
print("=== get_gl_mesh_oui refs ===")
print(out.strip() or "(none)")
rc,out,_ = b.run("grep -rn 'OUI_INTEL\\|0b0197\\|0b:01:97\\|0b001a\\|gl_mesh_oui' %s 2>/dev/null | head -15" % D, timeout=20)
print("\n=== OUI constant refs ===")
print(out.strip() or "(none)")
rc,out,_ = b.run("strings %s/i1905c.so 2>/dev/null | grep -iE 'oui|serial|alcl|bsgs|vendor|gl_mesh' | head -25" % D, timeout=20)
print("\n=== i1905c.so OUI/serial strings ===")
print(out.strip() or "(none)")
rc,out,_ = b.run("strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'oui|serial|alcl|bsgs|vendor_id' | head -25", timeout=20)
print("\n=== i1905d bin OUI/serial strings ===")
print(out.strip() or "(none)")
# any UCI section that i1905d reads for identity
rc,out,_ = b.run("grep -rniE 'uci\\.(get|get_first|foreach).*oui|uci.*(get|set).*serial' %s 2>/dev/null | head", timeout=20)
print("\n=== UCI-driven OUI/serial ===")
print(out.strip() or "(none - OUI/serial NOT uci-driven)")
b.close()
print("\nDONE")
