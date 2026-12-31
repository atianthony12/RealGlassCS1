# The kit the rooms of our own are built with (make-rooms.py): primitives gathered into meshes,
# scanned materials (Poly Haven, CC0: textures.txt), ready-made models (Poly Haven, CC0: models.txt),
# and the furniture, fittings and lights the layouts share. Runs in Blender's Python.
#
# Every piece of furniture is a PIECE ("with s.at(x, y, rot):", or a model): after a layout has run,
# Scene.split sorts the pieces into the room's shell (what is, or hugs, a wall, the floor or the
# ceiling) and two furniture layers, near and far, each with a depth of its own -- planes in depth
# behind the window, as Twinmotion's parallax windows and jiWindowBox have them. The shader
# (Interiors.cginc) draws the shell on the room's box and each layer on its plane.
#
# Metres; x across (0 the middle), y into the room (0 the window), z up. Furniture faces the window
# (-y) at rot 0.

import bpy
import bmesh
import importlib.util
import math
import mathutils
import os

import numpy as np

_spec = importlib.util.spec_from_file_location("rr", os.path.join(os.path.dirname(os.path.abspath(__file__)), "render-rooms.py"))
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)

H = 3.0                        # floor to ceiling, metres (the box's 2 half-heights)
HALF = H / 2.0
CACHE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "RealGlass-build")
MODELS = os.path.join(CACHE, "models")
TEXTURES = os.path.join(CACHE, "textures")

# The scanned materials: slug: (metres a picture spans, its mean colour, linear). A material takes the
# picture's pattern round the colour asked for: texel / mean x colour.
TEX = {
    "beige_wall_001": (2.0, (0.340, 0.262, 0.188)), "white_plaster_02": (2.5, (0.270, 0.245, 0.197)),
    "grey_plaster": (3.0, (0.265, 0.242, 0.180)), "yellow_plaster": (2.5, (0.260, 0.189, 0.074)),
    "painted_brick": (1.8, (0.194, 0.352, 0.412)), "ceiling_interior": (2.0, (0.200, 0.158, 0.130)),
    "laminate_floor_02": (1.8, (0.330, 0.218, 0.126)), "diagonal_parquet": (2.4, (0.378, 0.135, 0.037)),
    "rectangular_parquet": (2.0, (0.188, 0.107, 0.033)), "plank_flooring": (2.0, (0.171, 0.088, 0.043)),
    "dirty_carpet": (1.2, (0.037, 0.030, 0.019)), "floor_tiles_06": (2.4, (0.204, 0.169, 0.155)),
    "marble_01": (3.0, (0.443, 0.337, 0.194)), "concrete_floor_02": (3.0, (0.193, 0.162, 0.108)),
    "smooth_concrete_floor": (3.0, (0.092, 0.046, 0.022)), "garage_floor": (3.0, (0.202, 0.154, 0.095)),
    "dark_wood": (1.2, (0.113, 0.025, 0.009)), "wood_cabinet_worn_long": (1.5, (0.101, 0.030, 0.004)),
    "poly_wool_herringbone": (0.5, (0.192, 0.179, 0.165)), "rough_linen": (0.5, (0.284, 0.408, 0.613)),
    "velour_velvet": (0.6, (0.421, 0.026, 0.063)), "wool_boucle": (0.6, (0.235, 0.197, 0.158)),
    "terry_cloth": (0.4, (0.002, 0.066, 0.306)), "hessian_230": (0.4, (0.272, 0.193, 0.103)),
    "denim_fabric": (0.8, (0.079, 0.168, 0.272)), "leather_white": (0.8, (0.303, 0.289, 0.215)),
    "brown_leather": (0.8, (0.083, 0.027, 0.005)), "fabric_leather_02": (0.9, (0.220, 0.077, 0.011)),
}

# How much of a scan's pattern is kept (1 all, 0 its mean): stains and grain read far too strong at a
# room's size on a facade. And the scans taken for their pattern only, not their hue.
CONTRAST = {"white_plaster_02": 0.22, "beige_wall_001": 0.5, "grey_plaster": 0.5, "dark_wood": 0.4, "painted_brick": 0.7,
            "garage_floor": 0.6, "smooth_concrete_floor": 0.6, "marble_01": 0.6, "dirty_carpet": 0.6, "plank_flooring": 0.8}
GREY = {"painted_brick", "dirty_carpet", "rough_linen", "terry_cloth"}

# Plants: (slug, the parts kept -- a pack holds several side by side -- natural height in metres).
FLOOR_PLANTS = [
    ("potted_plant_01", None, 1.35),
    ("potted_plant_02", None, 0.84),
    ("pachira_aquatica_01", ["_bark_c", "_leaves_c"], 1.14),
    ("pachira_aquatica_01", ["_bark_d", "_leaves_d"], 1.89),
    ("pachira_aquatica_01", ["_bark_a", "_leaves_a"], 1.30),
]
DESK_PLANTS = [
    ("potted_plant_04", None),
    ("calathea_orbifolia_01", ["_b"]),
    ("anthurium_botany_01", ["_e"]),
    ("anthurium_botany_01", ["_f"]),
]

WHITE, OFFWHITE, BLACK = (0.80, 0.80, 0.78), (0.70, 0.67, 0.60), (0.025, 0.025, 0.028)
OAK, WALNUT, PINE, EBONY = (0.42, 0.27, 0.14), (0.16, 0.075, 0.035), (0.55, 0.38, 0.20), (0.035, 0.028, 0.024)
BOOKS = [(0.30, 0.05, 0.04), (0.05, 0.09, 0.22), (0.55, 0.48, 0.34), (0.06, 0.16, 0.09), (0.70, 0.67, 0.58), (0.03, 0.03, 0.035),
         (0.55, 0.26, 0.05), (0.14, 0.26, 0.38), (0.42, 0.12, 0.16), (0.62, 0.55, 0.12)]


class _At:
    def __init__(self, s, x, y, rot, z):
        self.s, self.m = s, mathutils.Matrix.Translation((x, y, z)) @ mathutils.Matrix.Rotation(math.radians(rot), 4, 'Z')

    def __enter__(self):
        s = self.s
        self.keep = s.M
        s.M = s.M @ self.m
        self.opened = s.piece is None
        if self.opened:
            s.piece = s.new_piece()
        return self

    def __exit__(self, *a):
        self.s.M = self.keep
        if self.opened:
            self.s.piece = None


class Scene:
    """Primitives gathered per material and piece into one mesh each; models; lights; the split into layers."""

    def __init__(self):
        self.meshes = {}          # (material, piece or None): bmesh
        self.smooth = set()
        self.mats = {}
        self.lights = []          # (object, night watts, day watts)
        self.templates = {}       # (slug, parts): (objects, size, [used])
        self.pieces = []          # per piece: [x0, y0, z0, x1, y1, z1]
        self.models = []          # (objects, piece)
        self.M = mathutils.Matrix.Identity(4)
        self.piece = None
        self.objects = []         # (object, piece) once built

    # ---- pieces

    def new_piece(self):
        self.pieces.append([1e9, 1e9, 1e9, -1e9, -1e9, -1e9])
        return len(self.pieces) - 1

    def at(self, x, y, rot=0.0, z=0.0):
        return _At(self, x, y, rot, z)

    def _grow(self, p):
        if self.piece is None:
            return
        b = self.pieces[self.piece]
        for i in range(3):
            b[i] = min(b[i], p[i])
            b[i + 3] = max(b[i + 3], p[i])

    def split(self, W, L):
        """
        Each piece's group: 0 the shell, 1 the near layer, 2 the far one; and the layers' depths (metres).
        A piece flat against a wall, on the floor or under the ceiling stays in the shell (its picture on
        the wall is as good); the rest go in two groups by depth (2-means, weighed by the size they
        show), each layer's plane towards the front of its group.
        """
        items = []
        group = [0] * len(self.pieces)
        for i, b in enumerate(self.pieces):
            if b[0] > b[3]:
                continue
            flat = b[2] >= 1.9 or b[5] <= 0.12 or b[1] >= L - 0.42
            side = b[4] - b[1] > 1.6 and (b[3] <= -W / 2 + 0.75 or b[0] >= W / 2 - 0.75)
            if flat or side:
                continue
            front = b[1] + 0.3 * (b[4] - b[1])
            items.append((front, max((b[3] - b[0]) * (b[5] - b[2]), 1e-3), i))
        if not items:
            return group, [None, None]
        lo, hi = min(t[0] for t in items), max(t[0] for t in items)
        c = [lo, hi]
        for _ in range(20):
            s = [[0.0, 0.0], [0.0, 0.0]]
            for y, w, _i in items:
                k = 0 if abs(y - c[0]) <= abs(y - c[1]) else 1
                s[k][0] += y * w
                s[k][1] += w
            c = [s[k][0] / s[k][1] if s[k][1] > 0 else c[k] for k in (0, 1)]
        depths = [None, None]
        for k in (0, 1):
            own = sorted((y, w, i) for y, w, i in items if (abs(y - c[0]) <= abs(y - c[1])) == (k == 0))
            if not own:
                continue
            total, run = sum(w for _, w, _i in own), 0.0
            for y, w, i in own:
                group[i] = k + 1
                run += w
                if depths[k] is None and run >= 0.4 * total:
                    depths[k] = y
        if depths[0] is None:                     # one group only: the near one
            depths = [depths[1], None]
            group = [1 if g == 2 else g for g in group]
        return group, depths

    # ---- materials

    def mat(self, name, rgb, rough=0.6, metal=0.0, emit=None, glass=False, tex=None, size=None, bump=0.6, coat=0.0, turn=False):
        """tex: a scanned material's slug, its pattern round rgb (None: its own colour); size: metres it spans."""
        if name not in self.mats:
            if rgb is None:
                rgb = TEX[tex][1]
            self.mats[name] = dict(rgb=rgb, rough=rough, metal=metal, emit=emit, glass=glass, tex=tex,
                                   size=size or (TEX[tex][0] if tex else 1.0), bump=bump, coat=coat, turn=turn)
        return name

    def colour(self, prefix, rgb, rough=0.5, **k):
        return self.mat("%s_%.3f_%.3f_%.3f" % ((prefix,) + tuple(rgb)), rgb, rough, **k)

    def glow(self, rgb, strength):
        return self.mat("glow_%.2f_%.2f_%.2f_%.1f" % (tuple(rgb) + (strength,)), (0.02, 0.02, 0.02), 0.4, emit=(rgb, strength))

    # ---- primitives

    def _bm(self, m):
        key = (m, self.piece)
        if key not in self.meshes:
            self.meshes[key] = bmesh.new()
        return self.meshes[key]

    def _place(self, verts):
        for v in verts:
            v.co = self.M @ v.co
            self._grow(v.co)

    def box(self, x0, y0, z0, x1, y1, z1, m, r=0.0, seg=2):
        """A box, its edges rounded by r metres."""
        bm = self._bm(m)
        xs, ys, zs = sorted((x0, x1)), sorted((y0, y1)), sorted((z0, z1))
        v = [bm.verts.new((xs[i], ys[j], zs[k])) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
        self._place(v)
        faces = [bm.faces.new([v[i] for i in f])
                 for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]
        r = min(r, 0.49 * min(xs[1] - xs[0], ys[1] - ys[0], zs[1] - zs[0]))
        if r > 0.0005:
            edges = {e for f in faces for e in f.edges}
            out = bmesh.ops.bevel(bm, geom=list(edges), offset=r, segments=seg, profile=0.5, affect='EDGES')
            for f in out["faces"]:
                f.smooth = True
            if r > 0.02:
                for f in faces:
                    if f.is_valid:
                        f.smooth = True

    def cushion(self, x0, y0, z0, x1, y1, z1, m, puff=3.0, sub=4):
        """A cushion, pillow or mattress: a superellipsoid filling the box (puff: 2 an ellipsoid, higher squarer)."""
        bm = self._bm(m)
        out = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        h = (abs(x1 - x0) / 2, abs(y1 - y0) / 2, abs(z1 - z0) / 2)
        for v in out["verts"]:
            n = sum(abs(a) ** puff for a in v.co) ** (1.0 / puff)
            v.co = mathutils.Vector([c[i] + h[i] * v.co[i] / n for i in range(3)])
        self._place(out["verts"])
        for f in {f for v in out["verts"] for f in v.link_faces}:
            f.smooth = True

    def cyl(self, x, y, z0, z1, r, m, seg=24, r2=None):
        bm = self._bm(m)
        out = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=z1 - z0)
        for v in out["verts"]:
            v.co += mathutils.Vector((x, y, (z0 + z1) / 2.0))
        self._place(out["verts"])
        for f in {f for v in out["verts"] for f in v.link_faces}:
            f.smooth = len(f.verts) == 4

    def bar(self, p, q, r, m, seg=10):
        """A round bar from p to q."""
        a, b = mathutils.Vector(p), mathutils.Vector(q)
        d = b - a
        bm = self._bm(m)
        out = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
        rot = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        t = mathutils.Matrix.Translation((a + b) / 2) @ rot
        for v in out["verts"]:
            v.co = t @ v.co
        self._place(out["verts"])
        for f in {f for v in out["verts"] for f in v.link_faces}:
            f.smooth = len(f.verts) == 4

    # ---- lights

    def _light(self, d, x, y, z, night, day):
        o = bpy.data.objects.new("l", d)
        o.location = self.M @ mathutils.Vector((x, y, z))
        bpy.context.scene.collection.objects.link(o)
        self.lights.append((o, night, day))

    def area(self, x, y, z, sx, sy, night, day, spot=None):
        d = bpy.data.lights.new("l", 'AREA')
        d.shape = 'RECTANGLE'
        d.size, d.size_y = sx, sy
        if spot is not None:
            d.spread = math.radians(spot)
        self._light(d, x, y, z, night, day)

    def point(self, x, y, z, night, day, radius=0.05):
        d = bpy.data.lights.new("p", 'POINT')
        d.shadow_soft_size = radius
        self._light(d, x, y, z, night, day)

    # ---- ready-made models

    def model(self, slug, x, y, rot=0.0, z=0.0, parts=None, height=None, scale=1.0, width=None):
        """
        A ready-made model, its footprint's middle at x, y, standing at z, turned rot degrees: imported
        once a scene (the parts named kept, the rest deleted), its copies sharing its meshes.
        height / width: scaled to that; else scale. Its size.
        """
        key = (slug, tuple(parts) if parts else None)
        sc = bpy.context.scene
        if key not in self.templates:
            path = os.path.join(MODELS, slug, slug + ".gltf")
            if not os.path.exists(path):
                raise IOError("model %s not downloaded (run fetch-models.ps1)" % slug)
            before = set(sc.objects)
            bpy.ops.import_scene.gltf(filepath=path)
            keep = []
            bpy.context.view_layer.update()
            for o in [o for o in sc.objects if o not in before]:
                if o.type == 'MESH' and (not parts or any(o.name.split(".")[0].endswith(p) for p in parts)):
                    keep.append(o)
            for o in keep:                        # their places kept, their parents and animations gone (an animated part jumps back at the render)
                o.animation_data_clear()
                w = o.matrix_world.copy()
                o.parent = None
                o.matrix_world = w
            for o in [o for o in sc.objects if o not in before and o not in keep]:
                bpy.data.objects.remove(o, do_unlink=True)
            if not keep:
                raise ValueError("model %s: no part %s" % (slug, parts))
            bpy.context.view_layer.update()
            lo, hi = [1e9] * 3, [-1e9] * 3
            for o in keep:
                for c in o.bound_box:
                    w = o.matrix_world @ mathutils.Vector(c)
                    lo = [min(lo[i], w[i]) for i in range(3)]
                    hi = [max(hi[i], w[i]) for i in range(3)]
            shift = mathutils.Matrix.Translation((-(lo[0] + hi[0]) / 2.0, -(lo[1] + hi[1]) / 2.0, -lo[2]))
            for o in keep:
                o.matrix_world = shift @ o.matrix_world
            self.templates[key] = (keep, [hi[i] - lo[i] for i in range(3)], [False], [o.matrix_world.copy() for o in keep])
        objs, size, used, own = self.templates[key]
        if height is not None:
            scale = height / max(size[2], 1e-3)
        elif width is not None:
            scale = width / max(size[0], 1e-3)
        with self.at(x, y, rot, z):
            t = self.M @ mathutils.Matrix.Scale(scale, 4)
            for a in (-0.5, 0.5):
                for b in (-0.5, 0.5):
                    for c in (0.0, 1.0):
                        self._grow(t @ mathutils.Vector((size[0] * a, size[1] * b, size[2] * c)))
            placed = []
            for o, w in zip(objs, own):
                c = o if not used[0] else o.copy()
                if used[0]:
                    sc.collection.objects.link(c)
                c.matrix_world = t @ w
                placed.append(c)
            used[0] = True
            self.models.append((placed, self.piece))
        return [v * scale for v in size]

    # ---- the meshes, once the layout has run

    def _material(self, name):
        spec = self.mats[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        p = nt.nodes["Principled BSDF"]
        rgb = tuple(spec["rgb"])
        p.inputs["Base Color"].default_value = (*rgb, 1.0)
        p.inputs["Roughness"].default_value = spec["rough"]
        p.inputs["Metallic"].default_value = spec["metal"]
        p.inputs["Coat Weight"].default_value = spec["coat"]
        if spec["glass"]:
            p.inputs["Transmission Weight"].default_value = 1.0
            p.inputs["Roughness"].default_value = 0.02
        if spec["emit"] is not None:
            c, strength = spec["emit"]
            p.inputs["Emission Color"].default_value = (*c, 1.0)
            p.inputs["Emission Strength"].default_value = strength
        if spec["tex"]:
            slug = spec["tex"]
            mean = TEX[slug][1]
            def image(which, colour):
                n = nt.nodes.new("ShaderNodeTexImage")
                n.image = bpy.data.images.load(os.path.join(TEXTURES, slug, which + ".jpg"), check_existing=True)
                n.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
                return n
            d = image("diff", True)
            mul = nt.nodes.new("ShaderNodeVectorMath")
            mul.operation = 'MULTIPLY'
            mul.inputs[1].default_value = tuple(min(rgb[i] / mean[i], 60.0) for i in range(3))
            low = nt.nodes.new("ShaderNodeVectorMath")
            low.operation = 'MINIMUM'
            low.inputs[1].default_value = (0.9, 0.9, 0.9)
            if slug in GREY:
                bw = nt.nodes.new("ShaderNodeRGBToBW")
                lum = 0.2126 * mean[0] + 0.7152 * mean[1] + 0.0722 * mean[2]
                mul.inputs[1].default_value = tuple(c / lum for c in rgb)
                nt.links.new(d.outputs[0], bw.inputs[0])
                nt.links.new(bw.outputs[0], mul.inputs[0])
            else:
                nt.links.new(d.outputs[0], mul.inputs[0])
            keep = nt.nodes.new("ShaderNodeMix")
            keep.data_type = 'VECTOR'
            by = {i.identifier: i for i in keep.inputs}      # (its sockets share their names)
            by["Factor_Float"].default_value = CONTRAST.get(slug, 1.0)
            by["A_Vector"].default_value = rgb
            nt.links.new(mul.outputs[0], by["B_Vector"])
            nt.links.new([o for o in keep.outputs if o.identifier == "Result_Vector"][0], low.inputs[0])
            nt.links.new(low.outputs[0], p.inputs["Base Color"])
            nor = image("nor", False)
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs[0].default_value = spec["bump"]
            nt.links.new(nor.outputs[0], nm.inputs[1])
            nt.links.new(nm.outputs[0], p.inputs["Normal"])
            ro = image("rough", False)
            f = nt.nodes.new("ShaderNodeMath")     # the scan's roughness round the one asked for
            f.operation = 'MULTIPLY'
            f.inputs[1].default_value = spec["rough"] / 0.6
            f.use_clamp = True
            nt.links.new(ro.outputs[0], f.inputs[0])
            nt.links.new(f.outputs[0], p.inputs["Roughness"])
        return m

    def build(self):
        sc = bpy.context.scene
        made = {}
        for (name, piece), bm in self.meshes.items():
            spec = self.mats[name]
            bm.normal_update()
            if spec["tex"]:
                # Metres on each face's own plane, over what the picture spans.
                uv = bm.loops.layers.uv.new("uv")
                k = 1.0 / spec["size"]
                turn = spec["turn"]
                shift = 0.37 * (piece or 0)
                for f in bm.faces:
                    n = f.normal
                    a = max(range(3), key=lambda i: abs(n[i]))
                    u, v = ((1, 2), (0, 2), (0, 1))[a]
                    if turn:
                        u, v = v, u
                    for l in f.loops:
                        l[uv].uv = (l.vert.co[u] * k + shift, l.vert.co[v] * k + shift * 1.7)
            me = bpy.data.meshes.new(name)
            bm.to_mesh(me)
            bm.free()
            if name not in made:
                made[name] = self._material(name)
            me.materials.append(made[name])
            o = bpy.data.objects.new(name, me)
            sc.collection.objects.link(o)
            self.objects.append((o, piece))
        self.meshes = {}
        for objs, piece in self.models:
            self.objects += [(o, piece) for o in objs]


class Room:
    """A room of a kind's shape (or a depth of its own, metres) and what stands in it."""

    def __init__(self, s, kind, r, depth=None):
        self.s, self.r, self.kind = s, r, kind
        a, d = rr.SHAPES[kind]
        self.A, self.D = a, (depth / HALF if depth else d)
        self.W = 2.0 * a * HALF               # across, metres
        self.L = self.D * HALF                # deep, metres
        self.x0, self.x1 = -self.W / 2.0, self.W / 2.0

    # ------------------------------------------------------------ materials the rooms share

    def wood(self, rgb=None, rough=0.42, grain=True):
        c = rgb or self.r.choice([OAK, WALNUT, PINE])
        return self.s.colour("wood", c, rough, tex="dark_wood" if grain else None, bump=0.25)

    def metal(self, rgb=(0.55, 0.55, 0.57), rough=0.32):
        return self.s.colour("metal", rgb, rough, metal=0.9)

    def paint(self, rgb, rough=0.45):
        return self.s.colour("paint", rgb, rough)

    def fabric(self, rgb, tex="rough_linen", rough=0.9):
        return self.s.colour("fabric_" + tex, rgb, rough, tex=tex, bump=1.0)

    def leather(self, rgb):
        return self.s.colour("leather", rgb, 0.45, tex="leather_white", bump=0.8)

    # ------------------------------------------------------------ the shell

    def shell(self, floor, wall, back=None, left=None, right=None, ceil=None, skirt=WHITE, crown=False):
        # (Trims start before the window's plane: their ends would show dark in the picture's corners.)
        s, L = self.s, self.L
        ceil = ceil or s.mat("ceiling", (0.78, 0.78, 0.76), 0.9, tex="white_plaster_02", bump=0.2)
        s.box(self.x0, 0, -0.05, self.x1, L, 0, floor)
        s.box(self.x0, 0, H, self.x1, L, H + 0.05, ceil)
        s.box(self.x0 - 0.1, 0, 0, self.x0, L, H, left or wall)
        s.box(self.x1, 0, 0, self.x1 + 0.1, L, H, right or wall)
        s.box(self.x0 - 0.1, L, 0, self.x1 + 0.1, L + 0.1, H, back or wall)
        if skirt:
            sk = self.paint(skirt, 0.4)
            s.box(self.x0, L - 0.018, 0, self.x1, L, 0.1, sk, r=0.004)
            s.box(self.x0, -0.5, 0, self.x0 + 0.018, L, 0.1, sk, r=0.004)
            s.box(self.x1 - 0.018, -0.5, 0, self.x1, L, 0.1, sk, r=0.004)
        if crown:
            c = self.paint(WHITE, 0.5)
            for (a, b, o) in ((0.0, 0.05, 0.10), (0.05, 0.09, 0.05)):
                s.box(self.x0, L - o, H - b, self.x1, L, H - a, c)
                s.box(self.x0, -0.5, H - b, self.x0 + o, L, H - a, c)
                s.box(self.x1 - o, -0.5, H - b, self.x1, L, H - a, c)

    def wainscot(self, h=1.0, rgb=WHITE):
        """Panelling up the back and side walls: a rail and raised frames."""
        s, L, p = self.s, self.L, self.paint(rgb, 0.4)
        s.box(self.x0, L - 0.02, 0.1, self.x1, L, h, p)
        s.box(self.x0, L - 0.045, h, self.x1, L, h + 0.04, p, r=0.01)
        for x0 in (self.x0, self.x1 - 0.02):
            s.box(x0, -0.5, 0.1, x0 + 0.02, L, h, p)
        s.box(self.x0, -0.5, h, self.x0 + 0.045, L, h + 0.04, p, r=0.01)
        s.box(self.x1 - 0.045, -0.5, h, self.x1, L, h + 0.04, p, r=0.01)
        def frame(a0, a1, put):
            for (u0, v0, u1, v1) in ((a0, 0.2, a1, 0.225), (a0, h - 0.125, a1, h - 0.1), (a0, 0.2, a0 + 0.025, h - 0.1), (a1 - 0.025, 0.2, a1, h - 0.1)):
                put(u0, v0, u1, v1)
        n = max(int(self.W / 0.75), 1)
        for i in range(n):
            w = self.W / n
            frame(self.x0 + i * w + 0.08, self.x0 + (i + 1) * w - 0.08, lambda a, b, c, d: s.box(a, L - 0.034, b, c, L - 0.02, d, p, r=0.004))
        n = max(int(L / 0.75), 1)
        for i in range(n):
            w = L / n
            for left in (True, False):
                x = self.x0 + 0.02 if left else self.x1 - 0.034
                frame(i * w + 0.08, (i + 1) * w - 0.08, lambda a, b, c, d: s.box(x, a, b, x + 0.014, c, d, p, r=0.004))

    def tile_ceiling(self):
        """An office's hung ceiling: 60 cm tiles in a grid, a grille or two, a detector."""
        s = self.s
        g = self.paint((0.62, 0.62, 0.61), 0.5)
        x = self.x0
        while x <= self.x1 + 1e-6:
            s.box(x - 0.012, 0, H - 0.01, x + 0.012, self.L, H, g)
            x += 0.6
        y = 0.0
        while y <= self.L + 1e-6:
            s.box(self.x0, y - 0.012, H - 0.01, self.x1, y + 0.012, H, g)
            y += 0.6
        dark = self.paint((0.12, 0.12, 0.12), 0.6)
        for (gx, gy) in ((self.x0 + 0.9, self.L * 0.5), (self.x1 - 0.9, self.L * 0.5)):
            for k in range(7):
                s.box(gx - 0.27, gy - 0.25 + k * 0.08, H - 0.016, gx + 0.27, gy - 0.21 + k * 0.08, H - 0.009, dark)
        s.cyl(0.3, self.L * 0.35, H - 0.05, H - 0.008, 0.055, self.paint(WHITE))

    def fittings(self):
        """What every wall has: sockets low, a switch by the door."""
        s, L, p = self.s, self.L, self.paint((0.72, 0.72, 0.70), 0.35)
        for x in (self.x0 + 0.7, self.x1 - 0.8):
            s.box(x - 0.075, L - 0.012, 0.27, x + 0.075, L, 0.35, p, r=0.004)
        for y in (1.2, L - 1.1):
            s.box(self.x0, y - 0.075, 0.27, self.x0 + 0.012, y + 0.075, 0.35, p, r=0.004)
            s.box(self.x1 - 0.012, y - 0.075, 0.27, self.x1, y + 0.075, 0.35, p, r=0.004)

    def door(self, x, w=0.9, h=2.1, rgb=None, glazed=False):
        s, L, r = self.s, self.L, self.r
        frame = self.paint((0.74, 0.74, 0.72), 0.4)
        leaf = self.paint(rgb, 0.4) if rgb else self.wood(r.choice([OAK, WALNUT]))
        s.box(x - w / 2 - 0.07, L - 0.045, 0, x - w / 2, L, h + 0.07, frame, r=0.006)
        s.box(x + w / 2, L - 0.045, 0, x + w / 2 + 0.07, L, h + 0.07, frame, r=0.006)
        s.box(x - w / 2 - 0.07, L - 0.045, h, x + w / 2 + 0.07, L, h + 0.07, frame, r=0.006)
        s.box(x - w / 2, L - 0.03, 0.01, x + w / 2, L - 0.004, h, leaf)
        if glazed:
            s.box(x - w / 2 + 0.14, L - 0.034, 1.0, x + w / 2 - 0.14, L - 0.03, h - 0.16, s.glow((0.75, 0.8, 0.85), 0.35))
        else:
            for (z0, z1) in ((0.22, 0.92), (1.06, h - 0.18)):
                s.box(x - w / 2 + 0.13, L - 0.038, z0, x + w / 2 - 0.13, L - 0.03, z1, leaf, r=0.008)
        m = self.metal((0.6, 0.58, 0.55), 0.25)
        s.box(x + w / 2 - 0.12, L - 0.05, 0.99, x + w / 2 - 0.08, L - 0.03, 1.09, m, r=0.005)
        s.bar((x + w / 2 - 0.1, L - 0.075, 1.05), (x + w / 2 - 0.23, L - 0.075, 1.05), 0.01, m)

    def picture(self, x, z, w, h, wall="back", y=0.0):
        """A framed print: an abstract of ours (plain shapes), on the back wall or a side one at y."""
        s, r, L = self.s, self.r, self.L
        frame = r.choice([self.paint(BLACK, 0.3), self.wood(OAK), self.wood(WALNUT), self.paint(WHITE, 0.3)])
        mount = self.paint((0.76, 0.75, 0.71), 0.8)
        pal = r.choice([[(0.62, 0.36, 0.16), (0.12, 0.2, 0.26), (0.7, 0.62, 0.48)], [(0.1, 0.22, 0.2), (0.5, 0.5, 0.4), (0.68, 0.32, 0.2)],
                        [(0.06, 0.07, 0.09), (0.55, 0.54, 0.5), (0.3, 0.3, 0.3)], [(0.2, 0.3, 0.45), (0.72, 0.66, 0.5), (0.45, 0.16, 0.12)]])
        inks = [self.paint(c, 0.85) for c in pal]
        def put(a0, d0, b0, a1, d1, b1, m, rad=0.0):
            if wall == "back":
                s.box(x + a0, L - d1, z + b0, x + a1, L - d0, z + b1, m, r=rad)
            elif wall == "left":
                s.box(self.x0 + d0, y + a0, z + b0, self.x0 + d1, y + a1, z + b1, m, r=rad)
            else:
                s.box(self.x1 - d1, y + a0, z + b0, self.x1 - d0, y + a1, z + b1, m, r=rad)
        put(-w / 2, 0.0, 0.0, w / 2, 0.028, h, frame, 0.004)
        put(-w / 2 + 0.02, 0.0, 0.02, w / 2 - 0.02, 0.030, h - 0.02, mount)
        a, b = w / 2 - 0.02 - 0.16 * w, 0.02 + 0.14 * h
        put(-a, 0.0, b, a, 0.031, h - b, inks[2])
        horizon = b + (h - 2 * b) * r.uniform(0.3, 0.6)
        put(-a, 0.0, b, a, 0.032, horizon, inks[0])
        for k in range(r.randint(1, 3)):
            u = r.uniform(-a, a * 0.4)
            v = r.uniform(b, h - b - 0.1 * h)
            put(u, 0.0, v, min(u + r.uniform(0.2, 0.7) * w, a), 0.033 + 0.0005 * k, min(v + r.uniform(0.08, 0.25) * h, h - b), inks[(k + 1) % 3])

    def clock(self, x, z, rad=0.16):
        s, L = self.s, self.L
        s.bar((x, L, z), (x, L - 0.03, z), rad, self.paint(BLACK, 0.3), seg=32)
        s.bar((x, L, z), (x, L - 0.032, z), rad * 0.9, self.paint(WHITE, 0.6), seg=32)
        ink = self.paint(BLACK, 0.3)
        s.box(x - 0.005, L - 0.036, z, x + 0.005, L - 0.033, z + rad * 0.75, ink)
        s.box(x, L - 0.036, z - 0.006, x + rad * 0.5, L - 0.033, z + 0.006, ink)

    # ------------------------------------------------------------ lights

    def lights(self, style, day=1.0, gain=1.0):
        """square 60 cm panels, linear recessed strips, pendant hung strips, down downlights, track spots."""
        s = self.s
        panel = s.mat("panel", (1, 1, 1), 0.5, emit=((1, 1, 1), 6.0))
        black = self.paint((0.04, 0.04, 0.04), 0.4)
        if style == "square":
            nx, ny = max(int(round(self.W / 2.4)), 2), max(int(round(self.L / 2.4)), 2)
            for i in range(nx):
                for j in range(ny):
                    x = self.x0 + 0.3 + 0.6 * round(((i + 0.5) * self.W / nx - 0.3) / 0.6)
                    y = 0.3 + 0.6 * round(((j + 0.5) * self.L / ny - 0.3) / 0.6)
                    s.box(x - 0.285, y - 0.285, H - 0.02, x + 0.285, y + 0.285, H - 0.012, panel)
                    s.area(x, y, H - 0.03, 0.56, 0.56, 60 * gain, 60 * day)
        elif style == "linear":
            nx = max(int(round(self.W / 2.0)), 2)
            for i in range(nx):
                x = self.x0 + (i + 0.5) * self.W / nx
                for y0 in np.arange(0.6, self.L - 1.0, 1.8):
                    s.box(x - 0.06, y0, H - 0.015, x + 0.06, y0 + 1.4, H - 0.005, panel)
                    s.area(x, y0 + 0.7, H - 0.03, 0.12, 1.4, 45 * gain, 45 * day)
        elif style == "pendant":
            nx = max(int(round(self.W / 2.2)), 2)
            for i in range(nx):
                x = self.x0 + (i + 0.5) * self.W / nx
                for yc in np.arange(1.4, self.L - 0.6, 2.2):
                    s.box(x - 0.05, yc - 0.8, 2.52, x + 0.05, yc + 0.8, 2.59, black, r=0.006)
                    s.box(x - 0.04, yc - 0.78, 2.513, x + 0.04, yc + 0.78, 2.52, panel)
                    for yy in (yc - 0.7, yc + 0.7):
                        s.bar((x, yy, 2.59), (x, yy, H), 0.003, black, seg=5)
                    s.area(x, yc, 2.50, 0.1, 1.56, 55 * gain, 55 * day)
        elif style == "track":
            lens = s.mat("lens", (1, 1, 1), 0.5, emit=((1, 1, 1), 18.0))
            for i in range(3):
                y = (i + 0.7) * self.L / 3.4
                s.box(self.x0 + 0.3, y - 0.018, H - 0.03, self.x1 - 0.3, y + 0.018, H, black)
                for k in range(5):
                    x = self.x0 + (k + 0.5) * self.W / 5
                    s.cyl(x, y, H - 0.21, H - 0.06, 0.045, black)
                    s.cyl(x, y, H - 0.213, H - 0.21, 0.036, lens)
                    s.area(x, y, H - 0.225, 0.07, 0.07, 28 * gain, 28 * day, spot=70)
        else:
            disc = s.mat("disc", (1, 1, 1), 0.5, emit=((1, 1, 1), 14.0))
            ring = self.paint((0.6, 0.6, 0.6), 0.3)
            nx, ny = max(int(round(self.W / 1.5)), 3), max(int(round(self.L / 1.5)), 3)
            for i in range(nx):
                for j in range(ny):
                    x = self.x0 + (i + 0.5) * self.W / nx
                    y = (j + 0.5) * self.L / ny
                    s.cyl(x, y, H - 0.008, H - 0.001, 0.07, ring)
                    s.cyl(x, y, H - 0.011, H - 0.008, 0.052, disc)
                    s.area(x, y, H - 0.02, 0.1, 0.1, 20 * gain, 20 * day, spot=80)

    def dome(self, x, y, z=2.05, rad=0.2, rgb=None, night=32.0, day=8.0):
        """A metal dome on a cord."""
        s = self.s
        c = self.s.colour("dome", rgb or self.r.choice([BLACK, (0.5, 0.33, 0.12), WHITE, (0.1, 0.2, 0.18)]), 0.35, metal=0.3)
        with s.at(x, y, 0, z):
            s.cyl(0, 0, 0, 0.17, rad, c, seg=32, r2=rad * 0.3)
            s.cyl(0, 0, 0.17, 0.22, 0.03, c)
            s.cyl(0, 0, -0.006, 0.0, rad * 0.86, s.mat("bulb", (1, 1, 1), 0.5, emit=((1, 0.97, 0.9), 9.0)))
            s.bar((0, 0, 0.2), (0, 0, H - z), 0.004, self.paint(BLACK), seg=5)
        s.point(x, y, z - 0.06, night, day, radius=0.08)

    def ceiling_lamp(self, x, y, drop=0.8, night=45.0):
        s = self.s
        self.s.model("modern_ceiling_lamp_01", x, y, z=H - drop, height=drop)
        s.point(x, y, H - drop - 0.05, night, 0.0, radius=0.16)

    def shade_lamp(self, x, y, z, base=0.3, rad=0.15, night=16.0):
        """A table lamp (z above the floor) or a standing one (z 0, base 1.4): a stem, a lit fabric shade."""
        s = self.s
        b = self.metal(self.r.choice([(0.5, 0.36, 0.14), (0.05, 0.05, 0.05), (0.55, 0.55, 0.55)]), 0.3)
        shade = s.mat("lampshade", (0.9, 0.86, 0.76), 0.8, emit=((1.0, 0.94, 0.82), 2.4))
        with s.at(x, y, 0, z):
            s.cyl(0, 0, 0, 0.025, rad * 0.62, b)
            s.cyl(0, 0, 0.02, base + 0.05, 0.011, b, seg=10)
            s.cyl(0, 0, base, base + 0.24, rad, shade, seg=32, r2=rad * 0.78)
        s.point(x, y, z + base + 0.13, night, 0.0, radius=0.1)

    # ------------------------------------------------------------ plants, rugs, books, small things

    def model(self, *a, **k):
        return self.s.model(*a, **k)

    def plant(self, x, y, tall=1.3):
        r = self.r
        options = sorted(FLOOR_PLANTS, key=lambda p: abs(p[2] - tall) + r.uniform(0.0, 0.35))
        slug, parts, natural = options[0]
        k = min(max(tall / natural, 0.85), 1.25)
        with self.s.at(x, y):
            if parts:                             # the pack's trees come without a pot
                pot = self.s.colour("pot", r.choice([(0.6, 0.58, 0.54), (0.06, 0.06, 0.065), (0.4, 0.2, 0.11)]), 0.6)
                self.s.cyl(0, 0, 0, 0.3, 0.13, pot, r2=0.18)
                self.s.cyl(0, 0, 0.3, 0.301, 0.165, self.paint((0.04, 0.025, 0.015), 0.95))
                self.model(slug, 0, 0, rot=r.uniform(0, 360), z=0.27, parts=parts, scale=k * 0.85)
            else:
                self.model(slug, 0, 0, rot=r.uniform(0, 360), parts=parts, scale=k)

    def small_plant(self, x, y, z):
        slug, parts = self.r.choice(DESK_PLANTS)
        with self.s.at(x, y, 0, z):
            if parts:
                self.s.cyl(0, 0, 0, 0.1, 0.05, self.paint((0.6, 0.58, 0.55), 0.5), r2=0.065)
                self.model(slug, 0, 0, rot=self.r.uniform(0, 360), z=0.09, parts=parts, scale=0.7)
            else:
                self.model(slug, 0, 0, rot=self.r.uniform(0, 360), parts=parts)

    def rug(self, x, y, w, d, rgb=None, tex=None):
        s, r = self.s, self.r
        c = rgb or r.choice([(0.42, 0.37, 0.29), (0.16, 0.19, 0.26), (0.40, 0.17, 0.12), (0.62, 0.59, 0.52), (0.13, 0.18, 0.15)])
        body = self.fabric(c, tex or r.choice(["wool_boucle", "hessian_230", "poly_wool_herringbone"]))
        edge = self.fabric(tuple(v * 0.45 for v in c), "poly_wool_herringbone")
        s.box(x - w / 2, y - d / 2, 0.0, x + w / 2, y + d / 2, 0.014, edge, r=0.004)
        s.box(x - w / 2 + 0.09, y - d / 2 + 0.09, 0.0, x + w / 2 - 0.09, y + d / 2 - 0.09, 0.017, body, r=0.004)

    def books(self, x0, x1, y0, y1, z, room, fill=0.9, palette=None):
        """A row of books on a shelf (spines to -y), some leaning gaps, up to room metres tall."""
        s, r = self.s, self.r
        x = x0
        pal = palette or BOOKS
        while x < x1 - 0.03:
            if r.random() > fill:
                x += r.uniform(0.06, 0.25)
                continue
            w = r.uniform(0.018, 0.05)
            c = r.choice(pal)
            m = s.colour("book", c, 0.7)
            d = r.uniform(0.0, 0.05)
            h = min(r.uniform(0.18, 0.31), room - 0.02)
            s.box(x, y0 + d, z, min(x + w, x1), y1, z + h, m)
            if r.random() < 0.4:
                s.box(x + 0.002, y0 + d - 0.001, z + h * 0.7, min(x + w, x1) - 0.002, y0 + d, z + h * 0.78, self.paint((0.6, 0.5, 0.25), 0.5))
            x += w + 0.002

    def binders(self, x0, x1, y0, y1, z, room, fill=0.85):
        s, r = self.s, self.r
        x = x0
        c = r.choice([(0.05, 0.05, 0.055), (0.06, 0.12, 0.32), (0.6, 0.6, 0.58), (0.35, 0.05, 0.05)])
        while x < x1 - 0.06:
            if r.random() > fill:
                x += r.uniform(0.08, 0.3)
                if r.random() < 0.3:
                    c = r.choice([(0.05, 0.05, 0.055), (0.06, 0.12, 0.32), (0.6, 0.6, 0.58), (0.35, 0.05, 0.05)])
                continue
            w = r.choice([0.05, 0.075])
            h = min(0.31, room - 0.02)
            s.box(x, y0, z, x + w, y1, z + h, self.paint(c, 0.5))
            s.box(x + 0.01, y0 - 0.001, z + h * 0.55, x + w - 0.01, y0, z + h * 0.85, self.paint(OFFWHITE, 0.8))
            x += w + 0.003

    def bookcase(self, x0, x1, h, rows, depth=0.32, wood=None, what="books", y1=None, back=True):
        """Shelves against the back wall (or their back at y1), filled: books, binders or a mix with things."""
        s, r = self.s, self.r
        y1 = self.L if y1 is None else y1
        y0 = y1 - depth
        m = wood or r.choice([self.wood(WALNUT), self.wood(OAK), self.paint(WHITE, 0.4)])
        if back:
            s.box(x0, y1 - 0.012, 0, x1, y1, h, m)
        n = max(int(round((x1 - x0) / 0.9)), 1)
        for i in range(n + 1):
            xx = x0 + (x1 - x0) * i / n
            s.box(xx - 0.013, y0, 0, xx + 0.013, y1, h, m, r=0.002)
        for k in range(rows + 1):
            z = 0.06 + k * (h - 0.085) / rows
            s.box(x0, y0 + 0.004, z, x1, y1, z + 0.024, m, r=0.002)
        gap = (h - 0.085) / rows - 0.024
        for k in range(rows):
            z = 0.06 + k * (h - 0.085) / rows + 0.024
            for i in range(n):
                a, b = x0 + (x1 - x0) * i / n + 0.02, x0 + (x1 - x0) * (i + 1) / n - 0.02
                u = r.random()
                if what == "binders" and u < 0.85:
                    self.binders(a, b, y0 + 0.03, y1 - 0.03, z, gap)
                elif what == "books" and u < 0.8 or u < 0.55:
                    self.books(a, b, y0 + 0.04, y1 - 0.05, z, gap)
                elif u < 0.9:
                    w = min(b - a, 0.36)
                    box = self.fabric(r.choice([(0.4, 0.33, 0.24), (0.2, 0.22, 0.25), (0.55, 0.52, 0.46)]), "hessian_230")
                    s.box(a + 0.02, y0 + 0.02, z, a + w - 0.02, y1 - 0.04, z + gap * 0.72, box, r=0.012)
                    if b - a > 0.7:
                        self.books(a + w + 0.04, b, y0 + 0.04, y1 - 0.05, z, gap)
                else:
                    self.trinket((a + b) / 2, (y0 + y1) / 2, z, gap)

    def trinket(self, x, y, z, room=0.4):
        """A vase, a bowl, a small plant, a candle: something on a surface."""
        s, r = self.s, self.r
        u = r.random()
        if u < 0.35 and room > 0.3:
            self.small_plant(x, y, z)
        elif u < 0.6:
            self.model(r.choice(["ceramic_vase_01", "ceramic_vase_03"]), x, y, z=z, height=min(0.36, room * 0.85))
        elif u < 0.75:
            self.model("wooden_bowl_01", x, y, z=z)
        else:
            c = r.choice([(0.5, 0.2, 0.1), (0.1, 0.2, 0.24), (0.62, 0.6, 0.55)])
            s.cyl(x - 0.05, y, z, z + 0.16, 0.045, s.colour("pottery", c, 0.35), r2=0.03)
            s.cyl(x + 0.07, y - 0.02, z, z + 0.09, 0.05, s.colour("pottery", (0.6, 0.57, 0.5), 0.35), r2=0.06)

    # ------------------------------------------------------------ seats

    def office_chair(self, x, y, rot=0.0, rgb=None, mesh=False):
        """A desk chair on a five-star base, its sitter facing rot (0: the window)."""
        s, r = self.s, self.r
        c = rgb or r.choice([BLACK, BLACK, (0.06, 0.07, 0.09), (0.04, 0.10, 0.22), (0.10, 0.10, 0.105), (0.03, 0.14, 0.13)])
        seat = self.fabric(c, "poly_wool_herringbone")
        base = self.paint(BLACK, 0.4)
        steel = self.metal()
        with s.at(x + r.uniform(-0.05, 0.05), y + r.uniform(-0.05, 0.05), rot + r.uniform(-18, 18)):
            s.cushion(-0.25, -0.25, 0.43, 0.25, 0.24, 0.53, seat, puff=5)
            s.box(-0.2, -0.2, 0.41, 0.2, 0.2, 0.445, base, r=0.01)
            s.cushion(-0.23, 0.21, 0.60, 0.23, 0.29, 1.12, seat, puff=5)
            s.box(-0.03, 0.27, 0.42, 0.03, 0.30, 0.95, base, r=0.008)
            s.box(-0.03, 0.1, 0.40, 0.03, 0.30, 0.43, base, r=0.008)
            s.cyl(0, 0, 0.1, 0.42, 0.025, steel)
            for sx in (-1, 1):
                s.box(sx * 0.30 - 0.025, -0.14, 0.66, sx * 0.30 + 0.025, 0.12, 0.69, base, r=0.01)
                s.box(sx * 0.30 - 0.012, -0.03, 0.44, sx * 0.30 + 0.012, 0.03, 0.67, base)
                s.box(min(0, sx * 0.30), -0.03, 0.42, max(0, sx * 0.30), 0.03, 0.44, base)
            for k in range(5):
                a = 2 * math.pi * k / 5 + 0.3
                s.bar((0, 0, 0.12), (0.29 * math.cos(a), 0.29 * math.sin(a), 0.075), 0.018, base)
                s.cushion(0.29 * math.cos(a) - 0.028, 0.29 * math.sin(a) - 0.028, 0.0, 0.29 * math.cos(a) + 0.028, 0.29 * math.sin(a) + 0.028, 0.056, base, puff=2, sub=2)

    def shell_chair(self, x, y, rot=0.0, rgb=None, wood_legs=True, jitter=8.0):
        """A moulded chair on four legs (meeting rooms, cafes, waiting rooms)."""
        s, r = self.s, self.r
        c = rgb or r.choice([WHITE, BLACK, (0.10, 0.22, 0.24), (0.50, 0.20, 0.06), (0.12, 0.13, 0.14)])
        body = s.colour("shellseat", c, 0.4)
        leg = self.wood(OAK) if wood_legs else self.metal()
        with s.at(x, y, rot + r.uniform(-jitter, jitter)):
            s.cushion(-0.23, -0.22, 0.43, 0.23, 0.22, 0.475, body, puff=4)
            s.cushion(-0.22, 0.17, 0.50, 0.22, 0.225, 0.86, body, puff=4)
            s.box(-0.17, 0.17, 0.44, 0.17, 0.205, 0.60, body, r=0.015)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    s.bar((sx * 0.14, sy * 0.13, 0.44), (sx * 0.21, sy * 0.2, 0.0), 0.013, leg)

    def sofa(self, x, y, w=2.0, rot=0.0, rgb=None, tex=None, chaise=0, d=0.92):
        """A modern sofa: a plinth, seat and back cushions, arms, pillows. chaise: -1 / 1 a long end."""
        s, r = self.s, self.r
        c = rgb or r.choice([(0.42, 0.39, 0.33), (0.16, 0.18, 0.20), (0.11, 0.19, 0.24), (0.45, 0.24, 0.12), (0.22, 0.25, 0.17)])
        m = self.leather(c) if tex == "leather" else self.fabric(c, tex or r.choice(["rough_linen", "poly_wool_herringbone"]))
        foot = self.wood(WALNUT)
        with s.at(x, y, rot):
            # No two parts share a face: Cycles renders surfaces that lie in each other black.
            s.box(-w / 2 + 0.03, -d / 2 + 0.02, 0.12, w / 2 - 0.03, d / 2 - 0.03, 0.30, m, r=0.03)
            s.box(-w / 2 + 0.02, d / 2 - 0.2, 0.18, w / 2 - 0.02, d / 2 - 0.01, 0.76, m, r=0.05, seg=4)
            for sx in (-1, 1):
                a, b = sorted((sx * w / 2, sx * (w / 2 - 0.17)))
                s.box(a, -d / 2, 0.14, b, d / 2 + 0.01, 0.60, m, r=0.05, seg=4)
                for sy in (-1, 1):
                    s.cyl(sx * (w / 2 - 0.12), sy * (d / 2 - 0.1), 0, 0.13, 0.02, foot, r2=0.026)
            n = max(int(round((w - 0.34) / 0.75)), 1)
            sw = (w - 0.34) / n
            for k in range(n):
                a = -w / 2 + 0.17 + k * sw
                front = -d / 2 - 0.02
                if chaise and k == (0 if chaise < 0 else n - 1):
                    front = -d / 2 - 0.65
                    s.box(a + 0.01, front + 0.02, 0.125, a + sw - 0.01, -d / 2 + 0.1, 0.295, m, r=0.03)
                s.cushion(a + 0.005, front, 0.27, a + sw - 0.005, d / 2 - 0.17, 0.47, m, puff=7)
                s.cushion(a + 0.01, d / 2 - 0.36, 0.42, a + sw - 0.01, d / 2 - 0.12, 0.86, m, puff=5)
            for k in range(r.randint(1, 3)):
                pc = r.choice([(0.55, 0.34, 0.08), (0.62, 0.58, 0.5), (0.36, 0.09, 0.07), (0.07, 0.15, 0.2), (0.3, 0.32, 0.22)])
                pm = self.fabric(pc, r.choice(["velour_velvet", "hessian_230", "wool_boucle"]))
                px = r.choice([-1, 1]) * (w / 2 - 0.42) + r.uniform(-0.12, 0.12)
                s.cushion(px - 0.21, d / 2 - 0.48, 0.46, px + 0.21, d / 2 - 0.33, 0.84, pm, puff=3.2)

    def armchair(self, x, y, rot=0.0, rgb=None):
        r = self.r
        if r.random() < 0.6:
            self.model(r.choice(["mid_century_lounge_chair", "modern_arm_chair_01", "ArmChair_01"]), x, y, rot=rot, scale=0.9)
            return
        s = self.s
        m = self.fabric(rgb or r.choice([(0.5, 0.31, 0.08), (0.10, 0.19, 0.17), (0.55, 0.5, 0.42), (0.35, 0.12, 0.10)]), "velour_velvet")
        with s.at(x, y, rot):
            s.cushion(-0.38, -0.38, 0.2, 0.38, 0.38, 0.46, m, puff=5)
            s.cushion(-0.38, 0.18, 0.25, 0.38, 0.42, 0.86, m, puff=4)
            for sx in (-1, 1):
                s.cushion(sx * 0.37 - 0.08, -0.34, 0.22, sx * 0.37 + 0.08, 0.36, 0.64, m, puff=4)
                for sy in (-1, 1):
                    s.bar((sx * 0.26, sy * 0.24, 0.24), (sx * 0.31, sy * 0.3, 0.0), 0.014, self.wood(WALNUT))

    # ------------------------------------------------------------ desks and screens

    def monitor(self, x, y, z=0.74, rot=0.0, w=0.56, on=True):
        """A screen facing the window at rot 0, something plain on it (no lettering)."""
        s, r = self.s, self.r
        bez = self.paint(BLACK, 0.35)
        h = w * 0.58
        b = z + 0.15
        with s.at(x, y, rot):
            s.box(-0.12, -0.02, z, 0.12, 0.14, z + 0.012, bez, r=0.004)
            s.box(-0.022, 0.05, z, 0.022, 0.07, b + h * 0.5, bez, r=0.004)
            s.box(-w / 2, -0.005, b, w / 2, 0.03, b + h, bez, r=0.006)
            a, c0, c1 = w / 2 - 0.008, b + 0.01, b + h - 0.008
            if not on:
                s.box(-a, -0.007, c0, a, -0.005, c1, self.paint((0.01, 0.01, 0.012), 0.12))
                return
            bg, ink, hue = r.choice([((0.82, 0.85, 0.9), (0.28, 0.32, 0.4), (0.15, 0.4, 0.85)), ((0.05, 0.07, 0.10), (0.45, 0.6, 0.65), (0.75, 0.45, 0.15)),
                                     ((0.80, 0.82, 0.82), (0.3, 0.33, 0.35), (0.12, 0.55, 0.35)), ((0.10, 0.22, 0.42), (0.7, 0.78, 0.9), (0.85, 0.85, 0.9))])
            k = 1.5
            s.box(-a, -0.007, c0, a, -0.005, c1, s.glow(bg, k))
            s.box(-a, -0.0075, c1 - 0.022, a, -0.007, c1, s.glow(hue, k * 0.7))
            side = -a + w * r.uniform(0.15, 0.28)
            s.box(-a, -0.0075, c0, side, -0.007, c1 - 0.022, s.glow(tuple(v * 0.7 for v in bg), k))
            zz = c1 - 0.05
            while zz > c0 + 0.02:
                s.box(side + 0.02, -0.0078, zz - 0.007, side + 0.02 + (a - side - 0.04) * r.uniform(0.3, 1.0), -0.007, zz, s.glow(ink, k * 0.8))
                s.box(-a + 0.012, -0.0078, zz - 0.007, -a + (side + a) * r.uniform(0.4, 0.85), -0.007, zz, s.glow(ink, k * 0.6))
                zz -= 0.026
            if r.random() < 0.5:
                bx = side + (a - side) * 0.45
                s.box(bx, -0.0082, c0 + 0.03, a - 0.02, -0.007, c0 + h * 0.45, s.glow(tuple(0.5 * (bg[i] + hue[i]) for i in range(3)), k))

    def laptop(self, x, y, z, rot=0.0):
        s = self.s
        b = self.metal((0.4, 0.4, 0.42), 0.4)
        with s.at(x, y, rot):
            s.box(-0.16, -0.11, z, 0.16, 0.11, z + 0.014, b, r=0.004)
            s.box(-0.145, -0.02, z + 0.014, 0.145, 0.09, z + 0.0155, self.paint(BLACK, 0.5))
            s.box(-0.16, 0.10, z + 0.01, 0.16, 0.112, z + 0.22, b, r=0.003)
            s.box(-0.15, 0.098, z + 0.022, 0.15, 0.10, z + 0.21, s.glow((0.6, 0.68, 0.8), 1.3))

    def clutter(self, w, d, z=0.74, busy=1.0):
        """What a desk's middle and corners hold, in the desk's own frame (its user at -y)."""
        s, r = self.s, self.r
        dark = self.paint((0.05, 0.05, 0.055), 0.5)
        s.box(-0.22, -0.16, z, 0.22, -0.03, z + 0.016, r.choice([dark, self.paint((0.6, 0.6, 0.6), 0.4)]), r=0.004)
        s.cushion(0.28, -0.14, z, 0.34, -0.04, z + 0.032, dark, puff=2.5, sub=2)
        paper = self.paint((0.72, 0.71, 0.67), 0.9)
        for _ in range(r.randint(1, 3)):
            if r.random() < 0.75 * busy:
                with s.at(r.choice([-1, 1]) * (w / 2 - r.uniform(0.18, 0.3)), r.uniform(-0.15, 0.15), r.uniform(-14, 14)):
                    s.box(-0.105, -0.15, z, 0.105, 0.15, z + r.choice([0.003, 0.01, 0.04]), r.choice([paper, paper, self.paint(r.choice(BOOKS), 0.6)]))
        if r.random() < 0.6 * busy:
            mx = r.choice([-1, 1]) * r.uniform(0.35, max(w / 2 - 0.12, 0.4))
            my = r.uniform(-0.1, d / 2 - 0.1)
            s.cyl(mx, my, z, z + 0.095, 0.04, s.colour("mug", r.choice([WHITE, (0.45, 0.07, 0.05), (0.05, 0.12, 0.3), (0.6, 0.42, 0.06), BLACK]), 0.25))
        if r.random() < 0.35 * busy:
            self.small_plant(r.choice([-1, 1]) * (w / 2 - 0.13), d / 2 - 0.13, z)
        if r.random() < 0.3 * busy:
            with s.at(r.choice([-1, 1]) * (w / 2 - 0.2), d / 2 - 0.12, 0, z):
                s.box(-0.13, -0.05, 0, 0.13, 0.1, 0.012, dark)
                s.box(-0.13, -0.05, 0.06, 0.13, 0.1, 0.066, dark)
                s.box(-0.13, 0.095, 0, 0.13, 0.1, 0.07, dark)
                s.box(-0.11, -0.04, 0.012, 0.10, 0.08, 0.035, paper)

    def desk(self, x, y, rot=0.0, top=None, w=1.6, d=0.8, screens=None, chair=True, drawers=None, rgb=None, busy=1.0, lamp=False):
        """
        A desk and its chair. rot 0: its user sits on the window's side looking into the room (we see
        the screens' faces past the chair); 180: the user faces the window (we see the screens' backs).
        """
        s, r = self.s, self.r
        top = top or self.wood()
        leg = self.metal(r.choice([(0.55, 0.55, 0.57), (0.04, 0.04, 0.045), (0.7, 0.7, 0.7)]))
        with s.at(x, y, rot):
            s.box(-w / 2, -d / 2, 0.715, w / 2, d / 2, 0.74, top, r=0.004)
            for sx in (-1, 1):
                xx = sx * (w / 2 - 0.05)
                s.box(xx - 0.02, -d / 2 + 0.05, 0, xx + 0.02, d / 2 - 0.05, 0.03, leg)
                s.box(xx - 0.02, -d / 2 + 0.05, 0.685, xx + 0.02, d / 2 - 0.05, 0.715, leg)
                for yy in (-d / 2 + 0.07, d / 2 - 0.07):
                    s.box(xx - 0.02, yy - 0.02, 0, xx + 0.02, yy + 0.02, 0.715, leg)
            s.box(-w / 2 + 0.06, d / 2 - 0.09, 0.64, w / 2 - 0.06, d / 2 - 0.07, 0.70, leg)
            if drawers if drawers is not None else r.random() < 0.6:
                p = self.paint(r.choice([(0.68, 0.68, 0.67), (0.10, 0.10, 0.11), (0.35, 0.36, 0.37)]), 0.4)
                a = r.choice([-1, 1]) * (w / 2 - 0.32)
                s.box(a - 0.2, -d / 2 + 0.12, 0.05, a + 0.2, d / 2 - 0.12, 0.60, p, r=0.006)
                for zz in (0.24, 0.42):
                    s.box(a - 0.19, -d / 2 + 0.118, zz - 0.003, a + 0.19, -d / 2 + 0.121, zz + 0.003, self.paint(BLACK))
            n = r.choice([1, 2, 2]) if screens is None else screens
            for k in range(n):
                off = k - (n - 1) / 2.0
                self.monitor(off * 0.59, d / 2 - 0.22 - 0.05 * abs(off), rot=-off * 14, w=0.56, on=r.random() < 0.85)
            if n == 0:
                self.laptop(r.uniform(-0.1, 0.1), 0.02, 0.74)
            self.clutter(w, d, busy=busy)
            if lamp:
                self.model("desk_lamp_arm_01", w / 2 - 0.18, d / 2 - 0.25, rot=60, z=0.74, scale=0.7)
            if chair:
                self.office_chair(r.uniform(-0.12, 0.12), -d / 2 - 0.18, 180, rgb=rgb)

    def screen_wall(self, x0, x1, y, z0=0.74, z1=1.18, rgb=None):
        """A fabric screen between desks."""
        m = self.fabric(rgb or self.r.choice([(0.10, 0.17, 0.24), (0.24, 0.25, 0.26), (0.14, 0.22, 0.14), (0.42, 0.22, 0.10)]), "poly_wool_herringbone")
        self.s.box(x0, y - 0.018, z0, x1, y + 0.018, z1, m, r=0.012)

    # ------------------------------------------------------------ storage

    def cabinet(self, x0, x1, h, d=0.45, rgb=None, wood=False, y1=None, handles=True, top=None):
        """Low cupboards against the back wall (or with their back at y1): doors, a gap round each, handles."""
        s, r = self.s, self.r
        y1 = self.L if y1 is None else y1
        y0 = y1 - d
        m = self.wood(rgb) if wood else self.paint(rgb or r.choice([(0.70, 0.70, 0.69), (0.09, 0.10, 0.11), (0.30, 0.32, 0.33)]), 0.4)
        dark = self.paint((0.03, 0.03, 0.03), 0.6)
        s.box(x0, y0 + 0.02, 0.06, x1, y1, h, dark if not wood else m)
        s.box(x0 + 0.03, y0 + 0.05, 0, x1 - 0.03, y1, 0.06, dark)
        s.box(x0 - 0.005, y0 - 0.005, h, x1 + 0.005, y1, h + 0.025, top or m, r=0.004)
        n = max(int(round((x1 - x0) / 0.5)), 1)
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n + 0.003, x0 + (x1 - x0) * (i + 1) / n - 0.003
            s.box(a, y0, 0.065, b, y0 + 0.02, h - 0.004, m, r=0.003)
            if handles:
                hx = b - 0.05 if i % 2 == 0 else a + 0.05
                s.box(hx - 0.006, y0 - 0.02, h - 0.22, hx + 0.006, y0 - 0.008, h - 0.06, self.metal(), r=0.003)

    def lockers(self, x0, x1, h=1.9, d=0.45, rgb=None):
        s, r, L = self.s, self.r, self.L
        m = self.paint(rgb or r.choice([(0.10, 0.18, 0.28), (0.35, 0.37, 0.38), (0.12, 0.24, 0.2)]), 0.4)
        dark = self.paint((0.03, 0.03, 0.03), 0.6)
        s.box(x0, L - d + 0.015, 0, x1, L, h, dark)
        n = max(int(round((x1 - x0) / 0.38)), 1)
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n + 0.004, x0 + (x1 - x0) * (i + 1) / n - 0.004
            for (z0, z1) in ((0.06, h / 2), (h / 2 + 0.008, h - 0.01)):
                s.box(a, L - d, z0, b, L - d + 0.015, z1, m, r=0.003)
                for k in range(3):
                    s.box(a + 0.08, L - d - 0.001, z1 - 0.10 - k * 0.025, b - 0.08, L - d, z1 - 0.092 - k * 0.025, dark)
                s.box(b - 0.05, L - d - 0.012, (z0 + z1) / 2 - 0.03, b - 0.035, L - d, (z0 + z1) / 2 + 0.03, self.metal())

    def whiteboard(self, x, w=1.8, z0=0.95, z1=2.05):
        s, r, L = self.s, self.r, self.L
        s.box(x - w / 2 - 0.02, L - 0.03, z0 - 0.02, x + w / 2 + 0.02, L, z1 + 0.02, self.metal(), r=0.004)
        s.box(x - w / 2, L - 0.034, z0, x + w / 2, L - 0.03, z1, self.paint((0.78, 0.79, 0.79), 0.15))
        s.box(x - w / 2 + 0.2, L - 0.09, z0 - 0.03, x + w / 2 - 0.2, L - 0.02, z0 - 0.015, self.metal())
        inks = [self.paint(c, 0.6) for c in ((0.03, 0.08, 0.4), (0.4, 0.04, 0.04), (0.02, 0.02, 0.02), (0.03, 0.28, 0.1))]
        def stroke(a, b, c, d, m, t=0.008):
            s.bar((x + a, L - 0.035, b), (x + c, L - 0.035, d), t / 2, m, seg=4)
        ink = r.choice(inks)
        for k in range(r.randint(3, 6)):              # notes: ragged lines, no lettering
            zz = z1 - 0.16 - k * 0.09
            a = -w / 2 + 0.12
            while a < -w / 2 + r.uniform(0.4, 0.5) * w:
                b = a + r.uniform(0.04, 0.16)
                stroke(a, zz + r.uniform(-0.006, 0.006), b, zz + r.uniform(-0.006, 0.006), ink)
                a = b + 0.03
        cx = w * 0.2                                  # a diagram
        for (bx, bz) in ((cx - 0.25, z0 + 0.72), (cx + 0.15, z0 + 0.72), (cx - 0.05, z0 + 0.32)):
            m = r.choice(inks)
            for (p, q) in (((bx, bz), (bx + 0.24, bz)), ((bx + 0.24, bz), (bx + 0.24, bz + 0.16)), ((bx + 0.24, bz + 0.16), (bx, bz + 0.16)), ((bx, bz + 0.16), (bx, bz))):
                stroke(p[0], p[1], q[0], q[1], m)
        stroke(cx - 0.13, z0 + 0.72, cx + 0.05, z0 + 0.48, ink)
        stroke(cx + 0.27, z0 + 0.72, cx + 0.09, z0 + 0.48, ink)

    def pinboard(self, x, w=1.4, z0=1.05, z1=1.95):
        s, r, L = self.s, self.r, self.L
        s.box(x - w / 2, L - 0.02, z0, x + w / 2, L, z1, self.wood(OAK), r=0.004)
        s.box(x - w / 2 + 0.03, L - 0.022, z0 + 0.03, x + w / 2 - 0.03, L - 0.01, z1 - 0.03, self.fabric((0.36, 0.22, 0.11), "hessian_230"))
        for _ in range(r.randint(8, 14)):
            c = r.choice([(0.72, 0.72, 0.7), (0.74, 0.62, 0.12), (0.35, 0.55, 0.7), (0.72, 0.3, 0.4), (0.4, 0.6, 0.35), (0.72, 0.72, 0.7)])
            pw, ph = r.choice([(0.08, 0.08), (0.15, 0.21), (0.21, 0.15), (0.21, 0.297)])
            px, pz = r.uniform(x - w / 2 + 0.06, x + w / 2 - 0.06 - pw), r.uniform(z0 + 0.06, z1 - 0.06 - ph)
            s.box(px, L - 0.026 - r.uniform(0, 0.004), pz, px + pw, L - 0.022, pz + ph, self.paint(c, 0.9))

    def tv(self, x, z, w=1.2, on=0.8, wall=True):
        s, L, r = self.s, self.L, self.r
        h = w * 0.565
        s.box(x - w / 2, L - 0.07, z, x + w / 2, L - 0.02, z + h, self.paint((0.012, 0.012, 0.014), 0.25), r=0.006)
        if on <= 0:
            s.box(x - w / 2 + 0.012, L - 0.072, z + 0.014, x + w / 2 - 0.012, L - 0.07, z + h - 0.012, self.paint((0.008, 0.008, 0.01), 0.08))
            return
        a = r.choice([((0.10, 0.28, 0.55), (0.25, 0.42, 0.18), (0.85, 0.7, 0.45)), ((0.35, 0.12, 0.10), (0.65, 0.4, 0.2), (0.85, 0.8, 0.7)), ((0.05, 0.10, 0.2), (0.2, 0.4, 0.6), (0.75, 0.8, 0.85))])
        x0, x1, z0, z1 = x - w / 2 + 0.012, x + w / 2 - 0.012, z + 0.014, z + h - 0.012
        s.box(x0, L - 0.072, z0, x1, L - 0.07, z1, s.glow(a[0], on))
        s.box(x0, L - 0.0725, z0, x1, L - 0.07, z0 + (z1 - z0) * 0.38, s.glow(a[1], on))
        s.box(x0 + (x1 - x0) * 0.55, L - 0.073, z0 + (z1 - z0) * 0.2, x0 + (x1 - x0) * 0.8, L - 0.07, z0 + (z1 - z0) * 0.72, s.glow(a[2], on))

    # ------------------------------------------------------------ kitchens

    def kitchen(self, x0, x1, rgb=None, top=None, splash=None, uppers=True, fridge=True, y1=None):
        """A run against the back wall: units, a worktop, splashback, sink, hob and hood, wall units, a fridge."""
        s, r = self.s, self.r
        L = self.L if y1 is None else y1
        c = rgb or r.choice([(0.68, 0.68, 0.65), (0.05, 0.10, 0.14), (0.17, 0.24, 0.18), (0.30, 0.31, 0.31)])
        front = self.paint(c, 0.4)
        dark = self.paint((0.03, 0.03, 0.03), 0.6)
        work = top or r.choice([self.wood(OAK), s.mat("stonetop", (0.60, 0.58, 0.54), 0.25, tex="marble_01", size=2.0, bump=0.1), self.paint((0.06, 0.06, 0.065), 0.25)])
        if fridge:
            f = self.metal((0.55, 0.55, 0.56), 0.35) if r.random() < 0.6 else self.paint(WHITE, 0.25)
            s.box(x1 - 0.68, L - 0.68, 0.02, x1 - 0.02, L, 1.95, f, r=0.01)
            s.box(x1 - 0.68, L - 0.682, 0.74, x1 - 0.02, L - 0.678, 0.75, dark)
            for (a, b) in ((0.82, 1.35), (0.36, 0.68)):
                s.box(x1 - 0.63, L - 0.72, a, x1 - 0.61, L - 0.69, b, self.metal(), r=0.004)
            x1 -= 0.72
        s.box(x0, L - 0.56, 0, x1, L, 0.1, dark)
        s.box(x0, L - 0.58, 0.1, x1, L, 0.87, dark)
        s.box(x0, L - 0.63, 0.87, x1, L, 0.905, work, r=0.004)
        tiles = splash or self.paint((0.66, 0.66, 0.63), 0.2)
        s.box(x0, L - 0.008, 0.905, x1, L, 1.45, self.paint((0.4, 0.4, 0.39), 0.8))
        zz, k = 0.91, 0
        while zz < 1.44:                              # a tiled splashback, running bond
            a = x0 - (0.1 if k % 2 else 0.0)
            while a < x1:
                s.box(max(a, x0) + 0.002, L - 0.014, zz, min(a + 0.2, x1) - 0.002, L - 0.006, min(zz + 0.096, 1.45), tiles, r=0.002, seg=1)
                a += 0.2
            zz += 0.1
            k += 1
        n = max(int(round((x1 - x0) / 0.6)), 1)
        hob = r.randint(1, max(n - 2, 1))
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n + 0.003, x0 + (x1 - x0) * (i + 1) / n - 0.003
            if i == hob:
                s.box(a, L - 0.605, 0.13, b, L - 0.58, 0.72, self.paint((0.02, 0.02, 0.022), 0.15), r=0.004)
                s.box(a, L - 0.605, 0.73, b, L - 0.58, 0.865, self.metal(), r=0.003)
                s.bar((a + 0.05, L - 0.63, 0.69), (b - 0.05, L - 0.63, 0.69), 0.008, self.metal())
                s.box(a + 0.02, L - 0.58, 0.905, b - 0.02, L - 0.08, 0.912, self.paint((0.015, 0.015, 0.017), 0.1))
            else:
                split = 0.68 if i % 2 else 0.5
                s.box(a, L - 0.605, 0.105, b, L - 0.58, split - 0.003, front, r=0.003)
                s.box(a, L - 0.605, split + 0.003, b, L - 0.58, 0.865, front, r=0.003)
                for z in (split - 0.05, 0.82):
                    s.box((a + b) / 2 - 0.07, L - 0.625, z - 0.005, (a + b) / 2 + 0.07, L - 0.613, z + 0.005, self.metal(), r=0.003)
            if uppers:
                if i == hob:
                    s.box(a + 0.02, L - 0.42, 1.62, b - 0.02, L, 1.70, self.metal(), r=0.006)
                    s.box((a + b) / 2 - 0.12, L - 0.28, 1.70, (a + b) / 2 + 0.12, L, 2.35, self.metal())
                else:
                    s.box(a - 0.003, L - 0.32, 1.46, b + 0.003, L, 2.25, dark)
                    s.box(a, L - 0.345, 1.46, b, L - 0.32, 2.25, front, r=0.003)
        sink = (hob + 2) % n
        sx = x0 + (x1 - x0) * (sink + 0.5) / n
        s.box(sx - 0.22, L - 0.5, 0.900, sx + 0.22, L - 0.16, 0.907, self.metal((0.35, 0.35, 0.36), 0.3))
        s.bar((sx, L - 0.1, 0.9), (sx, L - 0.1, 1.2), 0.011, self.metal())
        s.bar((sx, L - 0.1, 1.2), (sx, L - 0.27, 1.2), 0.011, self.metal())
        s.bar((sx, L - 0.27, 1.2), (sx, L - 0.27, 1.13), 0.011, self.metal())
        for i in range(n):
            if i in (hob, sink):
                continue
            a = x0 + (x1 - x0) * (i + 0.3) / n
            u = r.random()
            if u < 0.4:
                for j in range(3):
                    s.cyl(a + j * 0.1, L - 0.14 - 0.03 * (j % 2), 0.905, 0.905 + r.uniform(0.14, 0.27), 0.036,
                          s.colour("jar", r.choice([(0.25, 0.12, 0.05), (0.6, 0.56, 0.48), (0.07, 0.16, 0.07), (0.5, 0.3, 0.06)]), 0.25), r2=0.026)
            elif u < 0.7:
                self.model("wooden_bowl_01", a + 0.1, L - 0.3, z=0.905)
                for j in range(4):
                    s.cushion(a + 0.03 + j * 0.05, L - 0.34 + 0.05 * (j % 2), 0.95, a + 0.10 + j * 0.05, L - 0.27 + 0.05 * (j % 2), 1.02,
                              s.colour("fruit", r.choice([(0.6, 0.25, 0.02), (0.45, 0.05, 0.03), (0.35, 0.45, 0.05)]), 0.4), puff=2, sub=2)
            else:
                s.box(a, L - 0.36, 0.905, a + 0.28, L - 0.12, 1.11, self.paint((0.03, 0.03, 0.03), 0.3), r=0.015)
        if uppers:
            s.box(x0 + 0.02, L - 0.30, 1.448, x1 - 0.02, L - 0.28, 1.46, s.mat("undercab", (1, 1, 1), 0.5, emit=((1, 0.96, 0.88), 3.0)))
            s.area((x0 + x1) / 2, L - 0.29, 1.44, x1 - x0 - 0.1, 0.04, 6, 2)

    # ------------------------------------------------------------ beds

    def bed(self, x, y_head, w=1.6, rgb=None, frame=None, headboard=True):
        """A made bed, its head towards the back wall: base, mattress, duvet, a throw, pillows, a padded headboard."""
        s, r = self.s, self.r
        cover = self.fabric(rgb or r.choice([(0.70, 0.69, 0.66), (0.30, 0.36, 0.42), (0.52, 0.46, 0.37), (0.22, 0.27, 0.22)]), "rough_linen")
        white = self.fabric((0.74, 0.74, 0.72), "rough_linen")
        fr = frame or self.fabric(r.choice([(0.30, 0.29, 0.27), (0.10, 0.15, 0.20), (0.42, 0.33, 0.24)]), "poly_wool_herringbone")
        n = 2.05
        with s.at(x, y_head - n / 2):
            y0, y1 = -n / 2, n / 2
            s.box(-w / 2, y0, 0.06, w / 2, y1 - 0.08, 0.32, fr, r=0.03)
            s.box(-w / 2 + 0.02, y0 + 0.02, 0.30, w / 2 - 0.02, y1 - 0.09, 0.54, white, r=0.06, seg=4)
            s.cushion(-w / 2 - 0.05, y0 - 0.04, 0.24, w / 2 + 0.05, y1 - 0.62, 0.645, cover, puff=9)
            s.box(-w / 2 + 0.0, y1 - 0.74, 0.50, w / 2 - 0.0, y1 - 0.55, 0.652, white, r=0.05, seg=4)
            throw = self.fabric(r.choice([(0.45, 0.25, 0.06), (0.10, 0.17, 0.22), (0.35, 0.12, 0.10), (0.35, 0.33, 0.28)]), "wool_boucle")
            s.cushion(-w / 2 - 0.07, y0 + 0.18, 0.2, w / 2 + 0.07, y0 + 0.72, 0.668, throw, puff=9)
            k = 2 if w > 1.2 else 1
            for i in range(k):
                px = (i - (k - 1) / 2.0) * w / 2 * 0.98
                hw = min(w / k / 2 - 0.03, 0.36)
                s.cushion(px - hw, y1 - 0.34, 0.52, px + hw, y1 - 0.10, 0.96, white, puff=3.0)
                s.cushion(px - hw * 0.8, y1 - 0.50, 0.54, px + hw * 0.8, y1 - 0.28, 0.88, cover, puff=3.0)
            if headboard:
                s.box(-w / 2 - 0.04, y1 - 0.09, 0.0, w / 2 + 0.04, y1, 1.18, fr, r=0.035, seg=4)
                m = max(int(w / 0.22), 1)
                for i in range(m):
                    a, b = -w / 2 + w * i / m, -w / 2 + w * (i + 1) / m
                    s.box(a + 0.004, y1 - 0.12, 0.5, b - 0.004, y1 - 0.06, 1.14, fr, r=0.025, seg=3)

    # ------------------------------------------------------------ shops

    def product(self, x0, x1, y0, y1, z, h, palette, kind="mix", side=False):
        """
        A shelf's front row of goods, facings of the same thing side by side. side False: a shelf along
        x, its goods facing -y (y0 the front); True: along y (x0..x1 its depth), y0..y1 its run.
        """
        s, r = self.s, self.r
        a, end = (y0, y1) if side else (x0, x1)
        while a < end - 0.04:
            c = r.choice(palette)
            m = s.colour("goods", c, r.choice([0.25, 0.4, 0.6]))
            band = s.colour("goods", tuple(min(0.75, v * 0.4 + 0.3) for v in r.choice(palette)), 0.4)
            k = kind if kind != "mix" else r.choice(["box", "box", "bottle", "can", "bag"])
            w = {"box": r.uniform(0.07, 0.18), "bottle": 0.07, "can": 0.075, "bag": r.uniform(0.12, 0.18), "jar": 0.085}[k]
            top = h * {"box": r.uniform(0.65, 0.95), "bottle": r.uniform(0.75, 0.95), "can": r.uniform(0.45, 0.6), "bag": r.uniform(0.6, 0.85), "jar": 0.55}[k]
            for _ in range(r.randint(2, 5)):
                if a + w > end:
                    break
                if r.random() < 0.95:
                    b0, b1 = a + 0.003, a + w - 0.003
                    mid = (b0 + b1) / 2
                    if side:
                        fx = (x0 + x1) / 2
                        if k in ("bottle", "can", "jar"):
                            s.cyl(fx, mid, z, z + top, w / 2 - 0.004, m, seg=12)
                        else:
                            s.box(x0, b0, z, x1, b1, z + top, m)
                            s.box(x0 - 0.001, b0 + 0.004, z + top * 0.35, x1 + 0.001, b1 - 0.004, z + top * 0.6, band)
                    elif k == "bottle":
                        rad = w / 2 - 0.004
                        s.cyl(mid, y0 + rad, z, z + top * 0.62, rad, m, seg=14)
                        s.cyl(mid, y0 + rad, z + top * 0.62, z + top * 0.78, rad, m, seg=14, r2=rad * 0.4)
                        s.cyl(mid, y0 + rad, z + top * 0.78, z + top, rad * 0.4, band, seg=10)
                        s.cyl(mid, y0 + rad, z + top * 0.18, z + top * 0.48, rad + 0.001, band, seg=14)
                    elif k in ("can", "jar"):
                        rad = w / 2 - 0.004
                        s.cyl(mid, y0 + rad, z, z + top, rad, m, seg=14)
                        s.cyl(mid, y0 + rad, z + top * 0.25, z + top * 0.7, rad + 0.001, band, seg=14)
                    elif k == "bag":
                        s.cushion(b0, y0, z, b1, min(y0 + 0.12, y1), z + top, m, puff=4, sub=3)
                    else:
                        s.box(b0, y0, z, b1, y1, z + top, m, r=0.003, seg=1)
                        s.box(b0 + 0.004, y0 - 0.001, z + top * r.uniform(0.25, 0.4), b1 - 0.004, y0, z + top * r.uniform(0.55, 0.75), band)
                a += w
            a += r.uniform(0.0, 0.02)

    def shelving(self, x0, x1, h, rows, palette, depth=0.4, kind="mix", rgb=WHITE, y1=None, lit=False):
        """Shop shelving against the back wall (or its back at y1), stocked, price rails along the fronts."""
        s = self.s
        y1 = self.L if y1 is None else y1
        y0 = y1 - depth
        m = self.paint(rgb, 0.4)
        s.box(x0, y1 - 0.03, 0, x1, y1, h, m)
        s.box(x0, y0, 0, x1, y1, 0.12, m)
        n = max(int(round((x1 - x0) / 1.2)), 1)
        for i in range(n + 1):
            xx = x0 + (x1 - x0) * i / n
            s.box(xx - 0.015, y0 + 0.02, 0, xx + 0.015, y1, h, m)
        rail = self.paint((0.55, 0.56, 0.58), 0.3)
        step = (h - 0.14) / rows
        for k in range(rows):
            z = 0.12 + k * step
            s.box(x0, y0, z, x1, y1, z + 0.02, m)
            s.box(x0, y0 - 0.006, z - 0.012, x1, y0, z + 0.026, rail)
            if lit:
                s.box(x0 + 0.02, y0 + 0.02, z + step - 0.012, x1 - 0.02, y0 + 0.035, z + step - 0.004, s.glow((1.0, 0.97, 0.9), 3.0))
            for i in range(n):
                a, b = x0 + (x1 - x0) * i / n + 0.02, x0 + (x1 - x0) * (i + 1) / n - 0.02
                self.product(a, b, y0 + 0.02, y1 - 0.04, z + 0.02, step - 0.05, palette, kind)

    def side_shelving(self, left, y0, y1, h, rows, palette, depth=0.38, kind="mix", rgb=WHITE):
        s = self.s
        m = self.paint(rgb, 0.4)
        wall = self.x0 if left else self.x1
        k = 1 if left else -1
        def bx(a, b0, c0, d, b1, c1, mm):
            u, v = sorted((wall + k * a, wall + k * d))
            s.box(u, b0, c0, v, b1, c1, mm)
        bx(0, y0, 0, 0.03, y1, h, m)
        bx(0, y0, 0, depth, y1, 0.12, m)
        n = max(int(round((y1 - y0) / 1.2)), 1)
        for i in range(n + 1):
            yy = y0 + (y1 - y0) * i / n
            bx(0, yy - 0.015, 0, depth - 0.01, yy + 0.015, h, m)
        step = (h - 0.14) / rows
        rail = self.paint((0.55, 0.56, 0.58), 0.3)
        for j in range(rows):
            z = 0.12 + j * step
            bx(0, y0, z, depth, y1, z + 0.02, m)
            bx(depth, y0, z - 0.012, depth + 0.006, y1, z + 0.026, rail)
            a, b = sorted((wall + k * 0.05, wall + k * (depth - 0.02)))
            for i in range(n):
                self.product(a, b, y0 + (y1 - y0) * i / n + 0.02, y0 + (y1 - y0) * (i + 1) / n - 0.02, z + 0.02, step - 0.05, palette, kind, side=True)

    def gondola(self, x, y, w, h, rows, palette, d=0.7, kind="mix", rgb=WHITE):
        """A free-standing double-sided shelf across the shop, its near face stocked."""
        s = self.s
        with s.at(x, y):
            m = self.paint(rgb, 0.4)
            s.box(-w / 2, -d / 2, 0, w / 2, d / 2, 0.12, m)
            s.box(-w / 2, -0.015, 0, w / 2, 0.015, h, m)
            for sx in (-w / 2, w / 2):
                s.box(sx - 0.015, -d / 2, 0, sx + 0.015, d / 2, h, m)
            step = (h - 0.14) / rows
            rail = self.paint((0.55, 0.56, 0.58), 0.3)
            for k in range(rows):
                z = 0.12 + k * step
                s.box(-w / 2, -d / 2, z, w / 2, d / 2, z + 0.02, m)
                s.box(-w / 2, -d / 2 - 0.006, z - 0.012, w / 2, -d / 2, z + 0.026, rail)
                self.product(-w / 2 + 0.02, w / 2 - 0.02, -d / 2 + 0.02, -0.04, z + 0.02, step - 0.05, palette, kind)

    def rail_of_clothes(self, x, y, w, rot=0.0, z=1.55, palette=None, long=0.85, stand=True):
        """A clothes rail along x: hangers, each garment a thin padded slab, side on."""
        s, r = self.s, self.r
        steel = self.metal((0.6, 0.6, 0.6), 0.2)
        pal = palette or [(0.02, 0.02, 0.025), (0.65, 0.63, 0.58), (0.06, 0.09, 0.2), (0.3, 0.05, 0.06), (0.2, 0.23, 0.15), (0.45, 0.33, 0.2), (0.35, 0.42, 0.5)]
        with s.at(x, y, rot):
            s.bar((-w / 2, 0, z), (w / 2, 0, z), 0.014, steel)
            if stand:
                for sx in (-w / 2, w / 2):
                    s.bar((sx, 0, z), (sx, 0, 0.02), 0.014, steel)
                    s.box(sx - 0.02, -0.25, 0, sx + 0.02, 0.25, 0.025, steel, r=0.006)
            a = -w / 2 + 0.05
            while a < w / 2 - 0.06:
                c = r.choice(pal)
                m = self.fabric(c, r.choice(["rough_linen", "poly_wool_herringbone", "denim_fabric"]))
                for _ in range(r.randint(2, 6)):
                    if a > w / 2 - 0.06:
                        break
                    t = r.uniform(0.03, 0.055)
                    ln = long * r.uniform(0.75, 1.0)
                    s.cushion(a, -0.22, z - 0.06 - ln, a + t, 0.22, z - 0.05, m, puff=5, sub=2)
                    s.bar((a + t / 2, 0, z + 0.01), (a + t / 2, 0, z - 0.07), 0.003, steel, seg=4)
                    a += t + r.uniform(0.004, 0.02)
                a += r.uniform(0.0, 0.05)

    def folded(self, x0, x1, y, z, palette=None, d=0.3):
        """Piles of folded clothes on a table or shelf."""
        s, r = self.s, self.r
        pal = palette or [(0.05, 0.05, 0.06), (0.65, 0.63, 0.58), (0.08, 0.12, 0.25), (0.35, 0.1, 0.1), (0.3, 0.35, 0.25), (0.5, 0.4, 0.28)]
        a = x0
        while a < x1 - 0.2:
            zz = z
            for _ in range(r.randint(2, 6)):
                s.box(a, y - d / 2, zz, a + 0.24, y + d / 2, zz + 0.032, self.fabric(r.choice(pal), "rough_linen"), r=0.013)
                zz += 0.034
            a += 0.3

    def mannequin(self, x, y, rot=0.0, top=(0.06, 0.08, 0.12), bottom=(0.45, 0.4, 0.32)):
        s = self.s
        skin = s.mat("mannequin", (0.66, 0.64, 0.6), 0.35)
        t, b = self.fabric(top, "poly_wool_herringbone"), self.fabric(bottom, "rough_linen")
        with s.at(x, y, rot):
            s.cyl(0, 0, 0, 0.015, 0.17, self.metal())
            for sx in (-1, 1):
                s.bar((sx * 0.085, 0, 0.9), (sx * 0.10, 0.0, 0.10), 0.068, b, seg=14)
                s.cushion(sx * 0.10 - 0.05, -0.17, 0.015, sx * 0.10 + 0.05, 0.08, 0.1, self.paint(BLACK, 0.4), puff=3, sub=3)
                s.bar((sx * 0.20, 0, 1.36), (sx * 0.27, -0.02, 1.06), 0.043, t, seg=12)
                s.bar((sx * 0.27, -0.02, 1.06), (sx * 0.24, -0.10, 0.82), 0.032, skin, seg=12)
            s.cushion(-0.19, -0.12, 0.82, 0.19, 0.12, 1.46, t, puff=3)
            s.bar((0, 0, 1.4), (0, 0, 1.56), 0.045, skin)
            s.cushion(-0.075, -0.095, 1.5, 0.075, 0.095, 1.76, skin, puff=2.2)

    def counter(self, x, y, w, d=0.6, h=1.02, body=None, top=None, till=True):
        """A shop counter facing the window; a till on it."""
        s = self.s
        body = body or self.wood()
        top = top or self.paint((0.62, 0.61, 0.58), 0.2)
        with s.at(x, y):
            s.box(-w / 2, -d / 2, 0.08, w / 2, d / 2, h, body, r=0.004)
            s.box(-w / 2 + 0.04, -d / 2 + 0.04, 0, w / 2 - 0.04, d / 2, 0.08, self.paint(BLACK))
            n = max(int(w / 0.12), 2)
            for i in range(1, n):
                xx = -w / 2 + w * i / n
                s.box(xx - 0.003, -d / 2 - 0.001, 0.09, xx + 0.003, -d / 2 + 0.003, h - 0.01, self.paint(BLACK))
            s.box(-w / 2 - 0.03, -d / 2 - 0.03, h, w / 2 + 0.03, d / 2 + 0.02, h + 0.035, top, r=0.006)
            if till:
                tx = w * 0.28
                s.box(tx - 0.16, -0.12, h + 0.035, tx + 0.16, 0.2, h + 0.10, self.paint(BLACK, 0.4), r=0.008)
                s.box(tx - 0.15, 0.02, h + 0.16, tx + 0.15, 0.05, h + 0.37, self.paint(BLACK, 0.3), r=0.006)
                s.bar((tx, 0.04, h + 0.1), (tx, 0.04, h + 0.2), 0.015, self.paint(BLACK))
