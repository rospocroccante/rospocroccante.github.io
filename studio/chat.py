"""Chat server: a small network switch from the nineties. One socket speaks, and the others get it one by one."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

WIDE, DEEP, LOW, TOP = 138, 88, 4, 36  # the case in millimetres: its width and depth, and the heights of its underside and top
PITCH, FLOOR, LAMP = 14, 10.9, 27.2  # from socket to socket, the height of a socket's floor and that of the lamps
USED = (0, 2, 3, 6)  # sockets with a cable, in the order in which the message comes in
SPOTS = [(n - 3.5) * PITCH for n in range(8)]


def lying(points, steps=20):
    """The curve of a cable: the points only pull at it, so it has no kinks."""
    points = [points[0]] * 2 + points + [points[-1]] * 2
    out = []
    for four in zip(points, points[1:], points[2:], points[3:]):
        for t in (n / steps for n in range(steps)):
            pull = (1 - t) ** 3, 3 * t ** 3 - 6 * t * t + 4, -3 * t ** 3 + 3 * t * t + 3 * t + 1, t ** 3
            out.append(tuple(sum(p * v for p, v in zip(pull, line)) / 6 for line in zip(*four)))
    return out


def as_mesh(thing):
    """Turns a curve into a mesh, so that holes can be cut in it."""
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.convert(target='MESH')
    return bpy.context.object


def cut(thing, *tools):
    """Takes the shape of each tool out of the thing."""
    for tool in tools:
        tool.hide_render = True
        less = thing.modifiers.new('cut', 'BOOLEAN')
        less.operation, less.object, less.solver = 'DIFFERENCE', tool, 'EXACT'
    return thing


def flat(thing):
    """Keeps the large faces flat to the light after a cut."""
    thing.modifiers.new('flat', 'WEIGHTED_NORMAL').keep_sharp = True
    return thing


def across(name, outline, width, material, bevel=0.0):
    """A shape drawn from the side, as (depth, height), and pulled out over a width."""
    thing = slab(name, outline, width, material, bevel=bevel)
    thing.rotation_euler = (math.pi / 2, 0, math.pi / 2)
    return thing


def clear(name, tint, roughness):
    """Clear plastic that lets the light of the lamps through."""
    made = paint(name, tint, roughness, Transmission_Weight=0.88, IOR=1.5)
    tree = made.node_tree
    path, through, mix = (tree.nodes.new('ShaderNode' + kind) for kind in ('LightPath', 'BsdfTransparent', 'MixShader'))
    through.inputs['Color'].default_value = (0.86, 0.88, 0.87, 1)
    tree.links.new(path.outputs['Is Shadow Ray'], mix.inputs['Fac'])
    tree.links.new(tree.nodes['Principled BSDF'].outputs['BSDF'], mix.inputs[1])
    tree.links.new(through.outputs['BSDF'], mix.inputs[2])
    tree.links.new(mix.outputs['Shader'], tree.nodes['Material Output'].inputs['Surface'])
    return made


start()
SIZE = 0.17
room(SIZE)
studio_light(SIZE)

sheet = paint('painted sheet', rgb('#a4a29a'), 0.45, grain=0.1, scale=900)
bump = sheet.node_tree.nodes['Bump'].inputs  # sprayed paint is never quite flat
bump['Strength'].default_value, bump['Distance'].default_value = 1.0, 0.25 * MM
beige = paint('beige plastic', rgb('#aeaa9d'), 0.42, grain=0.08, scale=1800)
black = paint('black plastic', (0.018, 0.018, 0.019), 0.38, grain=0.06, scale=900)
rubber = paint('rubber', (0.025, 0.025, 0.026), 0.8)
gold = paint('gold', (0.90, 0.66, 0.30), 0.22, 1.0)
steel = paint('steel', (0.62, 0.61, 0.58), 0.3, 1.0, grain=0.05, scale=900)
jacket = paint('cable', rgb('#86888a'), 0.4, grain=0.06, scale=700)
plastic = clear('clear plastic', (0.95, 0.97, 0.96), 0.05)
WIRES = [paint(f'wire {n}', rgb(code), 0.4) for n, code in
         enumerate(('#e9d3bd', '#e06a1c', '#cfe3cf', '#2356b5', '#cdd8ee', '#2b8a45', '#dccdbf', '#6d4326'))]

# The case: a folded hood of sheet metal with air slots, on four feet.
MIDDLE = (0, (DEEP / 2 + 15) * MM, (TOP + LOW) / 2 * MM)
hood = block('hood', ((WIDE - 1) * MM, DEEP * MM, (TOP - LOW - 1) * MM), MIDDLE, sheet, bevel=1.2 * MM)
hollow = block('hollow', ((WIDE - 3) * MM, (DEEP - 2) * MM, (TOP - LOW - 3) * MM), MIDDLE)
slots = []
for n in range(9):
    slot = slab('slot', [(x * MM, z * MM) for x, z in arc((0, 7), 1.2, 0, 180, 10) + arc((0, -7), 1.2, 180, 360, 10)], 10 * MM)
    slot.location, slot.rotation_euler = (-WIDE / 2 * MM, (46 + 5.2 * n) * MM, 21 * MM), (math.pi / 2, 0, math.pi / 2)
    slots.append(as_mesh(slot))
flat(finish(cut(hood, hollow, *slots), bevel=0.2 * MM, segments=2))
block('inside', ((WIDE - 20) * MM, (DEEP - 20) * MM, 16 * MM), MIDDLE, black)
for x in (-1, 1):
    for y in (24, DEEP + 4):
        drum('foot', 5.5 * MM, (LOW + 1) * MM, (x * 56 * MM, y * MM, (LOW + 1) / 2 * MM), rubber, bevel=0.8 * MM)
for y in (24, 38):  # screws in the side
    head = drum('screw', 3 * MM, 1.6 * MM, (-WIDE / 2 * MM, y * MM, 10.5 * MM), steel, bevel=0.7 * MM, axis='X')
    for high, deep in ((0.7, 3.4), (3.4, 0.7)):
        groove = block('groove', (1.4 * MM, deep * MM, high * MM), ((-WIDE / 2 - 0.8) * MM, y * MM, 10.5 * MM))
        cut(head, groove)

# The front: a moulded frame, rounded above and below, with the sockets and the lamps in it.
side = rounded([(0, LOW - 0.4, 6.5), (0, TOP + 0.4, 6.5), (15.6, TOP + 0.4, 3), (15.6, LOW - 0.4, 3)])
front = as_mesh(across('front', side, (WIDE + 1) * MM, beige, bevel=2 * MM))
window = block('window', ((8 * PITCH + 2.2) * MM, 40 * MM, 13.2 * MM), (0, 0, (FLOOR + 5) * MM))
holes = [drum('hole', 1.75 * MM, 30 * MM, (x * MM, 0, LAMP * MM), axis='Y', sides=48) for x in SPOTS]
flat(finish(cut(front, window, *holes), bevel=0.3 * MM, segments=3))

# The sockets: one black block with eight openings, and eight springs in each.
OPENING = [(-5.95, 0), (5.95, 0), (5.95, 7), (3.1, 7), (3.1, 8.6), (1.9, 8.6), (1.9, 10), (-1.9, 10), (-1.9, 8.6), (-3.1, 8.6), (-3.1, 7), (-5.95, 7)]
w, h = 4 * PITCH + 0.8, 6.3
sockets = slab('sockets', [(x * MM, z * MM) for x, z in ((-w, -h), (w, -h), (w, h), (-w, h))], 14 * MM, black, bevel=0.25 * MM)
for x in SPOTS:
    opening = sockets.data.splines.new('POLY')
    opening.points.add(len(OPENING) - 1)
    for point, (a, b) in zip(opening.points, OPENING):
        point.co = ((x + a) * MM, (b - 5) * MM, 0, 1)
    opening.use_cyclic_u = True
sockets.location = (0, 7.5 * MM, (FLOOR + 5) * MM)
block('back', (2 * w * MM, 1 * MM, 2 * h * MM), (0, 15 * MM, (FLOOR + 5) * MM), black)
for n, x in enumerate(SPOTS):
    if n not in USED:
        for k in range(8):
            a = x + (k - 3.5) * 1.02
            tube('spring', [(a * MM, y * MM, (FLOOR + z) * MM) for y, z in ((2.2, 0.1), (3.0, 0.9), (13, 4.4))], 0.22 * MM, gold)

lamps = []
for n, x in enumerate(SPOTS):
    glow = paint(f'lamp {n}', (0.05, 0.20, 0.07), 0.25, Emission_Color=(0.05, 1.0, 0.16, 1))
    tree = glow.node_tree  # a lamp is brightest where one looks straight into it
    edge, middle, power = (tree.nodes.new('ShaderNode' + kind) for kind in ('LayerWeight', 'MapRange', 'Math'))
    middle.inputs['To Min'].default_value, middle.inputs['To Max'].default_value = 1.0, 0.12
    power.operation = 'MULTIPLY'
    tree.links.new(edge.outputs['Facing'], middle.inputs['Value'])
    tree.links.new(middle.outputs['Result'], power.inputs[0])
    tree.links.new(power.outputs['Value'], tree.nodes['Principled BSDF'].inputs['Emission Strength'])
    drum('lamp', 1.6 * MM, 6 * MM, (x * MM, 1.5 * MM, LAMP * MM), glow, axis='Y', bevel=1.45 * MM, sides=64)
    lamps.append(power.inputs[1])


def cable(x, floor):
    """A clear plug in the socket at `x`, and its cable, which sinks to the floor and goes on through the points in `floor`."""
    axis = FLOOR + 3.5
    block('plug', (11.6 * MM, 22 * MM, 6.6 * MM), (x * MM, -1.5 * MM, axis * MM), plastic, bevel=0.45 * MM)
    lever = [(9, 3.3, 0), (9, 4.3, 0.4), (-1, 6.0, 1), (-9.5, 8.0, 0.4), (-9.6, 7.1, 0.3), (-1, 5.0, 1), (7, 3.3, 0)]
    lever = across('lever', rounded([(y, axis + z, c) for y, z, c in lever]), 4.4 * MM, plastic, bevel=0.3 * MM)
    lever.location.x = x * MM
    for k, wire in enumerate(WIRES):
        near, far = x + (k - 3.5) * 0.55, x + (k - 3.5) * 1.02
        way = [(near, -6.5, axis), (far, -3.4, axis + 0.6), (far, 9, axis + 0.6)]
        tube('wire', [(a * MM, b * MM, c * MM) for a, b, c in way], 0.46 * MM, wire, rounds=8)
    way = [(x, -7, axis), (x, -14, axis), (x, -24, axis), (x, -40, axis - 5), (x, -56, 2.95)]
    way += [(a, b, 2.95) for a, b in floor]
    line = tube('cable', [(a * MM, b * MM, max(c, 2.95) * MM) for a, b, c in lying(way)], 2.9 * MM, jacket)
    for n, point in enumerate(line.data.splines[0].points):  # the twisted pairs show through the jacket
        point.radius = 1 + 0.012 * math.sin(n * 0.9 + x)


cable(SPOTS[0], [(-50, -68), (-60, -112), (-98, -162), (-150, -215), (-178, -290), (-215, -400), (-235, -520)])
cable(SPOTS[2], [(-21, -68), (-20, -112), (-46, -166), (-104, -226), (-132, -300), (-172, -400), (-200, -520)])
cable(SPOTS[3], [(-6, -70), (4, -118), (-4, -178), (-56, -242), (-96, -312), (-130, -404), (-160, -520)])
cable(SPOTS[6], [(36, -68), (52, -116), (58, -182), (20, -256), (-45, -326), (-88, -412), (-120, -520)])


def pose(t):
    """The first socket speaks. Its message comes in at the others, one after the other."""
    for power in lamps:
        power.default_value = 0
    for n, socket in enumerate(USED):
        lamps[socket].default_value = 14 * min(1, max(0, (t - (0.29 * n - 0.12)) / 0.12))


camera((-0.01, 0.012, 0.0), SIZE, side=-27, up=23, fill=0.68, fstop=12)
shoot(pose, exposure=-0.45)
