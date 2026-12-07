"""Beryl i1905d deep probe: is the broadcast serial/OUI configurable?
 - find all i1905d files (lua source, init, config)
 - init script: how it's started, what config/env it passes
 - strings in the binary/wrapper: serial/OUI/ALCL/bsgs refs + config file paths
 - ubus i1905d object methods (get/set knobs)
 - re-capture Beryl's OWN vendor frames on eth1 (the iface i1905d TX'ed on) to see
   exactly what identity Beryl broadcasts today (serial? OUI? hash?)"""
import os, sys, re
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()

rc,out,_ = b.run("find / -name '*i1905*' 2>/dev/null | head -20", timeout=40)
print("==== all i1905 files ====")
print(out.strip() or "(none)")

rc,out,_ = b.run("cat /etc/init.d/i1905d 2>/dev/null | head -60", timeout=15)
print("\n==== /etc/init.d/i1905d ====")
print(out.strip() or "(no init script)")

rc,out,_ = b.run("file /usr/sbin/i1905d 2>/dev/null; head -c 200 /usr/sbin/i1905d 2>/dev/null | strings | head -5", timeout=15)
print("\n==== /usr/sbin/i1905d type ====")
print(out.strip())

rc,out,_ = b.run("strings /usr/sbin/i1905d 2>/dev/null | grep -iE 'serial|alcl|bsgs|oui|vendor|config|\\.lua|uci' | head -40", timeout=25)
print("\n==== i1905d binary strings (serial/bsgs/config) ====")
print(out.strip() or "(no matches)")

rc,out,_ = b.run("ubus call i1905d help 2>/dev/null | head -c 800; echo; ubus list i1905d 2>/dev/null", timeout=20)
print("\n==== ubus i1905d ====")
print(out.strip() or "(ubus i1905d call failed)")

rc,out,_ = b.run("ubus call gl-mesh get_status 2>/dev/null | head -c 2000", timeout=20)
print("\n==== gl-mesh get_status (ubus) ====")
print(out.strip() or "(empty)")

rc,out,_ = b.run("ls /etc/config/ | grep -iE 'mesh|i1905|prpl' ", timeout=10)
print("mesh-related config files:", out.strip())
b.close()
print("\nDONE")
