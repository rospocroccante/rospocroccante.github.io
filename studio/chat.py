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
    """Turns a curve, or a part with everything cut out of it, into a plain mesh."""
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


def slot(x, y, turn=0.0):
    """The shape of an air slot, to cut it out of the sheet that stands at (x, y)."""
    line = arc((0, 7), 1.2, 0, 180, 10) + arc((0, -7), 1.2, 180, 360, 10)
    thing = slab('slot', [(a * MM, b * MM) for a, b in line], 10 * MM)
    thing.location, thing.rotation_euler.z = (x * MM, y * MM, 21 * MM), turn
    return as_mesh(thing)


def screw(x, y, z, turn=0.0):
    """The head of a screw with a cross in it. It looks to the left, unless it is turned."""
    whole = handle('screw', (x * MM, y * MM, z * MM))
    whole.rotation_euler.z = turn
    head = drum('head', 3 * MM, 1.6 * MM, (0, 0, 0), steel, whole, bevel=0.7 * MM, axis='X')
    cross = [block('groove', (1.4 * MM, a * MM, b * MM), (-0.8 * MM, 0, 0), parent=whole) for a, b in ((3.4, 0.7), (0.7, 3.4))]
    as_mesh(cut(head, *cross))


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
white = paint('label', (0.75, 0.75, 0.73), 0.5)
plastic = clear('clear plastic', (0.95, 0.97, 0.96), 0.05)
WIRES = [paint(f'wire {n}', rgb(code), 0.4) for n, code in
         enumerate(('#e9d3bd', '#e06a1c', '#cfe3cf', '#2356b5', '#cdd8ee', '#2b8a45', '#dccdbf', '#6d4326'))]

# The case: a folded hood of sheet metal with air slots, on four feet. It is open behind.
MIDDLE = (0, (DEEP / 2 + 15) * MM, (TOP + LOW) / 2 * MM)
hood = block('hood', ((WIDE - 1) * MM, DEEP * MM, (TOP - LOW - 1) * MM), MIDDLE, sheet, bevel=1.2 * MM)
hollow = block('hollow', ((WIDE - 3) * MM, DEEP * MM, (TOP - LOW - 3) * MM), (0, (DEEP / 2 + 16) * MM, MIDDLE[2]))
slots = [slot(side * WIDE / 2, 46 + 5.2 * n, math.pi / 2) for side in (-1, 1) for n in range(9)]
as_mesh(flat(finish(cut(hood, hollow, *slots), bevel=0.2 * MM, segments=2)))
block('inside', ((WIDE - 20) * MM, (DEEP - 20) * MM, 16 * MM), MIDDLE, black)
for side in (-1, 1):
    for y in (24, DEEP + 4):
        drum('foot', 5.5 * MM, (LOW + 1) * MM, (side * 56 * MM, y * MM, (LOW + 1) / 2 * MM), rubber, bevel=0.8 * MM)
    for y in (24, 38):
        screw(side * WIDE / 2, y, 10.5, (side + 1) * math.pi / 2)

# The back: a plate inside the rim of the hood, with more slots, a round socket for the power and a label.
BACK, JACK = DEEP + 14.2, -45
plate = block('plate', ((WIDE - 3.6) * MM, 1 * MM, (TOP - LOW - 3.6) * MM), (0, (BACK - 0.5) * MM, MIDDLE[2]), sheet)
jack = drum('jack', 5.5 * MM, 3 * MM, (JACK * MM, BACK * MM, 20 * MM), black, bevel=0.6 * MM, axis='Y')
hole = drum('hole', 3.2 * MM, 10 * MM, (JACK * MM, BACK * MM, 20 * MM), axis='Y', sides=64)
drum('pin', 1.1 * MM, 8 * MM, (JACK * MM, (BACK - 3) * MM, 20 * MM), steel, bevel=0.4 * MM, axis='Y', sides=48)
as_mesh(cut(jack, hole))
as_mesh(flat(finish(cut(plate, hole, *(slot(5.2 * n, BACK) for n in range(-4, 5))), bevel=0.2 * MM, segments=2)))
for side in (-1, 1):
    screw(side * 62, BACK, 20, -math.pi / 2)
block('label', (32 * MM, 0.1 * MM, 16 * MM), (41 * MM, BACK * MM, 20 * MM), white)
words = bpy.data.curves.new('words', 'FONT')
words.body, words.size = '8 PORT SWITCH\n10BASE-T\n7.5 V DC  1 A', 3.4 * MM
words = put('words', words, black)
words.location, words.rotation_euler = (55 * MM, (BACK + 0.1) * MM, 23.6 * MM), (math.pi / 2, 0, math.pi)

# The front: a moulded frame, rounded above and below, with the sockets and the lamps in it.
side = rounded([(0, LOW - 0.4, 6.5), (0, TOP + 0.4, 6.5), (15.6, TOP + 0.4, 3), (15.6, LOW - 0.4, 3)])
front = as_mesh(across('front', side, (WIDE + 1) * MM, beige, bevel=2 * MM))
window = block('window', ((8 * PITCH + 2.2) * MM, 40 * MM, 13.2 * MM), (0, 0, (FLOOR + 5) * MM))
holes = [drum('hole', 1.75 * MM, 30 * MM, (x * MM, 0, LAMP * MM), axis='Y', sides=48) for x in SPOTS]
as_mesh(flat(finish(cut(front, window, *holes), bevel=0.3 * MM, segments=3)))

# The sockets: one black block with eight openings, and eight springs in each.
OPENING = [(-5.95, 0), (5.95, 0), (5.95, 7), (3.1, 7), (3.1, 8.6), (1.9, 8.6), (1.9, 10),
           (-1.9, 10), (-1.9, 8.6), (-3.1, 8.6), (-3.1, 7), (-5.95, 7)]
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
    power.inputs[1].default_value = 0
    drum('lamp', 1.6 * MM, 6 * MM, (x * MM, 1.5 * MM, LAMP * MM), glow, axis='Y', bevel=1.45 * MM, sides=64)
    lamps.append(power.inputs[1])


def plug(place, turn=0.0):
    """A clear plug on the end of a cable, which is at `place`. Without a turn it points into a socket."""
    whole = handle('plug', [c * MM for c in place])
    whole.rotation_euler.z = turn
    block('body', (11.6 * MM, 22 * MM, 6.6 * MM), (0, 5.5 * MM, 0), plastic, whole, bevel=0.45 * MM)
    lever = [(16, 3.3, 0), (16, 4.3, 0.4), (6, 6.0, 1), (-2.5, 8.0, 0.4), (-2.6, 7.1, 0.3), (6, 5.0, 1), (14, 3.3, 0)]
    across('lever', rounded(lever), 4.4 * MM, plastic, bevel=0.3 * MM).parent = whole
    for k, wire in enumerate(WIRES):
        near, far = (k - 3.5) * 0.55, (k - 3.5) * 1.02
        way = [(near, 0.5, 0), (far, 3.6, 0.6), (far, 16, 0.6)]
        tube('wire', [(a * MM, b * MM, c * MM) for a, b, c in way], 0.46 * MM, wire, whole, rounds=8)
        block('contact', (0.36 * MM, 3.4 * MM, 2.8 * MM), (far * MM, 13.6 * MM, -2.0 * MM), gold, whole)


def cable(x, floor):
    """A cable with two plugs. It leaves the socket at `x`, sinks to the floor and goes on there through the points in `floor`."""
    axis, low = FLOOR + 3.5, 2.95
    way = [(x, -7, axis), (x, -14, axis), (x, -24, axis), (x, -40, axis - 5), (x, -56, low)]
    way += [(a, b, low) for a, b in floor[:-1]] + [(*floor[-1], 3.3)]
    line = tube('cable', [(a * MM, b * MM, c * MM) for a, b, c in lying(way)], 2.9 * MM, jacket)
    for n, point in enumerate(line.data.splines[0].points):  # the twisted pairs show through the jacket
        point.radius = 1 + 0.012 * math.sin(n * 0.9 + x)
    plug(way[0])
    (a, b, _), (c, d, _) = way[-2:]
    plug(way[-1], math.atan2(d - b, c - a) - math.pi / 2)


# In the still picture the far plugs lie just below its edge.
cable(SPOTS[0], [(-50, -68), (-60, -112), (-85, -149), (-105, -170), (-142, -165)])
cable(SPOTS[2], [(-21, -68), (-20, -112), (-41, -158), (-59, -190), (-83, -194), (-95, -188)])
cable(SPOTS[3], [(-6, -70), (4, -118), (-2, -167), (-15, -201), (-40, -213), (-56, -209)])
cable(SPOTS[6], [(36, -68), (52, -116), (47, -165), (24, -199), (-4, -219), (-47, -228), (-85, -210), (-121, -185)])


def pose(t):
    """The first socket speaks, and its message comes in at the others one after the other. Twice in a turn."""
    for n, socket in enumerate(USED):
        wave = math.cos(math.radians(720 * t + 14 - 54 * n))
        lamps[socket].default_value = 14 * min(1, max(0, 0.5 + 2.5 * wave))


camera((-0.01, 0.012, 0.0), SIZE, side=-27, up=23, fill=0.68, low=0.1, fstop=12)
shoot(turntable(pose, at=(0, 0.032)), exposure=-0.45, part=1.0)  # the cables reach to both sides of the picture
