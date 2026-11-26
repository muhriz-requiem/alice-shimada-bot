"""Restore the suspender/bodice layer offset lost in PMX->VRM conversion.

The converter emitted the dress's strap/bodice surface (material 21,
arisu_cm3d2_01) as separate vertices at EXACTLY the blouse's positions
(0.00 mm gap), so the two render coplanar and z-fight (white lace patches
eating through the black straps). Push those vertices out along their
normals so the strap layer always wins the depth test.

usage: patch_strap_offset.py <vrm> <out.vrm> [offset_m] [y_min]
"""
import json, struct, sys
from array import array

COMP = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

vrm_in, vrm_out = sys.argv[1], sys.argv[2]
offset = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0015
y_min = float(sys.argv[4]) if len(sys.argv) > 4 else 0.84
STRAP_MAT = 21

data = bytearray(open(vrm_in, "rb").read())
js_len, = struct.unpack_from("<I", data, 12)
g = json.loads(bytes(data[20:20 + js_len]).decode("utf-8"))
bin_start = 20 + js_len + 8


def acc_layout(idx):
    a = g["accessors"][idx]
    bv = g["bufferViews"][a["bufferView"]]
    off = bin_start + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = bv.get("byteStride") or (COMP[a["componentType"]] * NCOMP[a["type"]])
    return off, a["count"], stride, a


prims = g["meshes"][0]["primitives"]
attrs = prims[0]["attributes"]
pos_off, nvert, pos_stride, pos_acc = acc_layout(attrs["POSITION"])
nrm_off, _, nrm_stride, nrm_acc = acc_layout(attrs["NORMAL"])
assert pos_acc["componentType"] == 5126 and nrm_acc["componentType"] == 5126

pos = array("f")
pos.frombytes(bytes(data[pos_off:pos_off + nvert * pos_stride]))
nrm = array("f")
nrm.frombytes(bytes(data[nrm_off:nrm_off + nvert * nrm_stride]))
ps = pos_stride // 4
ns = nrm_stride // 4

# vertices referenced by strap-material triangles
idx_acc = g["accessors"][prims[STRAP_MAT]["indices"]] if False else None
strap_verts = set()
for prim in prims:
    if prim.get("material") != STRAP_MAT:
        continue
    ia = g["accessors"][prim["indices"]]
    bv = g["bufferViews"][ia["bufferView"]]
    off = bin_start + bv.get("byteOffset", 0) + ia.get("byteOffset", 0)
    fmt = {5121: "B", 5123: "H", 5125: "I"}[ia["componentType"]]
    cnt = ia["count"]
    stride = bv.get("byteStride") or COMP[ia["componentType"]]
    for i in range(cnt):
        strap_verts.add(struct.unpack_from("<" + fmt, data, off + i * stride)[0])

moved = 0
for v in strap_verts:
    y = pos[v * ps + 1]
    if y < y_min:
        continue
    nx, ny, nz = nrm[v * ns], nrm[v * ns + 1], nrm[v * ns + 2]
    ln = (nx * nx + ny * ny + nz * nz) ** 0.5
    if ln < 1e-6:
        continue
    pos[v * ps] += nx / ln * offset
    pos[v * ps + 1] += ny / ln * offset
    pos[v * ps + 2] += nz / ln * offset
    moved += 1

data[pos_off:pos_off + nvert * pos_stride] = pos.tobytes()
open(vrm_out, "wb").write(data)
print(f"strap layer: {len(strap_verts)} verts, {moved} moved by {offset*1000:.1f} mm")
print(f"written {vrm_out} ({len(data)} bytes)")
