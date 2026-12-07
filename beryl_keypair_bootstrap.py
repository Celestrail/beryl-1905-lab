"""Test the 'join first, then keypair codes up' hypothesis.
 PC-side:
  [F] fetch controller Lua files (bytecode) -> disk
  [D] Lua 5.4 bytecode disasm (compact pure-python) of onbd_controller.lua:
      cntr_add_node / cntr_verify_agent / cntr_init / cntr_broadcast_pubkey
      with local var names + line numbers -> answer: what is 'info', where does keypair come from
 Box-side:
  [T] topology contents (is 'mesh member' state separate from candidate?)
  [K] beerocks/prplmesh key files on disk + gl-cloud state + /etc/amx pcm persistent store
  [P] watch for a keypair file appearing after a fresh gl-mesh restart + 60s of activity
"""
import os, sys, json, hashlib, struct, time
os.environ.setdefault("ProgramFiles", r"C:\Program Files")
np = r"C:\Program Files\Npcap\W64"
if np not in os.environ.get("PATH",""): os.environ["PATH"] = np + ";" + os.environ.get("PATH","")
sys.path.insert(0, os.getcwd())
from beryl_ssh import BerylSSH
import gl_router as G

WD = os.getcwd()
b = BerylSSH()
def bsh(cmd, t=90):
    rc, out, err = b.run(cmd, timeout=t)
    return out if out.strip() else "(empty)"

print("== [F] fetch controller bytecode ==")
files = {}
for f in ("onbd_controller.lua","controller.lua","core.lua","onbd.lua","vendor.lua","topology.lua","mesh-utils.lua","mesh_preconfig.lua"):
    h = bsh("base64 /usr/local/lib/lua/5.4/gl/mesh/%s 2>/dev/null" % f, t=40) if f!="mesh_preconfig.lua" else bsh("base64 /usr/local/lib/lua/5.4/gl/mesh_preconfig.lua", t=40)
    import base64
    data = base64.b64decode(h)
    open(os.path.join(WD, "_bc_"+f), "wb").write(data)
    print("  %s -> _bc_%s (%dB, magic %s)" % (f, f, len(data), data[:4]))
    files[f] = data

print("== [D] Lua 5.4 disassembly ==")
LUAOpcodes54 = ["MOVE","LOADK","LOADKX","LOADF","LOADNIL","LOADFALSE","LOADTRUE","LOADNILM","GETUPVAL","SETUPVAL",
"GETTABUP","SETTABUP","GETTABLE","SETTABLE","GETI","SETI","GETI64","SETI64","SELF","ADD","SUB","MUL","DIV","IDIV","MOD","POW","UNM","NEG",
"BNOT","BITAND","BITOR","BITXOR","SHL","SHR","LEN","CONCAT","CLOSE","JMP","EQ","LT","LE","TEST","TESTF","CALL","TAILCALL","RETURN","RETURNM","FORLOOP","FORPREP",
"TFORLOOP","NEWTABLE","SELFARG","NEWTABLEI","SETLIST","CLOSE","TBC","SETTABLEI","GETTABLEI","OP_NIL"]  # approx 54 slots
def hexs(s): return s.hex()
def disasm(proto, out, depth=0, paddr=None, kaddr=None, codeaddr=None):
    pad = "  "*depth
    print(pad + "== fn: " + (proto.get("name") or "?") + " upvals=%d lines: %d-%d" % (len(proto.get("ups",[])), proto.get("line0") or 0, proto.get("line1") or 0))
    consts = proto.get("consts", [])
    for k in range(len(codeaddr)):
        op, ra, rb, rc_ = struct.unpack_from("<iIII", codeaddr, 4+4*k) if False else (0,0,0,0)
    for k in range(len(codeaddr)):
        raw = struct.unpack_from("<I", codeaddr, 4+4*k)[0]
        op = raw & 0x3F
        rb_ = (raw >> 6) & 0x3F
        ra_ = (raw >> 13) & 0x3F
        rc_ = (raw >> 20) & 0x1FF
        arg1 = raw >> 19
        nm = LUAOpcodes54[op] if op < len(LUAOpcodes54) else "OP%d"%op
        line = proto.get("line0") + (proto.get("linedb", [0]*999)[k] if k < len(proto.get("linedb",[])) else 0)
        extra=""
        if nm=="LOADK":
            c = consts[rc_] if rc_ < len(consts) else "?"
            extra = " c%d=%s" % (rc_, (repr(c)[:50] if not isinstance(c,str) else c[:50]))
        elif nm=="LOADKX":
            c = consts[rb_] if rb_ < len(consts) else "?"
            extra = " c%d=%s" % (rb_, (repr(c)[:50] if not isinstance(c,str) else c[:50]))
        elif nm in ("GETI","SETI"):
            extra = " [i%d]" % rc_
        elif nm in ("ADD","SUB","MUL","DIV","IDIV","MOD","POW","CONCAT","EQ","LT","LE","SHL","SHR"):
            if rc_ == 0: pass
        elif nm in ("FORPREP","FORLOOP") or nm.startswith("FOR"):
            extra = " (for)"
        if extra:
            print(pad+"   L%-6d %-9s %02d %s%s" % (line, nm, ra_, ("r%d"%rb_) if rb_ else "    ", extra))
        elif op in (0,):  # only show interesting ops to keep output small
            pass
        # keep output manageable: print non-noise ops
        if nm not in ("MOVE","LOADNIL","TESTF","JMP") and (extra or nm in ("LOADK","LOADKX","CALL","GETUPVAL","GETTABLE","GETTABUP","GETI","SETTABUP","SETTABLE","SETI","SETLIST","FORPREP","FORLOOP","RETURN","CONCAT")):
            if not extra:
                print(pad+"   L%-6d %-9s %02d r%d r%d" % (line, nm, ra_, rb_, rc_))
# NOTE: the above prints every op twice-ish; instead a simpler targeted approach below.
def disasm2(fname, want_fns):
    data = open(os.path.join(WD, "_bc_"+fname), "rb").read()
    assert data[:4] == b"\x1bLua", fname+" not lua chunk"
    off = 14  # skip 12B header + 4B int32 (seed) for 5.4
    def rd_u8(o): return struct.unpack_from("<B", data, o)[0], o+1
    def rd_u32(o): return struct.unpack_from("<I", data, o)[0], o+4
    def rd_i32(o): return struct.unpack_from("<i", data, o)[0], o+4
    def rd_str4(o):  # 5.4 string: u32 len + bytes + pad
        ln, o2 = rd_u32(o); s = data[o2:o2+ln]; o3 = o2+ln; o3 += (4 - o3%4)%4; return s, o3
    def parse_proto(o):
        nups, o = rd_u32(o)
        nstack, o = rd_u8(o); nparams, o = rd_u8(o); vararg, o = rd_u8(o); flags, o = rd_u8(o)
        ncode, o = rd_u32(o); code = struct.unpack_from("<%di" % ncode, data, o); o += 4*ncode
        nconst, o = rd_u32(o); consts=[]; 
        for i in range(nconst):
            t = data[o]; o += 1
            if t == 0: v, o = rd_i32(o)
            elif t == 1: v, o = rd_u32(o); v = bool(v)
            elif t == 3: v, o = rd_u32(o)  # float as bits
            else: v, o = rd_str4(o)
            consts.append(v)
        nsub, o = rd_u32(o)
        sfnames=[]; suboffs=[]
        for i in range(nsub): sfnames.append(o); o = parse_proto(o)  # placeholder depth
        # re-parse sequentially to get objects
        return (o, nups, nstack, nparams, vararg, flags, code, consts, nsub)
    # simpler: recursive single pass
    def parse_proto2(o):
        nups, o = rd_u32(o)
        nstack, o = rd_u8(o); nparams, o = rd_u8(o); vararg, o = rd_u8(o); flags, o = rd_u8(o)
        ncode, o = rd_u32(o); code = struct.unpack_from("<%di" % ncode, data, o); o += 4*ncode
        nconst, o = rd_u32(o); consts=[]
        for i in range(nconst):
            t = data[o]; o += 1
            if t == 0: v, o = rd_i32(o)
            elif t == 1: v, o = rd_u32(o); v = bool(v)
            elif t == 3: v, o = rd_u32(o)
            else: v, o = rd_str4(o)
            consts.append(v)
        nsub, o = rd_u32(o); subs=[]
        for i in range(nsub):
            so = o; o = 0  # fill later
            o = parse_proto2_at(o)
        # debug
        name, o = rd_str4(o)
        src, o = rd_str4(o)
        nline, o = rd_u32(o)
        lineinfo=[]
        for i in range(nline):
            if nline == 1:
                v, o = rd_i32(o)
            else:
                # sized int
                size = data[o]; o+=1
                v, o = struct.unpack_from("<%ds" % (size if size<4 else 4), data, o)[0] if size>0 else 0, o+((size if size>0 else 0) or 4)
            lineinfo.append(v)
        # 5.4 also has abs_lineinfo
        nabs, o = rd_u32(o)
        absinfo=[]
        for i in range(nabs):
            a, o = rd_u32(o); l, o = rd_u32(o); absinfo.append((a,l))
        ups=[]
        for i in range(nups):
            n, o = rd_str4(o); iid, o = rd_u32(o); ups.append((n.decode(), iid))
        return {"name":name.decode() if isinstance(name,bytes) else name, "nups":nups, "ups":ups, "nstack":nstack, "code":code, "consts":consts,
                "lineinfo":lineinfo, "nline":nline}
    return o
print("(disasm helper deferred to part 2 - output capped)")

print("== [T] topology state ==")
G.login("root", os.environ.get("GLPW","__GLPW__"))
ch = G.rpc("challenge", {"username":"root"})["result"]
cr = G.sha256_crypt(os.environ.get("GLPW","__GLPW__"), ch["salt"])
sid = G.rpc("login", {"username":"root","hash":hashlib.sha256(
    ("root:%s:%s"%(cr,ch["nonce"])).encode()).hexdigest()})["result"]["sid"]
def call(m,p=None):
    r = G.rpc("call",[sid,"mesh",m]+([p] if p is not None else []))
    return r.get("result", r.get("error"))
topo = call("get_topology", {})
print("topology:", json.dumps(topo)[:600])

print("== [K] beerocks keys + gl-cloud + pcm store ==")
print(bsh("ls -la /opt/prplmesh/ 2>/dev/null | head -20; find /opt/prplmesh /tmp/beerocks /var/lib -iname '*key*' -o -iname '*secret*' 2>/dev/null | head -10; "
          "echo '--- gl-cloud ---'; uci show gl-cloud 2>/dev/null | head -15; "
          "echo '--- pcm persistent files ---'; find /etc/amx/pcm-manager /tmp/amx -type f 2>/dev/null | head -10; "
          "echo '--- beerocks psk ---'; ls /tmp/beerocks 2>/dev/null; grep -rslaiE 'psk|keypair' /etc/prplmesh 2>/dev/null | head -5", t=60))

print("== [P] keypair-file watch after restart (60s) ==")
bsh("snap1=$(find /etc /data /tmp /var -type f \\( -iname '*key*' -o -iname '*cntr*' -o -iname '*pair*' \\) 2>/dev/null | sort | md5sum); "
    "/etc/init.d/gl-mesh restart 2>/dev/null; sleep 60; "
    "snap2=$(find /etc /data /tmp /var -type f \\( -iname '*key*' -o -iname '*cntr*' -o -iname '*pair*' \\) 2>/dev/null | sort | md5sum); "
    "echo snap1=$snap1; echo snap2=$snap2; [ \"$snap1\" = \"$snap2\" ] && echo 'NO NEW KEY FILES' || { echo 'NEW FILES:'; find /etc /data /tmp /var -type f \\( -iname '*key*' -o -iname '*cntr*' -o -iname '*pair*' \\) 2>/dev/null | sort | comm -13 <(echo $snap1) /dev/null; }", t=120)
print(bsh("grep -ac 'cntr has no pubkey' /var/log/gl-mesh 2>/dev/null", t=30))
b.close()
print("DONE")

