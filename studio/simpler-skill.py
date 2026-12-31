"""simpler: three pagers on the counter of a restaurant. The top one is calling, its red light runs once around the rim."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

LAMPS = 20
TOP, DISH, FOOT = 21, 2.4, 2.0  # millimetres: the height of the rim, the dish in the top, the foot that stands in the next dish


def turned(name, outline, material, parent=None, sides=256):
    """A turned ring: an outline of (radius, height), spun around the z axis."""
    count = len(outline)
    turns = [(math.cos(a), math.sin(a)) for a in (2 * math.pi * n / sides for n in range(sides))]
    points = [(r * x, r * y, z) for x, y in turns for r, z in outline]
    faces = [(s * count + i, (s + 1) % sides * count + i, (s + 1) % sides * count + (i + 1) % count, s * count + (i + 1) % count)
             for s in range(sides) for i in range(count)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    thing = put(name, mesh, material, parent)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    return finish(thing)


def node(tree, kind, out=0, **given):
    """Adds a shader node and returns one of its outputs. An input is a value or the output of another node."""
    made = tree.nodes.new('ShaderNode' + kind)
    for key, value in given.items():
        if hasattr(made, key):
            setattr(made, key, value)
            continue
        socket = made.inputs[int(key[1:]) if key[1:].isdigit() else key.replace('_', ' ')]
        if isinstance(value, bpy.types.NodeSocket):
            tree.links.new(value, socket)
        else:
            socket.default_value = value
    return made.outputs[out]


def let_through(material, colour):
    """The rays of the lamps go straight through this material and take its colour."""
    tree = material.node_tree
    whole = tree.nodes['Principled BSDF'].outputs['BSDF']
    clear = node(tree, 'BsdfTransparent', Color=(*colour, 1))
    mix = node(tree, 'MixShader', i0=node(tree, 'LightPath', 'Is Shadow Ray'), i1=whole, i2=clear)
    tree.links.new(mix, tree.nodes['Material Output'].inputs['Surface'])


def scratch(material, much):
    """Straight fine scratches on what lies flat, as a thing gets that is stacked every evening. They only show in the shine."""
    tree = material.node_tree
    rough = tree.nodes['Principled BSDF'].inputs['Roughness']
    place = node(tree, 'NewGeometry', 'Position')
    flat = node(tree, 'SeparateXYZ', 'Z', Vector=node(tree, 'NewGeometry', 'Normal'))
    much = node(tree, 'MapRange', Value=flat, From_Min=0.8, From_Max=0.97, To_Max=much)
    for turn, wide in ((0.4, 3000), (1.7, 3800)):
        lie = node(tree, 'Mapping', vector_type='TEXTURE', Vector=place, Rotation=(0, 0, turn), Scale=(1 / 60, 1 / wide, 1))
        line = node(tree, 'MapRange', Value=node(tree, 'TexNoise', Vector=lie, Scale=1, Detail=1), From_Min=0.73, From_Max=0.77, To_Max=much)
        tree.links.new(node(tree, 'Math', operation='ADD', i0=rough.links[0].from_socket, i1=line), rough)


def lamp(name):
    """Red plastic with a chip in it, hottest where one looks straight at it. Returns the material and its switch."""
    made = paint(name, (0.16, 0.006, 0.005), 0.12, Emission_Color=(1.0, 0.02, 0.006, 1))
    tree = made.node_tree
    straight = node(tree, 'Math', operation='SUBTRACT', i0=1, i1=node(tree, 'LayerWeight', 'Facing'))
    core = node(tree, 'Math', operation='POWER', i0=straight, i1=40)
    light = node(tree, 'Math', operation='MULTIPLY_ADD', i0=core, i1=0, i2=0)
    tree.links.new(light, tree.nodes['Principled BSDF'].inputs['Emission Strength'])
    return made, light.node.inputs


start()
SIZE = 0.13
room(SIZE)
studio_light(SIZE)

glass = paint('smoked', (0.39, 0.35, 0.36), 0.05, grain=0.03, scale=60, Transmission_Weight=1.0, IOR=1.43)
let_through(glass, (0.92, 0.45, 0.45))
black = paint('black', (0.026, 0.026, 0.028), 0.36, grain=0.10, scale=2600)
shiny = paint('shiny', (0.016, 0.016, 0.018), 0.16)
rubber = paint('rubber', (0.055, 0.055, 0.057), 0.85, grain=0.12, scale=1800)
board = paint('board', (0.17, 0.16, 0.16), 0.9, Specular_IOR_Level=0.1)
scratch(glass, 0.16)
scratch(black, 0.2)
gold = paint('gold', (0.86, 0.62, 0.30), 0.28, 1.0, grain=0.08, scale=3000)
dark = lamp('dark')

lamps = []


def pager(lit):
    """One pager, lying on its foot. The foot reaches below the height 0."""
    whole = handle('pager')
    turned('shell', rounded([
        (0.01, -FOOT, 0), (16, -FOOT, 0.6), (16.8, 0, 0.3), (47.6, 0, 2.5), (48.4, 6, 0.3), (46.6, 6, 0), (46.6, 2, 0), (0.01, 2, 0)]), black, whole)
    turned('rubber edge', rounded([(46, 0.8, 0), (50.4, 0.8, 1.2), (50.4, 6.2, 1.2), (46, 6.2, 0)]), rubber, whole)
    cover = turned('cover', rounded([
        (27.2, TOP, 0.5), (49, TOP, 4.5), (49, 6.5, 0.35), (47, 6.5, 0.35), (47, 19, 3), (27.2, 19, 0.2)], 10), glass, whole)
    cover.visible_diffuse = False  # or the small bright lamps leave specks on the floor
    cap = turned('cap', rounded([
        (0.01, TOP - DISH, 0), (25.6, TOP - DISH, 1.2), (26.1, TOP, 0.4), (27.0, TOP, 0.3), (27.0, 6, 0), (0.01, 6, 0)]), black, whole)
    for x, y in ((0, 0), *arc((0, 0), 3.6, 0, 300, 5)):  # the buzzer sounds through these holes
        hole = drum('hole', 0.9 * MM, 6 * MM, (x * MM, (y + 9) * MM, (TOP - DISH) * MM), parent=whole, sides=32)
        cut = cap.modifiers.new('hole', 'BOOLEAN')
        cut.operation, cut.object, cut.solver, hole.hide_render = 'DIFFERENCE', hole, 'EXACT', True
    turned('board', rounded([(24, 13.6, 0), (43.5, 13.6, 0.2), (43.5, 12.2, 0.2), (24, 12.2, 0)]), board, whole)
    for n in range(LAMPS):
        a = 2 * math.pi * (n + 0.5) / LAMPS
        red, switch = lamp(f'lamp {n}') if lit else dark
        dome = [(0.01, 0), (2.9, 0), (2.9, 0.8), (2.5, 0.8), *arc((0, 1.6), 2.5, 0, 89.8, 16)]
        light = turned('lamp', [(r * MM, z * MM) for r, z in dome], red, whole, 48)
        light.location = (38.5 * MM * math.cos(a), 38.5 * MM * math.sin(a), 13.6 * MM)
        if lit:
            lamps.append((a, switch))
    seat = handle('contacts', (0, -14.5 * MM, (TOP - DISH + 0.1) * MM))
    seat.parent = whole
    ends = [(9.6 + x, y) for x, y in arc((0, 0), 2.8, -90, 90)] + [(x - 9.6, y) for x, y in arc((0, 0), 2.8, 90, 270)]
    insert = slab('insert', [(x * MM, y * MM) for x, y in ends], 1.2 * MM, shiny, seat, bevel=0.3 * MM)
    insert.rotation_euler = (0, 0, 0)
    for n in range(4):
        drum('contact', 1.4 * MM, 1.6 * MM, ((n - 1.5) * 5 * MM, 0, 0.1 * MM), gold, seat, bevel=0.25 * MM, sides=64)
    return whole


low, middle, high = pager(False), pager(False), pager(True)
low.location, low.rotation_euler.z = (0, 0, FOOT * MM), 2.1
middle.location, middle.rotation_euler.z = (6 * MM, 5 * MM, (FOOT + TOP) * MM), 0.5

# The top one has slid 20 mm. Its foot has climbed on the rim there, so it comes to rest at 2.6 degrees.
turn = handle('turn', (6 * MM, 5 * MM, (FOOT + 2 * TOP) * MM))
turn.rotation_euler.z = math.radians(135)
lean = handle('lean', (20 * MM, 0, 1.91 * MM))
lean.rotation_euler.y, lean.parent = math.radians(-2.6), turn
high.rotation_euler.z, high.parent = math.radians(-135 - 35 + 10), lean


def pose(t):
    """The light runs round against the turn, twice. In the still picture its head is in front."""
    head = -math.pi / 2 - 2 * math.tau * t
    for a, (_, hot, plain) in lamps:
        behind = (a - head) % math.tau / math.tau  # 0 at the head, 1 all the way round
        power = max(0.0, 1 - behind / 0.7) ** 0.6
        hot.default_value, plain.default_value = 300 * power, 7.5 * power


camera((-0.006, 0.004, 0.030), 0.1, side=-28, up=55, fill=0.5)
shoot(turntable(pose, at=(-0.003, 0.0095)), exposure=-0.5, part=0.6)
