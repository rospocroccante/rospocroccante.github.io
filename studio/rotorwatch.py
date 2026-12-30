"""rotorwatch: a motor for a drone, with a propeller that has lost the outer fifth of one blade.

The measures are those of a real 2812 motor (twelve coils on a core of 28 x 12 mm, a bell with fourteen magnets around
them) and of a propeller of 7 x 4.5 inches. Shapes are in millimetres here, `solid` turns them into metres. The axis of
the motor stands upright in the middle of the floor.
"""
import os
import sys

import numpy as np
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

SIZE = 0.0464
FULL = 2 * np.pi
dice = np.random.default_rng(5)


# ---------------------------------------------------------------------------------------------------- shapes

def length(vectors):
    return np.linalg.norm(vectors, axis=-1, keepdims=True)


def solid(name, points, faces, material, parent=None, normals=None, sharp=None):
    """A mesh from arrays. `normals` say where each point faces."""
    mesh, faces = bpy.data.meshes.new(name), np.asarray(faces)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set('co', (np.asarray(points) / 1000).astype('f').ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set('vertex_index', faces.astype('i').ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set('loop_start', np.arange(0, faces.size, faces.shape[1], dtype='i'))
    mesh.update(calc_edges=True)
    mesh.shade_smooth()
    if normals is not None:
        mesh.normals_split_custom_set_from_vertices(np.asarray(normals).tolist())
    if sharp:
        mesh.set_sharp_from_angle(angle=sharp)
    return put(name, mesh, material, parent)


def skin(rows, columns, closed=True):
    """The four-cornered faces between the points of a grid. With `closed` the last column meets the first."""
    a = np.arange(rows * columns).reshape(rows, columns)
    b = np.roll(a, -1, axis=1)
    return np.stack([a[:-1], b[:-1], b[1:], a[1:]], axis=-1)[:, :columns - (not closed)].reshape(-1, 4)


def rounded(corners, closed=False, steps=6):
    """A line through `corners`, each with the radius of its bend. Gives its points and what lies to the right of them."""
    spots, bends = np.array([c[:2] for c in corners], float), [c[2] if len(c) > 2 else 0 for c in corners]
    ways = np.roll(spots, -1, axis=0) - spots
    ways /= np.maximum(length(ways), 1e-9)
    sides = ways[:, ::-1] * (1, -1)
    points, rights = [], []
    for k, (spot, bend) in enumerate(zip(spots, bends)):
        if not closed and k in (0, len(spots) - 1):
            points.append(spot)
            rights.append(sides[0 if k == 0 else k - 1])
            continue
        (x, y), after = sides[k - 1], sides[k]
        turn = math.atan2(x * after[1] - y * after[0], sides[k - 1] @ after)
        bend = math.copysign(bend, turn)
        middle = spot - ways[k - 1] * bend * math.tan(turn / 2) - sides[k - 1] * bend
        for part in np.linspace(0, 1, steps + 1) if bend else (0.5,) if closed else (0, 1):
            c, s = math.cos(turn * part), math.sin(turn * part)
            rights.append((c * x - s * y, s * x + c * y))
            points.append(middle + bend * np.array(rights[-1]))
    return np.array(points), np.array(rights)


def finer(line, step):
    """A closed line with more points, one at least every `step`."""
    ahead = np.roll(line, -1, axis=0)
    parts = np.ceil(length(ahead - line)[:, 0] / step).astype(int)
    return np.concatenate([a + (b - a) * np.arange(n)[:, None] / n for a, b, n in zip(line, ahead, parts)])


def turned(name, corners, material, parent=None, sides=256):
    """A part from the lathe. The line of (distance from the axis, height, bend) goes up on the outside, in on the top.

    A sharp edge ends one band and starts the next. Bands that shared it through a face without any area would get wrong
    normals from Cycles in some places.
    """
    line, right = rounded(corners)
    angle = np.arange(sides) * FULL / sides
    ring = np.stack([np.cos(angle), np.sin(angle)], axis=-1)
    points, normals = (np.concatenate([pairs[:, None, :1] * ring, np.repeat(pairs[:, None, 1:], sides, axis=1)], axis=-1)
                       for pairs in (line, right))
    bands = np.split(np.arange(len(line)), np.flatnonzero(length(np.diff(line, axis=0))[:, 0] < 1e-6) + 1)
    faces = np.concatenate([skin(len(band), sides) + band[0] * sides for band in bands])
    return solid(name, points.reshape(-1, 3), faces, material, parent, normals.reshape(-1, 3))


def inside(points, lines):
    """Which points lie inside an odd number of the closed `lines`."""
    odd = np.zeros(len(points), int)
    x, y = points[:, 0, None], points[:, 1, None]
    for line in lines:
        (x0, y0), (x1, y1) = line.T, np.roll(line, -1, axis=0).T
        cross = (y0 > y) != (y1 > y)
        odd += (cross & (x < (x1 - x0) * (y - y0) / np.where(cross, y1 - y0, 1) + x0)).sum(axis=1)
    return odd % 2 == 1


def milled(name, outline, holes, lift, thick, paints, parent=None, edge=0.25, seeds=None, rim=True, under=False, copies=1):
    """A part cut out of a plate, with broken edges.

    The outline and the holes are lines on a flat map, the outline to the left and the holes to the right around. `lift`
    puts points of the map into space, some way below the upper side. `seeds` are more points for a side that is bent.
    """
    points, faces, borders, count = [], [], [], 0
    for line in ([outline] if rim else []) + holes:
        way = np.roll(line, -1, axis=0) - np.roll(line, 1, axis=0)
        back = line - way[:, ::-1] * (1, -1) / length(way) * edge / lift(line, 0)[2]
        borders.append(back)
        for strip in (((back, thick), (line, thick - edge)), ((line, thick - edge), (line, edge)), ((line, edge), (back, 0))):
            points += [lift(flat, depth)[0] for flat, depth in strip]
            faces.append(skin(2, len(line)) + count)
            count += 2 * len(line)

    lines = borders if rim else [outline] + borders
    starts = np.cumsum([0] + [len(line) for line in lines])
    ties = [(a + k, a + (k + 1) % len(line)) for a, line in zip(starts, lines) for k in range(len(line))]
    seeds = np.zeros((0, 2)) if seeds is None else seeds[inside(seeds, lines)]
    spots, _, net = delaunay_2d_cdt([Vector(p) for p in np.concatenate(lines + [seeds])], ties, [], 0, 1e-7)[:3]
    spots, net = np.array([tuple(p) for p in spots]), np.array(net)
    net = net[inside(spots[net].mean(axis=1), lines)]
    (a, b, c) = spots[net].transpose(1, 0, 2)
    back = (b - a)[:, 0] * (c - a)[:, 1] < (b - a)[:, 1] * (c - a)[:, 0]
    net[back] = net[back][:, ::-1]

    def around(vectors):
        spin = np.arange(copies) * FULL / copies
        c, s = np.cos(spin)[:, None], np.sin(spin)[:, None]
        x, y, z = vectors.T
        return np.stack([c * x - s * y, s * x + c * y, np.tile(z, (copies, 1))], axis=-1).reshape(-1, 3)

    def every(corners, many):
        return (corners + many * np.arange(copies)[:, None, None]).reshape(-1, corners.shape[1])

    upper, normals, _ = lift(spots, 0)
    solid(name, around(upper), every(net, len(spots)), paints[0], parent, around(normals))
    if under:
        solid(name + ' underside', around(lift(spots, thick)[0]), every(net[:, ::-1], len(spots)), paints[1], parent)
    return solid(name + ' edges', around(np.concatenate(points)), every(np.concatenate(faces), count), paints[1], parent)


def level(top):
    """The map of a plate that lies flat, with its upper side at the height `top`."""
    def lift(flat, depth):
        return np.column_stack([flat, np.full(len(flat), top - depth)]), np.tile((0.0, 0.0, 1.0), (len(flat), 1)), 1.0
    return lift


def wires(name, paths, radius, out, material, parent=None, around=8):
    """Many round wires in one mesh. `out` is a direction, for every point or for all, that no wire runs along."""
    along = np.gradient(paths, axis=1)
    along /= length(along)
    side = np.cross(along, out)
    side /= length(side)
    up = np.cross(side, along)
    angle = np.arange(around)[:, None] * FULL / around
    points = paths[:, :, None] + radius * (np.cos(angle) * side[:, :, None] - np.sin(angle) * up[:, :, None])
    one = skin(paths.shape[1], around)
    faces = one + np.arange(len(paths))[:, None, None] * paths.shape[1] * around
    return solid(name, points.reshape(-1, 3), faces.reshape(-1, 4), material, parent)


def through(spots, count):
    """A smooth line through `spots`, as `count` points at equal distances."""
    spots = np.array(spots, float)
    ends = np.concatenate([[2 * spots[0] - spots[1]], spots, [2 * spots[-1] - spots[-2]]])
    t = np.linspace(0, 1, 60)[:, None]
    line = np.concatenate([b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
                           for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:])])
    gone = np.concatenate([[0], np.cumsum(length(np.diff(line, axis=0))[:, 0])])
    return np.stack([np.interp(np.linspace(0, gone[-1], count), gone, column) for column in line.T], axis=-1)


def mottle(u, v, seed):
    """A smooth random number for each place (u, v). It changes over a distance of about one."""
    lattice = np.random.default_rng(seed).uniform(-1, 1, (64, 64))
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    a, b = u - i, v - j
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    return ((1 - a) * ((1 - b) * lattice[i % 64, j % 64] + b * lattice[i % 64, (j + 1) % 64])
            + a * ((1 - b) * lattice[(i + 1) % 64, j % 64] + b * lattice[(i + 1) % 64, (j + 1) % 64]))


# ---------------------------------------------------------------------------------------------------- paints

def node(tree, kind, inputs, **settings):
    """A shader node. Its inputs are numbers, colours or the outputs of other nodes."""
    made = tree.nodes.new('ShaderNode' + kind)
    for key, value in settings.items():
        setattr(made, key, value)
    for key, value in inputs.items():
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, made.inputs[key])
        else:
            made.inputs[key].default_value = value
    return made.outputs


def from_the_lathe(name, colour, roughness, depth):
    """Metal with the fine rings that the tool leaves. They draw every light out into a streak across them."""
    made = paint(name, colour, roughness, metallic=1.0, Anisotropic=0.75, Anisotropic_Rotation=0.25)
    tree = made.node_tree
    face = tree.nodes['Principled BSDF']
    place = node(tree, 'SeparateXYZ', {0: node(tree, 'TexCoord', {})['Object']})
    far = node(tree, 'VectorMath', {0: node(tree, 'CombineXYZ', {'X': place['X'], 'Y': place['Y']})[0]}, operation='LENGTH')['Value']
    lane = node(tree, 'Math', {0: far, 1: place['Z']}, operation='SUBTRACT')['Value']  # runs up the outside and in on the top
    fine, wide = (node(tree, 'TexNoise', {'W': lane, 'Scale': scale, 'Detail': 3.0}, noise_dimensions='1D')['Fac'] for scale in (7000.0, 900.0))
    tree.links.new(node(tree, 'Bump', {'Height': fine, 'Strength': 1.0, 'Distance': depth})['Normal'], face.inputs['Normal'])
    shine = node(tree, 'MapRange', {'Value': wide, 'From Min': 0.3, 'From Max': 0.7, 'To Min': roughness * 0.75, 'To Max': roughness * 1.3})[0]
    tree.links.new(shine, face.inputs['Roughness'])
    tree.links.new(node(tree, 'Tangent', {}, direction_type='RADIAL', axis='Z')[0], face.inputs['Tangent'])
    return made


start()
room(SIZE)
studio_light(SIZE)
ALUMINIUM = from_the_lathe('aluminium', (0.56, 0.57, 0.585), 0.27, 0.0000035)
MILLED = paint('milled', (0.66, 0.67, 0.68), 0.22, metallic=1.0, grain=0.05, scale=2500)
STEEL = paint('steel', (0.40, 0.39, 0.375), 0.24, metallic=1.0, grain=0.05, scale=2000)
NICKEL = paint('nickel', (0.70, 0.66, 0.60), 0.18, metallic=1.0)
COPPER = paint('copper', (0.74, 0.355, 0.17), 0.26, metallic=1.0, Coat_Weight=0.6, Coat_Roughness=0.08)
RESIN = paint('resin', (0.035, 0.10, 0.045), 0.38, grain=0.08, scale=900)
BLACK = paint('plastic', (0.006, 0.006, 0.0063), 0.55, Specular_IOR_Level=0.10, grain=0.07, scale=4200)
BROKEN = paint('broken plastic', (0.034, 0.034, 0.035), 0.85, Specular_IOR_Level=0.15, grain=0.5, scale=3000)
RUBBER = paint('rubber', (0.018, 0.018, 0.019), 0.42, grain=0.06, scale=900)
THREAD = paint('thread', (0.020, 0.020, 0.022), 0.34)
NYLON = paint('nylon', (0.70, 0.70, 0.67), 0.45)

# ---------------------------------------------------------------------------------------------------- what stands still

ARMS = 45 + 90 * np.arange(4)


def foot():
    """Four arms with a threaded hole each, and hollow curves between them."""
    def bow(middle, radius, first, last):
        a = np.radians(np.linspace(first, last, 40))[:-1, None]
        return np.array(middle) + radius * np.concatenate([np.cos(a), np.sin(a)], axis=1)

    outline, holes = [], []
    for arm in ARMS:
        a, b = np.radians(arm), np.radians(arm + 45)
        end, neck = 9.5 * np.array((np.cos(a), np.sin(a))), 12.99 * np.array((np.cos(b), np.sin(b)))
        outline += [bow(end, 3.4, arm - 91.96, arm + 91.96), bow(neck, 5.79, arm + 271.96, arm + 178.04)]
        holes.append(bow(end, 1.5, 360, 0))
    milled('foot', np.concatenate(outline), holes, level(4.4), 4.4, (MILLED, MILLED), edge=0.4)
    turned('column', [(8.2, 4.4), (7.4, 5.6, 0.6), (7.4, 8.4)], ALUMINIUM)


def core():
    """Twelve teeth with a broad head each, under green resin."""
    outline = []
    for k in range(12):
        a = k * FULL / 12
        tooth = [(7.3, -1.2, 0.3), (12.3, -1.2, 0.3), (12.75, -2.7, 0.2)]
        head = [(13.9 * math.cos(b), 13.9 * math.sin(b), 0.2 if abs(b) > 0.2 else 0) for b in np.linspace(-0.213, 0.213, 9)]
        for x, y, bend in tooth + head + [(x, -y, bend) for x, y, bend in tooth[::-1]]:
            outline.append((x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), bend))
    milled('core', finer(rounded(outline, closed=True, steps=4)[0], 0.5), [], level(20.5), 12.4, (RESIN, RESIN), edge=0.35)
    turned('sleeve of the bearing', [(7.0, 20.4), (7.0, 21.6, 0.3), (5.4, 21.6), (5.4, 21.3)], ALUMINIUM)
    turned('bearing', [(5.3, 21.0), (5.3, 21.45, 0.15), (2.6, 21.45)], STEEL)


def coils():
    """Copper wire around each tooth, eight turns and a shorter second layer where there is room for one."""
    for k in range(12):
        for first, turns, wide, high in ((8.05, 8, 1.76, 6.62), (9.85, 5, 2.24, 7.10)):
            a = np.linspace(0, turns * FULL, turns * 56)
            c, s = np.cos(a), np.sin(a)
            loose = 1 + 0.018 * np.interp(a, np.arange(0, turns * FULL + 3, 2.1), dice.normal(0, 1, int((turns * FULL + 3) / 2.1) + 1))
            x = first + 0.555 * a / FULL
            y = wide * loose * np.sign(c) * np.abs(c) ** 0.46
            z = 14.3 + high * loose * np.sign(s) * np.abs(s) ** 0.46
            b = k * FULL / 12
            path = np.stack([x * np.cos(b) - y * np.sin(b), x * np.sin(b) + y * np.cos(b), z], axis=-1)
            wires('coil', path[None], 0.275, (math.cos(b), math.sin(b), 0), COPPER, around=10)


def cable():
    """Three wires in a woven sleeve. They come out between two arms, lie down on the floor and go away to the left."""
    middle = through([(-9.5, 0, 4.6), (-14.5, 0.1, 3.9), (-20, 0, 1.95), (-27, -0.8, 1.45), (-38, -2.6, 1.45), (-50, -3.4, 1.45), (-62, -2.4, 1.45)], 700)
    gone = np.concatenate([[0], np.cumsum(length(np.diff(middle, axis=0))[:, 0])])
    along = np.gradient(middle, axis=0)
    along /= length(along)
    side = np.cross(along, (0, 0, 1))
    side /= length(side)
    up = np.cross(side, along)

    # the sleeve is oval: `ring` goes around it in equal steps
    a = np.linspace(0, FULL, 2001)
    oval = np.stack([np.sign(np.cos(a)) * np.abs(np.cos(a)) ** 0.75, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** 0.75], axis=-1)
    steps = np.concatenate([[0], np.cumsum(length(np.diff(oval * (3.15, 1.2), axis=0))[:, 0])])
    ring = [np.interp(np.linspace(0, 1, 2001), steps / steps[-1], column) for column in oval.T]

    def place(at, share, wide, high):
        """A point at the distance `at` along the cable and `share` of the way around it."""
        x, y = (np.interp(share % 1, np.linspace(0, 1, 2001), column) for column in ring)
        centre, right, above = (np.stack([np.interp(at, gone, column) for column in v.T], axis=-1) for v in (middle, side, up))
        return centre + right * (x * wide)[..., None] + above * (y * high)[..., None]

    # the sleeve is woven: 14 bands of three threads to the left and 14 to the right, over and under each other
    at = np.arange(11, 47, 0.12)
    bands, pitch = 14, 21.0
    paths, outs = [], []
    for way in (1, -1):
        for band in range(bands):
            for thread in (-0.25, 0, 0.25):
                share = (band + thread) / bands + way * at / pitch
                over = way * 0.11 * np.cos(np.pi * (bands * (share + way * at / pitch) + band))
                paths.append(place(at, share, 3.15 + over, 1.2 + over))
                outs.append(paths[-1] - place(at, share, 0, 0))
    wires('sleeve', np.array(paths), 0.115, np.array(outs), THREAD, around=6)

    for first, last, wide, high in ((0, 13.5, 3.5, 1.5), (45.5, 50.5, 3.45, 1.42)):  # shrunk tubes hold its two ends
        at = np.linspace(first, last, 90)[:, None]
        share = np.linspace(0, 1, 96, endpoint=False)[None]
        end = np.minimum(1, (np.minimum(at - first, last - at) / 0.35).clip(0, 1) ** 0.5 * 0.12 + 0.88)
        ripple = 1 + 0.02 * mottle(at / 1.7, share * 9, 3) - 0.03 * np.cos(share * 2 * FULL) ** 8
        points = place(*np.broadcast_arrays(at, -share), wide * end * ripple, high * end * ripple)
        solid('tube', points.reshape(-1, 3), skin(90, 96), RUBBER)

    for k in (-1, 0, 1):
        inner = place(np.linspace(10, 49, 60), np.zeros(60), 0, 0) + 1.95 * k * np.stack([np.interp(np.linspace(10, 49, 60), gone, c) for c in side.T], axis=-1)
        spread = np.array([(-72, 0.9 * k - 1.2, 0.95), (-84, -0.5 - 3.2 * k, 0.95), (-100, 1.5 - 4.2 * k, 0.95), (-130, 6 - 5 * k, 0.95)])
        inner[:, 2] = np.minimum(inner[:, 2], np.interp(np.linspace(10, 49, 60), (10, 46, 49), (9, 1.45, 0.95)))
        wires('wire', through(np.concatenate([inner[::6], spread]), 500)[None], 0.95, (0, 0, 1), RUBBER, around=24)


foot()
core()
coils()
cable()

# ---------------------------------------------------------------------------------------------------- what turns

rotor = handle('rotor')


def bell():
    """A bell from one piece of aluminium. Seven windows go over its shoulder, so that air and light reach the coils."""
    turned('bell', [(16.2, 7.0), (16.45, 7.0), (16.8, 7.35), (16.8, 9.0), (16.62, 9.18), (16.8, 9.36), (16.8, 18.7), (16.62, 18.88), (16.8, 19.06),
                    (16.8, 20.3)], ALUMINIUM, rotor)
    turned('ring of the magnets', [(15.6, 7.2), (16.1, 7.2), (16.1, 20.9), (15.6, 20.9), (15.6, 7.2)], STEEL, rotor)
    for k in range(14):
        magnet = block('magnet', (0.0014, 0.0058, 0.0141), material=NICKEL, parent=rotor, bevel=0.0002)
        magnet.rotation_euler.z = k * FULL / 14
        magnet.location = (0.0149 * math.cos(k * FULL / 14), 0.0149 * math.sin(k * FULL / 14), 0.01465)

    # the upper part on a flat map: the angle to the right, and up a height that keeps the shapes as they are
    line, right = rounded([(16.8, 20.3), (16.8, 24.2, 3.2), (6.8, 27.25)], steps=40)
    ways = np.diff(line, axis=0)
    height = np.concatenate([[0], np.cumsum(length(ways)[:, 0] / (line[1:, 0] + ways[:, 0] / -2))])

    def at(r, z=None):
        """The height on the map of a place on the skin."""
        return np.interp(-r, -line[:, 0], height) if z is None else np.interp(z, line[:, 1], height)

    def lift(flat, depth):
        angle, up = flat.T
        r, z, *right_of = (np.interp(up, height, column) for column in (*line.T, *right.T))
        c, s = np.cos(angle), np.sin(angle)
        depth = depth * np.interp(up, (at(16.8, 21.8), at(13.5)), (0.33, 1))  # a thin wall by the magnets, strong ribs above
        far = r - depth * right_of[0]
        normals = np.stack([right_of[0] * c, right_of[0] * s, right_of[1]], axis=-1)
        return np.stack([far * c, far * s, z - depth * right_of[1]], axis=-1), normals, r[:, None]

    half = FULL / 14
    low, high = at(16.8, 21.0), at(8.3)
    heights = low, *np.linspace(low + 0.1, high - 0.13, 12), high  # the bends in the corners need some room
    sides = [(half - math.asin(1.15 / np.interp(h, height, line[:, 0])), h) for h in heights]
    bends = [1.3 / 16.8] + [0] * 12 + [1.0 / 8.3]
    window = [(-x, h, b) for (x, h), b in zip(sides, bends)] + [(x, h, b) for (x, h), b in zip(sides[::-1], bends[::-1])]
    window = finer(rounded(window, closed=True, steps=10)[0], 0.014)
    border = finer(np.array([(-half, 0), (half, 0), (half, height[-1]), (-half, height[-1])]), 0.02)
    seeds = np.concatenate([np.column_stack([np.linspace(-half, half, 46)[1:-1], np.full(44, h)]) for h in np.linspace(0, height[-1], 64)[1:-1]])
    milled('cap', border, [window], lift, 2.3, (ALUMINIUM, MILLED), rotor, edge=0.28, seeds=seeds, rim=False, under=True, copies=7)
    turned('boss', [(5.0, 21.9), (5.6, 21.9, 0.2), (6.9, 25.4)], ALUMINIUM, rotor)
    turned('seat', [(6.9, 27.1), (6.9, 27.65, 0.12), (2.5, 27.65)], MILLED, rotor)


def shaft():
    """A hollow steel shaft. Its thread shows above the nut."""
    rows, sides = np.arange(34, 42.61, 0.04), 144
    angle = np.arange(sides) * FULL / sides
    turn = (rows[:, None] / 0.8 - angle / FULL) % 1
    r = 2.46 - 0.42 * np.clip((np.abs(2 * turn - 1) - 0.14) / 0.74, 0, 1)
    r = np.minimum(r, 2.05 + (42.6 - rows[:, None]))
    z = np.repeat(rows[:, None], sides, axis=1)
    for far, high in ((1.5, 42.6), (1.3, 42.4), (1.3, 38), (0, 38)):
        r, z = np.vstack([r, np.full(sides, far)]), np.vstack([z, np.full(sides, high)])
    solid('shaft', np.stack([r * np.cos(angle), r * np.sin(angle), z], axis=-1).reshape(-1, 3), skin(len(r), sides), STEEL, rotor, sharp=0.6)


def nut():
    """A lock nut with a flange, 8 mm across, with a ring of nylon that holds the thread."""
    sides = 360
    angle = np.arange(sides) * FULL / sides
    flats = 4.0 / np.cos((angle % (FULL / 6)) - FULL / 12)
    flange = [(5.55, 0.0), (5.75, 0.2), (5.75, 0.85), (5.6, 1.05), (4.7, 1.45)]
    body = [(4.5, 1.6), (4.5, 4.0)] + [(c, 4.0 + (4.5 - c) * 0.58) for c in np.arange(4.48, 3.8, -0.04)]
    collar = [(3.7, 4.42), (3.7, 5.1), (3.6, 5.4), (3.4, 5.6), (3.15, 5.65), (3.05, 5.5)]
    r = np.concatenate([np.tile([[r] for r, _ in flange], sides), [np.minimum(c, flats) for c, _ in body], np.tile([[r] for r, _ in collar], sides)])
    z = np.tile([[35.15 + z] for _, z in flange + body + collar], sides)
    solid('nut', np.stack([r * np.cos(angle), r * np.sin(angle), z], axis=-1).reshape(-1, 3), skin(len(r), sides), STEEL, rotor, sharp=0.4)
    turned('ring in the nut', [(3.1, 40.62), (2.4, 40.62)], NYLON, rotor)


# distance from the axis, width of the blade, its angle in degrees, thickness per width
STATIONS = np.array([(4, 8.3, 20, 0.42), (9, 8.6, 25, 0.41), (13, 10.6, 29.5, 0.32), (18, 14.6, 32, 0.225), (26, 18.2, 30.5, 0.155), (35, 17.8, 26, 0.128),
                     (45, 16.2, 21.8, 0.114), (55, 14.4, 18.4, 0.105), (65, 12.7, 15.7, 0.1), (75, 11.2, 13.7, 0.096), (88.9, 9.4, 11.6, 0.094)])
TIP = STATIONS[-1, 0]
HUB, ROOT = 6.75, 0.9  # radius of the hub, and of the soft curve where a blade grows out of it
# where one blade has snapped: place across it, from the leading edge (0) to the trailing edge (1), and distance from the axis
BREAK = np.array([(0, 64.8), (0.24, 67.0), (0.26, 67.8), (0.50, 70.2), (0.54, 74.0), (0.82, 76.6), (0.83, 77.3), (1, 78.8)])


def station(reach, column):
    """A smooth line through one column of the table."""
    x, y = STATIONS[:, 0], STATIONS[:, column]
    slope = np.gradient(y, x)
    k = np.clip(np.searchsorted(x, reach) - 1, 0, len(x) - 2)
    wide = x[k + 1] - x[k]
    t = (reach - x[k]) / wide
    return ((2 * t - 3) * t * t + 1) * y[k] + (3 - 2 * t) * t * t * y[k + 1] + t * (t - 1) * wide * ((t - 1) * slope[k] + t * slope[k + 1])


def blade(broken):
    """One blade along x. It turns to the left, seen from above, so its leading edge is the one at +y.

    Rings of points go around it, one for each distance from the axis. On the broken blade the outer rings lean more and
    more, until the last one lies on the line of the break. A face of its own closes that end, so the edge stays crisp.
    """
    across = np.unique(np.round(np.r_[(1 - np.cos(np.linspace(0, FULL / 2, 97))) / 2, BREAK[:, 0]], 4))  # no two points in one place
    many = len(across)
    x = np.concatenate([across, across[:0:-1]])  # over the upper side to the trailing edge, and back below
    side = np.repeat([1, -1], [many, many - 1])
    last = np.full(len(x), TIP)
    if broken:
        last = np.interp(x, *BREAK.T) + 0.2 * mottle(x * 11, 0 * x, 8) + 0.12 * mottle(x * 40, 0 * x, 9)
        last += (side < 0) * 1.2 * np.sqrt(x * (1 - x))  # the lower side ends a little later
    rows = np.concatenate([[HUB - 0.4], HUB + ROOT * (1 - np.cos(np.linspace(0, FULL / 4, 26))), np.linspace(HUB + ROOT, 50, 200)[1:]])
    reach = np.concatenate([np.repeat(rows[:, None], len(x), axis=1), 50 + (last - 50) * np.sin(np.linspace(0, FULL / 4, 400))[1:, None]])

    wide, tilt = station(reach, 1), np.radians(station(reach, 2))
    end = np.clip((reach - TIP + 6) / 6, 0, 1)
    thick = station(reach, 3) * wide * (1 - 0.6 * end ** 6)
    front = 0.42 * wide - 0.55 * wide * (1 - np.sqrt(1 - end ** 2))
    rear = -0.58 * wide + 0.45 * wide * (1 - np.sqrt(1 - end ** 3))

    # the section: a wing outside, an egg near the hub
    egg = smooth((22 - reach) / 12)
    wing = 5 * (0.2969 * np.sqrt(x) - 0.126 * x - 0.3516 * x ** 2 + 0.2843 * x ** 3 - 0.1036 * x ** 4) + 0.11 * x
    half = egg * np.sqrt(x * (1 - x)) + (1 - egg) * wing
    rise = 0.05 * 4 * x * (1 - x) * (1 - egg) * wide + side * half * thick
    back = front - x * (front - rear)
    near = np.clip(HUB + ROOT - reach, 0, ROOT)
    soft = (ROOT - np.sqrt(ROOT ** 2 - near ** 2)) / np.maximum(np.hypot(back, rise), 0.1)
    back, rise = back * (1 + soft), rise * (1 + soft)

    # each ring lies on a cylinder around the axis, so the first one fits the round hub
    along, up = back * np.cos(tilt) - rise * np.sin(tilt), back * np.sin(tilt) + rise * np.cos(tilt)
    points = np.stack([reach * np.cos(along / reach), reach * np.sin(along / reach), 31.4 + up], axis=-1)
    made = [solid('blade', points.reshape(-1, 3), skin(len(points), len(x)), BLACK, rotor, sharp=0.75)]

    # the two halves of the mould leave a fine line along both edges
    for edge in (points[3:, 0], (points[3:, many - 1] + points[3:, many]) / 2):
        made.append(wires('seam', edge[None], 0.07, (0, 0, 1), BLACK, rotor, around=6))
    if broken:
        above, below = points[-1, :many], points[-1, np.r_[0, len(x) - 1:many - 1:-1]]
        down = np.linspace(0, 1, 11)[:, None]
        rough = 0.16 * mottle(across * 26, down * 4, 5) * (1 - (2 * down - 1) ** 4)
        face = above + (below - above) * down[..., None] + rough[..., None] * (1, 0, 0)
        made.append(solid('break', face.reshape(-1, 3), skin(len(down), many, closed=False), BROKEN, rotor, sharp=0.5))
    return made


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


bell()
shaft()
nut()
turned('hub', [(2.5, 27.65), (HUB, 27.65, 0.35), (HUB, 35.15, 0.6), (2.5, 35.15)], BLACK, rotor)
for broken in (True, False):
    for part in blade(broken):
        part.rotation_euler.z = 0 if broken else math.pi
        part.scale.y = -1  # a mirror image: this motor turns to the right


def pose(t):
    """The broken end follows the pointer from the left to the middle, and is slowest where it is best seen.

    So the other blade stays at the back on the right, and never comes behind the name of the project.
    """
    way = 2 * t - 1
    rotor.rotation_euler.z = math.radians(-115 + 34 * way * (0.55 + 0.45 * way * way))


camera((-0.009, 0, 0.019), SIZE, up=13, lens=200, fstop=22, focus=(-0.012, -0.036, 0.026))
shoot(pose)
