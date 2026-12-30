"""brickgauge: a piece of wall, as a bricklayer builds one to show it, with the printed sheet of the program taped on.

The bricks are Dutch Waal format, 210 x 100 x 50 mm, and every one is a mesh of its own. Two scans of real walls from
polyhaven.com give the tones of the clay and the folds that it gets when somebody throws it into a sanded mould.
"""
import itertools
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

SIZE = 1.1
LONG, DEEP, HIGH, JOINT = 0.210, 0.100, 0.050, 0.010
COURSES = 15
FRONT, RECESS = -DEEP / 2, 0.009

# Where bricks lie in the scans: the top left corner of a clean piece of each, in a picture of 1024 x 1024.
TONES = [(106, 25), (316, 26), (712, 23), (205, 97), (602, 97), (808, 97), (102, 170), (318, 170), (712, 172), (204, 240),
         (598, 242), (803, 242), (106, 314), (312, 314), (708, 314), (4, 386), (212, 386), (600, 384), (812, 386), (103, 462),
         (318, 460), (709, 460), (6, 534), (218, 535), (600, 533), (812, 534), (106, 608), (316, 608), (709, 609), (216, 683),
         (606, 683), (814, 683), (106, 757), (316, 759), (710, 756), (212, 829), (604, 830), (814, 831), (104, 904), (714, 904)]
FOLDS = [(184, 24), (28, 108), (532, 24), (870, 24), (355, 108), (715, 110), (188, 200), (530, 200), (866, 198), (20, 284),
         (356, 286), (708, 284), (186, 370), (538, 372), (872, 368), (22, 456), (358, 458), (718, 460), (188, 538), (532, 542),
         (22, 624), (358, 626), (700, 624), (190, 710), (532, 708), (870, 712), (14, 794), (360, 796), (702, 796), (188, 878),
         (540, 880), (14, 962), (346, 960), (702, 962)]
TONE_WIDE, FOLD_WIDE = 180, 190

dice = np.random.default_rng(11)
LATTICE = dice.uniform(-1, 1, (64, 64, 64, 3))
ASKEW = np.linalg.qr(dice.normal(size=(3, 3)))[0]


def noise(points, size, seed=0):
    """Three smooth random numbers around 0 for each point. They change over a distance of about `size`."""
    at = points @ ASKEW / size + 17.3 * seed
    cell = np.floor(at).astype(int)
    part = at - cell
    part = part * part * (3 - 2 * part)
    total = 0
    for corner in itertools.product((0, 1), repeat=3):
        share = np.prod(np.where(corner, part, 1 - part), axis=1, keepdims=True)
        x, y, z = ((cell + corner) % 64).T
        total = total + share * LATTICE[x, y, z]
    return total


def shell(xs, ys, zs):
    """The skin of a box as a fine grid: its points, its four-cornered faces, and the axis that each face looks along."""
    grid = np.stack(np.meshgrid(xs, ys, zs, indexing='ij'), axis=-1)
    skin = np.ones(grid.shape[:3], bool)
    skin[1:-1, 1:-1, 1:-1] = False
    number = skin.cumsum().reshape(skin.shape) - 1
    faces, axes = [], []
    for axis, end in itertools.product(range(3), (0, -1)):
        side = number.take(end, axis)
        quads = np.stack([side[:-1, :-1], side[1:, :-1], side[1:, 1:], side[:-1, 1:]], -1).reshape(-1, 4)
        faces.append(quads if (axis == 1) == (end == 0) else quads[:, ::-1])
        axes.append(np.full(len(quads), axis))
    return grid[skin], np.concatenate(faces), np.concatenate(axes)


def solid(name, points, faces, material, marks={}, maps={}):
    """A mesh from arrays. `marks` are numbers for its points, `maps` places in a picture for the corners of its faces."""
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set('co', points.astype('f').ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set('vertex_index', faces.astype('i').ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set('loop_start', np.arange(0, faces.size, faces.shape[1], dtype='i'))
    for key, places in maps.items():
        mesh.uv_layers.new(name=key).uv.foreach_set('vector', places.astype('f').ravel())
    for key, values in marks.items():
        mesh.attributes.new(key, 'FLOAT', 'POINT').data.foreach_set('value', values.astype('f'))
    mesh.update(calc_edges=True)
    mesh.shade_smooth()
    return put(name, mesh, material, wall)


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


def picture(path):
    return bpy.data.images.load(path, check_existing=True)


# ---------------------------------------------------------------- the clay

SCANS = {'tone': haven('red_brick_03', maps=('Diffuse',)), 'fold': haven('large_red_bricks', maps=('Diffuse', 'Displacement'))}


def clay():
    """The tone of one scan, the folds of the other, a tint for each brick, fresh clay where a piece broke off, lime."""
    made = paint('clay', (0.3, 0.12, 0.08), 0.92, Diffuse_Roughness=1.0, Specular_IOR_Level=0.3)
    tree = made.node_tree
    tone, fold = (node(tree, 'TexImage', {'Vector': node(tree, 'UVMap', {}, uv_map=key)['UV']}, image=picture(SCANS[key]['Diffuse']))['Color']
                  for key in ('tone', 'fold'))
    depth = node(tree, 'Math', {0: node(tree, 'RGBToBW', {'Color': fold})['Val'], 1: 0.17}, operation='DIVIDE')['Value']
    colour = node(tree, 'HueSaturation', {'Color': tone, 'Saturation': 0.86, 'Value': 2.1})['Color']
    colour = node(tree, 'VectorMath', {0: colour, 1: node(tree, 'ObjectInfo', {})['Color']}, operation='MULTIPLY')['Vector']
    colour = node(tree, 'VectorMath', {0: colour, 'Scale': depth}, operation='SCALE')['Vector']
    for mark, other in (('worn', (0.27, 0.125, 0.08, 1)), ('lime', (0.50, 0.46, 0.40, 1))):
        colour = node(tree, 'MixRGB', {'Fac': node(tree, 'Attribute', {}, attribute_name=mark)['Fac'], 'Color1': colour, 'Color2': other})['Color']
    shape = node(tree, 'Bump', {'Height': depth, 'Strength': 0.6, 'Distance': 0.0008})['Normal']
    face = tree.nodes['Principled BSDF']
    tree.links.new(colour, face.inputs['Base Color'])
    tree.links.new(shape, face.inputs['Normal'])
    return made


def heights(path):
    """The heights of a scan as an array, with row 0 at the bottom as in Blender."""
    image = picture(path)
    pixels = np.empty(len(image.pixels), 'f')
    image.pixels.foreach_get(pixels)
    return pixels.reshape(image.size[1], image.size[0], -1)[..., 0]


HEIGHTS = heights(SCANS['fold']['Displacement'])
ACROSS = ((1, 2), (0, 2), (0, 1))  # the two directions on a face that looks along x, y, z


def crop(corner, wide, share, axis):
    """The place in a scan for points of a brick. `share` counts from 0 to 1 along its length, depth and height."""
    tall = wide * HIGH / LONG
    places = share[:, ACROSS[axis]] * (DEEP / LONG if axis == 0 else 1, 1)
    return (np.array((corner[0], 1024 - corner[1] - tall)) + places * (wide, tall)) / 1024


def brick(at, fine):
    """One brick with its middle in `at`. `fine` ones show their ends and their top."""
    size = np.array((LONG, DEEP, HIGH)) + dice.normal(0, (0.0022, 0.0012, 0.0009))
    half = size / 2
    ys = np.linspace(-half[1], half[1], 66) if fine else np.concatenate([np.linspace(-half[1], -half[1] + 0.014, 12), np.linspace(-half[1] + 0.02, half[1], 8)])
    points, faces, axes = shell(np.linspace(-half[0], half[0], 176), ys, np.linspace(-half[2], half[2], 46))
    share = points / size + 0.5
    place = points + at + dice.uniform(0, 9, 3)
    tone, fold = TONES[dice.integers(len(TONES))], np.array(FOLDS[dice.integers(len(FOLDS))]) + (0, dice.integers(0, 14))

    # round edges, not equally round everywhere
    rim = 0.0045 + 0.0028 * noise(place, 0.03)[:, :1]
    core = np.clip(points, rim - half, half - rim)
    out = points - core
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    points = core + out * rim
    edge = 1 - np.abs(out).max(axis=1, keepdims=True)

    # folds of the clay, dents, and edges that crumbled
    relief = 0
    for axis in range(3):
        u, v = (crop(fold, FOLD_WIDE, share, axis) * 2048).astype(int).T
        relief = relief + out[:, axis] ** 2 * (HEIGHTS[v % 2048, u % 2048] - 0.72)
    small, tiny = noise(place, 0.02), noise(place, 0.006)
    points = points + 0.0017 * noise(place, 0.09) + out * (0.008 * relief[:, None] + 0.0006 * small[:, :1] + 0.0004 * tiny[:, :1])
    points -= out * edge * (0.013 * np.abs(tiny[:, 1:2]) + 0.014 * np.abs(small[:, 1:2]))

    # chips
    worn = np.zeros(len(points))
    for _ in range(dice.integers(3, 10)):
        way = dice.choice((-1, 1), 3) * dice.uniform(0.35, 1, 3)
        spot = np.sign(way) * half
        if dice.random() < 0.75:
            along = dice.choice(3, p=(0.7, 0.15, 0.15))
            way[along], spot[along] = 0, dice.uniform(-half[along], half[along])
        way /= np.linalg.norm(way)
        bite = dice.uniform(0.003, 0.010) * np.exp(-((points - spot) ** 2).sum(axis=1) / dice.uniform(0.008, 0.026) ** 2)
        over = np.clip(points @ way - spot @ way + bite + 0.0012 * tiny[:, 2], 0, None) * (bite > 0.0005)
        points -= over[:, None] * way
        worn = np.maximum(worn, np.clip(over / 0.004, 0, 0.75))

    near = np.sort(half - np.abs(core), axis=1)[:, 1]  # how far the next edge is
    specks = noise(place, 0.0032, 5)[:, 0] + 0.9 * noise(place, 0.045, 6)[:, 1] - near / 0.012
    lime = np.clip(4 * (specks - 0.35), 0, 0.8)

    maps = {}
    for key, corner, wide in (('tone', tone, TONE_WIDE), ('fold', fold, FOLD_WIDE)):
        maps[key] = np.empty((*faces.shape, 2))
        for axis in range(3):
            mine = faces[axes == axis]
            maps[key][axes == axis] = crop(corner, wide, share[mine.ravel()], axis).reshape(*mine.shape, 2)
    thing = solid('brick', points, faces, CLAY, {'worn': worn, 'lime': lime}, maps)
    thing.location = at
    thing.rotation_euler = np.radians(dice.normal(0, (0.5, 0.35, 0.45)))
    light = dice.uniform(0.38, 0.6) if dice.random() < 0.16 else dice.normal(1.0, 0.14)
    thing.color = (1.06 * light, 0.97 * light * dice.normal(1, 0.02), 0.80 * light * dice.normal(1, 0.03), 1)
    return thing


# ---------------------------------------------------------------- the mortar


def cement():
    """Grey mortar with sand in it."""
    made = paint('mortar', (0.5, 0.47, 0.42), 0.95, Diffuse_Roughness=1.0, Specular_IOR_Level=0.2)
    tree = made.node_tree
    place = node(tree, 'TexCoord', {})['Object']
    cloud, grain = (node(tree, 'TexNoise', {'Vector': place, 'Scale': scale, 'Detail': 4.0})['Fac'] for scale in (22.0, 700.0))
    both = node(tree, 'Math', {0: cloud, 1: grain}, operation='ADD')['Value']
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.36, (0.27, 0.25, 0.225, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.64, (0.80, 0.76, 0.69, 1)
    tree.links.new(node(tree, 'Math', {0: both, 1: 0.5}, operation='MULTIPLY')['Value'], ramp.inputs['Fac'])
    face = tree.nodes['Principled BSDF']
    tree.links.new(ramp.outputs['Color'], face.inputs['Base Color'])
    tree.links.new(node(tree, 'Bump', {'Height': grain, 'Strength': 0.8, 'Distance': 0.0012})['Normal'], face.inputs['Normal'])
    return made


def mortar(low, high):
    """A strip of mortar between two corners of the wall. It stands back from the bricks, a little more here and there."""
    steps = [max(2, round((b - a) / step)) for a, b, step in zip(low, high, (0.0014, 0.004, 0.0012))]
    points, faces, _ = shell(*(np.linspace(a, b, n + 1) for a, b, n in zip(low, high, steps)))
    rough = 0.0024 * noise(points, 0.035, 1) + 0.0022 * noise(points, 0.009, 2) + 0.0014 * noise(points, 0.0035, 3)
    front, ends = points[:, 1] < low[1] + 0.02, np.minimum(points[:, 0] - low[0], high[0] - points[:, 0]) < 0.012
    points[:, 1] += rough[:, 1] * front
    points[:, 0] += 1.6 * rough[:, 0] * ends
    return solid('mortar', points, faces, MORTAR)


start()
room(SIZE)
studio_light(SIZE)

CLAY = clay()
MORTAR = cement()
wall = handle('wall')

for n in range(COURSES):
    count = 5 - n % 2
    width = count * (LONG + JOINT) - JOINT
    low = JOINT + n * (HIGH + JOINT)
    for k in range(count):
        x = -width / 2 + LONG / 2 + k * (LONG + JOINT)
        slip = dice.normal(0, (0.0012, 0.0009, 0.0008))
        brick(np.array((x, 0, low + HIGH / 2)) + slip, fine=k in (0, count - 1) or n == COURSES - 1)
        if k:
            side = x - (LONG + JOINT) / 2
            mortar((side - 0.009, FRONT + RECESS, low - 0.004), (side + 0.009, -FRONT - RECESS, low + HIGH - 0.003))
    reach = (5 if n == 0 else 4) * (LONG + JOINT) / 2 - JOINT / 2 - 0.002
    mortar((-reach, FRONT + RECESS, low - JOINT - 0.004 * (n > 0)), (reach, -FRONT - RECESS, low + 0.004))


# ---------------------------------------------------------------- the sheet of paper and its tape


def touch(places):
    """How far one can go towards the wall at each (x, z) before something is in the way."""
    bpy.context.view_layer.update()
    ready = bpy.context.evaluated_depsgraph_get()
    reached = (bpy.context.scene.ray_cast(ready, (x, -0.5, z), (0, 1, 0)) for x, z in places.reshape(-1, 2))
    return np.array([where[1] if hit else 0.0 for hit, where, *_ in reached]).reshape(places.shape[:-1])


def leaf(wide, high, step, at, turn):
    """A flat piece on the wall: a grid of places from 0 to 1, where they are on the wall, and the faces between them."""
    u, v = np.meshgrid(np.linspace(0, 1, round(wide / step) + 1), np.linspace(0, 1, round(high / step) + 1), indexing='ij')
    x, z, c, s = (u - 0.5) * wide, (v - 0.5) * high, math.cos(turn), math.sin(turn)
    number = np.arange(u.size).reshape(u.shape)
    faces = np.stack([number[:-1, :-1], number[1:, :-1], number[1:, 1:], number[:-1, 1:]], -1).reshape(-1, 4)
    return u, v, np.stack([at[0] + x * c - z * s, at[1] + x * s + z * c], -1), faces


PAPER = (0.210, 0.297)
MIDDLE, LEAN = (-0.03, 0.505), math.radians(-0.9)


def sheet():
    """A4 on the highest bricks. Between the pieces of tape its edges come off the wall a little."""
    u, v, places, faces = leaf(*PAPER, 0.004, MIDDLE, LEAN)
    lift = 0.006 * (4 * u * (1 - u)) * (1 - v) ** 7 + 0.003 * (4 * u * (1 - u)) * v ** 9 + 0.0035 * (4 * v * (1 - v)) * np.abs(2 * u - 1) ** 7
    flat = np.concatenate([places, 0 * places[..., :1]], -1).reshape(-1, 3)
    lift = lift + 0.0011 * (1 + noise(flat, 0.07, 9)[:, 0].reshape(u.shape))
    y = touch(places).min() - 0.0006 - lift
    points = np.stack([places[..., 0], y, places[..., 1]], -1).reshape(-1, 3)
    white = paint('paper', (0.8, 0.8, 0.8), 0.6, Specular_IOR_Level=0.35)
    print_ = node(white.node_tree, 'TexImage', {}, image=picture(os.path.join(HERE, 'pictures', 'sheet-1.png')))['Color']
    ink = node(white.node_tree, 'MixRGB', {'Fac': 1.0, 'Color1': print_, 'Color2': (0.84, 0.84, 0.83, 1)}, blend_type='MULTIPLY')['Color']
    ink = node(white.node_tree, 'MixRGB', {'Fac': 1.0, 'Color1': ink, 'Color2': (0.018, 0.018, 0.020, 1)}, blend_type='ADD')['Color']
    white.node_tree.links.new(ink, white.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    solid('sheet', points, faces, white, maps={'UVMap': np.stack([u, v], -1).reshape(-1, 2)[faces]})


def tape(corner, turn):
    """Masking tape over a corner of the sheet, torn off by hand and pressed down on the bricks."""
    c, s = math.cos(LEAN), math.sin(LEAN)
    x, z = corner[0] * PAPER[0] / 2, corner[1] * PAPER[1] / 2
    at = (MIDDLE[0] + x * c - z * s, MIDDLE[1] + x * s + z * c)
    long = dice.uniform(0.050, 0.060)
    u, v, places, faces = leaf(long, 0.025, 0.0012, at, turn)
    ragged = 0.0012 * noise(np.stack([u * 0 + turn, u.round(), v * 0.025], -1).reshape(-1, 3), 0.0022, 3)[:, 0].reshape(u.shape)
    places = places + (ragged * np.abs(2 * u - 1) ** 9)[..., None] * (math.cos(turn), math.sin(turn))
    under = touch(places)
    y = under.copy()
    for _ in range(14):
        wide = np.pad(y, 1, 'edge')
        y = np.minimum((wide[:-2, 1:-1] + wide[2:, 1:-1] + wide[1:-1, :-2] + wide[1:-1, 2:]) / 4, under)
    points = np.stack([places[..., 0], y - 0.0003, places[..., 1]], -1).reshape(-1, 3)
    solid('tape', points, faces, TAPE)


sheet()
TAPE = paint('tape', (0.80, 0.63, 0.40), 0.6, grain=0.14, scale=900, Alpha=0.95)
for corner, turn in (((-1, 1), 47), ((1, 1), -43), ((-1, -1), -49), ((1, -1), 44)):
    tape(corner, math.radians(turn))

# ---------------------------------------------------------------- what fell on the floor


def rubble(count, small, large, reach, material):
    """Broken grains around the foot of the wall, many small ones and few large ones."""
    ball, faces, _ = shell(*[np.linspace(-1, 1, 4)] * 3)
    ball /= np.linalg.norm(ball, axis=1, keepdims=True)
    size = small * (large / small) ** (dice.random(count) ** 3)
    spin = np.linalg.qr(dice.normal(size=(count, 3, 3)))[0]
    # a few cuts through each ball make it a broken piece
    cuts = dice.normal(size=(count, 7, 3))
    cuts /= np.linalg.norm(cuts, axis=2, keepdims=True)
    over = np.maximum(ball @ cuts.transpose(0, 2, 1) / dice.uniform(0.45, 0.9, (count, 1, 7)), 1).max(axis=2)
    grains = ball / over[..., None] * dice.uniform(0.6, 1.15, (count, 1, 3)) * size[:, None, None] / 1.6 @ spin
    grains[..., 2] -= grains[..., 2].min(axis=1, keepdims=True)
    side = dice.choice((-1, 1), count, p=(0.72, 0.28))
    x, y = dice.uniform(-0.55, 0.55, count) + dice.normal(0, 0.02, count), side * (DEEP / 2 + dice.exponential(reach, count) - 0.004)
    grains[..., :2] += np.stack([x, y], -1)[:, None]
    solid('rubble', grains.reshape(-1, 3), (faces + len(ball) * np.arange(count)[:, None, None]).reshape(-1, 4), material).data.shade_flat()


for count, tone in ((15000, (0.56, 0.45, 0.31)), (9000, (0.40, 0.29, 0.19)), (5000, (0.70, 0.64, 0.54))):
    rubble(count, 0.0006, 0.0019, 0.022, paint('sand', tone, 0.85))
rubble(200, 0.0020, 0.011, 0.040, MORTAR)
rubble(60, 0.0020, 0.007, 0.035, paint('brick dust', (0.33, 0.13, 0.075), 0.95))


def pose(t):
    """The wall turns by 30 degrees, and its end comes into view."""
    wall.rotation_euler.z = math.radians(-22 - 30 * (t - 0.5))


camera((0, 0, 0.44), SIZE, up=9, fill=0.66, low=0.09)
shoot(pose)
