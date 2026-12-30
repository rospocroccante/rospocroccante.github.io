"""Fiets of OV: a folded map of Amsterdam, half of it in the rain, and a small bicycle that rides just ahead of the shower.

The project plans a trip by bicycle or by public transport, and lays the rain radar over the minutes outside. So the bicycle,
a painted metal miniature, follows its route over the map and the shower follows the bicycle: behind it the rain falls and
the paper is wet, before it the paper is dry. pictures/amsterdam.py draws the map and knows the route.

The bicycle is built in the millimetres of a real one, from the place where the rear wheel touches the ground: x to the
front, y away from the camera, z up. On the map x goes east and y goes north, in millimetres of paper from its middle.
"""
import os
import random
import sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pictures')]

import bmesh
import numpy as np
from amsterdam import ACROSS, DOWN, PICTURE, ROUTE, paper
from studio import *

# The bicycle
REAR, FRONT, PEDALS = (0, 355), (1130, 355), (475, 300)  # mm: the three axles, as (x, z). The wheels are 28 inch
STEER = (1065.6, 327.6)  # mm: the point of the steering axis next to the front axle, which the fork puts 70 mm ahead of it
HEAD, SEAT = 67, 66  # degrees between the floor and the steering tube, and the floor and the seat tube
LEAN = 6  # degrees that the stand lets it lean, away from the camera
MINI = 110 / 1840  # the miniature is 110 mm long, a real one 1840
RIDE = -18, 58  # mm east of the middle of the map: where the rear wheel stands at t = 0 and at t = 1

# The paper
WHITE = 0.46  # share of the light that white paper gives back. The studio shows its floor of 0.45 as nearly white
WET_LIGHT, WET_COLOUR = 0.32, 1.7  # wet paper against dry: times the light, and times the saturation
GAP = 26  # mm from the rear axle back to the first wet spots and the first rain
EDGE = 80  # mm over which the spots grow. From two thirds of it the paper is wet all over
WANDER = 50  # mm that this edge wanders to and fro
SPOT = 11  # mm between the first wet spots
RIPPLE = 0.8  # mm: height of the ripples in the water on the paper

# The rain
STREAKS = 3500  # lines in the air
LONG = 20, 60  # mm: the shortest line and the longest one
HAIR = 0.8  # mm: how wide a line is
SLANT = 7  # degrees from upright
HIGH = 300  # mm above the floor, where the rain begins
FALL = 37  # mm that it falls from one picture to the next
TONE = 0.82, 0.62  # brightness of a line in front of the map, and in front of the wall
NAME = 90, 148  # mm above the middle of the map, as the picture shows it: here the rain fades out, below the name of the project

UP = 35  # degrees that the camera looks down


def along(foot, angle, far, ahead=0):
    """The place `far` up a tube that leans back from `foot`, and `ahead` of the middle of that tube."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return foot[0] - far * c + ahead * s, foot[1] + far * s + ahead * c


def head(far, ahead=0):
    return along(STEER, HEAD, far, ahead)


def seat(far, ahead=0):
    return along(PEDALS, SEAT, far, ahead)


def around(middle, angle, radius):
    """The place on a circle, where 0 degrees is the front and 90 the top."""
    return middle[0] + radius * math.cos(math.radians(angle)), middle[1] + radius * math.sin(math.radians(angle))


def off(spot, y=0):
    """A place of the side view, `y` out of the middle."""
    return spot[0], y, spot[1]


def metres(spot):
    return [c * MM for c in spot]


def through(points, steps=10):
    """A smooth line through `points`. Each may hold more than a place, for example a thickness."""
    line = []
    for n in range(len(points) - 1):
        near = [points[max(0, min(len(points) - 1, n + k))] for k in (-1, 0, 1, 2)]
        for t in (s / steps for s in range(steps)):
            line.append(tuple((2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3) / 2
                              for a, b, c, d in zip(*near)))
    return line + [tuple(points[-1])]


def pipe(name, points, material, steps=0):
    """A tube through `points`, each (x, y, z, radius). With `steps` the line between them is smooth."""
    line = through(points, steps) if steps else points
    thing = tube(name, [metres(place) for *place, _ in line], MM, material)
    for spot, (*_, radius) in zip(thing.data.splines[0].points, line):
        spot.radius = radius
    return thing


def lug(start, towards, long, radius):
    """The sleeve that holds a tube of the frame where it meets another one."""
    way = (Vector(towards) - Vector(start)).normalized()
    pipe('lug', [(*(Vector(start) + way * far), radius + more) for far, more in ((0, 2.4), (long * 0.75, 2.2), (long, 0.3))], black)


def rods(name, lines, radius, material, parent=None):
    """Many thin rods as one part, each straight from one place to another."""
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps = '3D', radius * MM, 3, True
    for ends in lines:
        line = curve.splines.new('POLY')
        line.points.add(1)
        for spot, place in zip(line.points, ends):
            spot.co = (*metres(place), 1)
    return put(name, curve, material, parent)


def soft(corners):
    """A closed line through `corners`, each (x, y) or (x, y, r): with an r the bend begins that far before the corner."""
    line = []
    for n, (x, y, *r) in enumerate(corners):
        if not r:
            line.append((x, y))
            continue
        ends = []
        for px, py, *_ in (corners[n - 1], corners[(n + 1) % len(corners)]):
            part = r[0] / math.dist((px, py), (x, y))
            ends.append((x + (px - x) * part, y + (py - y) * part))
        line += bend(ends[0], (x, y), ends[1], 8)
    return line


def turn(name, section, material, at=(0, 0, 0), sweep=(0, 360), tilt=(90, 0, 0), parent=None, steps=180):
    """A round part. `section` is one half of the cut through it, (radius, out), where out points to the camera.

    A section that begins and ends on the axis gives a solid part, any other one a ring. With a smaller `sweep` the ring
    stays open. Another `tilt` points the axis somewhere else, (0, 0, 0) is upright.
    """
    line = soft(section)
    solid, whole = line[0][0] == 0, sweep[1] - sweep[0] == 360
    line = line[1:-1] if solid else line
    n, stops = len(line), steps if whole else steps + 1
    points = []
    for s in range(stops):
        a = math.radians(sweep[0] + (sweep[1] - sweep[0]) * s / steps)
        points += [metres((r * math.cos(a), r * math.sin(a), out)) for r, out in line]
    faces = []
    for s in range(steps):
        here, there = s * n, (s + 1) % stops * n
        faces += [(here + i, there + i, there + (i + 1) % n, here + (i + 1) % n) for i in range(n - 1 if solid else n)]
    if solid:
        faces += [[s * n for s in range(stops)], [s * n + n - 1 for s in range(stops)]]
    elif not whole:
        faces += [range(n), range(steps * n, steps * n + n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], [tuple(face) for face in faces])
    shape = bmesh.new()
    shape.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces)
    shape.to_mesh(mesh)
    shape.free()
    thing = put(name, mesh, material, parent)
    thing.location = metres(at)
    thing.rotation_euler = [math.radians(a) for a in tilt]
    return finish(thing)


def plate(name, outline, y, thick, material, bevel=0.0):
    """A flat piece that stands upright, cut along `outline`, a list of (x, z), with its middle at `y`."""
    thing = slab(name, [metres(spot) for spot in outline], thick * MM, material, bevel=bevel * MM)
    thing.location.y = y * MM
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.convert(target='MESH')
    finish(thing).modifiers.new('flat', 'WEIGHTED_NORMAL')
    return thing


def belt(a, ra, b, rb, steps=24):
    """The outline of a belt around two wheels: middle and radius of the rear one, middle and radius of the front one."""
    base = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    lift = math.degrees(math.acos((ra - rb) / math.dist(a, b)))
    front = arc(b, rb, base - lift, base + lift, steps)
    rear = arc(a, ra, base + lift, base + 360 - lift, steps)
    side = lambda p, q: [(p[0] + (q[0] - p[0]) * n / steps, p[1] + (q[1] - p[1]) * n / steps) for n in range(1, steps)]
    return front + side(front[-1], rear[0]) + rear + side(rear[-1], front[0])


start()
SIZE = 0.40  # metres of the map that the square in the middle of the picture shows
room(SIZE)
window = studio_light(SIZE)['window'].data
window.size, window.size_y = 0.4 * window.size, 0.4 * window.size_y  # a smaller window, for a firm shadow under the bicycle

black = paint('black', (0.011, 0.011, 0.012), 0.3, grain=0.04, scale=40, Coat_Weight=1.0, Coat_Roughness=0.04)
chrome = paint('chrome', (0.58, 0.58, 0.575), 0.17, 1.0, grain=0.04, scale=25)
steel = paint('steel', (0.50, 0.50, 0.49), 0.32, 1.0)
brass = paint('brass', (0.46, 0.40, 0.29), 0.38, 1.0)
copper = paint('copper', (0.50, 0.33, 0.23), 0.36, 1.0)
rubber = paint('rubber', (0.030, 0.030, 0.030), 0.6, grain=0.08, scale=200)
cloth = paint('cloth', (0.016, 0.016, 0.017), 0.40, grain=0.08, scale=300)
leather = paint('leather', rgb('#643922'), 0.42, grain=0.12, scale=70, Coat_Weight=0.35, Coat_Roughness=0.25)
white = paint('white', (0.68, 0.68, 0.66), 0.35, grain=0.05, scale=60, Coat_Weight=0.5)
stripe = paint('stripe', (0.50, 0.50, 0.49), 0.4)
glass = paint('glass', (0.55, 0.57, 0.57), 0.12, Transmission_Weight=0.6)
red = paint('red', rgb('#861815'), 0.2, Coat_Weight=0.6)
amber = paint('amber', rgb('#b8520f'), 0.5, grain=0.06, scale=300, Specular_IOR_Level=0.15)


def wheel(name, axle, flange, wide, barrel):
    """A wheel of 36 spokes, crossed over three. `flange` and `wide` say where they hold on to the hub."""
    made = handle(name)
    turn('tyre', arc((335.5, 0), 19.5, -132, 132, 32), rubber, parent=made)
    for side in (-1, 1):
        turn('stripe', [(339, side * 18.6), (339, side * 19.4), (342.6, side * 18.6), (342.6, side * 17.8)], stripe, parent=made)
    turn('rim', [(322, 15, 1), (311, 15, 3), (304, 8, 4), (304, -8, 4), (311, -15, 3), (322, -15, 1), (322, -13), (313, -12),
                 (313, 12), (322, 13)], chrome, parent=made)
    lines, ends = [], []
    for n in range(36):
        side, back = 1 if n % 2 else -1, 1 if n % 4 < 2 else -1
        hub = Vector(off(around((0, 0), 10 * n + 60 * back, flange), side * (wide + 1.4 * back)))
        rim = Vector(off(around((0, 0), 10 * n, 306), side * 3))
        lines.append((hub, rim))
        ends.append((rim, rim + (hub - rim).normalized() * 11))
    rods('spokes', lines, 2.6, steel, made)
    rods('nipples', ends, 3.2, brass, made)
    half = [(0, wide + 6), (barrel * 0.8, wide + 6, 2), (barrel, wide + 2, 1), (flange + 4, wide + 1.6, 0.8),
            (flange + 4, wide - 1.6, 0.8), (barrel, wide - 3, 3)]
    turn('hub', half + [(r, -out, *more) for r, out, *more in reversed(half)], steel, parent=made)
    made.location = metres(off(axle))
    return made


def guard(name, axle, sweep, material, round_ends=()):
    """A mudguard: a bent sheet with a rolled edge. The ends in `round_ends`, 0 or 1 of the sweep, are round like a tongue."""
    sheet = arc((346.4, 0), 31.6, -60, 60, 24) + arc((346.4, 0), 30.3, 60, -60, 24)
    parts = [turn(name, sheet, material, off(axle), sweep, steps=360)]
    parts += [turn(name + ' edge', arc((361.5, side * 27), 1.9, 0, 330, 10), material, off(axle), sweep, steps=360) for side in (-1, 1)]
    for spot in (spot for part in parts for spot in part.data.vertices):
        x, z, out = (c / MM for c in spot.co)
        far, angle = math.hypot(x, z), (math.degrees(math.atan2(z, x)) + 90) % 360 - 90
        near = min((abs(angle - sweep[n]) * math.radians(far) for n in round_ends), default=99)
        slim = math.sqrt(1 - min(0.998, max(0, 1 - near / 26)) ** 2)
        far += math.sqrt(31 ** 2 - (out * slim) ** 2) - math.sqrt(31 ** 2 - out ** 2)
        spot.co = metres((*around((0, 0), angle, far), out * slim))


rear, front = wheel('rear wheel', REAR, 29, 30, 24), wheel('front wheel', FRONT, 19, 35, 11)
wheels = set(bpy.data.objects)

# The frame: steel tubes in lugs.
pipe('seat tube', [(*off(PEDALS), 14.3), (*off(seat(572)), 14.3)], black)
pipe('down tube', [(*off(PEDALS), 14.3), (*off(head(458)), 14.3)], black)
pipe('top tube', [(*off(spot), 13) for spot in (head(618), (765, 806), (696, 715), (612, 636), (512, 573), seat(250))], black, 12)
for place, towards, long, radius in ((head(458), PEDALS, 58, 14.3), (head(618), (772, 816), 58, 13), (seat(250), (500, 567), 44, 13),
                                     (seat(276), PEDALS, 52, 14.3), (seat(224), seat(400), 52, 14.3), (seat(576), PEDALS, 48, 14.3)):
    lug(off(place), off(towards), long, radius)
upright = dict(at=off(STEER), tilt=(0, HEAD - 90, 0))
turn('head tube', [(0, 425), (17.5, 425, 1), (17.5, 645, 1), (0, 645)], black, **upright)
for low, high in ((426, 482), (594, 645)):
    turn('head lug', [(0, low), (19.6, low, 1), (19.6, high, 1), (0, high)], black, **upright)
for low, high in ((411, 426), (645, 668)):
    turn('headset', [(0, low), (19, low, 1), (22, low + 5, 2), (22, high - 5, 2), (19, high, 1), (0, high)], chrome, **upright)
drum('bottom bracket', 21 * MM, 74 * MM, metres(off(PEDALS)), black, bevel=0.002, axis='Y')
drum('seat bolt', 5 * MM, 40 * MM, metres(off(seat(562, -17))), steel, bevel=0.001, axis='Y')
for y in (-1, 1):
    pipe('seat stay', [(249, y * 17, 808, 8), (196, y * 40, 694, 8), (100, y * 50, 525, 8), (0, y * 60, 357, 7)], black, 12)
    pipe('chain stay', [(462, y * 26, 302, 11), (330, y * 36, 316, 10), (160, y * 48, 337, 8.5), (0, y * 60, 355, 7)], black, 10)

# The mudguards, their stays and the coat guard. The end of the rear mudguard is white, as Dutch bicycles have it.
guard('rear mudguard', REAR, (-12, 168), black)
guard('white end', REAR, (168.3, 196), white, (1,))
fan = soft([*arc(REAR, 366, 16, 135), (*around(REAR, 138, 366), 12), (*around(REAR, 138, 92), 14), *arc(REAR, 92, 128, 24, 20),
            (*around(REAR, 13, 92), 14), (*around(REAR, 13, 366), 12)])
for y in (-1, 1):
    rods('mudguard stay', [(off(REAR, y * 66), off(around(REAR, a, 361), y * 27)) for a in (152, 181)], 2.4, steel)
    plate('coat guard', fan, y * 31, 1.8, cloth, 0.7)
for a in (30, 52, 74, 96, 118):
    turn('stud', [(0, 32), (4.2, 32), (4.2, 33.6, 1), (0, 34.4)], steel, off(around(REAR, a, 354)), steps=24)

# The rack.
rail = [(234, 30), (212, 50), (120, 60), (0, 62), (-120, 62), (-186, 56), (-204, 30), (-206, 0)]
pipe('rack', [(x, y, 772, 6) for x, y in rail] + [(x, -y, 772, 6) for x, y in reversed(rail[:-1])], black, 8)
rods('rack bars', [((206, y, 772), (-205, y, 772)) for y in (-24, 0, 24)] + [((x, -62, 770), (x, 62, 770)) for x in (120, 0, -120)], 4, black)
for y in (-1, 1):
    pipe('rack stay', [(-118, y * 62, 770, 5.5), (-60, y * 66, 562, 5.5), (0, y * 71, 357, 5.5)], black, 8)
turn('reflector', [(0, -4), (22, -4, 1), (22, 4, 2), (0, 4)], red, (-214, 0, 754), tilt=(0, -90, 0))

# The chain case with its rear cover, the cranks and the pedals.
plate('chain case', belt(REAR, 50, PEDALS, 106), -46, 40, black, 9)
plate('case panel', belt(REAR, 35, PEDALS, 91), -66, 3, black, 1.4)
plate('case cover', [spot for spot in belt(REAR, 51.5, PEDALS, 107.5) if spot[0] < 92], -46, 43.5, black, 8)
turn('case ring', [(15, 66), (27, 66, 1), (27, 70, 2), (15, 71)], chrome, off(PEDALS))
for spot in ((62, 388), (62, 321), (-6, 316)):
    turn('screw', [(0, 66), (4, 66), (4, 69.5, 1.5), (0, 70.5)], steel, off(spot), steps=24)
for y, angle in ((-1, -26), (1, 154)):
    foot = around(PEDALS, angle, 170)
    plate('crank', belt(PEDALS, 17, foot, 13) if y < 0 else belt(foot, 13, PEDALS, 17), y * 81, 13, chrome, 4)
    drum('crank bolt', 9 * MM, 24 * MM, metres(off(PEDALS, y * 82)), steel, bevel=0.002, axis='Y')
    drum('pedal axle', 5.5 * MM, 118 * MM, metres(off(foot, y * 133)), steel, bevel=0.001, axis='Y')
    for side in (-1, 1):
        block('pedal rubber', metres((26, 86, 23)), metres((foot[0] + side * 25, y * 142, foot[1])), rubber, bevel=0.004)
        block('pedal reflector', metres((3, 52, 13)), metres((foot[0] + side * 39, y * 142, foot[1])), amber, bevel=0.001)
    for end in (97, 187):
        plate('pedal bar', belt((foot[0] - 25, foot[1]), 6, (foot[0] + 25, foot[1]), 6), y * end, 3, steel, 0.8)
        for side in (-1, 1):
            drum('pedal nut', 4 * MM, 7 * MM, metres((foot[0] + side * 25, y * end, foot[1])), steel, bevel=0.0006, sides=6, axis='Y')
    drum('pedal cap', 9 * MM, 9 * MM, metres(off(foot, y * 189)), chrome, bevel=0.002, axis='Y')
    drum('rear nut', 9 * MM, 9 * MM, metres(off(REAR, y * 77)), steel, bevel=0.0008, sides=6, axis='Y')

# The stand.
pipe('stand', [(392, 40, 300, 8), (374, 74, 232, 8), (344, 128, 104, 7.5), (326, 160, 25, 7)], black, 8)
pipe('stand foot', [(330, 153, 42, 9), (321, 166.4, 15.1, 9)], rubber)

# The saddle: thick leather over a steel frame, on two springs.
form = through([(17, 974, 32), (24, 984, 40), (28, 984, 46), (34, 980, 50), (47, 976, 53), (71, 976, 52), (95, 981, 47), (105, 986, 42),
                (100, 986, 36)], 12)


def saddle(u, angle):
    """A place on the leather: `u` runs from the nose (0) to the back (1), `angle` over the top from side to side."""
    half, top, skirt = form[round(u * (len(form) - 1))]
    nose, tail = math.sqrt(1 - max(0, 1 - u / 0.08) ** 2), math.sqrt(1 - max(0, (u - 0.9) / 0.1) ** 2)
    drop = 16 * (1 - nose) + 24 * (1 - tail)
    s, c = math.sin(math.radians(angle)), max(0, math.cos(math.radians(angle)))
    return (352 - 255 * u, math.copysign(abs(s) ** 0.8, s) * half * (0.35 + 0.65 * nose) * (0.9 + 0.1 * tail),
            top - skirt + (skirt - drop) * c ** 0.7)


rows = [[metres(saddle(u / 96, a)) for a in range(-90, 91, 6)] for u in range(97)]
wide = len(rows[0])
mesh = bpy.data.meshes.new('saddle')
mesh.from_pydata([spot for row in rows for spot in row], [],
                 [(n + i, n + i + 1, n + wide + i + 1, n + wide + i) for n in range(0, 96 * wide, wide) for i in range(wide - 1)])
thick = finish(put('saddle', mesh, leather)).modifiers.new('thick', 'SOLIDIFY')
thick.thickness, thick.offset = 5 * MM, -1
for u, a in [(0.955, a) for a in (-66, -42, -14, 14, 42, 66)] + [(0.05, a) for a in (-52, 0, 52)]:
    turn('rivet', [(0, -2), (5, -2), (5, 0.6, 1), (0, 2.4)], copper, saddle(u, a), tilt=(-a, 40 if u < 0.5 else -40, 0), steps=24)
pipe('seat post', [(*off(seat(560)), 12.7), (*off(seat(664)), 12.7)], chrome)
drum('saddle clamp', 14 * MM, 52 * MM, metres((204, 0, 908)), steel, bevel=0.002, axis='Y')
for y in (-1, 1):
    pipe('rail', [(128, y * 58, 914, 3.6), (164, y * 34, 906, 3.6), (206, y * 21, 908, 3.6), (262, y * 19, 926, 3.6), (326, y * 8, 958, 3.6)],
         steel, 8)
    pipe('spring', [(128 + 15 * math.cos(a / 4), y * 58 + 15 * math.sin(a / 4), 914 + 50 * a / 126, 2.7) for a in range(127)], steel)
standing = set(bpy.data.objects) - wheels

# Everything that turns with the handlebars.
turn('crown race', [(0, 390), (17, 390, 2), (17, 412, 2), (0, 412)], black, **upright)
drum('fork crown', 14 * MM, 106 * MM, metres(off(head(396))), black, bevel=0.009, axis='Y')
for y in (-1, 1):
    blade = []
    for far in (398, 330, 250, 170, 90, 0):
        part = (398 - far) / 398
        blade.append((*off(head(far, 70 * part ** 2.6), y * (40 + 10 * part)), 12.5 - 5.5 * part))
    pipe('fork blade', blade, black, 10)
    drum('fork end', 12 * MM, 5 * MM, metres(off(FRONT, y * 50)), black, bevel=0.001, axis='Y')
    drum('front nut', 9 * MM, 9 * MM, metres(off(FRONT, y * 58)), steel, bevel=0.0008, sides=6, axis='Y')
    rods('mudguard stay', [(off(FRONT, y * 54), off(around(FRONT, a, 361), y * 27)) for a in (164, 190)], 2.2, steel)
guard('front mudguard', FRONT, (80, 207), black, (0, 1))

pipe('stem', [(*off(head(*spot)), 11) for spot in ((640, 0), (690, 0), (735, 0), (755, 10), (760, 38))], chrome, 8)
x, z = head(760, 38)
drum('stem clamp', 16 * MM, 38 * MM, metres((x, 0, z)), chrome, bevel=0.002, axis='Y')
half = [(3, 45, 0), (24, 105, 10), (34, 170, 32), (8, 232, 50), (-60, 270, 52), (-145, 286, 42), (-235, 294, 26), (-300, 297, 12)]
bar = [(a, -out, up) for a, out, up in reversed(half)] + [(0, 0, 0)] + half
pipe('handlebar', [(x + a, out, z + up, 11) for a, out, up in bar], chrome, 10)
for y in (-1, 1):
    pipe('grip', [(x + a, y * out, z + up, r) for a, out, up, r in ((-176, 289.5, 37, 15), (-200, 291.5, 33, 16), (-250, 294.6, 23, 16.5),
                                                                    (-296, 297, 13, 16), (-306, 297.4, 11, 13))], leather, 6)
bell = dict(at=(x - 62, -270, z + 66), tilt=(12, -8, 0))
turn('bell', [(0, 0), (30, 0, 1), (30, 5, 4), (24, 20, 9), (0, 27)], chrome, **bell)
turn('bell foot', [(0, -14), (13, -14, 2), (13, 1), (0, 1)], chrome, **bell)
lamp = dict(at=off(head(556, 104)), tilt=(0, 94, 0))
turn('lamp', [(0, -58), (15, -58, 6), (31, -40, 12), (37.5, -8, 12), (38, 20, 1), (0, 20)], black, **lamp)
turn('lamp ring', [(33, 18), (41, 18, 2), (42, 25, 3), (38, 31, 3), (33, 30)], chrome, **lamp)
turn('lamp glass', [(0, 20), (34, 20), (34, 27, 4), (16, 33, 8), (0, 33.5)], glass, **lamp)
pipe('lamp arm', [(*off(head(*spot)), 5) for spot in ((660, 12), (662, 40), (648, 62), (610, 72), (580, 78))], black, 8)
steered = set(bpy.data.objects) - wheels - standing

# The map: a sheet of paper that was folded in six by three, and lies open again.
FOLDS_X, FOLDS_Y = (-200, -100, 0, 100, 200), (-75, 75)


def lift(x, y):
    """How far the sheet is off the floor at a place on the map, in millimetres."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ridge = lambda off, high, wide: high * np.exp(-np.hypot(off, 0.5) / wide)
    valley = lambda off, high, wide: high * np.hypot(off, 0.4) / wide * np.exp(1 - np.hypot(off, 0.4) / wide)
    z = 0.7 + 0.35 * np.sin(x / 23 + 1) * np.sin(y / 29 + 2) + 0.12 * np.sin(x / 7.3 + y / 11)
    for fold, at, high, wide in zip((valley, ridge, valley, ridge, valley), FOLDS_X, (1.7, 5.4, 1.5, 4.6, 1.9), (15, 25, 15, 24, 15)):
        z = z + fold(x - at, high, wide) * (1 + 0.18 * np.sin(y / 61 + at))
    for fold, at, high, wide in zip((valley, ridge), FOLDS_Y, (0.7, 3.4), (16, 20)):
        z = z + fold(y - at, high, wide) * (1 + 0.25 * np.sin(x / 47 + at))
    for side, end, high in ((-1, -1, 9), (1, -1, 14), (-1, 1, 7), (1, 1, 11)):  # the corners
        z = z + high * np.clip(1 - np.hypot(ACROSS / 2 - side * x, DOWN / 2 - end * y) / 95, 0, 1) ** 2
    return z


def lines(size, folds):
    """Where the net of the sheet has its lines: every 3 mm, and closer together at the folds."""
    close = [at + d for at in folds for d in (-2, -1.3, -0.8, -0.45, -0.2, 0, 0.2, 0.45, 0.8, 1.3, 2)]
    even = [v for v in np.linspace(-size / 2, size / 2, round(size / 3) + 1) if all(abs(v - at) > 2.6 for at in folds)]
    return np.array(sorted(close + even))


def printed_paper():
    """Matt paper with the map on it. Where the rain has been it is wet: darker, fuller in colour and glossy.

    Gives also the node that says how far the rain has come, in metres east of the middle of the map.
    """
    made = paint('print', (WHITE, WHITE, WHITE), 0.6, Coat_Roughness=0.05, Specular_IOR_Level=0.3)
    tree = made.node_tree

    def add(kind, *values, **settings):
        """A node. `values` go into its inputs in their order, and can be other nodes. Settings with a capital are inputs too."""
        node = tree.nodes.new('ShaderNode' + kind)
        for key, value in [*enumerate(values), *settings.items()]:
            if isinstance(key, str) and not key[0].isupper():
                setattr(node, key, value)
            elif isinstance(value, (bpy.types.Node, bpy.types.NodeSocket)):
                tree.links.new(value.outputs[0] if isinstance(value, bpy.types.Node) else value, node.inputs[key])
            else:
                node.inputs[key].default_value = value
        return node

    sums = lambda operation, *values: add('Math', *values, operation=operation)
    ramp = lambda *values: add('MapRange', *values, interpolation_type='SMOOTHSTEP')
    place, reach = add('TexCoord').outputs['Object'], add('Value')
    wander = add('TexNoise', Vector=place, Scale=16.0, Detail=5.0)
    behind = sums('ADD', sums('SUBTRACT', reach, add('SeparateXYZ', place)), sums('MULTIPLY_ADD', wander, WANDER * MM, -WANDER * MM / 2))
    # The first drops leave single spots. Further behind the front they run together.
    spots = add('TexVoronoi', Vector=place, Scale=1 / (SPOT * MM))
    luck = add('SeparateColor', spots.outputs['Color'])
    come = ramp(behind, 0.0, EDGE * MM, 0.0, 1.0)
    grown = ramp(sums('SUBTRACT', come, sums('MULTIPLY', luck.outputs[0], 0.8)), 0.0, 0.2, 0.0, 1.0)
    size = sums('MULTIPLY', grown, sums('MULTIPLY_ADD', luck.outputs[1], 0.25, 0.2))
    spot = ramp(sums('SUBTRACT', size, spots.outputs['Distance']), -0.01, 0.02, 0.0, 1.0)
    wet = sums('MAXIMUM', spot, ramp(come, 0.62, 0.68, 0.0, 1.0))
    # The ink, lighter where the folds have worn it.
    worn = sums('MULTIPLY', add('Attribute', attribute_name='worn').outputs['Fac'], 0.45)
    ink = add('MixRGB', worn, add('TexImage', image=bpy.data.images.load(PICTURE)), (1, 1, 1, 1))
    dry = add('MixRGB', 1.0, ink, (WHITE, WHITE, WHITE, 1), blend_type='MULTIPLY')
    colour = add('MixRGB', wet, dry, add('HueSaturation', Saturation=WET_COLOUR, Value=WET_LIGHT, Color=dry))
    ripples = add('Bump', Strength=1.0, Distance=RIPPLE * MM, Height=add('TexNoise', Vector=place, Scale=70.0, Detail=2.0))
    for key, node in (('Base Color', colour), ('Roughness', add('MapRange', wet, 0.0, 1.0, 0.6, 0.3)), ('Coat Weight', wet), ('Coat Normal', ripples)):
        tree.links.new(node.outputs[0], tree.nodes['Principled BSDF'].inputs[key])
    return made, reach


def sheet(material):
    x, y = np.meshgrid(lines(ACROSS, FOLDS_X), lines(DOWN, FOLDS_Y))
    tall, wide = x.shape
    bow = 4  # mm: the corners are a little round
    u, v = np.clip((abs(x) - ACROSS / 2) / bow + 1, 0, 1), np.clip((abs(y) - DOWN / 2) / bow + 1, 0, 1)
    x = np.where(u * v > 0, np.sign(x) * (ACROSS / 2 - bow + bow * u * np.sqrt(1 - v * v / 2)), x)
    y = np.where(u * v > 0, np.sign(y) * (DOWN / 2 - bow + bow * v * np.sqrt(1 - u * u / 2)), y)
    spots = np.stack([x, y, lift(x, y)], -1).reshape(-1, 3) * MM
    mesh = bpy.data.meshes.new('map')
    mesh.from_pydata(spots.tolist(), [], [(n, n + 1, n + wide + 1, n + wide) for r in range(tall - 1) for n in range(r * wide, r * wide + wide - 1)])
    corner = np.array([loop.vertex_index for loop in mesh.loops])
    places = np.stack([x.ravel() / ACROSS + 0.5, y.ravel() / DOWN + 0.5], -1)[corner]
    mesh.uv_layers.new(name='print').data.foreach_set('uv', places.ravel())
    mesh.shade_smooth()
    near = np.min([*(abs(x - at) for at in FOLDS_X), *(abs(y - at) for at in FOLDS_Y)], 0)
    mesh.attributes.new('worn', 'FLOAT', 'POINT').data.foreach_set('value', np.exp(-(near / 0.5) ** 2).ravel())
    thick = put('map', mesh, material).modifiers.new('thick', 'SOLIDIFY')
    thick.thickness, thick.offset = 0.6 * MM, -1


# The way of the wheels: the route with its corners a little rounder, as (x, y) for every millimetre.
corners = np.array([paper(*spot) for spot in ROUTE])
far = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(corners, axis=0).T))])
way = np.stack([np.interp(np.arange(0, far[-1]), far, corners[:, n]) for n in (0, 1)], -1)
soften = np.exp(-np.linspace(-3, 3, 37) ** 2 / 2)
way = np.stack([np.convolve(np.pad(way[:, n], 18, 'edge'), soften / soften.sum(), 'valid') for n in (0, 1)], -1)
BASE = (FRONT[0] - REAR[0]) * MINI  # mm from axle to axle
START, END = (float(np.argmin(abs(way[:, 0] - x))) for x in RIDE)


def on_way(s):
    """The place on the map after `s` millimetres of the route."""
    return np.array([np.interp(s, np.arange(len(way)), way[:, n]) for n in (0, 1)])


def smooth(low, high, v):
    """0 below `low`, 1 above `high`, and a soft step in between."""
    part = np.clip((np.asarray(v, float) - low) / (high - low), 0, 1)
    return part * part * (3 - 2 * part)


def rain():
    """The lines of rain as one part: narrow ribbons that face the camera, five places long.

    Gives also what `fall` needs of each line: where it lands, where in its fall it is, how long it is and how clear.
    """
    falls = []
    while len(falls) < STREAKS:
        x = random.uniform(-335, 120)
        if random.random() < 0.7 + 0.3 * smooth(0, -200, x):  # denser at the left
            falls.append((x, random.uniform(-DOWN / 2 - 10, DOWN / 2 + 10), random.uniform(0, HIGH + LONG[1]), random.uniform(*LONG),
                          random.uniform(0.35, 1)))
    mesh = bpy.data.meshes.new('rain')
    mesh.from_pydata([(0, 0, 0)] * (10 * STREAKS), [], [(n, n + 1, n + 3, n + 2) for line in range(0, 10 * STREAKS, 10) for n in range(line, line + 8, 2)])
    made = bpy.data.materials.new('line of rain')
    new, link = made.node_tree.nodes.new, made.node_tree.links.new
    nothing, light, mix = new('ShaderNodeBsdfTransparent'), new('ShaderNodeEmission'), new('ShaderNodeMixShader')
    for name, socket in (('clear', mix.inputs[0]), ('tone', light.inputs['Strength'])):
        mesh.attributes.new(name, 'FLOAT', 'POINT')
        value = new('ShaderNodeAttribute')
        value.attribute_name = name
        link(value.outputs['Fac'], socket)
    link(nothing.outputs[0], mix.inputs[1])
    link(light.outputs[0], mix.inputs[2])
    link(mix.outputs[0], made.node_tree.nodes['Material Output'].inputs['Surface'])
    thing = put('rain', mesh, made)
    thing.visible_shadow = thing.visible_diffuse = False
    return mesh, np.array(falls)


def fall(edge, t):
    """Lets the rain fall. It is seen left of `edge`, and not where the name of the project stands."""
    x, y, begin, long, clear = falls.T[:, :, None]
    z = (begin - t * (FRAMES - 1) * FALL) % (HIGH + LONG[1]) - LONG[1] + long * np.array([0, 0.25, 0.5, 0.75, 1])
    middle = np.stack([x - z * math.tan(math.radians(SLANT)), np.broadcast_to(y, z.shape), z], -1)
    ribbon = np.stack([middle - (HAIR / 2, 0, 0), middle + (HAIR / 2, 0, 0)], 2)
    down, level, away = math.sin(math.radians(UP)), math.cos(math.radians(UP)), bpy.context.scene.camera.location.length / MM
    up = (down * y + level * z) * away / (away + level * y - down * z)  # how high it stands in the picture
    clear = clear * np.array([0, 0.8, 1, 0.8, 0]) * smooth(0, 10, edge - x) * smooth(-335, -280, x) * (1 - smooth(*NAME, up))
    tone = TONE[0] + (TONE[1] - TONE[0]) * smooth(100, 122, up)  # the wall begins behind the far edge of the map
    shower.vertices.foreach_set('co', (ribbon * MM).ravel())
    shower.attributes['clear'].data.foreach_set('value', np.repeat(clear.ravel(), 2))
    shower.attributes['tone'].data.foreach_set('value', np.repeat(tone.ravel(), 2))
    shower.update()


# Hang the bicycle together, and make the map and the rain.
bike, neck, bars = handle('bike'), handle('neck', metres(off(STEER))), handle('bars')
neck.rotation_euler.y = math.radians(HEAD - 90)
neck.parent, bars.parent = bike, neck
bpy.context.view_layer.update()
for thing in [*standing, rear]:
    thing.parent = bike
for thing in [*steered, front]:
    thing.parent, thing.matrix_parent_inverse = bars, neck.matrix_world.inverted()
bike.scale = [MINI] * 3
print_and_paper, wet_to = printed_paper()
sheet(print_and_paper)
random.seed(4)
shower, falls = rain()


def pose(t):
    """The bicycle rides along its route with both wheels on the line, and the rain stays right behind it."""
    s = START + (END - START) * t
    back = on_way(s)
    ahead = next(a for a in np.arange(s + BASE * 0.9, len(way), 0.05) if math.dist(on_way(a), back) >= BASE)
    fore = on_way(ahead)
    heading = math.atan2(*(fore - back)[::-1])
    low, high = float(lift(*back)), float(lift(*fore))
    bike.location = metres((*back, low))
    bike.rotation_euler = math.radians(-LEAN), -math.asin((high - low) / BASE), heading
    rear.rotation_euler.y, front.rotation_euler.y = s / (REAR[1] * MINI), ahead / (FRONT[1] * MINI)
    course = on_way(ahead + 4) - on_way(ahead - 4)
    bars.rotation_euler.z = math.atan2(*course[::-1]) - heading
    edge = back[0] - GAP
    wet_to.outputs[0].default_value = edge * MM
    fall(edge, t)


camera((0, 0, 0), 0.30, up=UP, fill=0.72, low=0.075, lens=135, fstop=22)  # 30 cm of the map fill 0.72 of the height
shoot(pose)
