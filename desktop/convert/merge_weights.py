"""Deploy merge: native weights above the waist, patched below, with an
optional list of materials forced to native regardless of y.

usage: merge_weights.py <native.vrm> <patched.vrm> <deploy.vrm> <out.vrm> [y_cut] [force_native_mats]
  force_native_mats: comma-separated material indices, e.g. "14,15,18,21"
"""
import json, struct, sys

COMP = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def load(path):
    data = bytearray(open(path, "rb").read())
    js_len, = struct.unpack_from("<I", data, 12)
    g = json.loads(bytes(data[20:20 + js_len]).decode("utf-8"))
    return data, g, 20 + js_len + 8


def arr(g, bs, idx):
    a = g["accessors"][idx]
    bv = g["bufferViews"][a["bufferView"]]
    off = bs + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    size = COMP[a["componentType"]] * NCOMP[a["type"]]
    return off, a["count"] * size, a["componentType"], a["type"]


def decode(raw, ct, ty):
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
force_native_mats = set()
if len(sys.argv) > 6:
    force_native_mats = {int(x) for x in sys.argv[6].split(",") if x.strip()}

nat, ng, nbs = load(nat_p)
pat, pg, pbs = load(pat_p)
dep, dg, dbs = load(dep_p)

# positions from the deploy file (identical to both others)
pattr = dg["meshes"][0]["primitives"][0]["attributes"]
poff, pn, pct, pty = arr(dg, dbs, pattr["POSITION"])
nvert = pn // (COMP[pct] * NCOMP[pty])
pos = decode(bytes(dep[poff:poff + pn]), pct, pty)
assert nvert == len(pos)

# vertices that must stay native regardless of y (clothing layers that
# the engine handles correctly with native weights)
force_native_verts = set()
if force_native_mats:
    for prim in dg["meshes"][0]["primitives"]:
        if prim.get("material") not in force_native_mats:
            continue
        a = dg["accessors"][prim["indices"]]
        bv = dg["bufferViews"][a["bufferView"]]
        off = dbs + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        fmt = {5121: "B", 5123: "H", 5125: "I"}[a["componentType"]]
        stride = bv.get("byteStride") or COMP[a["componentType"]]
        for i in range(a["count"]):
            force_native_verts.add(struct.unpack_from("<" + fmt, dep, off + i * stride)[0])
    print(f"force-native materials {sorted(force_native_mats)} -> {len(force_native_verts)} verts")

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
    native_count = 0
    for v in range(nvert):
        if v in force_native_verts or pos[v][1] >= y_cut:
            merged.append(nrows[v])
            native_count += 1
        else:
            merged.append(prows[v])
            low += 1
    dep[doff:doff + dn] = encode(merged, dct, dty)
    print(f"merged {tag}: {low} low verts patched, {native_count} native")

open(out_p, "wb").write(dep)
print(f"written {out_p} ({len(dep)} bytes)")
