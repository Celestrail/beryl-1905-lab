"""Read the ACTUAL onbd_controller decision code: where direct_candidate_allowed is assigned,
what its source of truth is (uci? a file? a uci option?), and the exact candidate-admission block.
onbd_controller.lua has embedded readable source strings on Beryl - pull a wide window."""
import os, sys
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
b = BerylSSH()
def bsh(cmd, t=50):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

P = "/usr/local/lib/lua/5.4/gl/mesh/onbd_controller.lua"
print("== [1] every occurrence of direct_candidate_allowed with 300B context ==")
print(bsh("grep -aoE 'direct_candidate_allowed' %s | head; echo '--- byte offsets ---'; "
          "python3 - <<'PY' 2>/dev/null || true\nimport re\nd=open('%s','rb').read()\nfor m in re.finditer(b'direct_candidate_allowed', d):\n    s=m.start()\n    seg=d[max(0,s-250):s+250]\n    print('=== off',s,'===')\n    print(seg.decode('latin-1'))\n    print()\nPY" % (P, P), t=40))

print("== [2] what sets it: assignment patterns near the string ==")
print(bsh("grep -aoE '.{0,60}direct_candidate_allowed.{0,80}' %s 2>/dev/null | head -20; "
          "echo '--- grep for the uci/option source of candidate admission ---'; "
          "grep -aoiE '(uci|cfg|features)\\.[a-z_]* ?(get|:get)? ?\\([^)]{0,60}\\)|admit|allow_direct|direct_candidate' %s 2>/dev/null | head -25" % (P, P)))

print("== [3] candidate admission block: lines ~500-560 as readable source ==")
print(bsh("sed -n '495,560p' %s 2>/dev/null | tr -c '[:print:]\\n' '.' | grep -avE '^\\.+\\*?$' | head -70" % P))

print("== [4] does a uci option / /tmp file control it? ==")
print(bsh("uci show gl-mesh | grep -aiE 'direct|candidat|allow|admit|preconfig|whitel' ; echo '--- any candidate/preconfig state files ---'; "
          "ls -la /tmp/*mesh* /tmp/.mesh* /etc/glinet/*mesh* 2>/dev/null | head; "
          "grep -raoiE 'direct_candidate_allowed ?= ?[a-z0-9_.]+' %s /usr/local/lib/lua/5.4/gl/mesh/*.lua 2>/dev/null | head"))

print("== [5] krotname apk: is it a tar? extract on Beryl-side via python (binaries + deps) ==")
print("(skipped - do PC-side; just confirm prplMesh open WSC sequence below)")
b.close()

# [6] open prplMesh: the standard AP-autoconfiguration/WSC join sequence (the un-gated path)
print("== [6] open prplMesh AP-autoconfig / WSC M1 sequence (local) ==")
import subprocess, os, re
root = os.path.join(os.getcwd(), "_prplmesh")
def rg(pat, limit=25):
    rx = re.compile(pat, re.I)
    out=[]
    for dp,_,fns in os.walk(root):
        for fn in fns:
            if not fn.endswith((".cpp",".h")): continue
            p=os.path.join(dp,fn)
            try: lines=open(p,encoding="utf-8",errors="replace").read().splitlines()
            except Exception: continue
            for i,l in enumerate(lines,1):
                if rx.search(l):
                    out.append("%s:%d:%s" % (os.path.relpath(p,root), i, l.strip()[:140]))
                    if len(out)>=limit: return out
    return out[:limit]
for label, pat in [
    ("AP_AUTOCONFIGURATION cmd types","AP_AUTOCONFIGURATION|AP_AUTOCMD|autoconfig"),
    ("i1905 association request/complete OIDs","ASSOCIATION_(REQUEST|COMPLETE|REJECT|STATUS)|i1905_1_association"),
    ("WSC M1/M2 build","WSC_MSG|wsc.*M1|M1.*wsc|WSC_ASSOC"),
    ("how a node is admitted WITHOUT whitelist","node_add|NODE_ADD|add_node|ONBOARDING|onboard"),
]:
    print("\n-- %s --" % label)
    for l in rg(pat):
        print("   ", l[:160])
print("DONE")
