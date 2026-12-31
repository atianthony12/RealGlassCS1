# Packs the rooms behind the glass into the two atlases the mod ships (RealGlass\Resources\rooms-night.bytes
# and rooms-day.bytes; RealGlass/Glass/RoomAtlas.cs reads them, Interiors.cginc draws them).
#
#   blender -b --factory-startup -P bake-rooms.py -- <hdri dir> <rendered dir> <rooms.txt> <look dir> <resources dir>
#
# A room of our own (make-rooms.py) takes two tiles: its shell, and beside it its two furniture layers,
# the near one in the tile's lower half, the far one in its upper. A layer's half tile is the plane at the
# layer's depth itself, wall to wall and from the floor up to "top". A photographed room (render-rooms.py's
# box_view of a panorama) takes one tile. Each room is graded to one mean, its layers with its shell.
#
# The pictures are BC1 (DXT1), encoded here: a layer's empty texels take BC1's fourth colour, transparent
# black (Microsoft, "Block Compression", BC1's 1-bit alpha), which a filtered read turns into smooth,
# premultiplied edges (Shawn Hargreaves, "Premultiplied alpha and image composition"); each mip keeps the
# share of the layer that is covered (Ignacio Castano, "Computing Alpha Mipmaps", 2010). Endpoints: the
# colours' principal axis, then least squares (Simon Brown's squish, "DXT Compression Techniques").

import bpy  # noqa: F401  (render-rooms.py's pictures)
import importlib.util
import json
import os
import struct
import sys

import numpy as np

_spec = importlib.util.spec_from_file_location("rr", os.path.join(os.path.dirname(os.path.abspath(__file__)), "render-rooms.py"))
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)

NIGHT_TILE, DAY_TILE = 512, 256
PER_ROW, ROWS = 12, 8
TOP_STEPS = 16                    # a layer's top edge: -1 + k / 16 of the half-height, k 1..32
FLOOR = 0.012                     # the darkest a layer's own texel gets, linear: OpenGL has no alpha in this format, the shader reads "nothing here" off the black
DXT1 = 10                         # Unity's TextureFormat


def srgb(c):
    c = np.clip(c, 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-8), 1.0 / 2.4) - 0.055)


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, np.power((c + 0.055) / 1.055, 2.4))


# ------------------------------------------------------------------ BC1

def q565(c):
    """Colours 0..255 to 565: (packed, the colour it stands for)."""
    r = np.clip(np.rint(c[..., 0] * 31.0 / 255.0), 0, 31).astype(np.int32)
    g = np.clip(np.rint(c[..., 1] * 63.0 / 255.0), 0, 63).astype(np.int32)
    b = np.clip(np.rint(c[..., 2] * 31.0 / 255.0), 0, 31).astype(np.int32)
    back = np.stack([(r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)], axis=-1).astype(np.float32)
    return (r << 11) | (g << 5) | b, back


def fit(P, W, three):
    """Endpoints and indices for blocks P (n, 16, 3), weights W (n, 16); three: the 3-colour mode."""
    n = P.shape[0]
    w = W[..., None]
    count = np.maximum(W.sum(axis=1), 1.0)
    mean = (P * w).sum(axis=1) / count[:, None]
    X = (P - mean[:, None, :]) * w
    cov = np.einsum("nki,nkj->nij", X, X)
    axis = np.ones((n, 3), np.float32) * np.array([0.6, 0.65, 0.5], np.float32)
    for _ in range(8):
        axis = np.einsum("nij,nj->ni", cov, axis)
        axis /= np.maximum(np.linalg.norm(axis, axis=1, keepdims=True), 1e-6)
    t = np.einsum("nki,ni->nk", X, axis)
    lo, hi = t.min(axis=1), t.max(axis=1)
    inset = (hi - lo) / 16.0
    e0 = np.clip(mean + axis * (hi - inset)[:, None], 0, 255)
    e1 = np.clip(mean + axis * (lo + inset)[:, None], 0, 255)
    ts = np.array([0.0, 1.0, 0.5] if three else [0.0, 1.0, 1 / 3.0, 2 / 3.0], np.float32)
    best = np.full(n, np.inf, np.float32)
    b0, b1, bi = np.zeros(n, np.int32), np.zeros(n, np.int32), np.zeros((n, 16), np.int32)
    for step in range(4):
        u0, c0 = q565(e0)
        u1, c1 = q565(e1)
        pal = c0[:, None, :] * (1 - ts)[None, :, None] + c1[:, None, :] * ts[None, :, None]
        d = ((P[:, :, None, :] - pal[:, None, :, :]) ** 2).sum(axis=3)
        idx = d.argmin(axis=2)
        err = (np.take_along_axis(d, idx[..., None], 2)[..., 0] * W).sum(axis=1)
        better = err < best
        best = np.where(better, err, best)
        b0, b1 = np.where(better, u0, b0), np.where(better, u1, b1)
        bi = np.where(better[:, None], idx, bi)
        if step == 3:
            break
        b = ts[idx]                               # least squares: the endpoints these indices want
        a = 1.0 - b
        aa, bb, ab = (a * a * W).sum(1), (b * b * W).sum(1), (a * b * W).sum(1)
        ax, bx = (P * (a * W)[..., None]).sum(1), (P * (b * W)[..., None]).sum(1)
        det = aa * bb - ab * ab
        ok = det > 1e-3
        inv = 1.0 / np.where(ok, det, 1.0)
        e0 = np.where(ok[:, None], np.clip((ax * bb[:, None] - bx * ab[:, None]) * inv[:, None], 0, 255), e0)
        e1 = np.where(ok[:, None], np.clip((bx * aa[:, None] - ax * ab[:, None]) * inv[:, None], 0, 255), e1)
    if three:                                     # c0 <= c1 says 3 colours and transparent
        swap = b0 > b1
        bi = np.where(swap[:, None] & (bi < 2), 1 - bi, bi)
    else:
        swap = b0 < b1
        bi = np.where(swap[:, None], bi ^ 1, bi)
    b0, b1 = np.where(swap, b1, b0), np.where(swap, b0, b1)
    if three:
        bi = np.where(W > 0, bi, 3)
    else:
        bi = np.where((b0 == b1)[:, None], 0, bi)
    return b0, b1, bi


def encode(rgb, solid):
    """rgb (h, w, 3) linear, solid (h, w) bool: its BC1 blocks' bytes, rows as the array's."""
    h, w = rgb.shape[:2]
    ph, pw = -h % 4, -w % 4
    if ph or pw:
        rgb = np.pad(rgb, ((0, ph), (0, pw), (0, 0)), mode="edge")
        solid = np.pad(solid, ((0, ph), (0, pw)), mode="edge")
    out = []
    for y in range(0, rgb.shape[0], 256):         # in strips: the working arrays are large
        c = (srgb(rgb[y:y + 256]) * 255.0).astype(np.float32)
        s = solid[y:y + 256].astype(np.float32)
        bh, bw = c.shape[0] // 4, c.shape[1] // 4
        P = c.reshape(bh, 4, bw, 4, 3).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 3)
        W = s.reshape(bh, 4, bw, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
        n = P.shape[0]
        u0, u1, idx = np.zeros(n, np.int32), np.zeros(n, np.int32), np.full((n, 16), 3, np.int32)
        k = W.sum(axis=1)
        for some, three in ((k == 16, False), ((k > 0) & (k < 16), True)):
            if some.any():
                u0[some], u1[some], idx[some] = fit(P[some], W[some], three)
        bits = np.zeros(n, np.uint32)
        for i in range(16):
            bits |= idx[:, i].astype(np.uint32) << np.uint32(2 * i)
        b = np.empty(n, dtype=[("a", "<u2"), ("b", "<u2"), ("i", "<u4")])
        b["a"], b["b"], b["i"] = u0, u1, bits
        out.append(b.tobytes())
    return b"".join(out)


# ------------------------------------------------------------------ the rooms' tiles

def load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)


def shrink(a, size):
    f = a.shape[0] // size
    return a.reshape(size, f, size, f, -1).mean(axis=(1, 3))


def grade(c, night):
    """The grading (render-rooms.py's) as a function of one colour, its constants from the whole picture c."""
    lum = rr.luma(c)
    steps = []
    def scale(x, k):
        steps.append(("k", k))
        return x * k
    def knee(x, k):
        steps.append(("s", k))
        return rr.shoulder(x, k)
    if not night:
        c = scale(c, 0.18 / float(np.exp(np.log(np.maximum(lum, 1e-4)).mean())))
        c = knee(c, 0.9)
    c = scale(c, rr.TILE_MEAN / float(rr.luma(c).mean()))
    c = knee(c, 0.8)
    c = scale(c, rr.TILE_MEAN / float(rr.luma(c).mean()))
    def run(x):
        for what, k in steps:
            x = x * k if what == "k" else rr.shoulder(x, k)
        return x
    return c, run


def bilinear(a, x, y):
    h, w = a.shape[:2]
    x, y = np.clip(x * w - 0.5, 0, w - 1.001), np.clip(y * h - 0.5, 0, h - 1.001)
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    u, v = (x - i)[..., None], (y - j)[..., None]
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def plane_share(depth, z):
    """How much of the picture, across, the plane at depth z fills."""
    cam = rr.FAR * depth / (1.0 - rr.FAR)
    return cam / (cam + z)


def place_layer(alpha, depth, z):
    """
    The plane's depth and its top. The plane ends at the walls and the floor, and what stands in front of
    it shows larger than it is: brought forward until next to nothing of the layer falls outside.
    """
    n = alpha.shape[0]
    total = max(float(alpha.sum()), 1e-6)
    s = (np.arange(n) + 0.5) / n * 2.0 - 1.0
    least = 0.5 * z
    while True:
        k = plane_share(depth, z)
        ins = np.abs(s) <= k
        inside = float(alpha[np.ix_(ins, ins)].sum())
        if inside >= 0.996 * total or z <= least:
            break
        z -= 0.04
    rows = np.nonzero(alpha.max(axis=1) > 0.25)[0]
    top = (s[rows[-1]] if len(rows) else -0.9) / k
    steps = int(np.clip(np.ceil((top + 1.0) * TOP_STEPS + 0.2), 2, 2 * TOP_STEPS))
    return z, steps, 1.0 - inside / total


def layer_tile(px, depth, z, steps, w, h):
    """A layer's picture on its own plane, w x h, premultiplied."""
    k, top, n = plane_share(depth, z), steps / float(TOP_STEPS) - 1.0, 3
    u = (np.arange(w * n) + 0.5) / (w * n) * 2.0 - 1.0
    v = (np.arange(h * n) + 0.5) / (h * n) * (top + 1.0) - 1.0
    x, y = np.meshgrid(u * k * 0.5 + 0.5, v * k * 0.5 + 0.5)
    return bilinear(px, x, y).reshape(h, n, w, n, 4).mean(axis=(1, 3))


class Atlas:
    """The tiles level by level: a level's colours and which of its texels are there."""

    def __init__(self, tile):
        self.tile = tile
        self.levels = []
        w, h = tile * PER_ROW, tile * ROWS
        while True:
            self.levels.append((np.zeros((h, w, 3), np.float32), np.ones((h, w), bool)))
            if w == 1 and h == 1:
                break
            w, h = max(w // 2, 1), max(h // 2, 1)

    def put(self, slot, rgb):
        col, row, t, lev = slot % PER_ROW, slot // PER_ROW, self.tile, 0
        while t >= 1:
            self.levels[lev][0][row * t:(row + 1) * t, col * t:(col + 1) * t] = rgb
            if t == 1:
                break
            rgb = rgb.reshape(t // 2, 2, t // 2, 2, 3).mean(axis=(1, 3))
            t, lev = t // 2, lev + 1

    def put_layer(self, slot, upper, px):
        """px (tile / 2, tile, 4) premultiplied; None: nothing there."""
        col, row, t, lev = slot % PER_ROW, slot // PER_ROW, self.tile, 0
        cover = 0.0 if px is None else float(px[..., 3].mean())
        while t >= 2:
            h = t // 2
            y, x = row * t + (h if upper else 0), col * t
            c, there = np.zeros((h, t, 3), np.float32), np.zeros((h, t), bool)
            if px is not None:
                a = px[..., 3]
                n = int(round(cover * a.size))
                if n > 0:                         # as many texels as the layer covers, the fullest
                    cut = np.partition(a.ravel(), a.size - n)[a.size - n]
                    there = (a >= max(cut, 0.02))
                    c = np.where(there[..., None], np.maximum(px[..., :3] / np.maximum(a, 0.02)[..., None], FLOOR), 0.0)
            self.levels[lev][0][y:y + h, x:x + t] = c
            self.levels[lev][1][y:y + h, x:x + t] = there
            if px is not None and h > 1:
                px = px.reshape(h // 2, 2, t // 2, 2, 4).mean(axis=(1, 3))
            t, lev = t // 2, lev + 1

    def finish(self):
        for i in range(1, len(self.levels)):      # the levels smaller than a tile: nobody reads them
            c, s = self.levels[i]
            if c.shape[0] < ROWS or c.shape[1] < PER_ROW:
                p = self.levels[i - 1][0]
                c[:] = p.mean(axis=(0, 1))

    def bytes(self):
        return b"".join(encode(c, s) for c, s in self.levels)


def write(path, atlas, pools, rooms, slots):
    data = atlas.bytes()
    w, h = atlas.tile * PER_ROW, atlas.tile * ROWS
    head = b"RGRA" + struct.pack("<8i", 3, w, h, len(atlas.levels), DXT1, PER_ROW, atlas.tile, slots) + struct.pack("<f", rr.FAR)
    head += struct.pack("<i", len(pools)) + b"".join(struct.pack("<iiff", *p) for p in pools)
    head += struct.pack("<i", len(rooms)) + b"".join(struct.pack("<ifff", *r) for r in rooms)
    with open(path, "wb") as f:
        f.write(head + struct.pack("<i", len(data)) + data)
    print("BAKE", os.path.basename(path), len(head) + 4 + len(data), "bytes", len(atlas.levels), "mips", flush=True)


def main():
    hdri, rendered, listing, look, resources = sys.argv[sys.argv.index("--") + 1:]
    os.makedirs(look, exist_ok=True)
    rooms = rr.read_rooms(listing)
    rooms.sort(key=lambda r: rr.KINDS.index(r["kind"]))
    slots = sum(2 if r["slug"].startswith("@") else 1 for r in rooms)
    if slots > PER_ROW * ROWS:
        raise ValueError("%d tiles wanted, the atlas holds %d" % (slots, PER_ROW * ROWS))
    night, day = Atlas(NIGHT_TILE), Atlas(DAY_TILE)
    info, taken, slot = [], {}, 0
    for r in rooms:
        name = r["slug"].lstrip("@")
        if r["slug"].startswith("@"):
            meta = json.load(open(os.path.join(rendered, name + ".json")))
            if meta["kind"] != r["kind"]:
                raise ValueError("%s is a %s" % (name, meta["kind"]))
            D, own = meta["depth"], [0.0, 0.0]
            planes = {}
            for phase, atlas in (("night", night), ("day", day)):
                shell = load(os.path.join(rendered, "%s_%s_shell.exr" % (name, phase)))[..., :3]
                parts = {}
                full = shell
                for part in ("far", "near"):
                    if meta[part] is not None:
                        px = load(os.path.join(rendered, "%s_%s_%s.exr" % (name, phase, part)))
                        if part not in planes:
                            planes[part] = place_layer(px[..., 3], D, meta[part])
                        parts[part] = px
                        full = px[..., :3] + (1.0 - px[..., 3:4]) * full
                _, run = grade(shrink(full, 512), phase == "night")
                t = atlas.tile
                atlas.put(slot, run(shrink(shell, t)).astype(np.float32))
                for i, part in enumerate(("near", "far")):
                    px = None
                    if part in parts:
                        z, steps, lost = planes[part]
                        px = layer_tile(parts[part], D, z, steps, t, t // 2)
                        a = px[..., 3:4]
                        px = np.concatenate([run(px[..., :3] / np.maximum(a, 1e-4)) * a, a], axis=2)
                        own[i] = steps + min(max(z / D, 0.01), 0.98)
                    atlas.put_layer(slot + 1, i == 1, px)
                rr.save_png(run(shrink(full, 512)), os.path.join(look, "%02d_%s_%s_%s.png" % (len(info), r["kind"], name, phase)))
            info.append((slot, D, own[0], own[1]))
            print("ROOM", len(info) - 1, r["kind"], name, "tile", slot, " ".join("%s z %.2f top %.2f lost %.1f%%" % (p, v[0], v[1] / TOP_STEPS - 1, v[2] * 100) for p, v in planes.items()), flush=True)
            slot += 2
            continue
        pano = rr.load_hdri(os.path.join(hdri, name + ".hdr"))
        yaw = rr.align_yaw(pano, r["yaw"])
        aspect, D = rr.SHAPES[r["kind"]]
        v = rr.box_view(pano, yaw, aspect, D, NIGHT_TILE)
        night.put(slot, rr.night_picture(v, r["lamps"]).astype(np.float32))
        day.put(slot, rr.day_picture(shrink(v, DAY_TILE)).astype(np.float32))
        rr.save_png(rr.night_picture(v, r["lamps"]), os.path.join(look, "%02d_%s_%s_night.png" % (len(info), r["kind"], name)))
        rr.save_png(rr.day_picture(v), os.path.join(look, "%02d_%s_%s_day.png" % (len(info), r["kind"], name)))
        info.append((slot, D, 0.0, 0.0))
        print("ROOM", len(info) - 1, r["kind"], name, "tile", slot, "yaw", yaw, flush=True)
        slot += 1
    pools = []
    for kind in rr.KINDS:
        idx = [i for i, r in enumerate(rooms) if r["kind"] == kind]
        pools.append((idx[0] if idx else 0, len(idx)) + rr.SHAPES[kind])
    for atlas, name in ((night, "rooms-night.bytes"), (day, "rooms-day.bytes")):
        atlas.finish()
        write(os.path.join(resources, name), atlas, pools, info, slot)
    print("BAKE OK", len(rooms), "rooms,", slot, "tiles", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ROOMS FAILED", repr(e), flush=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)
