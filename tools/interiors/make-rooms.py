# The rooms of our own behind the glass: homes, offices, shops, hotels, bars, wards, workshops, built
# with roomkit.py from our own geometry, Poly Haven's scanned materials and ready-made models (CC0),
# and rendered in Blender (Cycles).
#
# Each room is rendered as the box room the shader expects (render-rooms.py: x -A..A across, -1..1 up,
# 0..D deep in half-heights; a camera in front of the window, far enough that the back wall fills FAR
# of the picture; the picture squeezed square), in three parts: its SHELL (walls, floor, ceiling and
# what hugs them, the furniture's shadows kept) and two layers of furniture, near and far, each cut
# out (alpha) and drawn by the shader on a plane at its own depth. By night only the room's own lights
# (neutral white: the shader colours each room by its lamp), by day the sky through the window.
#
#   blender -b --factory-startup -P make-rooms.py -- render <out dir> [name ...]
#       every room (or the ones named): <out>\<name>_<night|day>_<shell|near|far>.exr (linear, premultiplied),
#       <out>\<name>.json (its kind, depth, the layers' depths) and <out>\tiles\<name>_<night|day>.png (a look)
#   blender -b --factory-startup -P make-rooms.py -- list
#
# rooms.txt names one as "@<name>"; bake-rooms.py packs them.
#
# How they are laid out: Playground Games' rules for such rooms (Harwood, Game Developer 2019): the
# detail on the walls and in the corners, lines that run to one vanishing point, nothing right at the glass.

import bpy
import importlib.util
import json
import math
import os
import random
import sys
import time

import numpy as np

_spec = importlib.util.spec_from_file_location("roomkit", os.path.join(os.path.dirname(os.path.abspath(__file__)), "roomkit.py"))
kit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(kit)
rr, H, HALF = kit.rr, kit.H, kit.HALF
WHITE, OFFWHITE, BLACK, OAK, WALNUT, PINE, EBONY = kit.WHITE, kit.OFFWHITE, kit.BLACK, kit.OAK, kit.WALNUT, kit.PINE, kit.EBONY

RENDER = 1024                  # twice a tile
SAMPLES = 96

HOME_WALLS = [(0.66, 0.62, 0.54), (0.70, 0.69, 0.65), (0.55, 0.57, 0.52), (0.62, 0.55, 0.47)]
HOME_ACCENTS = [(0.08, 0.14, 0.17), (0.18, 0.23, 0.16), (0.40, 0.20, 0.12), (0.20, 0.21, 0.22), (0.38, 0.33, 0.24), (0.10, 0.17, 0.27)]
OFFICE_WALLS = [(0.72, 0.72, 0.70), (0.66, 0.65, 0.61), (0.60, 0.62, 0.63)]
OFFICE_ACCENTS = [(0.05, 0.14, 0.24), (0.10, 0.22, 0.17), (0.45, 0.21, 0.06), (0.16, 0.17, 0.18), (0.50, 0.36, 0.08), (0.24, 0.08, 0.08)]


def plaster(room, rgb, tex="white_plaster_02"):
    return room.s.colour("wall_" + tex, rgb, 0.85, tex=tex, bump=0.3)


def floor(room, which, rgb=None):
    """A floor: oak laminate, parquet, planks, carpet, checker, stone, concrete."""
    s = room.s
    table = {
        "laminate": ("laminate_floor_02", (0.36, 0.235, 0.135), 0.38, True), "parquet": ("diagonal_parquet", (0.27, 0.125, 0.05), 0.35, True),
        "strip": ("rectangular_parquet", (0.24, 0.13, 0.05), 0.35, False), "planks": ("plank_flooring", (0.17, 0.09, 0.045), 0.4, False),
        "carpet": ("dirty_carpet", (0.075, 0.08, 0.09), 0.95, False), "checker": ("floor_tiles_06", (0.30, 0.28, 0.26), 0.25, False),
        "stone": ("marble_01", (0.50, 0.46, 0.40), 0.22, True), "concrete": ("smooth_concrete_floor", (0.24, 0.235, 0.225), 0.4, False),
        "garage": ("garage_floor", (0.23, 0.225, 0.21), 0.45, False),
    }
    tex, own, rough, turn = table[which]
    return s.mat("floor", rgb or own, rough, tex=tex, bump=0.5, turn=turn)


def home(room, floor_="laminate", wall=None, accent=None, crown=True, brick=False):
    r = room.r
    w = plaster(room, wall or r.choice(HOME_WALLS))
    back = room.s.mat("brick", (0.55, 0.53, 0.49), 0.8, tex="painted_brick", bump=1.0) if brick else (plaster(room, accent) if accent else w)
    room.shell(floor(room, floor_), w, back=back, crown=crown)
    room.fittings()


def office(room, accent=None, floor_="carpet", rgb=None, ceiling=True, wall=None):
    r = room.r
    w = plaster(room, wall or r.choice(OFFICE_WALLS), "beige_wall_001")
    back = plaster(room, accent, "beige_wall_001") if accent else w
    room.shell(floor(room, floor_, rgb), w, back=back, skirt=(0.16, 0.16, 0.165) if floor_ == "carpet" else WHITE)
    if ceiling:
        room.tile_ceiling()
    room.fittings()


# ------------------------------------------------------------------ homes (4.2 x 4.2 m)

def living_modern(room):
    s, r, L = room.s, room.r, room.L
    home(room, "laminate", accent=HOME_ACCENTS[0])
    room.rug(0.1, L - 1.75, 2.9, 1.9, rgb=(0.55, 0.52, 0.45), tex="wool_boucle")
    room.sofa(-0.1, L - 0.52, 2.35, rgb=(0.44, 0.40, 0.33), chaise=-1)
    room.model("coffee_table_round_01", 0.35, L - 1.85, scale=0.72)
    room.trinket(0.35, L - 1.85, 0.36, 0.3)
    room.armchair(1.55, 1.75, rot=-65)
    room.picture(-0.7, 1.35, 0.6, 0.8)
    room.picture(0.05, 1.35, 0.6, 0.8)
    room.picture(0.0, 1.3, 0.7, 0.9, wall="left", y=1.6)
    with s.at(1.55, L - 0.4):
        room.model("side_table_tall_01", 0, 0)
        room.shade_lamp(0, 0, 0.76, night=20)
    room.plant(-1.75, 1.0, tall=1.7)
    for k in range(3):
        s.box(room.x1 - 0.24, 2.2, 1.15 + k * 0.38, room.x1, 3.5, 1.18 + k * 0.38, room.wood(OAK), r=0.003)
        for y in (2.35, 2.75, 3.2):
            room.trinket(room.x1 - 0.13, y, 1.18 + k * 0.38, 0.33)
    room.ceiling_lamp(0.1, 2.1, drop=0.75, night=42)


def living_classic(room):
    s, r, L = room.s, room.r, room.L
    home(room, "parquet", wall=(0.58, 0.53, 0.42))
    room.wainscot(0.95)
    room.rug(0, L - 1.8, 2.8, 2.0, rgb=(0.32, 0.09, 0.07), tex="poly_wool_herringbone")
    room.model("sofa_03", 0, L - 0.62, scale=0.85)
    room.model("CoffeeTable_01", 0, L - 1.85, scale=0.85)
    room.trinket(0.2, L - 1.85, 0.44, 0.3)
    room.model("GreenChair_01", -1.45, 1.75, rot=65)
    for sx in (-1, 1):
        with s.at(sx * 1.55, L - 0.35):
            room.model("side_table_01", 0, 0, scale=0.9)
            room.shade_lamp(0, 0, 0.5, night=18)
    room.picture(0.0, 1.45, 1.1, 0.8)
    room.picture(0, 1.3, 0.5, 0.65, wall="right", y=1.5)
    room.picture(0, 1.3, 0.5, 0.65, wall="right", y=2.3)
    room.picture(0, 1.3, 0.8, 0.65, wall="left", y=2.6)
    room.plant(1.7, 0.95, tall=1.2)
    room.ceiling_lamp(0, 2.0, drop=0.8, night=36)


def living_loft(room):
    s, r, L = room.s, room.r, room.L
    home(room, "planks", wall=(0.60, 0.59, 0.56), brick=True, crown=False)
    room.model("sofa_02", 0.45, L - 0.62, scale=1.1)
    room.rug(0.2, L - 1.8, 2.6, 1.7, rgb=(0.18, 0.2, 0.22))
    room.model("modern_coffee_table_01", 0.3, L - 1.75, rot=90)
    room.model("mid_century_lounge_chair", -1.35, L - 1.75, rot=50, scale=0.9)
    room.model("steel_frame_shelves_03", -1.05, L - 0.36, scale=0.72)
    for (x, z) in ((-1.45, 0.62), (-0.6, 0.72), (-0.75, 1.24), (-1.5, 1.05)):
        room.trinket(x, L - 0.36, z + 0.04, 0.3)
    room.picture(0.95, 1.35, 1.2, 0.85)
    room.shade_lamp(1.8, L - 0.55, 0.0, base=1.4, rad=0.2, night=30)
    room.plant(1.65, 1.1, tall=1.8)
    for x in (-0.9, 0.9):
        room.dome(x, 2.0, z=2.15, rad=0.19, rgb=BLACK, night=26)


def bedroom_modern(room):
    s, r, L = room.s, room.r, room.L
    home(room, "laminate", accent=HOME_ACCENTS[5])
    room.rug(0, L - 1.7, 2.7, 1.6, rgb=(0.55, 0.53, 0.48), tex="wool_boucle")
    room.bed(0, L, 1.6)
    for sx in (-1, 1):
        with s.at(sx * 1.2, L - 0.26):
            m = room.wood(OAK)
            s.box(-0.25, -0.2, 0.18, 0.25, 0.2, 0.5, m, r=0.006)
            s.box(-0.24, -0.205, 0.345, 0.24, -0.198, 0.35, room.paint(BLACK))
            for a in (-0.21, 0.21):
                s.cyl(a, 0, 0, 0.18, 0.014, room.metal())
            room.shade_lamp(0, 0.02, 0.5, base=0.26, rad=0.13, night=12)
    room.picture(-0.38, 1.4, 0.62, 0.8)
    room.picture(0.38, 1.4, 0.62, 0.8)
    m = room.paint(WHITE, 0.4)
    s.box(room.x1 - 0.6, 1.0, 0.05, room.x1, 2.9, 2.35, m)                # a wardrobe along the right wall
    for k in range(4):
        y0 = 1.0 + k * 0.475
        s.box(room.x1 - 0.62, y0 + 0.004, 0.08, room.x1 - 0.6, y0 + 0.471, 2.32, m, r=0.003)
        s.box(room.x1 - 0.645, y0 + (0.42 if k % 2 == 0 else 0.05), 1.0, room.x1 - 0.63, y0 + (0.43 if k % 2 == 0 else 0.06), 1.35, room.metal())
    room.picture(0, 1.3, 0.7, 0.9, wall="left", y=2.0)
    room.plant(-1.7, 1.0, tall=1.2)
    room.ceiling_lamp(0, 1.9, drop=0.6, night=30)


def bedroom_warm(room):
    s, r, L = room.s, room.r, room.L
    home(room, "strip", accent=HOME_ACCENTS[2])
    room.rug(0.2, L - 1.9, 2.6, 1.7, rgb=(0.50, 0.44, 0.33), tex="hessian_230")
    room.bed(0.2, L, 1.5, rgb=(0.68, 0.64, 0.56), headboard=True, frame=room.wood(WALNUT))
    room.model("ClassicNightstand_01", -0.95, L - 0.25, scale=0.9)
    room.shade_lamp(-0.95, L - 0.25, 0.63, night=16)
    room.model("ClassicNightstand_01", 1.35, L - 0.25, scale=0.9)
    room.shade_lamp(1.35, L - 0.25, 0.63, night=16)
    room.model("drawer_cabinet", room.x0 + 0.28, 1.9, rot=90, scale=0.85)
    room.picture(0.2, 1.42, 1.3, 0.75)
    room.picture(0, 1.4, 0.55, 0.7, wall="right", y=1.5)
    room.picture(0, 1.4, 0.55, 0.7, wall="right", y=2.25)
    room.model("Ottoman_01", 0.25, L - 2.45, scale=0.85)
    room.plant(1.65, 1.0, tall=1.3)
    room.ceiling_lamp(0, 1.8, drop=0.7, night=26)


def kitchen_modern(room):
    s, r, L = room.s, room.r, room.L
    home(room, "stone", wall=(0.68, 0.67, 0.64))
    room.kitchen(room.x0, room.x1, rgb=(0.06, 0.11, 0.14))
    with s.at(0.0, 2.15):                                                  # an island with stools
        s.box(-1.0, -0.38, 0.08, 1.0, 0.38, 0.88, room.wood(OAK), r=0.004)
        s.box(-0.95, -0.33, 0, 0.95, 0.33, 0.08, room.paint(BLACK))
        s.box(-1.1, -0.5, 0.88, 1.1, 0.45, 0.925, room.paint((0.62, 0.61, 0.58), 0.2), r=0.005)
        room.model("wooden_bowl_01", -0.5, 0.0, z=0.925)
        room.small_plant(0.75, 0.15, 0.925)
        for k in range(4):
            s.cyl(0.05 + k * 0.09, 0.1, 0.925, 1.06, 0.03, s.colour("glassware", (0.45, 0.5, 0.5), 0.1))
    for x in (-0.65, 0.0, 0.65):
        room.model("bar_chair_round_01", x, 1.42, scale=0.88)
        room.dome(x, 2.15, z=1.95, rad=0.13, rgb=(0.5, 0.33, 0.12), night=15)
    room.picture(0, 1.4, 0.8, 0.6, wall="left", y=1.7)
    room.plant(1.75, 1.0, tall=1.4)
    s.area(0, 1.6, H - 0.03, 2.0, 0.4, 30, 5)


def dining(room):
    s, r, L = room.s, room.r, room.L
    home(room, "parquet", accent=HOME_ACCENTS[1])
    room.wainscot(0.85, rgb=(0.70, 0.69, 0.65))
    room.rug(0, 2.2, 3.0, 2.2, rgb=(0.42, 0.38, 0.30), tex="hessian_230")
    room.model("round_wooden_table_01", 0, 2.25, height=0.76)
    for a in range(0, 360, 72):
        x, y = 0.95 * math.sin(math.radians(a + 20)), 2.25 + 0.85 * math.cos(math.radians(a + 20))
        room.model("dining_chair_02", x, y, rot=-(a + 20))
    room.trinket(0, 2.25, 0.76, 0.4)
    room.model("vintage_cabinet_01", -0.75, L - 0.32, scale=0.92)
    room.picture(1.15, 1.3, 0.8, 1.0)
    room.model("ClassicConsole_01", 1.25, L - 0.24, scale=0.75)
    room.shade_lamp(1.6, L - 0.24, 0.71, night=14)
    room.picture(0, 1.35, 0.6, 0.8, wall="right", y=2.2)
    room.picture(0, 1.35, 0.6, 0.8, wall="left", y=1.7)
    room.dome(0, 2.25, z=1.85, rad=0.27, rgb=(0.5, 0.33, 0.12), night=55)
    room.plant(-1.72, 1.0, tall=1.5)


def study(room):
    s, r, L = room.s, room.r, room.L
    home(room, "planks", accent=HOME_ACCENTS[1])
    room.bookcase(room.x0, 0.35, 2.45, 6, wood=room.wood(WALNUT), what="mix")
    room.desk(1.2, L - 0.55, 0, top=room.wood(WALNUT), w=1.5, d=0.75, screens=1, drawers=True, lamp=True, rgb=(0.3, 0.14, 0.05))
    room.picture(1.25, 1.65, 0.9, 0.65)
    room.rug(-0.4, 1.9, 2.3, 1.6, rgb=(0.36, 0.11, 0.08))
    room.armchair(-1.0, 1.95, rot=35)
    room.shade_lamp(-1.75, 2.5, 0.0, base=1.4, rad=0.2, night=30)
    room.model("side_table_tall_01", -0.3, 2.3, scale=0.75)
    room.plant(1.7, 1.1, tall=1.4)
    room.picture(0, 1.3, 0.9, 0.7, wall="right", y=1.7)
    room.ceiling_lamp(0.2, 1.9, drop=0.6, night=26)


def home_office(room):
    s, r, L = room.s, room.r, room.L
    home(room, "laminate", wall=(0.68, 0.67, 0.63), accent=(0.42, 0.47, 0.42))
    room.desk(-0.35, L - 0.5, 0, top=room.wood(OAK), w=2.0, d=0.75, screens=2, drawers=True, lamp=True)
    for k in range(2):
        z = 1.55 + k * 0.42
        s.box(-1.35, L - 0.26, z, 0.65, L, z + 0.03, room.wood(OAK), r=0.004)
        room.books(-1.3, -0.5, L - 0.2, L - 0.02, z + 0.03, 0.33)
        room.trinket(-0.1, L - 0.13, z + 0.03, 0.33)
        room.books(0.2, 0.6, L - 0.2, L - 0.02, z + 0.03, 0.33)
    room.model("wooden_bookshelf_worn", 1.35, L - 0.3, scale=0.88)
    room.rug(0, 1.9, 2.4, 1.6, rgb=(0.16, 0.2, 0.27))
    room.sofa(-1.55, 1.85, 1.7, rot=90, rgb=(0.12, 0.19, 0.18), d=0.85)
    room.plant(1.65, 1.2, tall=1.8)
    room.picture(0, 1.35, 0.7, 0.9, wall="left", y=1.85)
    room.ceiling_lamp(0.2, 1.9, drop=0.55, night=36)


def tv_lounge(room):
    s, r, L = room.s, room.r, room.L
    home(room, "strip", wall=(0.62, 0.60, 0.55), accent=(0.13, 0.14, 0.15))
    room.model("modern_wooden_cabinet", 0.0, L - 0.27, width=2.5)
    room.tv(0.0, 1.0, w=1.45, on=1.1)
    room.model("ceramic_vase_01", 1.05, L - 0.27, z=0.69, height=0.36)
    room.books(-1.15, -0.85, L - 0.36, L - 0.18, 0.69, 0.3)
    room.rug(0, 2.0, 2.7, 1.8, rgb=(0.52, 0.49, 0.42), tex="wool_boucle")
    room.model("coffee_table_round_01", 0.2, 2.35, scale=0.72)
    room.sofa(0.0, 1.05, 2.1, rot=180, rgb=(0.40, 0.20, 0.10), tex="leather")
    room.armchair(-1.5, 2.3, rot=100)
    room.bookcase(1.35, 2.05, 2.1, 5, what="mix")
    room.plant(-1.7, L - 0.5, tall=1.8)
    room.shade_lamp(1.65, 1.6, 0.0, base=1.4, rad=0.2, night=32)
    room.ceiling_lamp(0, 2.0, drop=0.5, night=22)


# ------------------------------------------------------------------ offices (6 x 6 m)

def openplan(room, accent, tops, light, back, screens, carpet=(0.075, 0.08, 0.09), seats=None):
    s, r, L = room.s, room.r, room.L
    office(room, accent=accent, rgb=carpet)
    room.lights(light)
    top = room.wood(tops) if tops != WHITE else room.paint(WHITE, 0.35)
    # Two islands of four desks: we look past the near sitters' backs at their screens.
    for yc in (1.95, 4.35):
        for x in (-0.95, 0.95):
            room.desk(x, yc - 0.41, 0, top=top, w=1.7, screens=None, rgb=seats)
            room.desk(x, yc + 0.41, 180, top=top, w=1.7, screens=None, rgb=seats)
        with s.at(0, yc):
            room.screen_wall(-1.78, 1.78, 0, rgb=screens)
    if back == "cabinets":
        room.cabinet(-2.9, 2.9, 1.05, wood=True, rgb=OAK)
        for x in (-2.4, -0.9, 1.0, 2.3):
            room.trinket(x, L - 0.22, 1.075, 0.35)
        room.binders(-0.5, 0.6, L - 0.38, L - 0.08, 1.075, 0.35)
        room.picture(-1.4, 1.5, 1.2, 0.8)
        room.picture(1.4, 1.5, 1.2, 0.8)
    elif back == "board":
        room.whiteboard(-0.7, w=2.4)
        room.door(2.2, rgb=(0.66, 0.66, 0.64), glazed=True)
        room.pinboard(-2.4, w=0.95)
    else:
        room.bookcase(-2.95, 0.4, 2.1, 5, what="binders", wood=room.paint(WHITE, 0.4))
        room.door(2.0, glazed=True)
        room.clock(1.0, 2.2)
    room.plant(-2.6, 3.1, tall=1.7)
    room.plant(2.6, 3.2, tall=1.3)
    room.picture(0, 1.3, 1.2, 0.8, wall="left", y=1.8)
    room.picture(0, 1.3, 1.2, 0.8, wall="right", y=4.4)


def benching(room, accent, back):
    s, r, L = room.s, room.r, room.L
    office(room, accent=accent, floor_="concrete" if back == "plants" else "carpet", ceiling=back != "plants")
    room.lights("pendant")
    top = room.paint((0.68, 0.68, 0.66), 0.35) if back == "plants" else room.wood(OAK)
    leg = room.metal((0.04, 0.04, 0.045))
    for yc in (1.9, 4.3):
        with s.at(0, yc):
            s.box(-2.3, -0.8, 0.715, 2.3, 0.8, 0.745, top, r=0.004)
            for x in (-2.2, 0, 2.2):
                s.bar((x, -0.7, 0), (x, -0.45, 0.715), 0.022, leg)
                s.bar((x, 0.7, 0), (x, 0.45, 0.715), 0.022, leg)
            for x in (-1.72, -0.58, 0.58, 1.72):
                for f in (1, -1):
                    with s.at(x, -0.4 * f, 0 if f > 0 else 180):
                        if r.random() < 0.75:
                            room.monitor(0, 0.22, w=0.62, on=r.random() < 0.85)
                        else:
                            room.laptop(0, 0.05, 0.745)
                        room.clutter(1.1, 0.8, z=0.745, busy=0.8)
                        if r.random() < 0.9:
                            room.office_chair(0, -0.62, 180)
            s.box(-2.1, -0.06, 0.745, 2.1, 0.06, 0.80, leg, r=0.01)
    if back == "plants":
        s.box(-2.9, L - 0.4, 0, 1.2, L, 0.5, room.wood(OAK), r=0.01)
        for x in (-2.6, -1.9, -1.2, -0.5, 0.2, 0.85):
            room.model("pachira_aquatica_01", x, L - 0.2, z=0.45, parts=r.choice([["_bark_c", "_leaves_c"], ["_bark_a", "_leaves_a"]]), rot=r.uniform(0, 360), scale=0.8)
        room.door(2.2, rgb=(0.05, 0.05, 0.055), glazed=True)
    else:
        room.cabinet(-2.9, -0.5, 1.1)
        room.binders(-2.8, -1.4, L - 0.4, L - 0.08, 1.125, 0.35)
        room.trinket(-0.9, L - 0.2, 1.125)
        room.whiteboard(1.2, w=2.6)
        room.clock(-1.7, 2.1)
    room.plant(2.65, 3.1, tall=1.8)
    room.plant(-2.65, 3.1, tall=1.2)


def cubicles(room):
    s, r, L = room.s, room.r, room.L
    office(room, rgb=(0.10, 0.095, 0.085))
    room.lights("square")
    m = room.fabric((0.24, 0.27, 0.29), "poly_wool_herringbone")
    trim = room.metal((0.6, 0.6, 0.6))
    top = room.paint((0.58, 0.55, 0.48), 0.4)
    for yc in (1.75, 4.2):
        with s.at(0, yc):
            for x in (-1.9, 0, 1.9):
                s.box(x - 0.95, 0.93, 0, x + 0.95, 0.98, 1.35, m, r=0.008)
                s.box(x - 0.96, 0.925, 1.35, x + 0.96, 0.985, 1.375, trim)
                room.desk(x, 0.5, 0, top=top, w=1.75, d=0.75, drawers=True, busy=1.4)
                for k in range(r.randint(2, 5)):
                    a, z = x + r.uniform(-0.8, 0.6), r.uniform(0.95, 1.12)
                    s.box(a, 0.924, z, a + r.choice([0.09, 0.16]), 0.93, z + r.choice([0.1, 0.18]), room.paint(r.choice([(0.7, 0.7, 0.68), (0.72, 0.6, 0.12), (0.4, 0.55, 0.65)]), 0.9))
            for x in (-2.85, -0.95, 0.95, 2.85):
                s.box(x - 0.025, -0.55, 0, x + 0.025, 0.95, 1.35, m, r=0.008)
                s.box(x - 0.03, -0.56, 1.35, x + 0.03, 0.96, 1.375, trim)
    room.cabinet(-2.9, 1.2, 1.25, rgb=(0.45, 0.45, 0.43))
    for x in (-2.5, -1.2, 0.4):
        room.trinket(x, L - 0.22, 1.275)
    room.clock(-0.8, 2.15)
    room.door(2.2)


def boardroom(room):
    s, r, L = room.s, room.r, room.L
    office(room, accent=OFFICE_ACCENTS[0], rgb=(0.11, 0.115, 0.13), ceiling=False)
    room.lights("down")
    wood = room.wood(WALNUT, 0.28)
    with s.at(0, 2.9):
        s.box(-0.75, -1.75, 0.70, 0.75, 1.75, 0.745, wood, r=0.015, seg=3)
        for y in (-1.1, 1.1):
            s.box(-0.32, y - 0.3, 0.03, 0.32, y + 0.3, 0.70, room.paint(BLACK, 0.4), r=0.02)
            s.box(-0.45, y - 0.42, 0, 0.45, y + 0.42, 0.03, room.paint(BLACK, 0.4), r=0.01)
        for y in (-1.3, -0.4, 0.5, 1.3):
            for sx in (-1, 1):
                if r.random() < 0.6:
                    with s.at(sx * 0.5, y, r.uniform(-8, 8)):
                        s.box(-0.1, -0.14, 0.745, 0.1, 0.14, 0.75, room.paint((0.72, 0.71, 0.68), 0.9))
        room.model("ceramic_vase_01", 0, 0.1, z=0.745, height=0.3)
    for k, y in enumerate((1.55, 2.45, 3.35, 4.2)):
        for sx in (-1, 1):
            room.office_chair(sx * 1.12, y, -90 * sx, rgb=(0.05, 0.05, 0.055))
    room.office_chair(0, 0.85, 180, rgb=(0.05, 0.05, 0.055))
    room.tv(0, 1.15, w=2.0, on=1.0)
    room.cabinet(-2.9, 2.9, 0.62, wood=True, rgb=WALNUT)
    for x in (-2.3, 2.2):
        room.trinket(x, L - 0.22, 0.645, 0.5)
    for y in (1.2, 2.6, 4.0):                                            # slatted acoustic panels
        for k in range(8):
            s.box(room.x0, y + k * 0.13, 0.12, room.x0 + 0.03, y + k * 0.13 + 0.08, 2.6, room.wood(OAK))
    room.picture(0, 1.2, 1.5, 0.95, wall="right", y=2.8)
    room.plant(2.55, 1.3, tall=1.7)


def huddle(room):
    s, r, L = room.s, room.r, room.L
    office(room, accent=OFFICE_ACCENTS[2], floor_="carpet", rgb=(0.05, 0.075, 0.10))
    room.lights("linear")
    with s.at(0, 2.6):
        s.cyl(0, 0, 0.71, 0.74, 0.85, room.paint((0.70, 0.70, 0.68), 0.3), seg=48)
        s.cyl(0, 0, 0.02, 0.71, 0.05, room.metal())
        s.cyl(0, 0, 0, 0.02, 0.42, room.metal(), seg=36)
        room.laptop(-0.35, -0.25, 0.74, rot=20)
        room.laptop(0.4, 0.2, 0.74, rot=-150)
        s.cyl(0.05, 0.35, 0.74, 0.83, 0.04, room.paint(WHITE, 0.2))
    for a in range(0, 360, 60):
        x, y = 1.22 * math.sin(math.radians(a)), 2.6 + 1.22 * math.cos(math.radians(a))
        room.shell_chair(x, y, -a, rgb=r.choice([(0.08, 0.2, 0.22), (0.62, 0.6, 0.55)]))
    room.whiteboard(-0.9, w=2.8)
    room.door(2.15, glazed=True)
    room.tv(1.02, 1.2, w=0.95, on=0.0)
    room.cabinet(-2.9, 1.2, 0.72, d=0.4)
    room.trinket(-2.5, L - 0.2, 0.745)
    room.trinket(0.8, L - 0.2, 0.745, 0.3)
    room.sofa(-2.45, 3.4, 1.8, rot=90, rgb=(0.4, 0.22, 0.08), d=0.8)
    room.plant(-2.5, 1.6, tall=1.8)
    room.plant(2.6, 3.9, tall=1.4)
    room.picture(0, 1.25, 1.6, 1.0, wall="right", y=2.7)


def executive(room):
    s, r, L = room.s, room.r, room.L
    office(room, floor_="strip", wall=(0.58, 0.55, 0.48), ceiling=False)
    room.lights("down")
    wood = room.wood(WALNUT)
    room.bookcase(-2.95, -0.95, 2.4, 6, wood=wood, what="mix")
    room.bookcase(0.95, 2.95, 2.4, 6, wood=wood, what="mix")
    room.picture(0, 1.35, 1.35, 0.95)
    room.cabinet(-0.93, 0.93, 0.75, d=0.4, wood=True, rgb=WALNUT)
    room.trinket(0.4, L - 0.2, 0.775)
    room.shade_lamp(-0.5, L - 0.2, 0.775, night=10)
    room.rug(0, 2.6, 4.2, 3.2, rgb=(0.17, 0.06, 0.05), tex="poly_wool_herringbone")
    with s.at(0, 4.1):
        s.box(-1.05, -0.45, 0.72, 1.05, 0.45, 0.77, wood, r=0.008)
        for sx in (-1, 1):
            a, b = sorted((sx * 1.0, sx * 0.55))
            s.box(a, -0.4, 0.03, b, 0.4, 0.72, wood, r=0.006)
        s.box(-0.55, -0.36, 0.2, 0.55, -0.33, 0.72, wood)
        with s.at(0, 0, 180):
            room.monitor(0.3, 0.2, z=0.77, w=0.6)
            room.clutter(2.0, 0.9, z=0.77)
        room.model("desk_lamp_arm_01", -0.85, 0.2, z=0.77, rot=200, scale=0.75)
        room.office_chair(0, 0.75, 0, rgb=(0.05, 0.03, 0.02))
    for x in (-0.6, 0.6):
        room.model("modern_arm_chair_01", x, 2.55, rot=180 + 12 * (1 if x > 0 else -1), scale=0.88)
    room.sofa(2.4, 2.4, 1.9, rot=-90, rgb=(0.10, 0.055, 0.03), tex="leather", d=0.85)
    room.model("coffee_table_round_01", 1.75, 1.2, scale=0.5)
    room.plant(-2.5, 3.6, tall=1.8)
    room.picture(0, 1.3, 1.2, 0.8, wall="left", y=2.2)


def manager(room):
    s, r, L = room.s, room.r, room.L
    office(room, accent=OFFICE_ACCENTS[1], rgb=(0.12, 0.12, 0.125))
    room.lights("square")
    room.desk(-0.9, 4.0, 180, top=room.wood(OAK), w=1.9, d=0.85, screens=2, drawers=True, lamp=True)
    for x in (-1.4, -0.4):
        room.shell_chair(x, 2.95, 180, rgb=(0.10, 0.12, 0.13))
    room.cabinet(-2.9, 0.6, 0.8, wood=True, rgb=OAK)
    room.binders(-2.8, -1.6, L - 0.38, L - 0.08, 0.825, 0.35)
    room.trinket(-1.1, L - 0.2, 0.825)
    room.books(-0.6, 0.4, L - 0.36, L - 0.1, 0.825, 0.33)
    room.whiteboard(-1.1, w=2.2, z0=1.3, z1=2.2)
    room.door(2.1)
    with s.at(1.75, 2.4):
        s.cyl(0, 0, 0.71, 0.735, 0.55, room.wood(OAK), seg=40)
        s.cyl(0, 0, 0.0, 0.71, 0.04, room.metal())
        s.cyl(0, 0, 0, 0.02, 0.3, room.metal(), seg=32)
        room.laptop(0.05, 0.0, 0.735, rot=30)
    for a in (40, 160, 280):
        room.shell_chair(1.75 + 0.85 * math.sin(math.radians(a)), 2.4 + 0.85 * math.cos(math.radians(a)), -a, rgb=(0.62, 0.6, 0.55))
    room.plant(-2.55, 2.2, tall=1.8)
    room.plant(2.6, 4.2, tall=1.1)
    room.pinboard(1.05, w=0.9)
    room.picture(0, 1.3, 1.3, 0.9, wall="left", y=3.4)


def reception(room):
    s, r, L = room.s, room.r, room.L
    office(room, floor_="stone", ceiling=False, wall=(0.68, 0.66, 0.62))
    room.lights("down")
    slat = room.wood(OAK)
    s.box(-2.95, L - 0.04, 0, 2.95, L, H, room.paint((0.05, 0.05, 0.055), 0.7))
    x = -2.9
    while x < 2.9:                                                         # a slatted wall
        s.box(x, L - 0.09, 0, x + 0.055, L - 0.04, H, slat)
        x += 0.095
    s.box(-0.9, L - 0.12, 1.75, 0.9, L - 0.09, 1.80, s.glow((1.0, 0.97, 0.9), 6.0))
    with s.at(0, 4.35):
        s.box(-1.6, -0.35, 0, 1.6, -0.27, 1.12, s.mat("deskstone", (0.60, 0.58, 0.54), 0.2, tex="marble_01", size=2.4, bump=0.1), r=0.004)
        s.box(-1.68, -0.38, 1.12, 1.68, 0.05, 1.16, room.paint((0.66, 0.65, 0.62), 0.2), r=0.006)
        s.box(-1.6, -0.27, 0.70, 1.6, 0.45, 0.735, slat)
        s.box(-1.55, -0.36, 0.05, 1.55, -0.35, 0.08, s.glow((1.0, 0.95, 0.85), 5.0))
        with s.at(-0.6, 0.1, 180):
            room.monitor(0, 0.05, z=0.735, w=0.5)
        with s.at(0.7, 0.1, 180):
            room.monitor(0, 0.05, z=0.735, w=0.5)
        room.model("ceramic_vase_01", 1.35, -0.15, z=1.16, height=0.35)
    room.office_chair(-0.6, 5.05, 0)
    room.rug(-1.75, 2.2, 2.0, 2.2, rgb=(0.32, 0.31, 0.28))
    room.sofa(-2.35, 2.2, 2.0, rot=90, rgb=(0.10, 0.15, 0.18), d=0.85)
    room.model("coffee_table_round_01", -1.25, 2.2, scale=0.6)
    for y in (1.8, 2.8):
        room.model("mid_century_lounge_chair", 2.1, y, rot=-80, scale=0.85)
    room.plant(-2.5, 3.8, tall=1.9)
    room.plant(2.5, 4.0, tall=1.9)
    room.plant(2.55, 1.1, tall=1.2)


def breakout(room):
    s, r, L = room.s, room.r, room.L
    office(room, floor_="laminate", ceiling=False, wall=(0.66, 0.65, 0.61))
    room.kitchen(-2.95, 1.8, rgb=(0.17, 0.25, 0.20))
    room.door(2.4, glazed=True)
    for (x, y) in ((-1.55, 1.75), (1.25, 1.6), (1.35, 3.6)):
        with s.at(x, y):
            s.cyl(0, 0, 0.71, 0.74, 0.42, room.wood(OAK), seg=36)
            s.cyl(0, 0, 0, 0.71, 0.03, room.paint(BLACK, 0.4))
            s.cyl(0, 0, 0, 0.02, 0.24, room.paint(BLACK, 0.4), seg=28)
            s.cyl(0.12, 0.05, 0.74, 0.83, 0.038, room.paint(WHITE, 0.2))
        for a in (30, 150, 270):
            room.shell_chair(x + 0.72 * math.sin(math.radians(a)), y + 0.72 * math.cos(math.radians(a)), -a)
        room.dome(x, y, z=2.0, rad=0.2, rgb=(0.45, 0.2, 0.05), night=30)
    with s.at(-1.4, 3.6):                                                  # a high table
        s.box(-1.0, -0.3, 1.0, 1.0, 0.3, 1.04, room.wood(OAK), r=0.006)
        for sx in (-0.9, 0.9):
            s.box(sx - 0.03, -0.22, 0, sx + 0.03, 0.22, 1.0, room.paint(BLACK, 0.4))
        room.trinket(0.2, 0, 1.04, 0.3)
    for x in (-2.0, -1.4, -0.8):
        room.model("metal_stool_01", x, 3.05, scale=0.85)
    for x in (-1.9, -0.9):
        room.dome(x, 3.6, z=2.0, rad=0.16, rgb=BLACK, night=20)
    room.plant(2.6, 2.6, tall=1.8)
    room.plant(-2.6, 1.0, tall=1.2)
    room.picture(0, 1.3, 1.5, 0.95, wall="left", y=2.6)
    room.picture(0, 1.3, 1.1, 0.8, wall="right", y=2.0)
    s.area(0, 2.6, H - 0.03, 3.0, 2.0, 60, 20)


# ------------------------------------------------------------------ shops (5.4 x 5.25 m)

GROCERY = [(0.50, 0.04, 0.03), (0.62, 0.42, 0.03), (0.04, 0.13, 0.42), (0.68, 0.67, 0.6), (0.05, 0.28, 0.07), (0.60, 0.20, 0.02), (0.25, 0.04, 0.18), (0.16, 0.08, 0.035), (0.05, 0.35, 0.40)]
PHARMA = [(0.70, 0.70, 0.69), (0.05, 0.22, 0.48), (0.03, 0.32, 0.18), (0.55, 0.09, 0.08), (0.66, 0.52, 0.08), (0.30, 0.18, 0.42), (0.70, 0.70, 0.69), (0.10, 0.42, 0.45)]
TECH = [(0.03, 0.03, 0.035), (0.68, 0.68, 0.67), (0.05, 0.10, 0.32), (0.35, 0.35, 0.36), (0.45, 0.08, 0.05), (0.68, 0.68, 0.67)]
BAKERY = [(0.42, 0.21, 0.07), (0.52, 0.31, 0.12), (0.30, 0.13, 0.04), (0.60, 0.42, 0.20)]


def shop(room, floor_, wall, back=None, rgb=None):
    room.shell(floor(room, floor_, rgb), plaster(room, wall), back=back)


def grocery(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "stone", (0.68, 0.68, 0.65), rgb=(0.56, 0.54, 0.50))
    room.lights("linear")
    room.side_shelving(True, 0.9, L - 0.9, 2.05, 5, GROCERY)
    dark = room.paint((0.04, 0.045, 0.05), 0.4)
    # a wall of chillers
    s.box(room.x0, L - 0.75, 0, room.x1, L, 2.25, dark)
    s.box(room.x0 + 0.04, L - 0.755, 0.28, room.x1 - 0.04, L - 0.74, 2.05, s.glow((0.85, 0.93, 1.0), 1.6))
    for k in range(5):
        z = 0.32 + k * 0.345
        s.box(room.x0 + 0.04, L - 0.90, z, room.x1 - 0.04, L - 0.74, z + 0.012, room.paint(WHITE, 0.3))
        room.product(room.x0 + 0.06, room.x1 - 0.06, L - 0.89, L - 0.76, z + 0.012, 0.29, GROCERY, r.choice(["bottle", "mix", "can"]))
    n = 7
    for i in range(n + 1):
        x = room.x0 + room.W * i / n
        s.box(x - 0.025, L - 0.93, 0.25, x + 0.025, L - 0.74, 2.1, dark)
    s.box(room.x0, L - 0.94, 2.05, room.x1, L - 0.74, 2.25, dark)
    s.area(0, L - 1.0, 2.0, room.W - 0.4, 0.08, 14, 8)
    room.gondola(0.35, 3.05, 2.9, 1.45, 4, GROCERY)
    # crates of fruit near the window
    for i, x in enumerate((-0.75, 0.15, 1.05)):
        with s.at(x, 1.55):
            w = room.wood(PINE)
            s.box(-0.42, -0.35, 0.0, 0.42, 0.35, 0.5, w, r=0.004)
            s.box(-0.42, -0.35, 0.5, 0.42, -0.33, 0.68, w)
            s.box(-0.42, 0.33, 0.5, 0.42, 0.35, 0.80, w)
            for sx in (-0.42, 0.40):
                s.box(sx, -0.35, 0.5, sx + 0.02, 0.35, 0.74, w)
            c = [(0.55, 0.20, 0.02), (0.40, 0.035, 0.03), (0.28, 0.42, 0.04)][i]
            for a in range(8):
                for b in range(6):
                    s.cushion(-0.39 + a * 0.097, -0.32 + b * 0.105, 0.58 + b * 0.02, -0.30 + a * 0.097, -0.225 + b * 0.105, 0.67 + b * 0.02,
                              s.colour("fruit", c, 0.35), puff=2, sub=2)
    room.counter(room.x1 - 0.75, 2.1, 1.1, 0.6, 0.95)


def boutique(room, wall, floor_, accent, pal, table=OAK):
    s, r, L = room.s, room.r, room.L
    shop(room, floor_, wall, back=plaster(room, accent))
    room.lights("track")
    room.rail_of_clothes(-1.35, L - 0.32, 2.2, z=1.72, palette=pal, stand=False)
    room.rail_of_clothes(1.35, L - 0.32, 2.2, z=1.72, palette=pal, stand=False)
    for x in (-1.35, 1.35):
        s.box(x - 1.15, L - 0.42, 1.95, x + 1.15, L, 1.99, room.wood(table), r=0.004)
        room.folded(x - 1.05, x + 1.1, L - 0.22, 1.99, palette=pal)
    s.box(-0.2, L - 0.03, 0.15, 0.2, L - 0.01, 2.1, s.mat("mirror", (0.85, 0.85, 0.86), 0.03, metal=1.0))
    for sx in (-1, 1):                                                      # rails along the side walls
        room.rail_of_clothes(sx * (room.W / 2 - 0.32), 3.0, 2.0, rot=90, z=1.6, palette=pal)
    with s.at(0.35, 2.75):
        w = room.wood(table)
        s.box(-0.8, -0.45, 0.72, 0.8, 0.45, 0.77, w, r=0.005)
        for sx in (-0.74, 0.74):
            for sy in (-0.38, 0.38):
                s.box(sx - 0.025, sy - 0.025, 0, sx + 0.025, sy + 0.025, 0.72, room.paint(BLACK, 0.4))
        s.box(-0.74, -0.4, 0.25, 0.74, 0.4, 0.28, w)
        room.folded(-0.72, 0.75, -0.18, 0.77, palette=pal)
        room.folded(-0.72, 0.75, 0.2, 0.77, palette=pal)
        room.folded(-0.65, 0.7, 0.0, 0.28, palette=pal, d=0.36)
    room.mannequin(-1.5, 1.45, 10, top=pal[0], bottom=pal[1])
    room.mannequin(-0.85, 1.7, -12, top=pal[2], bottom=pal[3])
    room.rail_of_clothes(1.55, 1.7, 1.1, rot=20, z=1.4, palette=pal, long=0.75)
    room.plant(room.x1 - 0.45, 1.0, tall=1.2)


def electronics(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "concrete", (0.66, 0.66, 0.66), back=room.paint((0.06, 0.065, 0.07), 0.6))
    room.lights("square")
    for (x, z, w) in ((-1.85, 1.25, 1.35), (-0.3, 1.25, 1.35), (1.3, 1.25, 1.5), (-1.85, 0.42, 1.2), (-0.3, 0.42, 1.2), (1.3, 0.42, 1.2)):
        room.tv(x, z, w=w, on=1.2)
    room.side_shelving(True, 0.9, L - 0.5, 2.0, 5, TECH, kind="box")
    room.side_shelving(False, 0.9, L - 0.5, 2.0, 5, TECH, kind="box")
    for yc in (1.6, 3.35):
        for x in (-0.9, 0.9):
            with s.at(x, yc):
                s.box(-0.75, -0.42, 0.80, 0.75, 0.42, 0.86, room.wood(OAK), r=0.006)
                for sx in (-0.68, 0.68):
                    s.box(sx - 0.03, -0.36, 0, sx + 0.03, 0.36, 0.80, room.paint(WHITE, 0.3))
                for k in range(3):
                    if r.random() < 0.6:
                        room.laptop(-0.48 + k * 0.48, 0.0, 0.86)
                    else:
                        with s.at(-0.48 + k * 0.48, 0):
                            s.box(-0.09, 0.02, 0.88, 0.09, 0.03, 1.12, room.paint(BLACK, 0.2), r=0.004)
                            s.box(-0.083, 0.017, 0.888, 0.083, 0.02, 1.112, s.glow(r.choice([(0.5, 0.2, 0.45), (0.15, 0.4, 0.7), (0.7, 0.45, 0.15)]), 1.3))
                            s.box(-0.05, 0.0, 0.86, 0.05, 0.08, 0.88, room.metal())


def pharmacy(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "stone", (0.70, 0.71, 0.70), rgb=(0.60, 0.59, 0.57))
    room.lights("square")
    room.shelving(room.x0 + 0.4, room.x1 - 0.4, 2.2, 7, PHARMA, depth=0.32, kind="box", lit=True)
    room.side_shelving(True, 0.9, L - 0.6, 2.0, 6, PHARMA)
    room.side_shelving(False, 0.9, L - 0.6, 2.0, 6, PHARMA)
    green = room.paint((0.03, 0.30, 0.16), 0.4)
    room.counter(0, L - 1.35, 3.0, body=room.paint(WHITE, 0.35))
    with s.at(0, L - 1.35):
        s.box(-1.5, -0.306, 0.45, 1.5, -0.30, 0.6, green)
        s.box(-0.95, -0.12, 1.055, -0.45, 0.12, 1.3, room.paint(WHITE, 0.4), r=0.004)
        room.product(-0.94, -0.46, -0.13, 0.0, 1.3, 0.12, PHARMA, "box")
    for (a, b, c, d) in ((-0.09, 2.42, 0.09, 2.9), (-0.24, 2.57, 0.24, 2.75)):      # the cross
        s.box(a, L - 0.05, b, c, L - 0.02, d, s.glow((0.06, 0.8, 0.3), 2.0))
    room.gondola(-0.75, 2.05, 1.15, 1.3, 4, PHARMA, d=0.6)
    room.gondola(0.95, 2.05, 1.15, 1.3, 4, PHARMA, d=0.6)


def bank(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "stone", (0.64, 0.64, 0.62), back=plaster(room, (0.05, 0.14, 0.24)))
    room.lights("down")
    slat = room.wood(OAK)
    x = -2.65
    while x < -0.9:
        s.box(x, L - 0.05, 0, x + 0.05, L, 2.7, slat)
        x += 0.09
    room.tv(0.55, 1.25, w=1.7, on=1.0)
    for x in (-1.35, 1.35):
        room.desk(x, 3.55, 180, top=room.wood(OAK), w=1.6, d=0.8, screens=1, drawers=True)
        for dx in (-0.4, 0.4):
            room.shell_chair(x + dx, 2.55, 180, rgb=(0.05, 0.14, 0.24))
    room.rug(0, 1.5, 3.4, 1.2, rgb=(0.2, 0.21, 0.22))
    room.sofa(-1.7, 1.4, 1.6, rot=90, rgb=(0.35, 0.33, 0.29), d=0.8)
    room.model("coffee_table_round_01", -0.75, 1.45, scale=0.5)
    for k, y in enumerate((1.3, 2.1)):                                      # cash machines
        s.box(room.x1 - 0.5, y, 0, room.x1, y + 0.65, 1.6, room.paint((0.06, 0.16, 0.28), 0.35), r=0.01)
        s.box(room.x1 - 0.505, y + 0.14, 1.05, room.x1 - 0.5, y + 0.51, 1.35, s.glow((0.5, 0.65, 0.8), 1.4))
        s.box(room.x1 - 0.56, y + 0.12, 0.9, room.x1 - 0.5, y + 0.53, 0.95, room.metal())
    room.plant(2.3, L - 0.5, tall=1.8)
    room.plant(-2.35, 2.7, tall=1.3)


def bookshop(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "planks", (0.56, 0.52, 0.43))
    room.lights("track", gain=1.1)
    w = room.wood(WALNUT)
    room.bookcase(room.x0 + 0.36, room.x1 - 0.36, 2.5, 7, wood=w)
    for left in (True, False):                                              # cases along the walls
        k = 1 if left else -1
        wall = room.x0 if left else room.x1
        a, b = sorted((wall, wall + k * 0.32))
        s.box(min(wall, wall + k * 0.015), 0.9, 0, max(wall, wall + k * 0.015), L - 0.3, 2.3, w)
        n = 4
        for i in range(n + 1):
            y = 0.9 + (L - 1.2) * i / n
            s.box(a, y - 0.013, 0, b, y + 0.013, 2.3, w)
        for j in range(7):
            z = 0.06 + j * 0.37
            s.box(a, 0.9, z, b, L - 0.3, z + 0.024, w)
            if j == 6:
                break
            y = 0.93
            while y < L - 0.36:
                if r.random() < 0.06:
                    y += r.uniform(0.05, 0.2)
                    continue
                t = r.uniform(0.02, 0.05)
                c = s.colour("book", r.choice(kit.BOOKS), 0.7)
                u, v = sorted((wall + k * 0.03, wall + k * r.uniform(0.24, 0.29)))
                s.box(u, y, z + 0.024, v, y + t, z + 0.024 + r.uniform(0.19, 0.31), c)
                y += t + 0.002
    for (x, y) in ((-0.95, 1.75), (0.95, 1.75), (0.0, 3.35)):               # tables of books
        with s.at(x, y):
            s.box(-0.7, -0.45, 0.68, 0.7, 0.45, 0.73, room.wood(OAK), r=0.006)
            for sx in (-0.62, 0.62):
                for sy in (-0.37, 0.37):
                    s.box(sx - 0.03, sy - 0.03, 0, sx + 0.03, sy + 0.03, 0.68, room.wood(OAK))
            for a in range(5):
                for b in range(3):
                    t = r.uniform(0.03, 0.2)
                    c = s.colour("book", r.choice(kit.BOOKS), 0.6)
                    s.box(-0.62 + a * 0.255, -0.40 + b * 0.28, 0.73, -0.44 + a * 0.255, -0.16 + b * 0.28, 0.73 + t, c)
                    s.box(-0.59 + a * 0.255, -0.36 + b * 0.28, 0.73 + t, -0.47 + a * 0.255, -0.30 + b * 0.28, 0.731 + t, room.paint((0.66, 0.62, 0.5), 0.6))
    room.armchair(1.7, 3.3, rot=-50)


def bakery(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "checker", (0.66, 0.62, 0.52), back=s.mat("brick", (0.58, 0.55, 0.49), 0.8, tex="painted_brick", bump=1.0))
    for x in (-1.7, -0.55, 0.6, 1.75):
        room.dome(x, L - 1.55, z=2.05, rad=0.17, rgb=(0.5, 0.33, 0.12), night=26)
    w = room.wood(OAK)
    for k in range(3):                                                      # shelves of loaves
        z = 1.2 + k * 0.42
        s.box(-1.9, L - 0.36, z, 1.9, L, z + 0.035, w, r=0.004)
        a = -1.8
        while a < 1.7:
            t = r.uniform(0.2, 0.34)
            s.cushion(a, L - 0.32, z + 0.03, a + t, L - 0.1, z + r.uniform(0.14, 0.2), s.colour("bread", r.choice(BAKERY), 0.7), puff=2.6, sub=3)
            a += t + r.uniform(0.02, 0.06)
    room.cabinet(-2.6, 2.6, 0.9, d=0.45, wood=True, rgb=OAK)
    with s.at(-0.45, L - 1.6):                                              # the glass case, its shelves lit
        s.box(-1.45, -0.35, 0, 1.45, 0.35, 0.55, room.paint((0.05, 0.12, 0.11), 0.4), r=0.006)
        s.box(-1.45, -0.33, 0.55, 1.45, 0.35, 0.57, room.paint(WHITE, 0.3))
        s.box(-1.45, 0.30, 0.57, 1.45, 0.35, 1.25, room.paint(WHITE, 0.4))
        s.box(-1.47, -0.36, 1.25, 1.47, 0.37, 1.285, w, r=0.006)
        s.box(-1.43, -0.30, 1.235, 1.43, -0.27, 1.25, s.glow((1.0, 0.94, 0.82), 7.0))
        for sx in (-1.45, 1.43):
            s.box(sx, -0.35, 0.57, sx + 0.02, 0.35, 1.25, room.metal())
        for z in (0.58, 0.92):
            s.box(-1.43, -0.25, z, 1.43, 0.30, z + 0.012, room.paint((0.6, 0.62, 0.62), 0.15))
            for a in range(17):
                for b in range(2):
                    c = r.choice(BAKERY + [(0.62, 0.25, 0.22), (0.66, 0.62, 0.5)])
                    s.cushion(-1.38 + a * 0.163, -0.21 + b * 0.22, z + 0.012, -1.25 + a * 0.163, -0.05 + b * 0.22, z + 0.10, s.colour("bread", c, 0.6), puff=2.4, sub=2)
        s.area(0, -0.1, 1.22, 2.7, 0.2, 8, 5)
    room.counter(1.65, L - 1.6, 1.15, 0.65, 1.0, body=room.paint((0.05, 0.12, 0.11), 0.4))
    for (x, y) in ((-1.55, 1.7), (1.35, 1.6)):
        room.model("round_wooden_table_02", x, y)
        for a in (70, 250):
            room.model("dining_chair_02", x + 0.62 * math.sin(math.radians(a)), y + 0.62 * math.cos(math.radians(a)), rot=-a, scale=0.95)
        room.dome(x, y, z=2.05, rad=0.17, rgb=(0.5, 0.33, 0.12), night=26)
    room.plant(room.x0 + 0.4, 2.8, tall=1.3)
    s.area(0, 2.0, H - 0.03, 3.0, 1.0, 35, 15)


# ------------------------------------------------------------------ hotels (4.2 x 4.2 m)

def hotel_double(room):
    s, r, L = room.s, room.r, room.L
    room.shell(floor(room, "carpet", (0.14, 0.11, 0.085)), plaster(room, (0.62, 0.57, 0.48)), crown=False)
    room.fittings()
    panel = room.fabric((0.30, 0.25, 0.19), "rough_linen")
    for i in range(6):                                                      # a padded wall behind the bed
        a, b = room.x0 + room.W * i / 6, room.x0 + room.W * (i + 1) / 6
        s.box(a + 0.008, L - 0.07, 0.1, b - 0.008, L, 1.55, panel, r=0.025, seg=3)
    s.box(room.x0, L - 0.05, 1.56, room.x1, L, 1.59, room.metal((0.5, 0.36, 0.14)))
    s.box(room.x0 + 0.1, L - 0.03, 1.60, room.x1 - 0.1, L - 0.01, 1.615, s.glow((1.0, 0.93, 0.8), 5.0))
    s.area(0, L - 0.08, 1.63, room.W - 0.4, 0.05, 12, 4)
    room.bed(0, L - 0.06, 1.8, rgb=(0.24, 0.20, 0.16), headboard=False)
    for sx in (-1, 1):
        s.box(sx * 1.3 - 0.24, L - 0.5, 0.35, sx * 1.3 + 0.24, L - 0.07, 0.5, room.wood(WALNUT), r=0.006)
        room.shade_lamp(sx * 1.3, L - 0.28, 0.5, base=0.28, rad=0.13, night=16)
    room.picture(0, 1.75, 1.4, 0.7)
    with s.at(room.x0 + 0.29, 1.9, 90):                                     # a desk along the wall
        s.box(-0.9, -0.28, 0.70, 0.9, 0.28, 0.74, room.wood(WALNUT), r=0.005)
        s.box(-0.9, -0.24, 0, -0.86, 0.28, 0.70, room.wood(WALNUT))
        s.box(0.86, -0.24, 0, 0.9, 0.28, 0.70, room.wood(WALNUT))
        room.shade_lamp(0.7, 0.08, 0.74, base=0.25, rad=0.11, night=9)
    room.shell_chair(room.x0 + 0.85, 1.9, 270, rgb=(0.3, 0.14, 0.05))
    s.box(room.x0, 1.5, 1.15, room.x0 + 0.05, 2.5, 1.72, room.paint((0.01, 0.01, 0.012), 0.15), r=0.006)
    room.armchair(1.45, 1.5, rot=-40, rgb=(0.08, 0.16, 0.17))
    room.lights("down", gain=0.6)


def hotel_twin(room):
    s, r, L = room.s, room.r, room.L
    home(room, "strip", wall=(0.64, 0.62, 0.56), accent=(0.16, 0.22, 0.22))
    for sx in (-1, 1):
        room.bed(sx * 0.95, L, 1.05, rgb=(0.08, 0.16, 0.22))
        room.picture(sx * 0.95, 1.5, 0.6, 0.75)
    with s.at(0, L - 0.24):
        s.box(-0.24, -0.2, 0.1, 0.24, 0.22, 0.55, room.wood(OAK), r=0.006)
        room.shade_lamp(0, 0, 0.55, base=0.3, rad=0.15, night=22)
    room.rug(0, 1.75, 3.0, 1.2, rgb=(0.45, 0.41, 0.33))
    room.model("modern_arm_chair_01", -1.4, 1.35, rot=50, scale=0.88)
    room.model("coffee_table_round_01", -0.6, 1.3, scale=0.4)
    s.box(room.x1 - 0.55, 0.9, 0.0, room.x1, 1.9, 2.2, room.wood(OAK), r=0.005)
    s.box(room.x1 - 0.555, 1.395, 0.05, room.x1 - 0.55, 1.405, 2.15, room.paint(BLACK))
    room.picture(0, 1.35, 0.8, 0.6, wall="left", y=2.0)
    room.ceiling_lamp(0, 1.8, drop=0.55, night=32)


def hotel_suite(room):
    s, r, L = room.s, room.r, room.L
    home(room, "parquet", wall=(0.60, 0.55, 0.45))
    room.wainscot(0.9, rgb=(0.66, 0.63, 0.55))
    room.model("GothicBed_01", -0.55, L - 0.95, scale=0.92)
    room.model("ClassicNightstand_01", 0.55, L - 0.25, scale=0.85)
    room.shade_lamp(0.55, L - 0.25, 0.6, night=18)
    room.model("ClassicNightstand_01", -1.65, L - 0.25, scale=0.85)
    room.shade_lamp(-1.65, L - 0.25, 0.6, night=18)
    room.model("chinese_cabinet", 1.45, L - 0.3, scale=0.8)
    room.picture(-0.55, 1.75, 0.8, 0.65)
    room.rug(0.2, 1.8, 3.0, 1.9, rgb=(0.28, 0.06, 0.05), tex="poly_wool_herringbone")
    room.model("ArmChair_01", 1.35, 2.0, rot=-55, scale=0.92)
    room.model("ArmChair_01", -0.15, 1.45, rot=60, scale=0.92)
    room.model("side_table_tall_01", 0.75, 1.55, scale=0.8)
    room.picture(0, 1.3, 0.6, 0.8, wall="left", y=1.9)
    room.ceiling_lamp(0.2, 1.8, drop=0.7, night=28)


# ------------------------------------------------------------------ leisure (5.4 x 5.25 m)

def place_setting(room, x, y, z):
    s = room.s
    s.cyl(x, y, z, z + 0.012, 0.11, room.paint((0.72, 0.72, 0.70), 0.15), seg=28)
    s.cyl(x + 0.15, y + 0.08, z, z + 0.1, 0.005, room.paint((0.5, 0.55, 0.55), 0.1), seg=8)
    s.cyl(x + 0.15, y + 0.08, z + 0.09, z + 0.19, 0.028, room.paint((0.42, 0.47, 0.47), 0.08), seg=16, r2=0.034)


def restaurant(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "planks", (0.42, 0.35, 0.25), back=plaster(room, (0.07, 0.12, 0.11)))
    room.wainscot(1.05, rgb=(0.16, 0.075, 0.035))
    m = room.leather((0.24, 0.05, 0.035))
    s.box(-2.65, L - 0.55, 0.0, 2.65, L - 0.05, 0.36, room.wood(WALNUT))      # a bench along the back wall
    for i in range(7):
        a, b = -2.65 + 5.3 * i / 7, -2.65 + 5.3 * (i + 1) / 7
        s.cushion(a + 0.005, L - 0.6, 0.33, b - 0.005, L - 0.1, 0.49, m, puff=6, sub=3)
        s.cushion(a + 0.005, L - 0.2, 0.46, b - 0.005, L - 0.04, 1.0, m, puff=6, sub=3)
    cloth = room.fabric((0.72, 0.71, 0.67), "rough_linen")
    for (x, y) in ((-1.75, L - 1.05), (0, L - 1.05), (1.75, L - 1.05), (-1.3, 2.0), (1.3, 2.0)):
        with s.at(x, y):
            s.box(-0.4, -0.38, 0.72, 0.4, 0.38, 0.75, cloth, r=0.004)
            for (a, b, c, d) in ((-0.402, -0.38, -0.39, 0.38), (0.39, -0.38, 0.402, 0.38), (-0.40, -0.392, 0.40, -0.38), (-0.4, 0.38, 0.4, 0.392)):
                s.box(a, b, 0.42, c, d, 0.75, cloth)
            s.cyl(0, 0, 0, 0.72, 0.035, room.paint(BLACK, 0.4))
            s.cyl(0, 0, 0, 0.02, 0.25, room.paint(BLACK, 0.4))
            place_setting(room, -0.02, -0.22, 0.75)
            place_setting(room, -0.02, 0.18, 0.75)
            s.cyl(-0.2, 0, 0.75, 0.82, 0.03, s.glow((1.0, 0.75, 0.4), 6.0), seg=12)
        room.model("dining_chair_02", x, y - 0.72, rot=180, scale=0.95)
        if y < 3:
            room.model("dining_chair_02", x, y + 0.72, rot=0, scale=0.95)
        room.dome(x, y, z=1.95, rad=0.18, rgb=(0.5, 0.33, 0.12), night=30)
    for x in (-1.75, 0.0, 1.75):
        room.picture(x, 1.4, 0.75, 0.75)
    room.picture(0, 1.4, 0.7, 0.9, wall="left", y=2.0)
    room.picture(0, 1.4, 0.7, 0.9, wall="right", y=2.9)
    room.plant(room.x0 + 0.4, 3.2, tall=1.7)
    room.plant(room.x1 - 0.4, 1.0, tall=1.2)


def bar(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "strip", (0.20, 0.13, 0.09), back=s.mat("brick", (0.26, 0.15, 0.10), 0.8, tex="painted_brick", bump=1.0), rgb=(0.17, 0.085, 0.035))
    w = room.wood(WALNUT)
    bottles = [(0.28, 0.12, 0.02), (0.05, 0.16, 0.05), (0.45, 0.42, 0.36), (0.35, 0.05, 0.02), (0.05, 0.12, 0.25), (0.5, 0.32, 0.06)]
    s.box(-2.1, L - 0.36, 0, 2.1, L, 0.95, w)
    s.box(-2.15, L - 0.40, 0.95, 2.15, L, 0.99, w, r=0.005)
    for k in range(4):                                                      # the back bar, lit from below each shelf
        z = 0.99 + k * 0.42
        s.box(-2.0, L - 0.26, z - 0.006, 2.0, L, z + 0.02, w)
        s.box(-1.95, L - 0.05, z + 0.02, 1.95, L - 0.02, z + 0.06, s.glow((1.0, 0.72, 0.38), 5.0))
        a = -1.92
        while a < 1.88:
            c = s.colour("bottle", r.choice(bottles), 0.12)
            h = r.uniform(0.24, 0.33)
            s.cyl(a, L - 0.15, z + 0.02, z + h * 0.62, 0.036, c, seg=14)
            s.cyl(a, L - 0.15, z + h * 0.62, z + h * 0.78, 0.036, c, seg=14, r2=0.013)
            s.cyl(a, L - 0.15, z + h * 0.78, z + h, 0.013, c, seg=8)
            s.box(a - 0.026, L - 0.188, z + 0.06, a + 0.026, L - 0.184, z + 0.13, room.paint(r.choice([(0.62, 0.58, 0.45), (0.05, 0.05, 0.05), (0.5, 0.1, 0.06)]), 0.6))
            a += r.uniform(0.082, 0.11)
    s.area(0, L - 0.4, 2.2, 3.6, 0.1, 25, 10)
    with s.at(0, L - 1.55):
        s.box(-2.1, -0.28, 0, 2.1, 0.28, 1.06, w, r=0.006)
        for i in range(7):
            a = -2.05 + i * 0.6
            s.box(a, -0.3, 0.15, a + 0.5, -0.28, 0.95, w, r=0.01)
        s.box(-2.2, -0.42, 1.06, 2.2, 0.32, 1.11, room.wood(WALNUT, 0.2), r=0.015, seg=3)
        s.bar((-2.05, -0.42, 0.18), (2.05, -0.42, 0.18), 0.02, room.metal((0.5, 0.36, 0.14), 0.25))
        for a in (-1.5, -0.4, 0.75, 1.6):
            s.cyl(a, -0.1, 1.11, 1.25, 0.03, room.paint((0.42, 0.30, 0.08), 0.1), seg=14)
        s.cyl(1.1, 0.05, 1.11, 1.5, 0.03, room.metal((0.5, 0.36, 0.14), 0.2))
        s.bar((0.95, 0.05, 1.45), (1.25, 0.05, 1.45), 0.025, room.metal((0.5, 0.36, 0.14), 0.2))
    for x in (-1.65, -0.85, -0.05, 0.75, 1.55):
        room.model("metal_stool_01", x, L - 2.3, scale=0.9)
        room.dome(x + 0.05, L - 1.55, z=2.0, rad=0.12, rgb=BLACK, night=14)
    for x in (-1.7, 1.7):
        room.model("round_wooden_table_02", x, 1.5)
        for a in (60, 200, 310):
            room.model("dining_chair_02", x + 0.62 * math.sin(math.radians(a)), 1.5 + 0.62 * math.cos(math.radians(a)), rot=-a, scale=0.95)
        room.dome(x, 1.5, z=1.95, rad=0.2, rgb=(0.5, 0.33, 0.12), night=26)
    room.picture(0, 1.4, 0.9, 0.7, wall="left", y=2.4)
    room.picture(0, 1.4, 0.9, 0.7, wall="right", y=2.4)


def coffee_shop(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "concrete", (0.64, 0.62, 0.57), back=plaster(room, (0.06, 0.14, 0.12)))
    w = room.wood(OAK)
    room.counter(0.55, L - 1.4, 3.4, 0.65, 1.0, body=w, top=room.paint((0.05, 0.05, 0.055), 0.2))
    with s.at(-0.3, L - 1.35):                                              # the machine and its grinders
        st = room.metal((0.55, 0.55, 0.56), 0.22)
        s.box(-0.42, -0.22, 1.05, 0.42, 0.25, 1.48, st, r=0.02, seg=3)
        s.box(-0.36, -0.24, 1.2, 0.36, -0.21, 1.3, room.paint(BLACK, 0.3))
        for a in (-0.2, 0.2):
            s.bar((a, -0.24, 1.23), (a, -0.36, 1.21), 0.014, room.paint(BLACK, 0.3))
        for k in range(6):
            s.cyl(-0.32 + k * 0.125, 0.0, 1.48, 1.55, 0.04, room.paint(WHITE, 0.2), seg=14)
        s.cyl(0.62, 0, 1.05, 1.4, 0.07, room.paint(BLACK, 0.3))
        s.cyl(0.62, 0, 1.4, 1.58, 0.05, room.paint((0.10, 0.05, 0.02), 0.2), r2=0.09)
    for x in (-1.35, -0.1, 1.15):                                           # blank menu boards
        s.box(x, L - 0.04, 1.95, x + 1.1, L, 2.6, room.paint((0.025, 0.025, 0.027), 0.7), r=0.004)
        for k in range(5):
            s.box(x + 0.1, L - 0.042, 2.5 - k * 0.1, x + r.uniform(0.45, 0.95), L - 0.04, 2.515 - k * 0.1, room.paint((0.55, 0.53, 0.47), 0.9))
    for z in (1.15, 1.52):
        s.box(-1.35, L - 0.28, z, 2.25, L, z + 0.03, w, r=0.004)
        for a in np.arange(-1.25, 2.2, 0.14):
            if r.random() < 0.8:
                s.cyl(a, L - 0.14, z + 0.03, z + 0.03 + r.uniform(0.08, 0.24), 0.045, s.colour("jar", r.choice([(0.12, 0.05, 0.02), (0.6, 0.57, 0.5), (0.45, 0.2, 0.05), (0.07, 0.07, 0.07)]), 0.25), seg=16)
    room.cabinet(-1.4, 2.6, 0.9, d=0.5, wood=True, rgb=OAK)
    room.sofa(-2.05, 2.6, 2.2, rot=90, rgb=(0.34, 0.15, 0.06), tex="leather", d=0.85)
    room.model("modern_coffee_table_01", -1.2, 2.5, scale=0.85)
    for (x, y) in ((0.7, 1.75), (1.95, 2.5), (-0.6, 1.3)):
        with s.at(x, y):
            s.cyl(0, 0, 0.71, 0.74, 0.36, w, seg=36)
            s.cyl(0, 0, 0, 0.71, 0.028, room.paint(BLACK, 0.4))
            s.cyl(0, 0, 0, 0.02, 0.22, room.paint(BLACK, 0.4), seg=28)
            s.cyl(0.1, 0.05, 0.74, 0.80, 0.04, room.paint(WHITE, 0.2))
        for a in (75, 255):
            room.shell_chair(x + 0.6 * math.sin(math.radians(a)), y + 0.6 * math.cos(math.radians(a)), -a, rgb=(0.05, 0.05, 0.055))
        room.dome(x, y, z=2.0, rad=0.19, rgb=(0.1, 0.2, 0.18), night=30)
    for x in (-0.6, 0.55, 1.7):
        room.dome(x, L - 1.45, z=2.0, rad=0.15, rgb=(0.5, 0.33, 0.12), night=24)
    room.plant(room.x0 + 0.45, L - 0.5, tall=1.9)
    room.plant(room.x1 - 0.4, 1.1, tall=1.4)
    s.area(0, 2.2, H - 0.03, 3.0, 1.5, 30, 15)


def gym(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "carpet", (0.60, 0.60, 0.59), back=s.mat("mirror", (0.80, 0.81, 0.82), 0.04, metal=1.0), rgb=(0.035, 0.036, 0.04))
    room.lights("linear")
    black, steel = room.paint(BLACK, 0.4), room.metal()
    for x in (-1.75, 0.0, 1.75):                                            # treadmills, seen from behind
        with s.at(x, 3.2, 0):
            s.box(-0.42, -0.95, 0.06, 0.42, 0.85, 0.2, black, r=0.03)
            s.box(-0.27, -0.93, 0.2, 0.27, 0.6, 0.212, room.paint((0.06, 0.06, 0.065), 0.8))
            for sx in (-0.4, 0.4):
                s.bar((sx, 0.7, 0.15), (sx, 0.85, 1.25), 0.035, steel)
                s.bar((sx, 0.80, 0.98), (sx, 0.15, 0.95), 0.022, black)
            s.box(-0.42, 0.72, 1.12, 0.42, 0.86, 1.45, black, r=0.03)
            s.box(-0.25, 0.71, 1.2, 0.25, 0.72, 1.4, s.glow((0.2, 0.55, 0.75), 1.4))
    with s.at(-1.35, 1.45):                                                 # a dumbbell rack
        for z in (0.35, 0.72):
            s.box(-0.95, -0.2, z, 0.95, 0.15, z + 0.03, steel)
            for k in range(7):
                a = -0.82 + k * 0.27
                for sy in (-0.12, 0.10):
                    s.bar((a, sy - 0.05, z + 0.11), (a, sy + 0.05, z + 0.11), 0.055 + 0.006 * (k % 4), black, seg=8)
        for sx in (-0.92, 0.92):
            s.box(sx - 0.03, -0.22, 0, sx + 0.03, 0.2, 0.8, steel)
    with s.at(1.4, 1.5, 15):                                                # a bench
        red = room.leather((0.30, 0.03, 0.025))
        s.box(-0.14, -0.65, 0.40, 0.14, 0.6, 0.48, red, r=0.03, seg=3)
        for y in (-0.5, 0.45):
            s.box(-0.25, y - 0.03, 0, 0.25, y + 0.03, 0.04, steel)
            s.box(-0.03, y - 0.03, 0, 0.03, y + 0.03, 0.40, steel)
    for (x, c) in ((2.3, (0.05, 0.2, 0.4)), (2.35, (0.4, 0.12, 0.05))):
        y = 2.7 if c[2] > 0.1 else 3.6
        with s.at(x, y):
            s.cushion(-0.3, -0.3, 0, 0.3, 0.3, 0.6, s.colour("ball", c, 0.35), puff=2)
    room.plant(room.x0 + 0.4, 2.3, tall=1.5)


# ------------------------------------------------------------------ public (5.4 x 5.25 m)

def classroom(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "laminate", (0.66, 0.66, 0.60), back=plaster(room, (0.52, 0.58, 0.55)))
    room.tile_ceiling()
    room.lights("linear")
    s.box(-1.75, L - 0.05, 0.9, 1.75, L - 0.01, 2.15, room.wood(OAK), r=0.004)
    s.box(-1.7, L - 0.055, 0.95, 1.7, L - 0.045, 2.1, room.paint((0.025, 0.065, 0.045), 0.7))
    chalk = room.paint((0.55, 0.57, 0.55), 0.9)
    for k in range(7):                                                      # chalk lines, no lettering
        a = -1.55
        while a < -0.2:
            b = a + r.uniform(0.05, 0.2)
            s.bar((a, L - 0.057, 1.95 - k * 0.11), (b, L - 0.057, 1.95 - k * 0.11 + r.uniform(-0.01, 0.01)), 0.004, chalk, seg=4)
            a = b + 0.05
    for k in range(24):
        a, b = 2 * math.pi * k / 24, 2 * math.pi * (k + 1) / 24
        s.bar((0.75 + 0.33 * math.cos(a), L - 0.057, 1.55 + 0.33 * math.sin(a)), (0.75 + 0.33 * math.cos(b), L - 0.057, 1.55 + 0.33 * math.sin(b)), 0.004, chalk, seg=4)
    s.bar((0.42, L - 0.057, 1.55), (1.08, L - 0.057, 1.55), 0.004, chalk, seg=4)
    s.bar((0.75, L - 0.057, 1.55), (0.98, L - 0.057, 1.78), 0.004, chalk, seg=4)
    room.clock(-2.25, 2.3)
    room.door(2.2)
    with s.at(-1.4, L - 1.05):                                              # the teacher's desk
        s.box(-0.7, -0.35, 0.72, 0.7, 0.35, 0.76, room.wood(OAK), r=0.005)
        s.box(-0.65, -0.33, 0.1, 0.65, -0.31, 0.72, room.wood(OAK))
        for sx in (-0.66, 0.64):
            s.box(sx, -0.33, 0, sx + 0.03, 0.33, 0.72, room.wood(OAK))
        room.books(-0.55, -0.2, -0.05, 0.18, 0.76, 0.3)
        with s.at(0.2, 0, 180):
            room.laptop(0, 0, 0.76)
    for y in (1.35, 2.75):
        for x in (-1.75, -0.6, 0.6, 1.75):
            room.model("SchoolDesk_01", x, y, rot=180, scale=0.92)
            room.model("SchoolChair_01", x + r.uniform(-0.05, 0.05), y - 0.5, rot=180 + r.uniform(-12, 12), scale=0.85)
            if r.random() < 0.7:
                with s.at(x, y, r.uniform(-10, 10)):
                    s.box(-0.12, -0.12, 0.70, 0.12, 0.08, 0.72, s.colour("book", r.choice(kit.BOOKS), 0.6))
    for k in range(6):                                                      # work pinned along a wall
        y = 0.9 + k * 0.62
        s.box(room.x0, y, 1.25 + 0.1 * (k % 2), room.x0 + 0.006, y + 0.42, 1.55 + 0.1 * (k % 2), room.paint(r.choice([(0.7, 0.68, 0.6), (0.65, 0.5, 0.12), (0.2, 0.42, 0.55), (0.55, 0.2, 0.15)]), 0.9))
    room.model("painted_wooden_shelves", room.x1 - 0.2, L - 1.6, rot=-90)


def ward(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "stone", (0.60, 0.65, 0.64), back=plaster(room, (0.66, 0.68, 0.66)), rgb=(0.42, 0.45, 0.46))
    room.tile_ceiling()
    room.lights("square")
    steel, white = room.metal((0.65, 0.66, 0.67), 0.25), room.paint(WHITE, 0.35)
    s.box(room.x0, L - 0.09, 1.25, room.x1, L, 1.5, room.wood(OAK), r=0.005)   # the services rail over the beds
    s.box(room.x0 + 0.1, L - 0.10, 1.46, room.x1 - 0.1, L - 0.09, 1.49, s.glow((1, 1, 1), 3.0))
    sheet = room.fabric((0.72, 0.73, 0.72), "rough_linen")
    blanket = room.fabric((0.13, 0.33, 0.38), "terry_cloth")
    for x in (-1.45, 1.45):
        with s.at(x, L - 1.2):
            s.box(-0.45, -1.0, 0.48, 0.45, 1.0, 0.56, steel, r=0.01)
            s.box(-0.43, -0.97, 0.56, 0.43, 0.97, 0.70, sheet, r=0.05, seg=3)
            s.cushion(-0.46, -1.0, 0.45, 0.46, 0.35, 0.745, blanket, puff=9)
            s.cushion(-0.33, 0.55, 0.68, 0.33, 0.93, 0.84, sheet, puff=3)
            s.box(-0.45, -1.04, 0.35, 0.45, -1.0, 0.92, white, r=0.02)
            s.box(-0.45, 1.0, 0.35, 0.45, 1.04, 1.12, white, r=0.02)
            s.box(-0.3, -0.6, 0.18, 0.3, 0.6, 0.48, room.paint((0.45, 0.46, 0.47), 0.4), r=0.02)
            for sx in (-0.4, 0.4):
                s.bar((sx * 1.18, -0.4, 0.85), (sx * 1.18, 0.4, 0.85), 0.013, steel)
                for y in (-0.4, 0, 0.4):
                    s.bar((sx * 1.18, y, 0.5), (sx * 1.18, y, 0.85), 0.01, steel)
                for y in (-0.85, 0.85):
                    s.cyl(sx, y, 0.0, 0.12, 0.05, room.paint(BLACK))
                    s.bar((sx, y, 0.1), (sx, y, 0.48), 0.018, steel)
        s.bar((x + 0.75, L - 0.3, 0.0), (x + 0.75, L - 0.3, 1.95), 0.012, steel)
        s.cushion(x + 0.70, L - 0.34, 1.62, x + 0.80, L - 0.28, 1.88, room.paint((0.6, 0.64, 0.62), 0.1), puff=3, sub=3)
        s.box(x + 0.35, L - 0.14, 1.62, x + 0.68, L - 0.09, 1.88, room.paint(BLACK, 0.3), r=0.008)       # a monitor
        s.box(x + 0.365, L - 0.143, 1.64, x + 0.665, L - 0.14, 1.865, s.glow((0.02, 0.05, 0.07), 1.0))
        for k, c in enumerate(((0.1, 0.9, 0.3), (0.9, 0.7, 0.1), (0.2, 0.6, 0.95))):
            s.box(x + 0.38, L - 0.145, 1.69 + k * 0.06, x + 0.58, L - 0.143, 1.697 + k * 0.06, s.glow(c, 2.0))
    cur = room.fabric((0.24, 0.42, 0.44), "rough_linen")
    for k in range(16):                                                     # the curtain between the beds
        s.cyl(0.0 + 0.035 * (k % 2), L - 2.0 + k * 0.075, 0.35, 2.3, 0.05, cur, seg=12)
    s.bar((0.02, 1.4, 2.32), (0.02, L, 2.32), 0.014, steel)
    room.model("wheelchair_01", -0.35, 1.75, rot=30)
    with s.at(2.25, 2.35):
        for z in (0.2, 0.55, 0.88):
            s.box(-0.3, -0.22, z, 0.3, 0.22, z + 0.02, steel, r=0.004)
        for sx in (-0.29, 0.29):
            for sy in (-0.21, 0.21):
                s.bar((sx, sy, 0.05), (sx, sy, 0.95), 0.012, steel)
        room.model("medical_box", 0, 0, z=0.9, scale=0.8)
        room.product(-0.27, 0.27, -0.2, 0.1, 0.57, 0.22, PHARMA, "box")
    room.model("SchoolChair_01", -2.25, 2.4, rot=100, scale=0.85)
    room.plant(2.3, 1.1, tall=1.0)


def waiting(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "stone", (0.66, 0.66, 0.62), back=plaster(room, (0.13, 0.27, 0.30)))
    room.tile_ceiling()
    room.lights("square")
    steel = room.metal()
    def bench(x, y, rot, n, c):
        with s.at(x, y, rot):
            w = n * 0.58
            s.box(-w / 2, -0.03, 0.34, w / 2, 0.03, 0.39, steel)
            for sx in (-w / 2 + 0.25, w / 2 - 0.25):
                s.box(sx - 0.03, -0.27, 0, sx + 0.03, 0.27, 0.03, steel)
                s.box(sx - 0.03, -0.03, 0, sx + 0.03, 0.03, 0.36, steel)
            for k in range(n):
                a = -w / 2 + 0.29 + k * 0.58
                m = s.colour("benchseat", c, 0.45)
                s.cushion(a - 0.26, -0.25, 0.40, a + 0.26, 0.24, 0.465, m, puff=5)
                s.cushion(a - 0.25, 0.20, 0.50, a + 0.25, 0.27, 0.90, m, puff=5)
    bench(-1.2, L - 0.5, 0, 4, (0.45, 0.20, 0.04))
    bench(-2.25, 2.5, 90, 4, (0.04, 0.14, 0.18))
    bench(0.4, 2.3, 180, 3, (0.04, 0.14, 0.18))
    room.model("coffee_table_round_01", -1.05, 3.1, scale=0.55)
    room.tv(-1.2, 1.55, w=1.2, on=0.9)
    room.counter(1.75, L - 1.3, 1.7, 0.6, 1.08, body=room.wood(OAK))
    room.office_chair(1.7, L - 0.65, 0)
    room.cabinet(0.95, 2.65, 1.1, d=0.38)
    room.binders(1.1, 2.4, L - 0.33, L - 0.07, 1.125, 0.35)
    room.clock(1.8, 2.25)
    room.plant(2.35, 2.4, tall=1.8)
    room.plant(-2.35, 0.95, tall=1.2)
    room.picture(0, 1.35, 1.1, 0.8, wall="right", y=2.6)
    room.picture(0, 1.35, 1.1, 0.8, wall="left", y=3.6)


def library(room):
    s, r, L = room.s, room.r, room.L
    shop(room, "strip", (0.60, 0.57, 0.48))
    w = room.wood(OAK)
    room.bookcase(room.x0, room.x1, 2.5, 7, wood=w)
    for left in (True, False):
        k = 1 if left else -1
        with s.at(k * (-room.W / 2 + 0.95), L - 1.7):                      # book stacks end on
            s.box(-0.28, -0.9, 0, 0.28, 0.9, 0.08, w)
            s.box(-0.28, -0.92, 0, 0.28, -0.89, 1.75, w, r=0.004)
            s.box(-0.28, 0.89, 0, 0.28, 0.92, 1.75, w)
            for j in range(5):
                z = 0.08 + j * 0.34
                s.box(-0.28, -0.9, z, 0.28, 0.9, z + 0.02, w)
                for sx in (-1, 1):
                    y = -0.87
                    while y < 0.84:
                        t = r.uniform(0.02, 0.05)
                        u, v = sorted((sx * 0.03, sx * r.uniform(0.22, 0.26)))
                        s.box(u, y, z + 0.02, v, y + t, z + r.uniform(0.2, 0.3), s.colour("book", r.choice(kit.BOOKS), 0.7))
                        y += t + 0.002
    with s.at(0, 2.0):
        s.box(-1.5, -0.55, 0.71, 1.5, 0.55, 0.75, w, r=0.008)
        for sx in (-1.35, 1.35):
            s.box(sx - 0.04, -0.45, 0, sx + 0.04, 0.45, 0.71, w)
        for a in (-0.8, 0.8):
            s.cyl(a, 0, 0.75, 1.08, 0.012, room.metal((0.5, 0.36, 0.14)))
            s.cushion(a - 0.2, -0.08, 1.07, a + 0.2, 0.08, 1.17, s.colour("green", (0.02, 0.16, 0.08), 0.15), puff=3, sub=3)
            s.box(a - 0.16, -0.05, 1.062, a + 0.16, 0.05, 1.068, s.glow((1.0, 0.92, 0.75), 6.0))
            s.area(a, 0, 1.05, 0.3, 0.1, 6, 3)
        room.books(-0.3, 0.1, -0.1, 0.12, 0.75, 0.3)
        with s.at(0.35, -0.3, 15):
            s.box(-0.2, -0.14, 0.75, 0.2, 0.14, 0.77, room.paint((0.70, 0.68, 0.60), 0.9), r=0.006)
    for x in (-1.0, 0.0, 1.0):
        room.model("dining_chair_02", x, 1.2, rot=180 + r.uniform(-10, 10), scale=0.95)
        room.model("dining_chair_02", x, 2.85, rot=r.uniform(-10, 10), scale=0.95)
    room.lights("down", gain=0.8)
    room.plant(-2.3, 1.2, tall=1.4)
    room.armchair(2.1, 1.7, rot=-60, rgb=(0.35, 0.12, 0.10))


# ------------------------------------------------------------------ industry (5.4 x 5.25 m)

def cartons(room, x0, x1, y, z, h, d=0.7):
    """Cartons on a pallet or a shelf, along x."""
    s, r = room.s, room.r
    a = x0
    while a < x1 - 0.2:
        w = min(r.uniform(0.28, 0.6), x1 - a)
        t = h * r.uniform(0.6, 0.95)
        if r.random() < 0.88:
            c = r.choice([(0.36, 0.22, 0.11), (0.40, 0.26, 0.14), (0.30, 0.18, 0.09), (0.55, 0.53, 0.48), (0.05, 0.12, 0.25)])
            s.box(a + 0.01, y - d / 2 * r.uniform(0.8, 1.0), z, a + w - 0.01, y + d / 2 * 0.95, z + t, s.colour("carton", c, 0.85, tex="hessian_230", bump=0.1), r=0.006)
            s.box(a + w / 2 - 0.03, y - d / 2 - 0.001, z + t * 0.55, a + w / 2 + 0.03, y - d / 2 * 0.79, z + t + 0.001, room.paint((0.5, 0.4, 0.24), 0.4))
            s.box(a + 0.05, y - d / 2 - 0.002, z + t * 0.2, a + 0.05 + min(0.12, w * 0.3), y - d / 2 * 0.79, z + t * 0.4, room.paint((0.68, 0.68, 0.66), 0.8))
        a += w


def industrial(room, wall=(0.52, 0.52, 0.50), brick=True, stripe=True):
    s, L = room.s, room.L
    back = s.mat("brick", (0.46, 0.45, 0.42), 0.85, tex="painted_brick", bump=1.0) if brick else None
    room.shell(floor(room, "garage"), plaster(room, wall, "grey_plaster"), back=back, skirt=None, ceil=s.mat("roof", (0.30, 0.30, 0.31), 0.8, tex="grey_plaster"))
    steel = room.paint((0.12, 0.13, 0.14), 0.5)
    for y in (0.9, 2.5, 4.1):                                               # beams, ducts, high lamps
        s.box(room.x0, y - 0.06, H - 0.16, room.x1, y + 0.06, H, steel)
    s.bar((room.x0 + 0.6, 0, H - 0.32), (room.x0 + 0.6, L, H - 0.32), 0.14, room.metal((0.5, 0.5, 0.5), 0.4), seg=20)
    s.bar((room.x1 - 0.3, 0, H - 0.25), (room.x1 - 0.3, L, H - 0.25), 0.035, room.paint((0.45, 0.05, 0.03), 0.4))
    for x in (-1.3, 1.3):
        for y in (1.6, 3.5):
            s.cyl(x, y, H - 0.42, H - 0.16, 0.24, room.metal((0.4, 0.4, 0.4), 0.4), r2=0.06)
            s.cyl(x, y, H - 0.426, H - 0.42, 0.2, s.mat("highbay", (1, 1, 1), 0.5, emit=((1, 1, 1), 9.0)))
            s.area(x, y, H - 0.44, 0.35, 0.35, 80, 60)
    if stripe:
        for x in (-0.95, 0.95):
            s.box(x - 0.04, 0, 0.0, x + 0.04, L, 0.002, room.paint((0.60, 0.42, 0.03), 0.6))


def warehouse(room):
    s, r, L = room.s, room.r, room.L
    industrial(room)
    blue, orange = room.paint((0.04, 0.10, 0.28), 0.4), room.paint((0.55, 0.15, 0.02), 0.4)
    for left in (True, False):                                              # racks down both walls
        k = 1 if left else -1
        wall = room.x0 if left else room.x1
        a, b = sorted((wall + k * 0.05, wall + k * 0.85))
        for y in (1.0, 2.6, 4.2):
            for x in (a, b - 0.06):
                s.box(x, y - 0.03, 0, x + 0.06, y + 0.03, 2.45, blue)
        for z in (0.12, 0.95, 1.75):
            for x in (a, b - 0.05):
                s.box(x, 1.0, z, x + 0.05, 4.2, z + 0.08, orange)
            s.box(a, 1.0, z + 0.08, b, 4.2, z + 0.10, room.wood(PINE))
            y = 1.1
            while y < 4.0:
                w = r.uniform(0.35, 0.65)
                if r.random() < 0.85:
                    c = r.choice([(0.36, 0.22, 0.11), (0.40, 0.26, 0.14), (0.30, 0.18, 0.09), (0.5, 0.48, 0.44)])
                    s.box(a + 0.04, y, z + 0.1, b - 0.02, min(y + w - 0.03, 4.15), z + 0.1 + r.uniform(0.3, 0.6), s.colour("carton", c, 0.85, tex="hessian_230", bump=0.1), r=0.006)
                y += w
    with s.at(0, L - 0.55):                                                 # a rack across the back
        for x in (-1.6, 0, 1.6):
            for y in (-0.38, 0.38):
                s.box(x - 0.035, y - 0.03, 0, x + 0.035, y + 0.03, 2.45, blue)
        for z in (0.1, 0.9, 1.7):
            for y in (-0.4, 0.36):
                s.box(-1.6, y, z, 1.6, y + 0.04, z + 0.09, orange)
            s.box(-1.6, -0.4, z + 0.09, 1.6, 0.4, z + 0.11, room.wood(PINE))
            cartons(room, -1.55, -0.05, 0, z + 0.11, 0.62)
            cartons(room, 0.05, 1.55, 0, z + 0.11, 0.62)
    for (x, y, h) in ((-0.55, 2.0, 2), (0.65, 2.7, 1)):                     # pallets on the floor
        with s.at(x, y, r.uniform(-6, 6)):
            p = room.wood(PINE)
            for b in range(5):
                s.box(-0.5, -0.4 + b * 0.18, 0.10, 0.5, -0.29 + b * 0.18, 0.125, p)
            for sx in (-0.5, -0.05, 0.4):
                s.box(sx, -0.4, 0, sx + 0.1, 0.43, 0.10, p)
            for j in range(h):
                cartons(room, -0.48, 0.48, 0.0, 0.125 + j * 0.42, 0.44, d=0.75)


def workshop(room):
    s, r, L = room.s, room.r, room.L
    industrial(room, stripe=False)
    w = room.wood(PINE)
    s.box(-2.55, L - 0.75, 0.82, 2.55, L - 0.03, 0.90, w, r=0.006)            # the bench
    room.cabinet(-2.5, 2.5, 0.80, d=0.62, rgb=(0.30, 0.04, 0.03))
    s.box(-2.0, L - 0.04, 1.15, 2.0, L - 0.01, 2.15, room.paint((0.34, 0.36, 0.36), 0.6))
    steel, red = room.metal(), room.paint((0.42, 0.04, 0.03), 0.4)
    for k in range(26):                                                     # tools on the board
        a, z = -1.88 + (k % 13) * 0.3, 1.28 + 0.48 * (k // 13)
        u = r.random()
        if u < 0.4:
            s.bar((a, L - 0.06, z), (a, L - 0.06, z + 0.26), 0.012, steel)
            s.bar((a - 0.035, L - 0.06, z + 0.27), (a + 0.035, L - 0.06, z + 0.27), 0.018, steel)
        elif u < 0.7:
            s.bar((a, L - 0.06, z), (a, L - 0.06, z + 0.13), 0.018, r.choice([red, room.paint((0.55, 0.35, 0.03), 0.4)]))
            s.bar((a, L - 0.06, z + 0.13), (a, L - 0.06, z + 0.3), 0.007, steel)
        else:
            s.box(a - 0.09, L - 0.065, z + 0.1, a + 0.12, L - 0.055, z + 0.2, steel)
            s.box(a - 0.13, L - 0.075, z + 0.08, a - 0.07, L - 0.05, z + 0.22, w)
    room.product(-2.4, -1.2, L - 0.4, L - 0.1, 0.90, 0.26, [(0.35, 0.04, 0.03), (0.05, 0.1, 0.25), (0.5, 0.35, 0.04), (0.3, 0.3, 0.3)], "can")
    with s.at(1.3, L - 0.45):                                               # a vice and a drill stand
        s.box(-0.1, -0.2, 0.9, 0.1, 0.1, 1.05, room.paint((0.05, 0.13, 0.28), 0.4), r=0.01)
        s.cyl(0.6, 0, 0.9, 1.5, 0.03, steel)
        s.box(0.47, -0.2, 1.3, 0.73, 0.1, 1.55, room.paint((0.06, 0.25, 0.15), 0.4), r=0.02)
    with s.at(-0.2, 2.6):                                                   # a table saw mid-floor
        g = room.paint((0.08, 0.22, 0.16), 0.4)
        s.box(-0.45, -0.38, 0.05, 0.45, 0.38, 0.80, g, r=0.02)
        s.box(-0.9, -0.5, 0.80, 0.9, 0.5, 0.86, steel, r=0.006)
        s.bar((0.0, 0, 0.8), (0.012, 0, 0.8), 0.17, steel, seg=40)
        s.box(0.35, -0.5, 0.86, 0.40, 0.5, 0.94, room.paint((0.5, 0.33, 0.03), 0.4))
        s.box(-0.7, -0.35, 0.86, -0.1, 0.3, 0.885, w)
    room.model("wooden_stool_02", -1.5, 2.2, height=0.5)
    with s.at(1.75, 1.9, -10):                                              # stacked timber
        for j in range(5):
            for k in range(4):
                s.box(-0.35 + k * 0.18, -0.9 + r.uniform(-0.05, 0.05), 0.08 + j * 0.055, -0.20 + k * 0.18, 0.9 + r.uniform(-0.08, 0.08), 0.13 + j * 0.055, room.wood(r.choice([PINE, OAK])), r=0.003)
        for y in (-0.6, 0.6):
            s.box(-0.42, y - 0.04, 0, 0.42, y + 0.04, 0.08, w)
    room.model("steel_frame_shelves_03", -1.95, 1.4, rot=60, scale=0.65)


def machine_hall(room):
    s, r, L = room.s, room.r, room.L
    industrial(room, brick=False, wall=(0.50, 0.53, 0.54))
    steel, dark = room.metal(), room.paint((0.05, 0.055, 0.06), 0.4)
    for (x, y, c) in ((-1.55, 3.9, (0.62, 0.63, 0.62)), (1.45, 3.9, (0.62, 0.63, 0.62)), (-1.75, 1.75, (0.05, 0.16, 0.28))):
        with s.at(x, y):                                                    # machine tools
            m = room.paint(c, 0.35)
            s.box(-0.85, -0.55, 0.0, 0.85, 0.6, 1.75, m, r=0.02, seg=3)
            s.box(-0.72, -0.57, 0.75, 0.2, -0.55, 1.55, dark, r=0.01)
            s.box(-0.66, -0.575, 0.82, 0.14, -0.57, 1.48, s.glow((0.75, 0.85, 0.95), 0.9))
            s.box(-0.3, -0.578, 0.95, 0.0, -0.575, 1.48, steel)
            s.box(0.36, -0.62, 1.0, 0.74, -0.55, 1.5, dark, r=0.01)
            s.box(0.40, -0.625, 1.2, 0.70, -0.62, 1.46, s.glow((0.25, 0.5, 0.7), 1.4))
            for k in range(6):
                s.cyl(0.43 + 0.05 * k, -0.63, 1.08, 1.10, 0.012, room.paint([(0.5, 0.03, 0.02), (0.03, 0.35, 0.08), (0.6, 0.45, 0.03)][k % 3], 0.3), seg=8)
            s.box(-0.85, -0.56, 0.55, 0.85, -0.55, 0.62, room.paint((0.55, 0.15, 0.02), 0.4))
            s.cyl(0.7, 0.1, 1.75, 1.95, 0.03, steel)
            for k, cc in enumerate(((0.05, 0.6, 0.15), (0.7, 0.45, 0.05), (0.6, 0.05, 0.03))):
                s.cyl(0.7, 0.1, 1.95 + k * 0.07, 2.01 + k * 0.07, 0.035, s.glow(cc, 2.0 if k == 0 else 0.2))
    with s.at(1.5, 1.7):                                                    # a bench of parts
        s.box(-0.8, -0.35, 0.82, 0.8, 0.35, 0.87, room.wood(PINE), r=0.005)
        for sx in (-0.74, 0.74):
            for sy in (-0.3, 0.3):
                s.box(sx - 0.025, sy - 0.025, 0, sx + 0.025, sy + 0.025, 0.82, dark)
        for k in range(4):
            c = [(0.04, 0.12, 0.35), (0.5, 0.04, 0.03), (0.55, 0.4, 0.03), (0.05, 0.25, 0.1)][k]
            s.box(-0.72 + k * 0.37, -0.15, 0.87, -0.42 + k * 0.37, 0.28, 1.02, room.paint(c, 0.4), r=0.012)
        s.box(-0.7, -0.3, 0.3, 0.7, 0.3, 0.33, dark)
        cartons(room, -0.65, 0.65, 0.0, 0.33, 0.36, d=0.5)
    room.lockers(-0.5, 0.5, h=1.9)
    room.clock(0.0, 2.3)
    room.model("metal_stool_01", 1.4, 1.1, scale=0.8)


def stockroom(room):
    s, r, L = room.s, room.r, room.L
    room.shell(floor(room, "concrete"), plaster(room, (0.62, 0.62, 0.60), "grey_plaster"), skirt=(0.16, 0.16, 0.165))
    room.tile_ceiling()
    room.lights("linear")
    grey = room.paint((0.26, 0.28, 0.30), 0.4)
    def rack(x, y, w, h, rows, d, what):
        with s.at(x, y):
            for sx in (-w / 2, w / 2 - 0.035):
                for sy in (-d / 2, d / 2 - 0.035):
                    s.box(sx, sy, 0, sx + 0.035, sy + 0.035, h, grey)
            for k in range(rows + 1):
                z = 0.08 + k * (h - 0.12) / rows
                s.box(-w / 2, -d / 2, z, w / 2, d / 2, z + 0.025, grey)
                if k < rows:
                    gap = (h - 0.12) / rows - 0.03
                    if what == "bins" and k % 2 == 0:
                        n = int(w / 0.24)
                        for i in range(n):
                            c = [(0.04, 0.12, 0.35), (0.48, 0.05, 0.03), (0.55, 0.38, 0.03)][(i // 3 + k) % 3]
                            a = -w / 2 + 0.05 + i * (w - 0.1) / n
                            s.box(a, -d / 2 + 0.02, z + 0.025, a + (w - 0.1) / n - 0.012, d / 2 - 0.05, z + 0.025 + gap * 0.6, room.paint(c, 0.4), r=0.012)
                    else:
                        cartons(room, -w / 2 + 0.05, w / 2 - 0.05, 0.0, z + 0.025, gap, d=d * 0.95)
    rack(-1.35, L - 0.3, 2.5, 2.2, 5, 0.55, "cartons")
    rack(1.35, L - 0.3, 2.5, 2.2, 5, 0.55, "bins")
    rack(-1.45, 3.1, 1.9, 1.9, 4, 0.5, "bins")
    rack(1.45, 3.1, 1.9, 1.9, 4, 0.5, "cartons")
    with s.at(0.2, 1.55, 6):                                                # a trolley of boxes
        s.box(-0.45, -0.3, 0.16, 0.45, 0.3, 0.2, room.paint((0.05, 0.14, 0.28), 0.4), r=0.008)
        for sx in (-0.36, 0.36):
            for sy in (-0.22, 0.22):
                s.bar((sx, sy - 0.02, 0.07), (sx, sy + 0.02, 0.07), 0.07, room.paint(BLACK), seg=20)
        s.bar((0.44, -0.25, 0.2), (0.5, -0.25, 1.0), 0.014, room.metal())
        s.bar((0.44, 0.25, 0.2), (0.5, 0.25, 1.0), 0.014, room.metal())
        s.bar((0.5, -0.25, 1.0), (0.5, 0.25, 1.0), 0.014, room.metal())
        cartons(room, -0.42, 0.38, 0.0, 0.2, 0.4, d=0.5)
        cartons(room, -0.38, 0.2, 0.0, 0.58, 0.3, d=0.45)
    room.cabinet(-2.65, -1.6, 0.95, d=0.5, y1=1.6)


PAL_A = [(0.02, 0.02, 0.025), (0.62, 0.60, 0.55), (0.30, 0.22, 0.13), (0.05, 0.08, 0.17), (0.42, 0.38, 0.30)]
PAL_B = [(0.45, 0.14, 0.11), (0.65, 0.60, 0.50), (0.10, 0.20, 0.17), (0.52, 0.36, 0.12), (0.25, 0.32, 0.40), (0.62, 0.45, 0.42)]


def catalog():
    """(name, kind, layout, seed, depth in metres or None: the kind's)."""
    def o(*a, **k):
        return lambda room: openplan(room, *a, **k)
    rooms = [
        ("living_modern", "home", living_modern, None), ("living_classic", "home", living_classic, None), ("living_loft", "home", living_loft, None),
        ("bedroom_modern", "home", bedroom_modern, None), ("bedroom_warm", "home", bedroom_warm, None),
        ("kitchen_modern", "home", kitchen_modern, None), ("dining", "home", dining, None),
        ("study", "home", study, None), ("home_office", "home", home_office, None), ("tv_lounge", "home", tv_lounge, None),
        ("openplan_blue", "office", o(OFFICE_ACCENTS[0], OAK, "pendant", "cabinets", (0.10, 0.17, 0.24)), None),
        ("openplan_white", "office", o(None, WHITE, "square", "board", (0.24, 0.25, 0.26), carpet=(0.12, 0.12, 0.125)), None),
        ("openplan_ochre", "office", o(OFFICE_ACCENTS[4], WHITE, "linear", "shelves", (0.14, 0.22, 0.14), carpet=(0.055, 0.06, 0.07), seats=(0.10, 0.10, 0.105)), None),
        ("benching_green", "office", lambda room: benching(room, OFFICE_ACCENTS[1], "plants"), None),
        ("benching_oak", "office", lambda room: benching(room, None, "board"), None),
        ("cubicles", "office", cubicles, None), ("boardroom", "office", boardroom, None), ("huddle", "office", huddle, None),
        ("executive", "office", executive, None), ("manager", "office", manager, None), ("reception", "office", reception, None),
        ("breakout", "office", breakout, None),
        ("grocery", "shop", grocery, None),
        ("boutique_light", "shop", lambda room: boutique(room, (0.70, 0.69, 0.66), "laminate", (0.60, 0.53, 0.43), PAL_A), None),
        ("boutique_dark", "shop", lambda room: boutique(room, (0.52, 0.50, 0.46), "concrete", (0.07, 0.10, 0.11), PAL_B, table=WALNUT), None),
        ("electronics", "shop", electronics, None), ("pharmacy", "shop", pharmacy, None), ("bank", "shop", bank, None),
        ("bookshop", "shop", bookshop, None), ("bakery", "shop", bakery, None),
        ("hotel_double", "hotel", hotel_double, None), ("hotel_twin", "hotel", hotel_twin, None), ("hotel_suite", "hotel", hotel_suite, None),
        ("restaurant", "leisure", restaurant, None), ("bar", "leisure", bar, None), ("coffee_shop", "leisure", coffee_shop, None), ("gym", "leisure", gym, None),
        ("classroom", "public", classroom, None), ("ward", "public", ward, None), ("waiting", "public", waiting, None), ("library", "public", library, None),
        ("warehouse", "industry", warehouse, None), ("workshop", "industry", workshop, None), ("machine_hall", "industry", machine_hall, None),
        ("stockroom", "industry", stockroom, None),
    ]
    # A room's seed is its name's, so adding or moving a room leaves the others as they are.
    return [(n, k, f, sum((i + 1) * 131 * ord(c) for i, c in enumerate(n)), d) for (n, k, f, d) in rooms]


# ------------------------------------------------------------------ render

def setup(kind, D):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.denoising_use_gpu = True
    sc.render.use_persistent_data = True      # the six passes of a room share its geometry
    sc.cycles.max_bounces = 8
    sc.cycles.sample_clamp_indirect = 4.0
    try:                                          # a GPU when there is one
        p = bpy.context.preferences.addons["cycles"].preferences
        for t in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                p.compute_device_type = t
            except TypeError:
                continue
            p.get_devices()
            if any(d.type == t for d in p.devices):
                for d in p.devices:
                    d.use = d.type == t
                sc.cycles.device = 'GPU'
                break
    except Exception as e:
        print("GPU", repr(e), flush=True)
    sc.render.resolution_x = sc.render.resolution_y = RENDER
    sc.render.resolution_percentage = 100
    a, _ = rr.SHAPES[kind]
    sc.render.pixel_aspect_x = a          # the A:1 window squeezed into a square
    sc.render.pixel_aspect_y = 1.0
    sc.render.image_settings.file_format = 'OPEN_EXR'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.image_settings.color_depth = '16'
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    sc.world = w
    cam_d = rr.FAR * D / (1.0 - rr.FAR)   # half-heights in front of the window
    cam = bpy.data.cameras.new("c")
    cam.sensor_fit = 'VERTICAL'
    cam.angle_y = 2.0 * math.atan(1.0 / cam_d)
    cam.clip_start = 0.1
    co = bpy.data.objects.new("c", cam)
    co.location = (0.0, -cam_d * HALF, HALF)
    co.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    sc.collection.objects.link(co)
    sc.camera = co
    return sc


def load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)


def render_one(name, kind, fn, seed, depth, out):
    t0 = time.time()

    a, d = rr.SHAPES[kind]
    D = depth / HALF if depth else d
    sc = setup(kind, D)
    s = kit.Scene()
    room = kit.Room(s, kind, random.Random(seed), depth)
    fn(room)
    s.build()
    group, depths = s.split(room.W, room.L)
    parts = ["shell"] + [n for n, z in zip(("near", "far"), depths) if z is not None]
    number = {"shell": 0, "near": 1, "far": 2}
    bg = sc.world.node_tree.nodes["Background"]
    for phase in ("night", "day"):
        night = phase == "night"
        bg.inputs[0].default_value = (0.004, 0.005, 0.008, 1.0) if night else (0.75, 0.85, 1.0, 1.0)
        bg.inputs[1].default_value = 1.0 if night else 6.0
        for (o, n, dd) in s.lights:
            o.data.energy = n if night else dd
        for part in parts:
            for o, piece in s.objects:
                o.visible_camera = (0 if piece is None else group[piece]) == number[part]
            sc.render.film_transparent = part != "shell"
            sc.render.filepath = os.path.join(out, "%s_%s_%s.exr" % (name, phase, part))
            bpy.ops.render.render(write_still=True)
    with open(os.path.join(out, name + ".json"), "w") as f:
        json.dump({"kind": kind, "aspect": a, "depth": D, "near": None if depths[0] is None else depths[0] / HALF,
                   "far": None if depths[1] is None else depths[1] / HALF}, f)
    for phase in ("night", "day"):
        c = load(os.path.join(out, "%s_%s_shell.exr" % (name, phase)))[..., :3]
        for part in reversed(parts[1:]):
            l = load(os.path.join(out, "%s_%s_%s.exr" % (name, phase, part)))
            c = l[..., :3] + (1.0 - l[..., 3:4]) * c
        c = c.reshape(RENDER // 2, 2, RENDER // 2, 2, 3).mean(axis=(1, 3))
        g = rr.to_mean(rr.shoulder(rr.to_mean(c, rr.TILE_MEAN)), rr.TILE_MEAN) if phase == "night" else rr.day_picture(c)
        rr.save_png(g, os.path.join(out, "tiles", "%s_%s.png" % (name, phase)))
    print("RENDERED %s %.0fs, layers at %s of %.1f m" % (name, time.time() - t0, ["%.2f" % z for z in depths if z is not None], room.L), flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    rooms = catalog()
    if argv[0] == "list":
        for r in rooms:
            print("ROOM", r[0], r[1])
        return 0
    out, names = argv[1], set(argv[2:])
    os.makedirs(os.path.join(out, "tiles"), exist_ok=True)
    failed = 0
    for name, kind, fn, seed, depth in rooms:
        if names and name not in names:
            continue
        try:
            render_one(name, kind, fn, seed, depth, out)
        except Exception as e:
            failed += 1
            print("FAILED", name, repr(e), flush=True)
            import traceback
            traceback.print_exc()
    return failed


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
