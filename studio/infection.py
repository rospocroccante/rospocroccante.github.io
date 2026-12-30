"""Infection: thirty living cells in a drop of liquid, under a dark field microscope. One of them is sick.

In dark field the lamp is a wide ring behind the drop, and its light goes past the lens. Only light that a cell bends
reaches the camera, so the edges shine and the rest stays black. The ring, the glass and the lens do the same here.
"""
import itertools
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

dice = np.random.default_rng(31)
RED, PALE = np.array((1.0, 0.022, 0.012)), np.array((0.72, 0.86, 1.0))

SICK = (0.0, 0.0, -0.095, 0.112)  # across, depth, up, radius. The picture is 1 high and 2.06 wide
COUNT, COLONY = 30, 12


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def ball(n):
    """A round mesh made from a cube, so that its faces are all about the same size."""
    line = np.tan(np.linspace(-1, 1, n + 1) * np.pi / 4)
    grid = np.stack(np.meshgrid(line, line, line, indexing='ij'), -1)
    skin = np.ones(grid.shape[:3], bool)
    skin[1:-1, 1:-1, 1:-1] = False
    number = skin.cumsum().reshape(skin.shape) - 1
    faces = []
    for axis, end in itertools.product(range(3), (0, -1)):
        side = number.take(end, axis)
        quads = np.stack([side[:-1, :-1], side[1:, :-1], side[1:, 1:], side[:-1, 1:]], -1).reshape(-1, 4)
        faces.append(quads if (axis == 1) == (end == 0) else quads[:, ::-1])
    points = grid[skin]
    return points / np.linalg.norm(points, axis=1, keepdims=True), np.concatenate(faces)


def shape(name, points, faces, material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.shade_smooth()
    return put(name, mesh, material)


def place_points(thing, points):
    thing.data.vertices.foreach_set('co', points.astype('f').ravel())
    thing.data.update()


# ---------------------------------------------------------------- the light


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


def ring(strength):
    """A ring of light around the direction of the lens, stronger from below. In its middle there is almost nothing."""
    world = bpy.context.scene.world
    world.cycles.sampling_method = 'NONE'
    tree = world.node_tree
    way = node(tree, 'SeparateXYZ', {'Vector': node(tree, 'TexCoord', {})['Generated']})
    ramp = tree.nodes.new('ShaderNodeValToRGB')
    stops = ((0.0, (0, 0, 0)), (0.50, (0.30, 0.30, 0.32)), (0.80, (1.0, 0.95, 0.88)), (0.90, (0.80, 0.92, 1.0)),
             (0.955, (0.16, 0.27, 0.42)), (0.972, (0.0030, 0.0042, 0.0060)))
    for n, (at, colour) in enumerate(stops):
        stop = ramp.color_ramp.elements[n] if n < 2 else ramp.color_ramp.elements.new(at)
        stop.position, stop.color = at, (*colour, 1)
    tree.links.new(way['Y'], ramp.inputs['Fac'])
    below = node(tree, 'MapRange', {'Value': way['Z'], 'From Min': -0.5, 'From Max': 0.5, 'To Min': 1.25, 'To Max': 0.45})['Result']
    sky = tree.nodes['Background']
    tree.links.new(ramp.outputs['Color'], sky.inputs['Color'])
    tree.links.new(node(tree, 'Math', {0: below, 1: strength}, operation='MULTIPLY')['Value'], sky.inputs['Strength'])


# ---------------------------------------------------------------- the cells


def skin(name, bend=None, dents=0.0, size=1.0, depth=0.004):
    """A clear skin with something faint inside it. `bend` is how much it bends the light, `dents` make it uneven."""
    made = bpy.data.materials.new(name)
    tree = made.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    if bend:
        height = node(tree, 'TexNoise', {'Vector': node(tree, 'TexCoord', {})['Object'], 'Scale': size, 'Detail': 4.0})['Fac']
        normal = node(tree, 'Bump', {'Height': height, 'Strength': dents, 'Distance': depth})['Normal']
        tree.links.new(node(tree, 'BsdfGlass', {'Roughness': 0.0, 'IOR': bend, 'Normal': normal})['BSDF'], out.inputs['Surface'])
    else:
        tree.links.new(node(tree, 'BsdfTransparent', {})['BSDF'], out.inputs['Surface'])
    inside = tree.nodes.new('ShaderNodeEmission')
    inside.name = 'inside'
    tree.links.new(inside.outputs[0], out.inputs['Volume'])
    return made


def fill_with(material, colour, strength):
    inside = material.node_tree.nodes['inside']
    inside.inputs['Color'].default_value, inside.inputs['Strength'].default_value = (*colour, 1), strength


def bubble_paint():
    """Small bubbles inside a cell: one sees only their edges."""
    made = bpy.data.materials.new('bubble')
    tree = made.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    edge = node(tree, 'Math', {0: node(tree, 'LayerWeight', {'Blend': 0.5})['Facing'], 1: 3.0}, operation='POWER')['Value']
    shine = node(tree, 'Emission', {'Color': node(tree, 'Attribute', {}, attribute_name='glow')['Color']})['Emission']
    tree.links.new(node(tree, 'MixShader', {0: edge, 1: node(tree, 'BsdfTransparent', {})['BSDF'], 2: shine})['Shader'], out.inputs['Surface'])
    return made


def grain_paint():
    """Small grains shine by themselves, each with its own colour and brightness, and cover a little of what is behind."""
    made = bpy.data.materials.new('grain')
    tree = made.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    shine = node(tree, 'Emission', {'Color': node(tree, 'Attribute', {}, attribute_name='glow')['Color']})['Emission']
    clear = node(tree, 'BsdfTransparent', {'Color': (0.8, 0.8, 0.8, 1)})['BSDF']
    tree.links.new(node(tree, 'AddShader', {0: shine, 1: clear})['Shader'], out.inputs['Surface'])
    return made


def colony(count):
    """Cells side by side under the glass, drawn to the sick one until they press on each other."""
    cells = np.column_stack([dice.normal(0, 0.35, count), dice.normal(0, 0.016, count), dice.normal(-0.2, 0.22, count), dice.uniform(0.070, 0.106, count)])
    cells[0] = SICK
    same, flat = np.eye(count), [0, 2]
    for _ in range(600):
        apart = cells[:, None, flat] - cells[None, :, flat]
        gap = np.linalg.norm(apart, axis=2) + same
        push = np.clip(0.915 * (cells[:, None, 3] + cells[None, :, 3]) - gap, 0, None) * (1 - same)
        move = ((0.35 * push / gap)[..., None] * apart).sum(axis=1) + 0.006 * (cells[0, flat] - cells[:, flat]) * (0.5, 1.3)
        cells[1:, flat] += move[1:]
    return list(cells)


def loose(made, count):
    """Cells at random around the colony, many far from the plane in focus, few where the name is written."""
    while len(made) < count:
        far = dice.random() < 0.72
        depth = dice.normal(0.02, 0.06) if not far else dice.choice((-1, 1), p=(0.35, 0.65)) * dice.uniform(0.25, 1.1)
        new = np.array((dice.uniform(-1.08, 1.08), depth, dice.uniform(-0.56, 0.19), dice.uniform(0.066, 0.112)))
        gaps = [np.linalg.norm(new[:3] - other[:3]) / (new[3] + other[3]) for other in made]
        flat = [np.hypot(new[0] - other[0], new[2] - other[2]) / (new[3] + other[3]) for other in made]
        if min(gaps) > 0.93 and min(flat) > 0.55 and flat[0] > 1.5 and new[2] + new[3] * (1 + abs(depth)) < 0.24:
            made.append(new)
    return np.array(made)


CELLS = loose(colony(COLONY), COUNT)
RADII = CELLS[:, 3]
LUMPS = dice.normal(0, 1.9, (COUNT, 9, 3)), dice.uniform(0, 6.3, (COUNT, 9)), dice.uniform(0.3, 1, (COUNT, 9)) * 0.016


def reach(k, ways, middles):
    """How far cell `k` goes in each direction: round and a little uneven, flat where it presses on another one."""
    waves, starts, sizes = (part[k] for part in LUMPS)
    far = RADII[k] * (1 + (np.sin(ways @ waves.T + starts) * sizes).sum(axis=1))
    total = far ** -16.0
    for j in range(len(middles)):
        apart = middles[j] - middles[k]
        gap = np.linalg.norm(apart)
        if j != k and gap < 1.12 * (RADII[j] + RADII[k]):
            wall = (gap ** 2 + RADII[k] ** 2 - RADII[j] ** 2) / (2 * gap) - 0.0012
            total += (np.clip(ways @ apart / gap, 0, 1) / wall) ** 16
    return total ** (-1 / 16)


start()
scene = bpy.context.scene
scene.cycles.max_bounces = scene.cycles.transmission_bounces = scene.cycles.transparent_max_bounces = 40
ring(1.0)

ROUND, FACES = ball(40)
KERNEL = 0.50 * RADII * dice.uniform(0.82, 1.18, COUNT)  # the size of each nucleus
OFF = dice.normal(size=(COUNT, 3))
ROOM = [reach(k, ROUND, CELLS[:, :3]).min() for k in range(COUNT)]
KERNEL = np.minimum(KERNEL, 0.68 * np.array(ROOM))
OFF *= (np.minimum(0.33 * RADII, 0.95 * np.array(ROOM) - 1.1 * KERNEL) * dice.uniform(0.3, 1, COUNT) / np.linalg.norm(OFF, axis=1))[:, None]
DRIFT = dice.normal(0, 0.016, (COUNT, 3)) + (0.010, 0, 0.004)
DRIFT[:COLONY] = DRIFT[0] + 0.3 * (DRIFT[:COLONY] - DRIFT[0])

skins = [skin(f'skin {k}', 1.085, 0.45, 16.0) for k in range(COUNT)]
kernels = [skin(f'kernel {k}', 1.038, 1.0, 70.0) for k in range(COUNT)]
cells = [shape(f'cell {k}', ROUND, FACES, skins[k]) for k in range(COUNT)]
hearts = [shape(f'nucleus {k}', ROUND, FACES, kernels[k]) for k in range(COUNT)]

# the sick cell and the three that catch it, with the moment when each one does, and the glow in layers inside them
TOUCH = np.linalg.norm(CELLS[:, :3] - CELLS[0, :3], axis=1) / (RADII + RADII[0])
CATCH = dict(zip(np.argsort(TOUCH)[1:4].tolist(), (0.24, 0.50, 0.70)))
LAYERS = ((0.84, 0.28), (0.66, 0.52), (0.48, 0.95), (0.30, 1.5))  # how large, how strong
embers = {k: [shape('ember', ROUND, FACES, skin(f'ember {k}')) for _ in LAYERS] for k in (0, *CATCH)}

# grains and bubbles: which cell they are in, in which direction from its middle, how far out, how big and how bright
BODY, CORE, BUBBLES = 420, 420, 6
KIND = np.tile(np.repeat((0, 1, 2), (BODY, CORE, BUBBLES)), COUNT)  # 0 in the body, 1 in the nucleus, 2 a bubble
OWNER = np.repeat(np.arange(COUNT), BODY + CORE + BUBBLES)
MANY = len(OWNER)
WAY = dice.normal(size=(MANY, 3))
WAY /= np.linalg.norm(WAY, axis=1, keepdims=True)
SIZE = 0.00085 * dice.lognormal(0, 0.42, MANY)
SIZE[KIND == 2] = RADII[OWNER[KIND == 2]] * dice.uniform(0.05, 0.16, COUNT * BUBBLES)
OUT = np.choose(KIND, (0.94 - 0.42 * dice.random(MANY) ** 1.6, dice.random(MANY) ** (1 / 3) * 0.92, 0.90 - SIZE / RADII[OWNER]))
SHINE = np.choose(KIND, (0.10, 0.07, 0.16)) * dice.lognormal(0, np.choose(KIND, (1.1, 1.1, 0.5)))
WARM = dice.uniform(0.6, 3.2, MANY)[:, None] ** (0, 1, 0)


def swarm(name, one, material):
    """Many copies of a small ball in one mesh. Each copy has its own colour."""
    (points, faces), which = one, np.flatnonzero((KIND == 2) == (name == 'bubbles'))
    faces = (faces + len(points) * np.arange(len(which))[:, None, None]).reshape(-1, 4)
    made = shape(name, np.zeros((len(which) * len(points), 3)), faces, material)
    made.data.attributes.new('glow', 'FLOAT_COLOR', 'POINT')

    def fill(middles, colours):
        place_points(made, (middles[which, None] + points * SIZE[which, None, None]).reshape(-1, 3))
        colours = np.column_stack([colours[which], np.ones(len(which))]).repeat(len(points), axis=0)
        made.data.attributes['glow'].data.foreach_set('color', colours.astype('f').ravel())
    return fill


fill_grains = swarm('grains', ball(2), grain_paint())
fill_bubbles = swarm('bubbles', ball(12), bubble_paint())


def pose(t):
    """The cells drift, and the red goes from the first cell into its neighbours."""
    middles = CELLS[:, :3] + (t - 0.5) * DRIFT
    ill = np.zeros(COUNT)
    ill[0] = 1
    for k, begin in CATCH.items():
        ill[k] = smooth((t - begin) / 0.8)

    spots, red = np.zeros((MANY, 3)), np.zeros(MANY)
    for k in range(COUNT):
        waves, starts, sizes = (part[k] for part in LUMPS)
        place_points(cells[k], middles[k] + ROUND * reach(k, ROUND, middles)[:, None])
        heart = KERNEL[k] * (1 + 1.7 * (np.sin(1.2 * ROUND @ waves.T - starts) * sizes).sum(axis=1))
        place_points(hearts[k], middles[k] + OFF[k] + ROUND * heart[:, None])
        fill_with(skins[k], PALE * 0.10 * (1 - ill[k]) + RED * 0.22 * ill[k] ** 2, 1.0)
        fill_with(kernels[k], PALE * 0.14 * (1 - ill[k]) + RED * 0.6 * ill[k] ** 2, 1.0)

        # in a neighbour the red starts where it touches the first cell
        touch = middles[k] + (middles[0] - middles[k]) * RADII[k] / (RADII[k] + RADII[0])
        for (large, strong), ember in zip(LAYERS, embers.get(k, ())):
            middle = touch + (middles[k] + 0.7 * OFF[k] - touch) * (0.35 + 0.65 * ill[k])
            place_points(ember, middle + ROUND * RADII[k] * large * (0.35 + 0.65 * ill[k]))
            fill_with(ember.active_material, RED, strong * min(1, 1.5 * ill[k]))
        mine = OWNER == k
        body = middles[k] + WAY[mine] * (OUT[mine] * reach(k, WAY[mine], middles))[:, None]
        core = middles[k] + OFF[k] + WAY[mine] * (OUT[mine] * KERNEL[k] * 0.95)[:, None]
        spots[mine] = np.where(KIND[mine, None] == 1, core, body)
        away = np.linalg.norm(spots[mine] - touch, axis=1) / (2 * RADII[k])
        red[mine] = 1 if k == 0 else smooth((1.5 * ill[k] - away) / 0.35)

    colours = SHINE[:, None] * ((1 - red)[:, None] * PALE + red[:, None] * RED * WARM * 6)
    fill_grains(spots, colours)
    fill_bubbles(spots, colours)


def lens_glow(strength):
    """A lens spreads a little of the light around everything that is bright."""
    tree = scene.compositing_node_group = bpy.data.node_groups.new('lens', 'CompositorNodeTree')
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    taken, glare, out = (tree.nodes.new(kind) for kind in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput'))
    for key, value in {'Type': 'Bloom', 'Quality': 'High', 'Threshold': 0.12, 'Smoothness': 0.6, 'Strength': strength, 'Size': 0.35}.items():
        glare.inputs[key].default_value = value
    tree.links.new(taken.outputs['Image'], glare.inputs['Image'])
    tree.links.new(glare.outputs['Image'], out.inputs['Image'])


lens_glow(0.25)
camera((0.055, 0, 0), 1.0, up=0, fill=1.0, low=0, lens=500, fstop=0.75)
shoot(pose)
