"""Find the exact reboot CGI filename + confirm how it's invoked."""
import re, glob, os
hits = set()
files = [os.path.join("beacon2_main.js")] + glob.glob(os.path.join("out", "chunks", "*.js"))
for f in files:
    src = open(f, encoding="utf-8", errors="replace").read()
    for m in re.finditer(r'reboot_system\s*:\s*"([^"]+)"', src):
        hits.add("urlmap: " + m.group(1))
    for m in re.finditer(r'(reboot[a-zA-Z_]*\.cgi)', src):
        hits.add("ref: " + m.group(1))
    for m in re.finditer(r'POST_CSRF_NULL,\s*this\.getRelativeUrl\("([a-z_]+)"\)', src):
        hits.add("null-csf: " + m.group(1))
for h in sorted(hits):
    print(h)
