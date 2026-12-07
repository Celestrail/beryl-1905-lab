"""Correct Lua 5.4 disassembly of onbd_controller.lua to read cntr_init / cntr_verify_agent /
   cntr_add_node and find the EXACT condition that gates the controller keypair.
 Strategy: brute-force the main-proto start offset (custom 'eco' header) by requiring the
   full recursive parse to land exactly on EOF with all opcodes < 54 and endianness that works.
 Output: main + sub-proto const pools, sub-proto line ranges, and a compact disassembly of
   cntr_init / cntr_broadcast_pubkey / cntr_verify_agent / cntr_add_node, highlighting any
   reference to gen_x25519_key / random_bytes / pubkey / privkey / 'no pubkey' / topology/members.
"""
import os, struct

WD = os.getcwd()
PATH = os.path.join(WD, "_bc_onbd_controller.lua")
d = open(PATH, "rb").read()
print("file len=%d  header=%s" % (len(d), d[:20].hex()))

# ---- Lua 5.4 Proto parser (body is stock 5.4; only the chunk header is custom) ----
def make_parser(endian):
    P = "<" if endian == "little" else ">"
    def rd_u32(o):
        v = struct.unpack_from(P + "I", d, o)[0]; return v, o + 4
    def rd_i32(o):
        v = struct.unpack_from(P + "i", d, o)[0]; return v, o + 4
    def rd_str(o):
        ln, o2 = rd_u32(o); s = d[o2:o2 + ln]; o3 = o2 + ln; o3 += (4 - o3 % 4) % 4; return s, o3
    def rd_const(o):
        t = d[o]; o += 1
        if t == 0:
            v, o = rd_i32(o)
        elif t == 1:
            v, o = rd_u32(o); v = bool(v)
        elif t == 3:
            v, o = struct.unpack_from(P + "d", d, o)[0], o + 8
        elif t == 4:
            v, o = rd_str(o)
        else:
            raise ValueError("const tag %d @%d" % (t, o - 1))
        return v, o
    def parse_proto(o):
        nups, o = rd_u32(o)
        if nups > 4096: raise ValueError("bad nups")
        numstack = d[o]; o += 1
        nparams = d[o]; o += 1
        vararg = d[o]; o += 1
        flags = d[o]; o += 1
        ncode, o = rd_u32(o)
        code = struct.unpack_from(P + ("%di" % ncode), d, o) if ncode else ()
        o += 4 * ncode
        nconst, o = rd_u32(o)
        consts = []
        for _ in range(nconst):
            v, o = rd_const(o); consts.append(v)
        nsub, o = rd_u32(o)
        subs = []
        for _ in range(nsub):
            subs.append(parse_proto(o)); o = subs[-1]["end"]
        source, o = rd_str(o)
        linedb, o = rd_u32(o)
        if linedb == 1:
            li = struct.unpack_from(P + "i", d, o)[0]; o += 4
            linedb_list = [li]
        else:
            linedb_list = struct.unpack_from(P + ("%di" % linedb), d, o) if linedb else ()
            o += 4 * linedb
        nabs, o = rd_u32(o)
        o += 8 * nabs
        ups = []
        for _ in range(nups):
            inst = d[o]; o += 1
            nm, o = rd_str(o)
            ups.append((inst, nm))
        return dict(end=o, nups=nups, numstack=numstack, nparams=nparams, vararg=vararg,
                    flags=flags, code=code, consts=consts, subs=subs,
                    source=source, linedb=linedb_list, ups=ups)
    return parse_proto

def find_main_offset():
    for endian in ("little", "big"):
        parse = make_parser(endian)
        for off in range(16, 33):
            try:
                p = parse(off)
                # must consume exactly to EOF
                if p["end"] != len(d):
                    continue
                # main code ops must be valid
                if p["code"] and max(x & 0x3F for x in p["code"]) >= 54:
                    continue
                return off, endian, p
            except Exception:
                continue
    return None, None, None

off, endian, MAIN = find_main_offset()
if MAIN is None:
    print("!! could not locate a clean main-proto start; dumping per-offset diagnostics")
    for endian in ("little", "big"):
        parse = make_parser(endian)
        for off in range(16, 33):
            try:
                p = parse(off)
                src = p["source"].decode("utf8", "replace") if isinstance(p["source"], bytes) else p["source"]
                print("  %s off=%d end=%d/len=%d nups=%d ncode=%d nsub=%d src=%s" %
                      (endian, off, p["end"], len(d), p["nups"], len(p["code"]), len(p["subs"]), src[:50]))
            except Exception as e:
                pass
    raise SystemExit

print("main-proto @ off=%d endian=%s" % (off, endian))
print("main source=%r nups=%d numstack=%d ncode=%d nconst=%d nsub=%d" %
      (MAIN["source"], MAIN["nups"], MAIN["numstack"], len(MAIN["code"]), len(MAIN["consts"]), len(MAIN["subs"])))

print("\n== MAIN string const pool ==")
for i, c in enumerate(MAIN["consts"]):
    if isinstance(c, bytes):
        print("  K%-3d %s" % (i, c.decode("utf8", "replace")[:80]))

def line(p, k):
    if p["linedb"]:
        return p["linedb"][0] + (p["linedb"][k] if k < len(p["linedb"]) else 0)
    return -1

def find_sub_by_keyword(keyword):
    """find sub-protos whose const pool or upvalue names mention keyword."""
    hits = []
    for i, s in enumerate(MAIN["subs"]):
        blob = " ".join((c.decode("utf8","replace") if isinstance(c, bytes) else str(c)) for c in s["consts"])
        blob += " " + " ".join(u[1].decode("utf8","replace") if isinstance(u[1], bytes) else str(u[1]) for u in s["ups"])
        if keyword.lower() in blob.lower():
            hits.append((i, s))
    return hits

OP = ["MOVE","LOADK","LOADKX","LOADF","LOADNIL","LOADFALSE","LOADTRUE","LOADNILM","GETUPVAL","SETUPVAL",
"GETTABUP","SETTABUP","GETTABLE","SETTABLE","GETI","SETI","GETI64","SETI64","SELF","ADD","SUB","MUL","DIV",
"IDIV","MOD","POW","UNM","NEG","BNOT","BAND","BOR","BXOR","SHL","SHR","LEN","CONCAT","CLOSE","JMP","EQ","LT",
"LE","TEST","TESTF","CALL","TAILCALL","RETURN","FORLOOP","FORPREP","TFORLOOP","NEWTABLE","NEWI","SETLIST","TBC",
"SETTABLEI","GETTABLEI"]

def disasm_sub(s, cap=200):
    consts = s["consts"]; ups = s["ups"]
    lines = []
    for k, raw in enumerate(s["code"][:cap]):
        op = raw & 0x3F
        a = (raw >> 13) & 0x3F
        bx = (raw >> 6) & 0x3FFFF
        cs = (raw >> 20) & 0x1FF
        nm = OP[op] if op < len(OP) else "OP%d" % op
        L = line(s, k)
        ex = ""
        if op in (1, 2):  # LOADK / LOADKX
            c = consts[bx] if bx < len(consts) else "?"
            ex = " K=%s" % (c.decode()[:40] if isinstance(c, bytes) else c)
        elif op == 0:     # MOVE
            ex = " -> r%d" % cs
        elif op in (10, 11, 12, 13, 22, 47, 48, 49):  # getupval/setupval/gettabup/settabup/gettable/settable
            ex = " up=%s K=%s" % (ups[a][1].decode()[:16] if a < len(ups) else "?",
                                 (consts[cs].decode()[:24] if isinstance(consts[cs], bytes) else consts[cs]) if cs < len(consts) else "?")
        elif op in (30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41):  # arithmetic
            ex = " r%d r%d r%d" % (a, cs & 0x3F, cs)
        elif op in (44, 45, 46, 47):  # TEST TESTF CALL TAILCALL
            ex = " nret=%d" % (bx - 1) if op in (46, 47) else ""
        elif op == 48:  # RETURN
            ex = " nret=%d" % bx
        elif op in (52, 53):  # FORPREP FORLOOP
            ex = " r%d K=%s" % (a, (consts[cs].decode()[:20] if isinstance(consts[cs], bytes) else cs) if cs < len(consts) else cs)
        elif op in (8, 9):  # getupval/setupval
            ex = " up=%s" % (ups[a][1].decode()[:16] if a < len(ups) else "?")
        lines.append("    L%-5d %-9s a=%02d%s%s" % (L, nm, a, ex, ""))
    return "\n".join(lines)

# Identify the sub-protos of interest by keyword and disassemble them
for kw in ("gen_x25519_key", "cntr_init", "cntr_broadcast_pubkey", "cntr_verify_agent", "cntr_add_node", "no pubkey", "shared_key", "privkey", "pubkey"):
    hits = find_sub_by_keyword(kw)
    if not hits:
        continue
    print("\n### keyword '%s' -> sub-protos: %s" % (kw, [i for i, _ in hits]))

# Disassemble: main + the subs that mention keypair/pubkey/no-pubkey
print("\n================ MAIN disasm (first 120 ops) ================")
print(disasm_sub(MAIN, 120))

for kw in ("pubkey", "x25519", "shared_key", "no pubkey"):
    for i, s in find_sub_by_keyword(kw):
        print("\n================ SUB[%d] (keyword %s) L%d-%d ncode=%d upvals=%s ================" %
              (i, kw, line(s, 0), line(s, len(s["code"]) - 1), len(s["code"]),
               [u[1].decode()[:16] for u in s["ups"]][:12]))
        print(disasm_sub(s, 160))
    break  # only first keyword group to cap output

print("\nSUB count=%d, listing each sub with line-range + first const:" % len(MAIN["subs"]))
for i, s in enumerate(MAIN["subs"]):
    fc = next((c.decode() for c in s["consts"] if isinstance(c, bytes)), "")
    print("  [%2d] L%d-%d ncode=%d up=%s first=%s" % (i, line(s,0), line(s,len(s["code"])-1), len(s["code"]),
          len(s["ups"]), fc[:40]))
print("DISASM_DONE")
