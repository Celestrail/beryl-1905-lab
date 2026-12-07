"""Tooling check + capture 193's own 1905 root-announce off the PC's cable (Ethernet 4).
1905 ctrl groups: MAC_02 / MAC_03. VENDOR_SPECIFIC=0x0004.
We need the real Nokia/BSGS 'I am root' vendor body to spoof it from the PC later."""
import sys, os, shutil

# 1) do we have a raw-capture tool?
print("=== tooling ===")
for bin_ in ["tshark", "dumpcap", "npcap"]:
    p = shutil.which(bin_)
    print("  %s : %s" % (bin_, p or "(missing)"))
try:
    import scapy  # noqa
    print("  scapy : installed (%s)" % scapy.__version__)
except Exception:
    print("  scapy : MISSING")
try:
    import requests; print("  requests: ok")
except Exception:
    print("  requests: missing")

# 2) interface that's cabled to 193
print("\n=== 193 cable interface ===")
try:
    import subprocess
    out = subprocess.run("Get-NetAdapter | Where-Object Status -eq 'Up' | Select-Object Name,MacAddress,InterfaceDescription | Format-List",
                         shell=True, capture_output=True, text=True).stdout
    print(out)
except Exception as e:
    print("iface read err:", e)

print("DONE")

