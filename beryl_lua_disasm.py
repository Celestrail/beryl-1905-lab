"""Lua 5.4 bytecode disassembly of Beryl's gl/mesh controller modules (local, pure python).
Fetches via base64-ssh, then dumps:
 - onbd_controller.lua : main + ALL sub-fn listings (small file) -> keypair init, cntr_add_node 'info', verify/collect
 - onbd_agent.lua      : main + ALL sub-fns -> the AGENT side: agent_scan + association/code message building
 - onbd.lua / i1905.lua: full const pools (OUI_TYPE_*, DATA_TYPE_*, CMDU/TLV names+values)
 - controller.lua / vendor.lua / mesh-utils.lua : const pools filtered + sub-fn name maps
Output is bounded; full listings also saved to _disasm_onbd_controller.txt for re-reading.
"""
import os, sys, json, struct, base64
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

b = BerylSSH()
b.connect()

def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

WD = os.getcwd()
data = {}
for n in ("onbd_controller","onbd_agent","onbd","i1905","controller","vendor","mesh-utils"):
    p2 = "/usr/local/lib/lua/5.4/gl/mesh/%s.lua" % n
    cin, cout, cerr = b.client.exec_command("cat %s" % p2, timeout=60)
    raw = cout.read()
    data[n] = raw
    open(os.path.join(WD, "_bc_%s.lua" % n), "wb").write(raw)
    print("fetched %-16s %dB header=%s" % (n, len(raw), raw[:16].hex()))
b.close()

# ---------- Lua 5.4 chunk reader ----------
def rd_u32(d,o): return struct.unpack_from('<I',d,o)[0], o+4
def rd_i32(d,o): return struct.unpack_from('<i',d,o)[0], o+4
def rd_u8(d,o): return d[o], o+1
def rd_str(d,o):
    ln,o2 = rd_u32(d,o); s = d[o2:o2+ln]; o3=o2+ln; o3 += (4-o3%4)%4; return s, o3

def read_proto(d, off):
    nups, off = rd_u32(d, off)
    numstack, off = rd_u8(d, off)
    nparams, off = rd_u8(d, off)
    vararg, off = rd_u8(d, off)
    flags, off = rd_u8(d, off)
    ncode, off = rd_u32(d, off)
    code = struct.unpack_from('<%di' % ncode, d, off) if ncode else ()
    off += 4*ncode
    nconst, off = rd_u32(d, off)
    consts=[]
    for i in range(nconst):
        t = d[off]; off += 1
        if t == 0: v, off = rd_i32(d, off)
        elif t == 1: v, off = rd_u32(d, off); v = bool(v)
        elif t == 3: v, off = struct.unpack_from('<d', d, off)[0], off+8
        elif t == 4: v, off = rd_str(d, off)
        else: raise ValueError('const type %d @%d' % (t, off-1))
        consts.append(v)
    nsub, off = rd_u32(d, off)
    subs=[]
    for i in range(nsub):
        subs.append(read_proto(d, off)); off = subs[-1]["off_end"]
    source, off = rd_str(d, off)
    nline, off = rd_u32(d, off)
    lineinfo = struct.unpack_from('<%di' % nline, d, off) if nline else ()
    off += 4*nline
    nabs, off = rd_u32(d, off)
    off += 8*nabs
    ups=[]
    for i in range(nups):
        inst, off = rd_u8(d, off)
        nm, off = rd_str(d, off)
        ups.append((inst, nm.decode() if isinstance(nm,bytes) else nm))
    p = dict(nups=nups, numstack=numstack, nparams=nparams, vararg=vararg, flags=flags,
             code=code, consts=consts, subs=subs, source=source, lineinfo=lineinfo, ups=ups, off_end=off)
    return p

def parse_chunk(raw):
    assert raw[:4] == b'\x1bLua', "not a lua chunk"
    off = 12                      # magic(4)+version(1)+format(1)+6 size bytes
    seed = struct.unpack_from('<d', raw, off)[0]; off += 8
    main = read_proto(raw, off)
    return main

OP54 = ["MOVE","LOADK","LOADKX","LOADF","LOADNIL","LOADFALSE","LOADTRUE","LOADNILM","GETUPVAL","SETUPVAL",
"GETTABUP","SETTABUP","GETTABLE","SETTABLE","GETI","SETI","GETI64","SETI64","SELF","ADD","SUB","MUL","DIV",
"IDIV","MOD","POW","UNM","NEG","BNOT","BAND","BOR","BXOR","SHL","SHR","LEN","CONCAT","CLOSE","JMP","EQ",
"LT","LE","TEST","TESTF","CALL","TAILCALL","RETURN","FORLOOP","FORPREP","TFORLOOP","NEWTABLE","NEWI","SETLIST",
"TBC","SETTABLEI","GETTABLEI"]
FMT = {op:0 for op in range(54)}
for op in ("LOADK","LOADKX","UNM","NEG","BNOT","LOADNIL","LOADFALSE","LOADTRUE","LOADNILM","CALL","TAILCALL","RETURN"):
    FMT[OP54.index(op)] = 1
FMT[OP54.index("LOADF")] = 2
FMT[OP54.index("LEN")] = 2
FMT[OP54.index("JMP")] = 2

def dec(raw):
    op = raw & 0x3F
    a  = (raw>>13) & 0x3F
    bx = (raw>>6)  & 0x3FFFF
    b  = (raw>>6)  & 0x3F
    cs = (raw>>20) & 0x1FF
    s  = (raw>>20) & 0x1F
    if s >= 0x10: s -= 0x20
    return op,a,b,bx,cs,s

def kstr(v):
    if isinstance(v, bytes): return v.decode('utf8','replace')
    return repr(v)

def line_of(p, k):
    li = p["lineinfo"]
    if li:
        return li[0] + (li[k] if k < len(li) else 0)
    return -1

def list_fn(p, idx, fname, label, out):
    consts = p["consts"]; ups = p["ups"]
    out.append("\n### %s [%d] '%s' upvals=%s lines ~%d-%d" % (label, idx, kstr(p.get("name")), [u[1] for u in ups][:12], *({line_of(p,0), line_of(p,len(p["code"])-1)} if p["code"] else (-1,-1))))
    for k, raw in enumerate(p["code"]):
        op,a,b,bx,cs,s = dec(raw)
        nm = OP54[op] if op < len(OP54) else "OP%d"%op
        L = line_of(p, k)
        ex = ""
        if op in (1,2):
            ex = " K%d=%s" % (bx, kstr(consts[bx])[:60] if bx < len(consts) else "?")
        elif op == 3:  # LOADF AsC: idx=s, step=cs
            ex = " K%d=%s step=%d" % (s, kstr(consts[s])[:20] if s < len(consts) else "?", cs)
        elif op == 10: ex = " up[%s] K%d=%s" % (ups[a][1] if a < len(ups) else '?', cs, kstr(consts[cs])[:40] if cs < len(consts) else '?')
        elif op == 11: ex = " up[%s] K%d=%s" % (ups[a][1] if a < len(ups) else '?', cs, kstr(consts[cs])[:40] if cs < len(consts) else '?')
        elif op == 12: ex = " K%d=%s" % (b, kstr(consts[b])[:40] if b < len(consts) else '?')
        elif op == 13: ex = " K%d K%d=%s" % (b, cs, kstr(consts[cs])[:40] if cs < len(consts) else '?')
        elif op in (41,42,43):  # EQ/LT/LE: K[b] K[cs]
            ex = " K%d=%s K%d=%s" % (b, kstr(consts[b])[:30] if b<len(consts) else '?', cs, kstr(consts[cs])[:30] if cs<len(consts) else '?')
        elif op in (44,45):  # TEST/TESTF: cond K[b]
            ex = " K%d=%s" % (b, kstr(consts[b])[:30] if b<len(consts) else '?')
        elif op in (46,47,48):  # CALL/TAILCALL/RETURN
            ex = " nrets=%d" % (bx-1) if op != 48 else " nrets=%d" % bx
        elif op in (52,53):
            ex = " K%d K%d" % (b, cs)
        fmt = FMT.get(op, 0)
        if fmt == 0: arg = "a=%d b=%d c=%d" % (a,b,cs)
        elif fmt == 1: arg = "a=%d bx=%d" % (a,bx)
        else: arg = "a=%d b=%d s=%d" % (a,b,s)
        out.append("   L%-5d %-9s %s%s" % (L, nm, arg, ex))

print("\n================= onbd_controller.lua ===============")
main = parse_chunk(data["onbd_controller"])
full = []
# main fn
list_fn(main, 0, "main", "MAIN", full)
# sub fn map
print("sub fns: %s" % [(i, kstr(p.get('name')), len(p['code'])) for i,p in enumerate(main["subs"])])
# full listing of every sub fn (file is small)
for i, p in enumerate(main["subs"]):
    list_fn(p, i, kstr(p.get("name")), "FN", full)
txt = "\n".join(full)
open(os.path.join(WD, "_disasm_onbd_controller.txt"), "w", encoding="utf-8").write(txt)
print(txt[:20000])
print("...[truncated; full listing in _disasm_onbd_controller.txt (%dB)]..." % len(txt))

print("\n================= onbd_agent.lua ===============")
main2 = parse_chunk(data["onbd_agent"])
full2 = []
list_fn(main2, 0, "main", "MAIN", full2)
print("sub fns: %s" % [(i, kstr(p.get('name')), len(p['code'])) for i,p in enumerate(main2["subs"])])
for i, p in enumerate(main2["subs"]):
    list_fn(p, i, kstr(p.get("name")), "FN", full2)
txt2 = "\n".join(full2)
open(os.path.join(WD, "_disasm_onbd_agent.txt"), "w", encoding="utf-8").write(txt2)
print(txt2[:14000])
print("...[full in _disasm_onbd_agent.txt (%dB)]..." % len(txt2))

print("\n================= const pools ===============")
for name in ("onbd","i1905","controller","vendor","mesh-utils"):
    m = parse_chunk(data[name])
    allc = []
    def walk(p, d=0):
        for c in p["consts"]:
            if isinstance(c,(str,bytes)) or (isinstance(c,int) and c < 1000):
                allc.append((kstr(c)))
        for sp in p["subs"]: walk(sp, d+1)
    walk(m)
    # unique, ordered
    seen=[]; 
    for x in allc:
        if x not in seen: seen.append(x)
    filt = [x for x in seen if any(t in x.upper() for t in ("OUI","DATA_TYPE","CMDU","TLV","MSG_TYPE","ONBD","PUBKEY","PRIVKEY","SALT","FACTORY","CODE","PRECONFIG","CANDIDATE","PENDING","SHARED","BLOCK","POLICY")) or (x.isdigit() and int(x) < 200)]
    print("--- %s (%d consts, %d filtered) ---" % (name, len(allc), len(filt)))
    print("  " + " | ".join(filt[:80]))
print("DONE")
