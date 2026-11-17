"""Cut the commander's app hours calculation out of its bundle, unchanged, into one plain JS file."""
import sys, re

src = open(sys.argv[1], encoding="utf-8").read()


def balanced(i):
    """End index (exclusive) of the bracketed expression starting at src[i] in '([{', skipping strings."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack, j = [], i
    while j < len(src):
        ch = src[j]
        if ch in "`'\"":
            q = ch; j += 1
            while src[j] != q:
                if src[j] == "\\": j += 1
                elif q == "`" and src[j] == "$" and src[j + 1] == "{":
                    k = balanced(j + 1); j = k - 1
                j += 1
        elif ch in pairs:
            stack.append(pairs[ch])
        elif ch in ")]}":
            assert stack.pop() == ch
            if not stack:
                return j + 1
        j += 1
    raise ValueError


def literal(name, before):
    p = src.rfind(name + "=", 0, before)
    start = p + len(name) + 1
    return f"var {name}={src[start:balanced(start)]};"


def function(name, after):
    p = src.find(f"function {name}(", after)
    body = src.find("{", src.find(")", p))
    return src[p:balanced(body)]


anchor = src.find("function St(e)")
base = src.find("function ct(e,t=at.anchorDate)") - 4000
parts = [literal("at", base + 4000), literal("st", base + 4000), literal("bt", anchor), literal("xt", anchor)]
parts += [function(n, base) for n in ("ct", "lt", "dt", "ft", "mt")] + ["var ut=lt;"]
parts += [function(n, anchor - 10) for n in ("St", "Ct", "Tt", "Et", "Dt", "Ot")]
comp = src.find("dw=({employees:e,leaves:t=[]")
ne_start = src.find("ne=(0,C.useMemo)(", comp) + len("ne=")
d_start = src.find("D=(0,C.useMemo)(", comp) + len("D=")
parts.append(
    "function appMonth(e, t, s, l, d){var C={useMemo:function(f){return f();}};"
    f"var ee=mt(s,l,d);var ne={src[ne_start:balanced(src.index('(', ne_start + 10))]};"
    f"var D={src[d_start:balanced(src.index('(', d_start + 10))]};return {{norm:ne, rows:D}};}}"
)
parts.append("module.exports={appMonth:appMonth, Ct:Ct, ft:ft};")
open(sys.argv[2], "w", encoding="utf-8").write("\n".join(parts))
print("ok", sum(len(p) for p in parts), "chars")
