"""Capture the real firmware-build package inputs: full `opkg status`, the 'user installed'
subset (the layered packages to reinstall on a custom image), /etc/opkg.conf, and the
opkg info dir listing. No status file on this build (per-package info dirs instead)."""
import os, sys, time, re, io
sys.path.insert(0, os.getcwd())
import paramiko

HOST, USER, PW, PORT = "192.168.8.1", "root", os.environ.get("GLPW", "__GLPW__"), 22
OUT = os.path.join(os.getcwd(), "beryl_pkg_firmware_inputs.txt")

def cat(text_cmd, timeout=180):
    c = paramiko.SSHClient(); c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PW, port=PORT, timeout=25,
              allow_agent=False, look_for_keys=False)
    tr = c.get_transport(); ch = tr.open_session()
    ch.exec_command(text_cmd)
    buf = b""
    while True:
        d = ch.recv(1 << 20)
        if d:
            buf += d
        else:
            if ch.exit_status_ready():
                break
    rc = ch.recv_exit_status()
    c.close()
    return buf.decode(errors="replace"), rc

opkg_status, rc1 = cat("opkg status 2>/dev/null")
opkg_conf, _    = cat("cat /etc/opkg.conf 2>/dev/null")
opkg_info_ls, _ = cat("ls -1 /usr/lib/opkg/info/ 2>/dev/null | grep -E '\\.list$' | sed 's/.list$//'")
user_installed, _ = cat("opkg status 2>/dev/null | awk '/^Package:/{n=$2} /user installed/{print n}' | sort -u")
pkg_count_line, _ = cat("opkg status 2>/dev/null | grep -c '^Package:'")

with open(OUT, "w", encoding="utf-8") as f:
    f.write("BERYL FIRMWARE-BUILD PACKAGE INPUTS  (%s)\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
    f.write("=" * 64 + "\n")
    f.write("base image: OpenWrt 21.02-SNAPSHOT r15812+934, mediatek/mt7981, aarch64_cortex-a53, kernel 5.4.211\n")
    f.write("opkg uses per-package info dirs (/usr/lib/opkg/info/*.control), NO /var/opkg/status\n")
    f.write("total package records: %s\n\n" % pkg_count_line.strip() or "?")
    f.write("\n===== /etc/opkg.conf =====\n" + opkg_conf + "\n")
    f.write("\n===== USER-INSTALLED PACKAGES (layered on base image -> reinstall on custom fw) =====\n")
    f.write(user_installed)
    f.write("\n\n===== OPKG INFO DIR (installed package names) =====\n")
    f.write(opkg_info_ls)
    f.write("\n\n===== FULL `opkg status` (all %s records) =====\n" % (pkg_count_line.strip() or "?"))
    f.write(opkg_status)

n_user = len([l for l in user_installed.splitlines() if l.strip()])
print("total package records:", (pkg_count_line.strip() or "?"))
print("USER-INSTALLED count: %d" % n_user)
print("\n--- user-installed list (these are what to carry into a custom image) ---")
print(user_installed.strip())
print("\nopkg.conf:\n" + opkg_conf.strip()[:400])
print("\nwrote %s (%.1f KB)" % (OUT, os.path.getsize(OUT) / 1024.0))
print("DONE")

