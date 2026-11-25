"""Extract the game's script archive, disassembling its LuaJIT bytecode into rough pseudo-Lua.

[AI GENERATED]

Usage: py extract.py

Output goes to %TEMP%\\necro_gamescripts, never the mod folder: writing ~1,850 files there overflowed the game's
file watcher, which silently stopped mod auto-reload until the game was restarted.
"""
import os, shutil, struct, sys, tempfile, zlib

WSP = r"C:\Program Files (x86)\Steam\steamapps\common\Crypt of the NecroDancer\Necrodancer64\NecroDancer.wsp"
OUT = os.path.join(tempfile.gettempdir(), "necro_gamescripts")

OPS = [
    ("ISLT", "var", "___", "var"), ("ISGE", "var", "___", "var"), ("ISLE", "var", "___", "var"), ("ISGT", "var", "___", "var"),
    ("ISEQV", "var", "___", "var"), ("ISNEV", "var", "___", "var"), ("ISEQS", "var", "___", "str"), ("ISNES", "var", "___", "str"),
    ("ISEQN", "var", "___", "num"), ("ISNEN", "var", "___", "num"), ("ISEQP", "var", "___", "pri"), ("ISNEP", "var", "___", "pri"),
    ("ISTC", "dst", "___", "var"), ("ISFC", "dst", "___", "var"), ("IST", "___", "___", "var"), ("ISF", "___", "___", "var"),
    ("ISTYPE", "var", "___", "lit"), ("ISNUM", "var", "___", "lit"),
    ("MOV", "dst", "___", "var"), ("NOT", "dst", "___", "var"), ("UNM", "dst", "___", "var"), ("LEN", "dst", "___", "var"),
    ("ADDVN", "dst", "var", "num"), ("SUBVN", "dst", "var", "num"), ("MULVN", "dst", "var", "num"), ("DIVVN", "dst", "var", "num"),
    ("MODVN", "dst", "var", "num"),
    ("ADDNV", "dst", "var", "num"), ("SUBNV", "dst", "var", "num"), ("MULNV", "dst", "var", "num"), ("DIVNV", "dst", "var", "num"),
    ("MODNV", "dst", "var", "num"),
    ("ADDVV", "dst", "var", "var"), ("SUBVV", "dst", "var", "var"), ("MULVV", "dst", "var", "var"), ("DIVVV", "dst", "var", "var"),
    ("MODVV", "dst", "var", "var"),
    ("POW", "dst", "var", "var"), ("CAT", "dst", "rbase", "rbase"),
    ("KSTR", "dst", "___", "str"), ("KCDATA", "dst", "___", "cdata"), ("KSHORT", "dst", "___", "lits"), ("KNUM", "dst", "___", "num"),
    ("KPRI", "dst", "___", "pri"), ("KNIL", "base", "___", "base"),
    ("UGET", "dst", "___", "uv"), ("USETV", "uv", "___", "var"), ("USETS", "uv", "___", "str"), ("USETN", "uv", "___", "num"),
    ("USETP", "uv", "___", "pri"), ("UCLO", "rbase", "___", "jump"), ("FNEW", "dst", "___", "func"),
    ("TNEW", "dst", "___", "lit"), ("TDUP", "dst", "___", "tab"), ("GGET", "dst", "___", "str"), ("GSET", "var", "___", "str"),
    ("TGETV", "dst", "var", "var"), ("TGETS", "dst", "var", "str"), ("TGETB", "dst", "var", "lit"), ("TGETR", "dst", "var", "var"),
    ("TSETV", "var", "var", "var"), ("TSETS", "var", "var", "str"), ("TSETB", "var", "var", "lit"), ("TSETM", "base", "___", "num"),
    ("TSETR", "var", "var", "var"),
    ("CALLM", "base", "lit", "lit"), ("CALL", "base", "lit", "lit"), ("CALLMT", "base", "___", "lit"), ("CALLT", "base", "___", "lit"),
    ("ITERC", "base", "lit", "lit"), ("ITERN", "base", "lit", "lit"), ("VARG", "base", "lit", "lit"), ("ISNEXT", "base", "___", "jump"),
    ("RETM", "base", "___", "lit"), ("RET", "rbase", "___", "lit"), ("RET0", "rbase", "___", "lit"), ("RET1", "rbase", "___", "lit"),
    ("FORI", "base", "___", "jump"), ("JFORI", "base", "___", "jump"), ("FORL", "base", "___", "jump"), ("IFORL", "base", "___", "jump"),
    ("JFORL", "base", "___", "lit"), ("ITERL", "base", "___", "jump"), ("IITERL", "base", "___", "jump"), ("JITERL", "base", "___", "lit"),
    ("LOOP", "rbase", "___", "jump"), ("ILOOP", "rbase", "___", "jump"), ("JLOOP", "rbase", "___", "lit"), ("JMP", "rbase", "___", "jump"),
    ("FUNCF", "rbase", "___", "___"), ("IFUNCF", "rbase", "___", "___"), ("JFUNCF", "rbase", "___", "lit"),
    ("FUNCV", "rbase", "___", "___"), ("IFUNCV", "rbase", "___", "___"), ("JFUNCV", "rbase", "___", "lit"),
    ("FUNCC", "rbase", "___", "___"), ("FUNCCW", "rbase", "___", "___"),
]
FIXED_VARS = [None, "(for index)", "(for limit)", "(for step)", "(for generator)", "(for state)", "(for control)"]
CMP = {"ISLT": "<", "ISGE": ">=", "ISLE": "<=", "ISGT": ">", "ISEQV": "==", "ISNEV": "~=", "ISEQS": "==", "ISNES": "~=",
       "ISEQN": "==", "ISNEN": "~=", "ISEQP": "==", "ISNEP": "~="}
ARITH = {"ADD": "+", "SUB": "-", "MUL": "*", "DIV": "/", "MOD": "%"}
PRI = ["nil", "false", "true"]


def wsp_entries(path):
    d = open(path, "rb").read()
    assert d[:4] == b"WSP1"
    n = struct.unpack_from("<I", d, 4)[0]
    p = 9
    for _ in range(n):
        l = struct.unpack_from("<H", d, p)[0]
        p += 2 + l
    for o in struct.unpack_from("<%dQ" % n, d, p):
        l = struct.unpack_from("<H", d, o)[0]
        name = d[o + 2:o + 2 + l].decode()
        o += 2 + l
        comp = d[o + 1]
        csize, usize = struct.unpack_from("<II", d, o + 2)
        data = d[o + 10:o + 10 + csize]
        yield name, (zlib.decompress(data) if comp == 1 else data)


class Reader:
    def __init__(self, data):
        self.d, self.p = data, 0

    def u8(self):
        v = self.d[self.p]
        self.p += 1
        return v

    def uleb(self):
        v = sh = 0
        while True:
            b = self.u8()
            v |= (b & 0x7f) << sh
            sh += 7
            if b < 0x80:
                return v

    def uleb33(self):
        v = self.u8() >> 1
        if v >= 0x40:
            v &= 0x3f
            sh = -1
            while True:
                b = self.u8()
                sh += 7
                v |= (b & 0x7f) << sh
                if b < 0x80:
                    break
        return v

    def take(self, n):
        v = self.d[self.p:self.p + n]
        self.p += n
        return v

    def cstr(self):
        e = self.d.index(b"\0", self.p)
        v = self.d[self.p:e]
        self.p = e + 1
        return v.decode("utf-8", "replace")


def i32(v):
    return struct.unpack("<i", struct.pack("<I", v & 0xffffffff))[0]


def dbl(lo, hi):
    return struct.unpack("<d", struct.pack("<II", lo, hi))[0]


def ktabk(r):
    tp = r.uleb()
    if tp >= 5:
        return r.take(tp - 5).decode("utf-8", "replace")
    if tp == 3:
        return i32(r.uleb())
    if tp == 4:
        lo = r.uleb()
        return dbl(lo, r.uleb())
    return [None, False, True][tp]


class Proto:
    pass


def parse(data):
    r = Reader(data)
    assert r.take(3) == b"\x1bLJ", "not LuaJIT bytecode"
    assert r.u8() == 2, "not LuaJIT 2.1 bytecode"
    flags = r.uleb()
    strip = flags & 2
    fr2 = 1 if flags & 8 else 0
    chunk = r.take(r.uleb()).decode("utf-8", "replace") if not strip else "?"
    stack = []
    while r.p < len(data):
        ln = r.uleb()
        if ln == 0:
            break
        start = r.p
        pt = Proto()
        pt.chunk = chunk
        pt.fr2 = fr2
        pt.flags, pt.numparams, pt.framesize, sizeuv = r.u8(), r.u8(), r.u8(), r.u8()
        sizekgc, sizekn, sizebc = r.uleb(), r.uleb(), r.uleb()
        sizedbg = firstline = numline = 0
        if not strip:
            sizedbg = r.uleb()
            if sizedbg:
                firstline, numline = r.uleb(), r.uleb()
        pt.firstline, pt.lastline = firstline, firstline + numline
        pt.ins = struct.unpack_from("<%dI" % sizebc, data, r.p)
        r.p += 4 * sizebc
        pt.uv = struct.unpack_from("<%dH" % sizeuv, data, r.p)
        r.p += 2 * sizeuv
        pt.kgc = []
        for _ in range(sizekgc):
            tp = r.uleb()
            if tp >= 5:
                pt.kgc.append(("str", r.take(tp - 5).decode("utf-8", "replace")))
            elif tp == 0:
                pt.kgc.append(("func", stack.pop()))
            elif tp == 1:
                na, nh = r.uleb(), r.uleb()
                arr = [ktabk(r) for _ in range(na)]
                hsh = [(ktabk(r), ktabk(r)) for _ in range(nh)]
                pt.kgc.append(("tab", (arr, hsh)))
            else:
                pt.kgc.append(("cdata", [r.uleb() for _ in range(4 if tp == 4 else 2)]))
        pt.kn = []
        for _ in range(sizekn):
            isnum = data[r.p] & 1
            lo = r.uleb33()
            pt.kn.append(dbl(lo, r.uleb()) if isnum else i32(lo))
        pt.lines, pt.uvnames, pt.vars = None, ["uv%d" % i for i in range(sizeuv)], []
        if sizedbg:
            end = r.p + sizedbg
            w = 1 if numline < 256 else 2 if numline < 65536 else 4
            li = struct.unpack_from("<%d%s" % (sizebc, {1: "B", 2: "H", 4: "I"}[w]), data, r.p)
            r.p += w * sizebc
            pt.lines = [firstline + x for x in li]
            pt.uvnames = [r.cstr() for _ in range(sizeuv)]
            lastpc = 0
            while True:
                vn = data[r.p]
                if vn == 0:
                    r.p += 1
                    break
                if vn < 7:
                    name = FIXED_VARS[vn]
                    r.p += 1
                else:
                    name = r.cstr()
                startpc = lastpc = lastpc + r.uleb()
                pt.vars.append((name, startpc, startpc + r.uleb()))
            assert r.p == end, "debug info size mismatch"
        assert r.p - start == ln, "proto size mismatch"
        stack.append(pt)
    assert len(stack) == 1
    return stack[0]


def fmtk(v):
    if isinstance(v, str):
        s = v.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
        return '"%s"' % (s if len(s) <= 80 else s[:80] + '"..."')
    if v is None:
        return "nil"
    if v is True or v is False:
        return str(v).lower()
    if isinstance(v, float) and v.is_integer() and abs(v) < 2 ** 53:
        return str(int(v))
    return repr(v)


def ident(k):
    return isinstance(k, str) and k.isidentifier()


def wrap(x, kinds):
    return "(%s)" % x[0] if x[1] in kinds else x[0]


def const(a, text):
    return a, text, "op" if text.startswith("-") else "atom"


class Dis:
    def __init__(self, out):
        self.out = out
        self.pend, self.reads, self.writes, self.new = {}, [], [], 0

    def slot(self, pt, s, pc):
        n = 0
        for name, sp, ep in pt.vars:
            if sp > pc:
                break
            if pc < ep:
                if n == s:
                    return None if name.startswith("(") else name  # Hidden for-loop state reads like a temporary.
                n += 1
        return None

    def reg(self, pt, s, pc, dst=False):
        n = self.slot(pt, s, pc)
        if n is None and dst:
            n = self.slot(pt, s, pc + 1)
            self.new += n is not None
        if n is None:
            (self.writes if dst else self.reads).append(s)
        return n if n else "r%d" % s

    def X(self, pt, s, pc):
        # Read a register as (text, kind), taking a held single-use value if there is one.
        return self.pend.pop(s)[:2] if s in self.pend else (self.reg(pt, s, pc), "prefix")

    def multi(self, pt, s, pc):
        text, kind = self.X(pt, s, pc)
        return text if kind == "multi" else "..."

    def lhs(self, pt, pc, slots):
        self.new = 0
        names = [self.reg(pt, s, pc, True) for s in slots]
        return ("local " if self.new == len(names) else "") + ", ".join(names)

    def kstr(self, pt, d):
        return pt.kgc[len(pt.kgc) - 1 - d][1]

    def fname(self, parent, pc):
        # Guess a name for a child function from the instruction that stores it.
        if pc < len(parent.ins):
            ins = parent.ins[pc]  # instruction at pc+1
            op = OPS[ins & 0xff][0]
            a, c, b, d = (ins >> 8) & 0xff, (ins >> 16) & 0xff, ins >> 24, ins >> 16
            fa = (parent.ins[pc - 1] >> 8) & 0xff
            if op == "TSETS" and a == fa:
                return "%s.%s" % (self.reg(parent, b, pc + 1), self.kstr(parent, c))
            if op == "GSET" and a == fa:
                return self.kstr(parent, d)
        local = self.slot(parent, (parent.ins[pc - 1] >> 8) & 0xff, pc + 1)
        return local or "anonymous"

    def render(self, pt, pc, ins):
        # Returns a statement, or a (slot, text, kind) tuple for a value written to one register.
        op = ins & 0xff
        a, c, b, d = (ins >> 8) & 0xff, (ins >> 16) & 0xff, ins >> 24, ins >> 16
        name, ma, mb, md = OPS[op]
        V = lambda s: self.X(pt, s, pc)[0]
        R = lambda s: wrap(self.X(pt, s, pc), ("op",))
        P = lambda s: wrap(self.X(pt, s, pc), ("op", "atom"))
        M = lambda s: self.multi(pt, s, pc)
        W = lambda s: self.reg(pt, s, pc, True)
        tgt = pc + 1 + d - 0x8000
        if name in CMP:
            rhs = {"var": lambda: R(d), "str": lambda: fmtk(self.kstr(pt, d)), "num": lambda: fmtk(pt.kn[d]),
                   "pri": lambda: PRI[d]}[md]()
            return "if %s %s %s then" % (R(a), CMP[name], rhs)
        if name == "ISTC":
            return "if %s then %s = %s;" % (V(d), W(a), V(d))
        if name == "ISFC":
            return "if not %s then %s = %s;" % (R(d), W(a), V(d))
        if name == "IST":
            return "if %s then" % V(d)
        if name == "ISF":
            return "if not %s then" % R(d)
        if name in ("ISTYPE", "ISNUM"):
            return "%s %s %d" % (name, V(a), d)
        if name == "MOV":
            return (a,) + self.X(pt, d, pc)
        if name in ("NOT", "UNM", "LEN"):
            return a, {"NOT": "not ", "UNM": "-", "LEN": "#"}[name] + R(d), "op"
        if name[:3] in ARITH and name[3:] in ("VN", "NV", "VV"):
            o = ARITH[name[:3]]
            kc = fmtk(pt.kn[c]) if name[3:] != "VV" else R(c)
            lhs, rhs = (R(b), kc) if name[3:] != "NV" else (kc, R(b))
            return a, "%s %s %s" % (lhs, o, rhs), "op"
        if name == "POW":
            return a, "%s ^ %s" % (R(b), R(c)), "op"
        if name == "CAT":
            return a, " .. ".join(R(i) for i in range(b, c + 1)), "op"
        if name == "KSTR":
            return a, fmtk(self.kstr(pt, d)), "atom"
        if name == "KSHORT":
            return const(a, str(d - 0x10000 if d > 0x7fff else d))
        if name == "KNUM":
            return const(a, fmtk(pt.kn[d]))
        if name == "KPRI":
            return a, PRI[d], "atom"
        if name == "KNIL":
            return "%s = nil" % self.lhs(pt, pc, range(a, d + 1))
        if name == "UGET":
            return a, pt.uvnames[d], "prefix"
        if name == "USETV":
            return "%s = %s" % (pt.uvnames[a], V(d))
        if name == "USETS":
            return "%s = %s" % (pt.uvnames[a], fmtk(self.kstr(pt, d)))
        if name == "USETN":
            return "%s = %s" % (pt.uvnames[a], fmtk(pt.kn[d]))
        if name == "USETP":
            return "%s = %s" % (pt.uvnames[a], PRI[d])
        if name == "UCLO":
            return "goto L%d" % tgt
        if name == "FNEW":
            return a, "function <line %d>" % self.kstr(pt, d).firstline, "atom"
        if name == "TNEW":
            return a, "{}", "atom"
        if name == "TDUP":
            arr, hsh = self.kstr(pt, d)
            items = [fmtk(v) for v in arr[1:]] + \
                    ["%s = %s" % (k if ident(k) else "[%s]" % fmtk(k), fmtk(v)) for k, v in hsh]
            return a, "{%s}" % ", ".join(items), "atom"
        if name == "GGET":
            return a, self.kstr(pt, d), "prefix"
        if name == "GSET":
            return "%s = %s" % (self.kstr(pt, d), V(a))
        if name in ("TGETV", "TGETR"):
            return a, "%s[%s]" % (P(b), V(c)), "prefix"
        if name == "TGETS":
            k = self.kstr(pt, c)
            return a, P(b) + (".%s" % k if ident(k) else "[%s]" % fmtk(k)), "prefix"
        if name == "TGETB":
            return a, "%s[%d]" % (P(b), c), "prefix"
        if name in ("TSETV", "TSETR"):
            return "%s[%s] = %s" % (P(b), V(c), V(a))
        if name == "TSETS":
            k = self.kstr(pt, c)
            return "%s%s = %s" % (P(b), ".%s" % k if ident(k) else "[%s]" % fmtk(k), V(a))
        if name == "TSETB":
            return "%s[%d] = %s" % (P(b), c, V(a))
        if name == "TSETM":
            return "%s[%d...] = %s" % (P(a - 1), int(pt.kn[d]) & 0xffffffff, M(a))
        if name in ("CALL", "CALLM", "CALLT", "CALLMT"):
            nargs = c - 1 if name in ("CALL", "CALLT") else c
            fn = P(a)
            # With two-slot frames (FR2, 64-bit builds) the slot after the function holds the frame link.
            args = [V(a + 1 + pt.fr2 + i) for i in range(nargs)] + \
                   ([M(a + 1 + pt.fr2 + nargs)] if name in ("CALLM", "CALLMT") else [])
            method = fn[len(args[0]) + 1:] if args and fn.startswith(args[0] + ".") else ""
            if ident(method) and all(ident(p) for p in args[0].split(".")):
                call = "%s:%s(%s)" % (args[0], method, ", ".join(args[1:]))
            else:
                call = "%s(%s)" % (fn, ", ".join(args))
            if name in ("CALLT", "CALLMT"):
                return "return " + call
            if b == 0:
                return a, call, "multi"
            if b == 1:
                return call
            if b == 2:
                return a, call, "prefix"
            return "%s = %s" % (self.lhs(pt, pc, range(a, a + b - 1)), call)
        if name in ("ITERC", "ITERN"):
            return "%s = %s(%s, %s)  -- for-in step" % (", ".join(W(a + i) for i in range(b - 1)), V(a - 3), V(a - 2), V(a - 1))
        if name == "ISNEXT":
            return "goto L%d  -- for-in (pairs/next)" % tgt
        if name in ("ITERL", "IITERL"):
            return "if %s ~= nil then %s = %s; goto L%d end" % (V(a), V(a - 1), V(a), tgt)
        if name == "VARG":
            if b < 3:
                return a, "...", "multi" if b == 0 else "atom"
            return "%s = ..." % self.lhs(pt, pc, range(a, a + b - 1))
        if name == "RETM":
            return "return %s" % ", ".join([V(a + i) for i in range(d)] + [M(a + d)])
        if name == "RET":
            return "return %s" % ", ".join(V(a + i) for i in range(d - 1))
        if name == "RET0":
            return "return"
        if name == "RET1":
            return "return %s" % V(a)
        if name in ("FORI", "JFORI"):
            return "for %s = %s, %s, %s do  -- exit L%d" % (W(a + 3), V(a), V(a + 1), V(a + 2), tgt)
        if name in ("FORL", "IFORL"):
            return "end  -- for loop back to L%d" % tgt
        if name in ("LOOP", "ILOOP"):
            return "-- loop (exit L%d)" % tgt
        if name == "JMP":
            return "goto L%d" % tgt
        return "%s %d %d %d" % (name, a, b, c)

    def dump(self, pt, title):
        params = [self.slot(pt, i, 0) or "r%d" % i for i in range(pt.numparams)] + (["..."] if pt.flags & 2 else [])
        self.out.write("\n-- function %s  [lines %d-%d]%s\nfunction %s(%s)\n" % (
            title, pt.firstline, pt.lastline, "  upvalues: " + ", ".join(pt.uvnames) if pt.uvnames else "",
            title.split(" ")[0], ", ".join(params)))
        targets = set()
        for i, ins in enumerate(pt.ins):
            if OPS[ins & 0xff][3] == "jump":
                targets.add(i + 2 + (ins >> 16) - 0x8000)
        # Pass 1: count how often each temporary register write is read, so values read once can be inlined.
        uses, last, children = {}, {}, []
        for pc, ins in enumerate(pt.ins, 1):
            self.reads, self.writes = [], []
            r = self.render(pt, pc, ins)
            if isinstance(r, tuple):
                self.reg(pt, r[0], pc, True)
            for s in self.reads:
                uses[last.get(s)] = uses.get(last.get(s), 0) + 1
            for s in self.writes:
                last[s] = (pc, s)
            if OPS[ins & 0xff][0] == "FNEW":
                children.append((pc, self.kstr(pt, ins >> 16)))
        # Pass 2: hold single-use values until read; anything still held is written out before the next line or label.
        lastline = None

        def put(text, at):
            nonlocal lastline
            line = pt.lines[at - 1] if pt.lines else 0
            self.out.write("\t%s%s\n" % (text, "  -- line %d" % line if line != lastline else ""))
            lastline = line

        def flush():
            for s, (text, kind, at) in self.pend.items():
                put("r%d%s = %s" % (s, "..." if kind == "multi" else "", text), at)
            self.pend.clear()

        pc = 1
        while pc <= len(pt.ins):
            self.reads, self.writes = [], []
            if pc in targets:
                flush()
                self.out.write("::L%d::\n" % pc)
            r = self.render(pt, pc, pt.ins[pc - 1])
            if isinstance(r, tuple):
                if uses.get((pc, r[0])) == 1:
                    self.pend[r[0]] = r[1:] + (pc,)
                    pc += 1
                    continue
                r = "%s%s = %s" % (self.lhs(pt, pc, [r[0]]), "..." if r[2] == "multi" else "", r[1])
            nxt = pt.ins[pc] if pc < len(pt.ins) else 0
            skip = r.startswith("if ") and r.endswith((" then", ";")) and OPS[nxt & 0xff][0] == "JMP" and pc + 1 not in targets
            if skip:
                r += " goto L%d end" % (pc + 2 + (nxt >> 16) - 0x8000)
            flush()
            put(r, pc)
            pc += 1 + skip
        flush()
        self.out.write("end\n")
        for pc, child in children:
            self.dump(child, "%s (from %s:%d)" % (self.fname(pt, pc), title.split(" ")[0], pc))


def disassemble(data, out):
    pt = parse(data)
    out.write("-- chunk: %s\n" % pt.chunk)
    Dis(out).dump(pt, "main")


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    copied = disassembled = failed = 0
    for name, data in wsp_entries(WSP):
        dest = os.path.join(OUT, *name.split("/"))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if not data.startswith(b"\x1bLJ"):
            with open(dest, "wb") as f:
                f.write(data)
            copied += 1
            continue
        try:
            with open(dest, "w", encoding="utf-8") as f:
                disassemble(data, f)
            disassembled += 1
        except Exception as e:
            failed += 1
            print("FAILED", name, repr(e), file=sys.stderr)
    print("disassembled %d, copied %d, failed %d -> %s" % (disassembled, copied, failed, OUT))


if __name__ == "__main__":
    main()
