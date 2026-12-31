"""Infection: thirty living cells in a drop of liquid, under a dark field microscope. One of them is sick.

In dark field the lamp is a wide ring behind the drop, and its light goes past the lens. Only light that a cell bends
reaches the camera, so the edges shine and the rest stays black. The ring, the glass and the lens do the same here.

Twelve cells hold together. They turn in the liquid, out of the blur, through the sharp plane and back into the blur.
The others float around them and stay where they are.
"""
import itertools
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

dice = np.random.default_rng(31)
RED, PALE = np.array((1.0, 0.022, 0.012)), np.array((0.72, 0.86, 1.0))

SICK = (0.0, 0.0, -0.095, 0.112)  # across, depth, up, radius. The picture is 1.06 high and 2.19 wide
COUNT, COLONY = 30, 12
MIDDLE = 0.104  # the colony turns about the upright line here, and the camera looks at it
CAUGHT = 6  # the healthy cell that presses on the sick one, and has a little of the red already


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
    stops = ((0.0, (0, 0, 0)), (0.50, (0.24, 0.28, 0.33)), (0.80, (0.86, 0.94, 1.0)), (0.90, (0.80, 0.92, 1.0)),
             (0.955, (0.16, 0.27, 0.42)), (0.972, (0.0019, 0.0027, 0.0038)))
    for n, (at, colour) in enumerate(stops):
        stop = ramp.color_ramp.elements[n] if n < 2 else ramp.color_ramp.elements.new(at)
        stop.position, stop.color = at, (*colour, 1)
    tree.links.new(way['Y'], ramp.inputs['Fac'])
    heights = {'From Min': -0.5, 'From Max': 0.5, 'To Min': 1.25 * strength, 'To Max': 0.45 * strength}
    sky = tree.nodes['Background']
    tree.links.new(ramp.outputs['Color'], sky.inputs['Color'])
    tree.links.new(node(tree, 'MapRange', {'Value': way['Z'], **heights})['Result'], sky.inputs['Strength'])


# ---------------------------------------------------------------- the cells


def skin(name, colour, light, bend=None, dents=0.0, size=1.0, clear=(1, 1, 1)):
    """A skin with a faint light inside it. It bends the light by `bend` and lets `clear` through. `dents` make it uneven."""
    made = bpy.data.materials.new(name)
    tree = made.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    if bend:
        height = node(tree, 'TexNoise', {'Vector': node(tree, 'TexCoord', {})['Object'], 'Scale': size, 'Detail': 4.0})['Fac']
        normal = node(tree, 'Bump', {'Height': height, 'Strength': dents, 'Distance': 0.004})['Normal']
        glass = node(tree, 'BsdfGlass', {'Color': (*clear, 1), 'Roughness': 0.0, 'IOR': bend, 'Normal': normal})
        tree.links.new(glass['BSDF'], out.inputs['Surface'])
    else:
        tree.links.new(node(tree, 'BsdfTransparent', {})['BSDF'], out.inputs['Surface'])
    tree.links.new(node(tree, 'Emission', {'Color': (*colour, 1), 'Strength': light})['Emission'], out.inputs['Volume'])
    return made


def bubble_paint():
    """Small bubbles inside a cell: one sees only their edges."""
    made = bpy.data.materials.new('bubble')
    tree = made.node_tree
    tree.nodes.clear()
    out = tree.nodes.new('ShaderNodeOutputMaterial')
    edge = node(tree, 'Math', {0: node(tree, 'LayerWeight', {'Blend': 0.5})['Facing'], 1: 3.0}, operation='POWER')['Value']
    shine = node(tree, 'Emission', {'Color': node(tree, 'Attribute', {}, attribute_name='glow')['Color']})['Emission']
    clear = node(tree, 'BsdfTransparent', {})['BSDF']
    tree.links.new(node(tree, 'MixShader', {0: edge, 1: clear, 2: shine})['Shader'], out.inputs['Surface'])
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
    cells = np.column_stack([dice.normal(0, 0.35, count), dice.normal(0, 0.016, count), dice.normal(-0.2, 0.22, count),
                             dice.uniform(0.070, 0.106, count)])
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
        depth = dice.normal(0.028, 0.084) if not far else dice.choice((-1, 1), p=(0.35, 0.65)) * dice.uniform(0.35, 1.54)
        new = np.array((dice.uniform(-1.08, 1.08), depth, dice.uniform(-0.56, 0.19), dice.uniform(0.066, 0.112)))
        gaps = [np.linalg.norm(new[:3] - other[:3]) / (new[3] + other[3]) for other in made]
        flat = [np.hypot(new[0] - other[0], new[2] - other[2]) / (new[3] + other[3]) for other in made]
        if min(gaps) > 0.93 and min(flat) > 0.55 and flat[0] > 1.5 and new[2] + new[3] * (1 + 0.7 * abs(depth)) < 0.24:
            made.append(new)
    return np.array(made)


def bent(cells):
    """Bends the flat colony into a shallow cone with the sick cell at its tip, which one then sees from the sides too.

    The further a cell is from the sick one, the further back it stands. Cells that touch keep touching.
    """
    size = cells[:, None, 3] + cells[None, :, 3]
    far = np.linalg.norm(cells[:, None, :3] - cells[None, :, :3], axis=2)
    touch = (far > 0) & (far < 0.95 * size)
    cells[:, 1] = 0.45 * far[0] - 0.05
    for _ in range(300):
        apart = cells[:, None, :3] - cells[None, :, :3]
        gap = np.linalg.norm(apart, axis=2) + np.eye(len(cells))
        cells[:, :3] += ((0.2 * touch * (0.88 * size / gap - 1))[..., None] * apart).sum(axis=1)
    return cells


CELLS = loose(colony(COLONY), COUNT)
CELLS[-1, 2] -= 0.12  # it hung behind the words in a low window
CELLS[:COLONY] = bent(CELLS[:COLONY])
MIDDLES, RADII = CELLS[:, :3], CELLS[:, 3]
LUMPS = dice.normal(0, 1.9, (COUNT, 9, 3)), dice.uniform(0, 6.3, (COUNT, 9)), dice.uniform(0.3, 1, (COUNT, 9)) * 0.016


def reach(k, ways):
    """How far cell `k` goes in each direction: round and a little uneven, flat where it presses on another one."""
    waves, starts, sizes = (part[k] for part in LUMPS)
    far = RADII[k] * (1 + (np.sin(ways @ waves.T + starts) * sizes).sum(axis=1))
    total = far ** -16.0
    for j in range(COUNT):
        apart = MIDDLES[j] - MIDDLES[k]
        gap = np.linalg.norm(apart)
        if j != k and gap < 1.12 * (RADII[j] + RADII[k]):
            wall = (gap ** 2 + RADII[k] ** 2 - RADII[j] ** 2) / (2 * gap) - 0.0012
            total += (np.clip(ways @ apart / gap, 0, 1) / wall) ** 16
    return total ** (-1 / 16)


# grains and bubbles: which cell they are in, in which direction from its middle, how far out, how big and how bright
BODY, CORE, BUBBLES = 420, 420, 6
KIND = np.tile(np.repeat((0, 1, 2), (BODY, CORE, BUBBLES)), COUNT)  # 0 in the body, 1 in the nucleus, 2 a bubble
OWNER = np.repeat(np.arange(COUNT), BODY + CORE + BUBBLES)
MANY = len(OWNER)

ROUND, FACES = ball(40)
FORMS = [reach(k, ROUND) for k in range(COUNT)]
ROOM = np.array([form.min() for form in FORMS])
KERNEL = np.minimum(0.50 * RADII * dice.uniform(0.82, 1.18, COUNT), 0.68 * ROOM)  # the size of each nucleus
OFF = dice.normal(size=(COUNT, 3))
OFF *= (np.minimum(0.33 * RADII, 0.95 * ROOM - 1.1 * KERNEL) * dice.uniform(0.3, 1, COUNT) / np.linalg.norm(OFF, axis=1))[:, None]

WAY = dice.normal(size=(MANY, 3))
WAY /= np.linalg.norm(WAY, axis=1, keepdims=True)
SIZE = 0.00085 * dice.lognormal(0, 0.42, MANY)
SIZE[KIND == 2] = RADII[OWNER[KIND == 2]] * dice.uniform(0.05, 0.16, COUNT * BUBBLES)
OUT = np.choose(KIND, (0.94 - 0.42 * dice.random(MANY) ** 1.6, dice.random(MANY) ** (1 / 3) * 0.92, 0.90 - SIZE / RADII[OWNER]))
SHINE = np.choose(KIND, (0.125, 0.088, 0.20)) * dice.lognormal(0, np.choose(KIND, (1.1, 1.1, 0.5)))
WARM = dice.uniform(0.6, 3.2, MANY)[:, None] ** (0, 1, 0)

FAR = np.where(KIND == 1, 0.95 * KERNEL[OWNER], np.concatenate([reach(k, WAY[OWNER == k]) for k in range(COUNT)]))
SPOTS = MIDDLES[OWNER] + (KIND == 1)[:, None] * OFF[OWNER] + WAY * (OUT * FAR)[:, None]

# The red has come into the next cell where the two touch.
TOUCH = MIDDLES[CAUGHT] + (MIDDLES[0] - MIDDLES[CAUGHT]) * RADII[CAUGHT] / (RADII[CAUGHT] + RADII[0])
AWAY = np.linalg.norm(SPOTS - TOUCH, axis=1) / RADII[CAUGHT]
ILL = np.select((OWNER == 0, OWNER == CAUGHT), (1, np.clip(1.06 - 1.43 * AWAY, 0, 1)))[:, None]
COLOURS = np.column_stack([SHINE[:, None] * ((1 - ILL) * PALE + ILL * RED * WARM * 6), np.ones(MANY)])


def swarm(name, material, which):
    """Many small balls, each with its own size and colour. They are points, because meshes take three times as long."""
    made = bpy.data.pointclouds.new(name)
    made.resize(int(which.sum()))
    for key, kind, field, values in (('position', 'FLOAT_VECTOR', 'vector', SPOTS), ('radius', 'FLOAT', 'value', SIZE),
                                     ('glow', 'FLOAT_COLOR', 'color', COLOURS)):
        put_in = made.attributes.get(key) or made.attributes.new(key, kind, 'POINT')
        put_in.data.foreach_set(field, values[which].astype('f').ravel())
    put(name, made, material)


def build(which):
    """These cells, each with its nucleus, grains and bubbles."""
    for k in which:
        waves, starts, sizes = (part[k] for part in LUMPS)
        heart = KERNEL[k] * (1 + 1.7 * (np.sin(1.2 * ROUND @ waves.T - starts) * sizes).sum(axis=1))
        outer, inner = sick if k == 0 else healthy
        shape('cell', MIDDLES[k] + ROUND * FORMS[k][:, None], FACES, outer)
        shape('nucleus', MIDDLES[k] + OFF[k] + ROUND * heart[:, None], FACES, inner)
    here = np.isin(OWNER, which)
    swarm('grains', grain, here & (KIND != 2))
    swarm('bubbles', bubble, here & (KIND == 2))


def lens_glow(strength):
    """A lens spreads a little of the light around everything that is bright."""
    tree = scene.compositing_node_group = bpy.data.node_groups.new('lens', 'CompositorNodeTree')
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    taken, glare, out = (tree.nodes.new(kind) for kind in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput'))
    for key, value in {'Type': 'Bloom', 'Quality': 'High', 'Threshold': 0.12, 'Smoothness': 0.6, 'Strength': strength,
                       'Size': 0.35}.items():
        glare.inputs[key].default_value = value
    tree.links.new(taken.outputs['Image'], glare.inputs['Image'])
    tree.links.new(glare.outputs['Image'], out.inputs['Image'])


start()
scene = bpy.context.scene
scene.cycles.max_bounces = scene.cycles.transmission_bounces = scene.cycles.transparent_max_bounces = 40
ring(1.56)
lens_glow(0.25)

# An outer skin swallows a fifth of the light. If it did not, cells one behind the other would turn white and hide the sick one.
DIM = (0.79, 0.80, 0.81)
healthy = skin('skin', PALE, 0.125, 1.085, 0.45, 16.0, DIM), skin('nucleus', PALE, 0.175, 1.038, 1.0, 70.0)
sick = skin('sick skin', RED, 0.275, 1.085, 0.45, 16.0, DIM), skin('sick nucleus', RED, 0.75, 1.038, 1.0, 70.0)
grain, bubble = grain_paint(), bubble_paint()

build(range(COLONY))
# Inside the sick cell the light lies in layers, strongest in the middle. The next cell has a little of it.
for middle, size, share in ((MIDDLES[0] + 0.7 * OFF[0], RADII[0], 1.0),
                            ((TOUCH + MIDDLES[CAUGHT] + 0.7 * OFF[CAUGHT]) / 2, RADII[CAUGHT] / 2, 0.37)):
    for large, strong in ((0.84, 0.35), (0.66, 0.65), (0.48, 1.19), (0.30, 1.88)):
        shape('ember', middle + ROUND * size * large, FACES, skin('ember', RED, strong * share))

turned = turntable(at=(MIDDLE, 0))
build(range(COLONY, COUNT))  # not on the table, so these stay where they are

camera((MIDDLE, 0, 0), 1.0, up=0, fill=0.94, low=0, lens=500, fstop=1.0)
shoot(turned, part=0.43)
