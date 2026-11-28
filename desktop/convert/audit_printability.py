"""Printability audit of a VRM: manifoldness, thin shells, alpha-card hair."""
import json, struct, sys
from collections import defaultdict

import numpy as np

COMP = {5121: ('B', 1), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def load(path):
    data = open(path, 'rb').read()
    js_len, = struct.unpack_from('<I', data, 12)
    g = json.loads(data[20:20 + js_len].decode('utf-8'))
    return data, g, 20 + js_len + 8


def read(data, g, bs, idx):
    a = g['accessors'][idx]
    bv = g['bufferViews'][a['bufferView']]
    fmt, size = COMP[a['componentType']]
    n = NCOMP[a['type']]
    off = bs + bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride') or size * n
    if a['componentType'] == 5126:
        out = np.empty((a['count'], n), dtype=np.float32)
        for i in range(a['count']):
            out[i] = struct.unpack_from('<' + fmt * n, data, off + i * stride)
        return out
    fmt_np = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32}[a['componentType']]
    out = np.empty((a['count'], n), dtype=fmt_np)
    for i in range(a['count']):
        out[i] = struct.unpack_from('<' + fmt * n, data, off + i * stride)
    return out


def main(path):
    data, g, bs = load(path)
    prims = g['meshes'][0]['primitives']
    mats = g['materials']
    imgs = g['images']
    texs = g['textures']

    all_tris = []
    per_mat = []
    for prim in prims:
        mi = prim.get('material', -1)
        pos = read(data, g, bs, prim['attributes']['POSITION'])
        idx = read(data, g, bs, prim['indices']).reshape(-1)
        tris = idx.reshape(-1, 3)
        v = pos[tris]
        area = 0.5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1)
        pbr = mats[mi].get('pbrMetallicRoughness') or {}
        ti = (pbr.get('baseColorTexture') or {}).get('index', -1)
        src = texs[ti].get('source', -1) if ti >= 0 else -1
        nm = imgs[src].get('name', '-') if src >= 0 else '-'
        per_mat.append((mi, nm, len(tris), area.sum(), len(pos)))
        all_tris.append(tris)

    print('per-material: tris, area(cm2), verts')
    for mi, nm, nt, ar, nv in sorted(per_mat, key=lambda x: -x[3]):
        print(f'  {mi:>2} {nm[:36]:<36} tris={nt:>6} area={ar*1e4:>8.1f} cm2  verts={nv:>5}')

    # global manifoldness on the raw index buffer (no welding)
    T = np.vstack(all_tris)
    e = np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    e = np.sort(e, axis=1)
    uniq, counts = np.unique(e, axis=0, return_counts=True)
    total_edges = len(uniq)
    boundary = int((counts == 1).sum())
    manifold = int((counts == 2).sum())
    nonman = int((counts > 2).sum())
    print(f'\nedges: {total_edges}  boundary={boundary} ({boundary/total_edges*100:.1f}%)  '
          f'manifold={manifold} ({manifold/total_edges*100:.1f}%)  non-manifold(>2)={nonman}')

    # welding test: how many verts coincide across primitives (separate shells)
    allpos = []
    for prim in prims:
        allpos.append(read(data, g, bs, prim['attributes']['POSITION']))
    P = np.vstack(allpos)
    key = np.round(P, 5)
    uniqp, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    print(f'vertices: {len(P)} raw, {len(uniqp)} unique positions '
          f'-> {len(P)-len(uniqp)} duplicates ({100*(len(P)-len(uniqp))/len(P):.1f}%)')

    # thin flat "card" detection: triangles whose bbox min thickness is ~0
    v = P[T]
    ext = v.max(axis=1) - v.min(axis=1)
    thin = (np.sort(ext, axis=1)[:, 0] < 1e-5)
    big = (0.5 * np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1)) > 1e-4
    print(f'perfectly flat tris: {int(thin.sum())} / {len(T)}   flat and >1cm2: {int((thin&big).sum())}')


if __name__ == '__main__':
    main(sys.argv[1])
