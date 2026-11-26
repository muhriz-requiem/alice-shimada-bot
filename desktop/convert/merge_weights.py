"""Deploy merge: native weights above the hips, patched weights below.

The engine remaps helper-bone weights with its own logic, which renders the
upper body (bust, blouse, straps, arms, head) correctly. The patch pipeline
was only needed below the waist (thigh/hips splitting), so keep its weights
there and stop overriding the torso.

usage: merge_weights.py <native.vrm> <patched.vrm> <deploy.vrm> <out.vrm> [y_cut]
"""
import json, struct, sys

COMP = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load(path):
    data = bytearray(open(path, "rb").read())
    js_len, = struct.unpack_from("<I", data, 12)
    g = json.loads(bytes(data[20:20 + js_len]).decode("utf-8"))
    return data, g, 20 + js_len + 8


def rng(g, bs, idx):
    a = g["accessors"][idx]
    bv = g["bufferViews"][a["bufferView"]]
    off = bs + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    size = COMP[a["componentType"]] * NCOMP[a["type"]]
    return off, a["count"] * size, a["componentType"], a["type"]


def arr(g, bs, idx):
    off, n, ct, ty = rng(g, bs, idx)
    return off, n, ct, ty


def decode(raw, ct, ty):
    # only VEC4 here
    fmt = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[ct]
    cnt = NCOMP[ty]
    size = COMP[ct] * cnt
    return [[struct.unpack_from("<" + fmt * cnt, raw, i)[k]
             for k in range(cnt)] for i in range(0, len(raw), size)]


def encode(rows, ct, ty):
    fmt = {5121: "B", 5123: "H", 5125: "I", 5126: "f"}[ct]
    cnt = NCOMP[ty]
    out = bytearray()
    for r in rows:
        out += struct.pack("<" + fmt * cnt, *r)
    return bytes(out)


nat_p, pat_p, dep_p, out_p = sys.argv[1:5]
y_cut = float(sys.argv[5]) if len(sys.argv) > 5 else 0.72

nat, ng, nbs = load(nat_p)
pat, pg, pbs = load(pat_p)
dep, dg, dbs = load(dep_p)

# positions from the deploy file (identical to both others)
pattr = dg["meshes"][0]["primitives"][0]["attributes"]
poff, pn, pct, pty = arr(dg, dbs, pattr["POSITION"])
nvert = pn // (COMP[pct] * NCOMP[pty])
pos = decode(bytes(dep[poff:poff + pn]), pct, pty)
assert nvert == len(pos)

for idx, tag in ((3, "WEIGHTS_0"), (4, "JOINTS_0")):
    noff, nn, nct, nty = arr(ng, nbs, idx)
    ooff, on, oct_, oty = arr(pg, pbs, idx)
    doff, dn, dct, dty = arr(dg, dbs, idx)
    assert (nct, nty) == (oct_, oty) == (dct, dty)
    nrows = decode(bytes(nat[noff:noff + nn]), nct, nty)
    prows = decode(bytes(pat[ooff:ooff + on]), nct, nty)
    assert len(nrows) == len(prows) == nvert
    merged = []
    low = 0
    for v in range(nvert):
        if pos[v][1] < y_cut:
            merged.append(prows[v])
            low += 1
        else:
            merged.append(nrows[v])
    dep[doff:doff + dn] = encode(merged, dct, dty)
    print(f"merged {tag}: {low} low verts patched, {nvert - low} native")

open(out_p, "wb").write(dep)
print(f"written {out_p} ({len(dep)} bytes)")
