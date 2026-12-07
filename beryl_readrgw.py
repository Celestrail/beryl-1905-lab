import json, re
t = open("out/beryl_onbd/193_pre_reset_backup.json", encoding="utf-8", errors="replace").read()
print("=== is_rgwSerialNo value(s) ===")
for m in re.finditer(r'"is_rgwSerialNo"\s*:\s*(\[[^\]]*\]|"[^"]*"|[^,}\]]+)', t):
    print("  ", m.group(1)[:200])
print("=== ALCL serials present ===")
for s in sorted(set(re.findall(r'ALCL[0-9A-Z]{8}', t))):
    print("  ", s)
print("=== operator/provision/bsgs fields ===")
for m in re.finditer(r'"[a-zA-Z_]*[Pp]rovision[a-zA-Z_]*"\s*:\s*[^,}\]]+', t):
    print("  ", m.group(0)[:120])
for m in re.finditer(r'"[a-zA-Z_]*[Bb]sgs[a-zA-Z_]*"\s*:\s*[^,}\]]+', t):
    print("  ", m.group(0)[:120])
for m in re.finditer(r'"g_[a-zA-Z_]*"\s*:\s*[^,}\]]+', t):
    print("  ", m.group(0)[:120])
# also: what does 193 think its OWN serial is vs 195's? (the add used ALCLB2A55934)
print("=== rgw / root serial mentions ===")
for m in re.finditer(r'"[a-zA-Z_]*[Rr]g[wW]?[a-zA-Z_]*[Ss]erial[a-zA-Z_]*"\s*:\s*[^,}\]]+', t):
    print("  ", m.group(0)[:120])
