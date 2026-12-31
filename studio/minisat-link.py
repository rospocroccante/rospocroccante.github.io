"""minisat-link: a CubeSat of three units with both solar panels out, hanging in the studio.

Measures are millimetres. The body follows the CubeSat standard: 100 x 100 x 340.5, rails of 8.5 with round edges. The
solar cells follow the data sheet of a common one for space: 80 x 40, two corners cut by 13.5, a silver line in the
shape of a V that leads to two gold pads. The long axis is Z, the front looks at the camera, the lens is at the lower end.
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *
from mathutils import noise

start()
SIZE = 0.36
room(SIZE)
studio_light(SIZE)
random.seed(4)


def wire(tree, *links):
    """Joins sockets of a material: (from node, its output, to node, its input)."""
    for a, out, b, into in links:
        tree.links.new(a.outputs[out], b.inputs[into])


def nodes(tree, *kinds):
    return [tree.nodes.new(f'ShaderNode{kind}') for kind in kinds]


def metal(name, colour, roughness, along, streak=0.15, fine=1.8):
    """Milled metal: fine lines along one axis, in its tone and in its shine, and the shine spreads across them."""
    made = paint(name, colour, roughness, 1.0, Anisotropic=0.65)
    tree, node = made.node_tree, made.node_tree.nodes['Principled BSDF']
    place, stretch, lines, shade, spread, bump, across = nodes(tree, 'TexCoord', 'Mapping', 'TexNoise', 'ValToRGB', 'MapRange', 'Bump', 'Tangent')
    for stop, position, part in zip(shade.color_ramp.elements, (0.35, 0.65), (0.6, 1.0)):
        stop.position, stop.color = position, (*(c * part for c in colour), 1)
    across.direction_type, across.axis = 'RADIAL', along
    stretch.inputs['Scale'].default_value = [0.012 * fine if axis == along else fine for axis in 'XYZ']
    lines.inputs['Scale'].default_value, lines.inputs['Detail'].default_value = 1.0, 5
    spread.inputs['To Min'].default_value, spread.inputs['To Max'].default_value = roughness - streak, roughness + streak
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.12, 0.0002
    wire(tree, (place, 'Object', stretch, 'Vector'), (stretch, 'Vector', lines, 'Vector'), (lines, 'Fac', spread, 'Value'),
         (spread, 'Result', node, 'Roughness'), (lines, 'Fac', bump, 'Height'), (bump, 'Normal', node, 'Normal'),
         (across, 'Tangent', node, 'Tangent'), (lines, 'Fac', shade, 'Fac'), (shade, 'Color', node, 'Base Color'))
    return made


def cell_glass():
    """Blue-black under a cover glass, with a thin contact line every 2.5 mm. No cell has quite the tone of the next."""
    made = paint('cell', (0, 0, 0), 0.3, Specular_IOR_Level=0.2, Coat_Weight=1.0, Coat_IOR=1.3)
    tree, node = made.node_tree, made.node_tree.nodes['Principled BSDF']
    place, split, scale, part, line, one, tone, mix, smudge, spread = nodes(
        tree, 'TexCoord', 'SeparateXYZ', 'Math', 'Math', 'Math', 'ObjectInfo', 'Mix', 'Mix', 'TexNoise', 'MapRange')
    scale.operation, part.operation, line.operation = 'MULTIPLY', 'FRACT', 'LESS_THAN'
    scale.inputs[1].default_value, line.inputs[1].default_value = 1 / 2.5, 0.09
    tone.data_type = mix.data_type = 'RGBA'
    tone.inputs['A'].default_value, tone.inputs['B'].default_value = (0.004, 0.009, 0.028, 1), (0.018, 0.016, 0.034, 1)
    mix.inputs['B'].default_value = (0.10, 0.105, 0.12, 1)
    smudge.inputs['Scale'].default_value, smudge.inputs['Detail'].default_value = 0.05, 4
    spread.inputs['From Min'].default_value, spread.inputs['From Max'].default_value = 0.35, 0.7
    spread.inputs['To Min'].default_value, spread.inputs['To Max'].default_value = 0.015, 0.09
    wire(tree, (place, 'Object', split, 0), (split, 'X', scale, 0), (scale, 0, part, 0), (part, 0, line, 0), (line, 0, mix, 'Factor'),
         (one, 'Random', tone, 'Factor'), (tone, 'Result', mix, 'A'), (mix, 'Result', node, 'Base Color'),
         (one, 'Location', smudge, 'Vector'), (place, 'Object', smudge, 'Vector'), (smudge, 'Fac', spread, 'Value'),
         (spread, 'Result', node, 'Coat Roughness'))
    return made


bare = metal('bare', (0.46, 0.46, 0.47), 0.58, 'Z')
cross = metal('cross', (0.43, 0.43, 0.44), 0.58, 'X')
steel = paint('steel', (0.55, 0.55, 0.56), 0.24, 1.0, grain=0.05, scale=2.0)
silver = paint('silver', (0.60, 0.59, 0.57), 0.38, 1.0)
gold = paint('gold', (0.78, 0.54, 0.25), 0.36, 1.0, grain=0.02, scale=0.3)
black = paint('black', (0.012, 0.012, 0.013), 0.42, grain=0.08, scale=1.5)
dark = paint('dark', (0.006, 0.006, 0.007), 0.7)
lacquer = paint('lacquer', (0.020, 0.022, 0.025), 0.38, grain=0.05, scale=0.6, Coat_Weight=0.4, Coat_Roughness=0.2)
green = paint('green', (0.012, 0.10, 0.045), 0.36, grain=0.05, scale=0.6, Coat_Weight=0.4, Coat_Roughness=0.2)
fibre = paint('fibre', (0.34, 0.33, 0.17), 0.6)
film = paint('film', (0.86, 0.47, 0.11), 0.17, 1.0, Coat_Weight=0.5, Coat_Roughness=0.06)
tape = paint('tape', (0.30, 0.122, 0.016), 0.25, Coat_Weight=0.8, Coat_Roughness=0.1, Alpha=0.85)
ivory = paint('ivory', (0.62, 0.60, 0.54), 0.42)
chip = paint('chip', (0.016, 0.016, 0.018), 0.55, grain=0.1, scale=2.0)
rubber = paint('rubber', (0.02, 0.02, 0.022), 0.5)
lens = paint('lens', (1, 1, 1), 0.0, Transmission_Weight=1.0, IOR=1.5, Specular_IOR_Level=0.22, Thin_Film_Thickness=420, Thin_Film_IOR=1.9)
glass = cell_glass()

craft = handle('craft', (0, 0, 0.224))
craft.scale = (0.001, 0.001, 0.001)
body = handle('body')
body.parent = craft


def ring(radius, middle=(0, 0), steps=64):
    return arc(middle, radius, 0, 360 * (steps - 1) / steps, steps - 1)


def rounded(wide, high, radius, middle=(0, 0)):
    """The outline of a rectangle with round corners."""
    x, y, r = wide / 2 - radius, high / 2 - radius, radius
    corners = ((x, y, 0), (-x, y, 90), (-x, -y, 180), (x, -y, 270))
    return [point for cx, cy, a in corners for point in arc((middle[0] + cx, middle[1] + cy), r, a, a + 90, 10)]


def cut(plate, *holes):
    """Holes in a slab."""
    for hole in holes:
        line = plate.data.splines.new('POLY')
        line.points.add(len(hole) - 1)
        for point, (x, z) in zip(line.points, hole):
            point.co = (x, z, 0, 1)
        line.use_cyclic_u = True
    return plate


def flat(name, outline, thick, material, parent, z, bevel=0.0, holes=()):
    """A slab that lies in the plane of X and Y."""
    plate = cut(slab(name, outline, thick, material, parent, bevel), *holes)
    plate.rotation_euler, plate.location.z = (0, 0, 0), z
    return plate


def turned(name, profile, material, parent, at=(0, 0, 0), sides=128, bevel=0.0):
    """A part from the lathe. `profile` lists radius and height."""
    circle = [(math.cos(2 * math.pi * k / sides), math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(r * x, r * y, z) for r, z in profile for x, y in circle], [], [
        (i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k)
        for i in range(len(profile) - 1) for k in range(sides)])
    thing = put(name, mesh, material, parent)
    thing.location = at
    return finish(thing, bevel)


def screw(at, parent, flush=False, down=False):
    """A socket screw that looks to the front, or down. A flush one sits in the metal up to its top."""
    head = handle('screw', at)
    head.parent, head.rotation_euler = parent, (math.pi if down else math.pi / 2, 0, random.uniform(0, 1))
    if flush:
        flat('gap', ring(2.9), 0.1, dark, head, 0.02)
    high, wide = (0.24, 2.65) if flush else (1.5, 2.4)
    flat('cap', ring(wide), high, steel, head, high / 2, 0.1 if flush else 0.35, [arc((0, 0), 1.25, 0, 300, 5)])
    flat('socket', ring(1.4), 0.1, dark, head, 0.06)


CELL = [(-40, -20), (40, -20), (40, 6.5), (26.5, 20), (-26.5, 20), (-40, 6.5)]
LINE = [(-39.6, 0, 6.6), (-19, 0, 19.2), (-12.2, 0, 19.2), (0, 0, 11.7), (12.2, 0, 19.2), (19, 0, 19.2), (39.6, 0, 6.6)]
PITCH = 42.6
shapes = {}


def cells(parent, x, y, bottom, count):
    """A column of solar cells, each one glued on by hand, with the silver tabs that join them."""
    for n in range(count):
        one = handle('one', (x, y, bottom + 20 + n * PITCH))
        one.parent = parent
        one.rotation_euler = [math.radians(random.uniform(-wild, wild)) for wild in (0.45, 0.2, 0.35)]
        if not shapes:
            shapes['wafer'] = slab('wafer', CELL, 0.6, glass, one, bevel=0.18, rounds=3).data
            shapes['line'] = tube('line', LINE, 0.2, silver, one, rounds=2).data
            bpy.data.objects.remove(bpy.data.objects['wafer'])
            bpy.data.objects.remove(bpy.data.objects['line'])
        put('wafer', shapes['wafer'], parent=one).rotation_euler = (math.pi / 2, 0, 0)
        line = put('line', shapes['line'], parent=one)
        line.scale.y, line.location.y = 0.1, -0.31
        for side in (-15.6, 15.6):
            block('pad', (6.8, 0.1, 1.0), (side, -0.31, 19.2), gold, one)
            if n < count - 1:
                for k in (-1.7, 1.7):
                    block('tab', (2.4, 0.14, 3.0), (side + k, -0.1, 21.3), silver, one, bevel=0.05)


def board(wide, high, at, parent, skin, *holes):
    """A circuit board of 1.6 mm: lacquer over yellowish fibre, which shows at the edge."""
    for name, less, thick, material in (('fibre', 0, 1.5, fibre), ('lacquer', 0.8, 1.6, skin)):
        cut(slab(name, rounded(wide - less, high - less, 1.5), thick, material, parent, bevel=0.05), *holes).location = at


def foil(wide, high, at, turn, parent, step=0.8):
    """Golden film, crumpled by hand and flattened again: flat facets between straight folds."""
    nx, nz = round(wide / step), round(high / step)
    shift = [Vector([random.uniform(0, 99) for _ in range(3)]) for _ in range(4)]

    def depth(x, z):
        total = 0
        for n, (size, much) in enumerate(((16, 0.24), (6.5, 0.12))):
            a, b = (noise.voronoi(Vector((x, z, 0)) / size + shift[2 * n + k], distance_metric='DISTANCE_SQUARED')[0][0] for k in (0, 1))
            total += much * size * (a - b)
        return total

    points = [((i / nx - 0.5) * wide, (j / nz - 0.5) * high) for j in range(nz + 1) for i in range(nx + 1)]
    mesh = bpy.data.meshes.new('foil')
    mesh.from_pydata([(x, depth(x, z), z) for x, z in points], [], [
        (a, a + 1, a + nx + 2, a + nx + 1) for j in range(nz) for a in range(j * (nx + 1), j * (nx + 1) + nx)])
    thing = put('foil', mesh, film, parent)
    thing.location, thing.rotation_euler = at, (0, 0, math.radians(turn))
    return finish(thing, angle=3)


def frame():
    for x in (-45.75, 45.75):
        for y in (-45.75, 45.75):
            block('rail', (8.5, 8.5, 340.5), (x, y, 0), bare, body, bevel=1.0)
            for z in (-170.25, 170.25):
                drum('foot', 2.2, 1.6, (x, y, z), steel, body, bevel=0.3, sides=48)
    for turn in range(4):
        side = handle('side')
        side.parent, side.rotation_euler = body, (0, 0, math.pi / 2 * turn)
        windows = [rounded(69, 94, 5, (0, z)) for z in (-104.5, 0, 104.5)]
        cut(slab('frame', rounded(83, 326, 0.5), 3, cross, side, bevel=0.35), *windows).location.y = -46
        for x in (-45.75, 45.75):
            for z in (-157, -53, 53, 157):
                screw((x, -50, z), side, flush=True)
    block('core', (76, 76, 200), (0, 0, 62), dark, body)
    for hand in (-1, 1):
        foil(82, 214, (hand * 41.5, 0, 55), 90 * hand, body)
    foil(82, 118, (0, 39, -103), 0, body)


def front():
    board(82, 217, (0, -48.3, 53), body, lacquer)
    cells(body, 0, -49.65, -53.5, 5)
    for z in (-51.5, 157):
        for x in (-37.5, 37.5):
            screw((x, -49.1, z), body)


def camera_bay():
    """Behind the open window: the barrel of the lens, the box of its sensor and the board above it."""
    bay = handle('bay', (-8, -13, 0))
    bay.parent = body
    profile = [(25, -66), (25, -92), (24.2, -92.6), (24.2, -95.4), (25, -96), (26.3, -97), (26.3, -113), (25, -114), (25, -167)]
    turned('barrel', profile, black, bay, bevel=0.2)
    turns = [(27.1 if k % 4 < 2 else 26.4, k * math.pi / 144) for k in range(288)]
    flat('grip', [(r * math.cos(a), r * math.sin(a)) for r, a in turns], 11, black, bay, -105, 0.15)
    block('box', (46, 46, 17), (0, 0, -57.5), cross, bay, bevel=0.8)
    for x in (-19, 19):
        screw((x, -23, -57.5), bay)
    # A temperature sensor sits under a strip of amber film, and its two wires leave behind the front panel.
    flat('strip', [*arc((0, 0), 25.2, -158, -42), *reversed(arc((0, 0), 25.0, -158, -42))], 10, tape, bay, -82)
    for x in (4, 5.3):
        tube('lead', bend((x, -24.2, -79), (x, -26.2, -70), (x + 3, -25.6, -44)), 0.55, ivory, bay, rounds=6)


def end():
    """The lower end: the lens, a flat antenna and a plug."""
    quarter = (49.5, -41), (49.5, 41), (41, 41), (41, 49.5)      # the lid leaves room for the rails at its corners
    lid = [*quarter, *((-x, y) for x, y in reversed(quarter[1:])), (-49.5, -41), (-41, -41), (-41, -49.5), (41, -49.5), (41, -41)]
    flat('lid', lid, 2.5, cross, body, -161.5, 0.3, [ring(27.2, (-8, -13))])
    for x, y in ((-36, 36), (36, 5), (-3, 36), (-36, -36)):
        screw((x, y, -162.7), body, down=True)
    eye = handle('eye', (-8, -13, -161))
    eye.parent, eye.rotation_euler = body, (math.pi, 0, 0)
    outside = [(26.6, -3), (26.6, 6.0), (26.0, 6.6), (24.2, 6.6), (23.2, 5.4), (23.2, 1.0), (21.4, 0.8), (21.4, -3)]
    inside = [(20, -3.2), (20, -8), (17, -8.4), (17, -14), (13, -14.4), (13, -24), (0.01, -24)]
    turned('mouth', outside + inside, black, eye, bevel=0.12)
    dome = lambda radius, rise, z: [(radius * math.sin(a), z + rise * math.cos(a)) for a in (math.pi / 2 * (1 - k / 16) for k in range(17))]
    turned('glass', [(23.1, 1.2), *[(r + 0.001, z) for r, z in dome(23.1, 4.2, 1.2)]], lens, eye)
    turned('glass', [(17, -9.0), *[(r + 0.001, z) for r, z in dome(17, 3, -9)]], lens, eye)
    patch = handle('patch', (25.5, 25.5, -165))
    patch.parent, patch.rotation_euler = body, (math.pi, 0, 0)
    block('ceramic', (28, 28, 4), (0, 0, 0), ivory, patch, bevel=0.5)
    flat('metal', [(-10.5, -10.5), (7, -10.5), (10.5, -7), (10.5, 10.5), (-7, 10.5), (-10.5, 7)], 0.2, gold, patch, 2.05, 0.05)
    turned('solder', [(1.5, 2.1), (1.2, 2.5), (0.6, 2.8), (0.01, 2.85)], silver, patch, (2.5, -1, 0), sides=32)
    plug = handle('plug', (31, -26, -163))
    plug.parent, plug.rotation_euler = body, (math.pi, 0, math.pi / 2)
    flat('shell', rounded(24, 7.5, 1.2), 3, steel, plug, 1.2, 0.3, [rounded(13.5, 4.6, 1.4)])
    flat('inside', rounded(13.8, 4.9, 1.4), 2, rubber, plug, 0.6)
    for k in range(9):
        drum('contact', 0.36, 1, (-5.2 + 1.3 * k, 0.9 if k % 2 else -0.9, 1.9), gold, plug, sides=16)
    for x in (-9.3, 9.3):
        drum('nut', 1.7, 1.5, (x, 0, 3), steel, plug, bevel=0.2, sides=6)


HINGE = 45.0


def wing(hand):
    """A panel that has folded out from the back edge of the body."""
    panel = handle('wing', (hand * 53.5, HINGE, 0))
    panel.parent, panel.rotation_euler = body, (0, 0, math.radians(hand * 4))
    middle = hand * (3 + 41)
    holes = [(x, z) for x in (-36, 36) for z in (-157.5, 157.5)]
    board(82, 326, (middle, 0, 0), panel, lacquer, *[ring(1.5, hole, 32) for hole in holes])
    for x, z in holes:
        cut(slab('land', ring(2.8, steps=48), 1.7, gold, panel), ring(1.55, steps=32)).location = (middle + x, 0, z)
    cells(panel, middle, -1.35, -139, 7)
    for z in (-112, 0, 112):
        drum('pin', 1.3, 31, (0, 0, z), steel, panel, bevel=0.3, sides=32)
        for k in (-11, 11):
            drum('knuckle', 3.0, 6.5, (0, 0, z + k), bare, panel, bevel=0.4, sides=48)
            low, turns = z + math.copysign(3.9, k) - 1.5, [10 * math.pi * s / 120 for s in range(121)]
            tube('spring', [(2.4 * math.cos(a), 2.4 * math.sin(a), low + 0.3 * a / math.pi) for a in turns], 0.3, steel, panel, rounds=4)
            block('leaf', (9, 1.2, 6.5), (hand * 5, 1.5, z + k), bare, panel, bevel=0.3)
        drum('knuckle', 3.0, 4.4, (hand * 53.5, HINGE, z), bare, body, bevel=0.4, sides=48)
        block('leaf', (5, 1.8, 4.4), (hand * 51, HINGE, z), bare, body, bevel=0.3)
    socket = hand * 14
    block('socket', (13, 4, 6), (socket, -2.8, -151), ivory, panel, bevel=0.35)
    for x in (30, 41):
        block('diode', (4.6, 2.0, 3.2), (hand * x, -1.8, -151), chip, panel, bevel=0.25)
        for side in (-2.6, 2.6):
            block('lead', (1.0, 0.9, 2.0), (hand * x + side, -1.2, -151), silver, panel, bevel=0.1)
    colours = [ivory, ivory, rubber, ivory, rubber]
    for n, colour in enumerate(colours):
        lead = hand * (53.5 + 10 + 2 * n)
        path = [*bend((lead, 42.2, -147.5), (lead, 39.5, -139 + n), (hand * (56 + n), 37 - n, -137 + 1.6 * n), 14),
                *bend((hand * (56 + n), 37 - n, -137 + 1.6 * n), (hand * (51 - n), 34 - n, -135.5 + 2 * n), (hand * 43, 24, -128 + 1.5 * n), 14)[1:]]
        tube('wire', path, 0.62, colour, body, rounds=6)


frame()
front()
camera_bay()
flat('green', rounded(78, 78, 2), 1.6, green, body, -46)
for x, y, wide, deep, high, material in (
        (24, -20, 12, 12, 1.6, chip), (30, 5, 7, 10, 1.4, chip), (25, 24, 15, 13, 3, silver), (-32, -30, 9, 6, 5, ivory)):
    block('part', (wide, deep, high), (x, y, -46.8 - high / 2), material, body, bevel=0.2)
end()
for hand in (-1, 1):
    wing(hand)
foil(82, 214, (0, 41.5, 55), 0, body)  # the back, last, so that the other sheets keep their folds


def pose(t):
    """The satellite turns about its long axis."""
    body.rotation_euler.z = math.radians(-22) + math.tau * t


craft.rotation_euler = (math.radians(-37), math.radians(15), 0)
camera((0, 0, 0.210), SIZE, up=10, fill=0.59, low=0.08)
shoot(pose, part=0.6)
