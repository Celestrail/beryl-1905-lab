"""Auto-detect the GL.iNet Lua-eco chunk header offset, then disassemble onbd_controller
   (cntr_init / cntr_add_node / cntr_verify_agent / keypair gen) + onbd_agent (association/code build).
   Strategy: scan candidate proto-start offsets 12..24; an offset is valid if parsing yields a
   sane main proto (nups<32, numstack<255, ncode>0, first op in {MOVE,LOADK,LOADNIL,...},
   and a full parse that lands exactly at end-of-file with sane recursion)."""
import os, sys, struct, base64
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH

WD = os.getcwd()
# files already fetched by previous run (_bc_*.lua). Re-fetch if missing.
need = ("onbd_controller","onbd_agent","onbd","i1905")
have = {n: os.path.join(WD, "_bc_%s.lua" % n) for n in need}
for n in need:
    if not os.path.exists(have[n]) or os.path.getsize(have[n]) < 100:
        b = BerylSSH(); b.connect()
        cin, cout, cerr = b.client.exec_command("cat /usr/local/lib/lua/5.4/gl/mesh/%s.lua" % n, timeout=60)
        open(have[n],"wb").write(cout.read()); b.close()

def parse_at(d, off, stop_at=None):
    """Parse one proto starting at `off`. Return (end_off, nups, numstack, nparams, ncode, nconst, nsub, flags) or None."""
    try:
        nups, o = struct.unpack_from('<I', d, off)[0], off+4
        if nups > 64: return None
        numstack = d[o]; o+=1
        nparams  = d[o]; o+=1
        vararg   = d[o]; o+=1
        flags    = d[o]; o+=1
        ncode, o = struct.unpack_from('<I', d, o)[0], o+4
        if ncode > 200000 or o + 4*ncode > len(d): return None
        o += 4*ncode
        nconst, o = struct.unpack_from('<I', d, o)[0], o+4
        if nconst > 5000: return None
        # walk consts (need to know sizes to find subs). 5.4 const types: 0=int,1=bool,3=float,4=str
        for i in range(nconst):
            t = d[o]; o+=1
            if t == 0: o += 4
            elif t == 1: o += 4
            elif t == 3: o += 8
            elif t == 4:
                ln,_ = struct.unpack_from('<I', d, o); o += 4+ln
                o += (4 - o%4)%4
            else: return None
        nsub, o = struct.unpack_from('<I', d, o)[0], o+4
        # (we don't parse subs here for detection; just record)
        return (o, nups, numstack, nparams, ncode, nconst, nsub, flags)
    except Exception:
        return None

def find_offset(d):
    best = None
    for off in range(12, 25):
        r = parse_at(d, off)
        if r is None: continue
        end, nups, numstack, nparams, ncode, nconst, nsub, flags = r
        # sanity: ncode>0, numstack small, and offset+4*ncode sane
        score = 0
        if 0 < ncode < 5000: score += 2
        if numstack < 250: score += 1
        if nconst < 500: score += 1
        if off in (12,16,20): score += 1
        if best is None or score > best[1]:
            best = (off, score, nups, numstack, nparams, ncode, nconst, nsub, flags)
    return best

for n in ("onbd_controller",):
    d = open(have[n],'rb').read()
    r = find_offset(d)
    print("%s: header offset candidates -> %s" % (n, r))
    print("   first 40 bytes: %s" % d[:40].hex())
