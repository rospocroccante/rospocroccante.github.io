"""workbench: a steel cabinet with small drawers, which is how a dictionary keeps its words.

Measures are millimetres. The cabinet is 232 wide, 150 deep and 273 high, and a drawer is 100 x 57 x 140. Every drawer
holds parts of one kind, and Blender's physics pours them in.
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

start()
SIZE = 0.30
room(SIZE)
studio_light(SIZE)
random.seed(7)

WIDE, HIGH, FOOT = 232, 268, 5
FRAME, POST, RAIL = 10, 8, 3.6
ROWS, DEEP, WALL = 4, 140, 1.8          # the last two are a drawer's
CELL_WIDE = (WIDE - 2 * FRAME - POST) / 2
CELL_HIGH = (HIGH - 2 * FRAME - (ROWS - 1) * RAIL) / ROWS


def feed(tree, node, *inputs, **more):
    """Fills the inputs of a node by order or by name. Each one is a value, or another node and one of its outputs."""
    for name, given in [*enumerate(inputs), *more.items()]:
        if hasattr(node, str(name)):
            setattr(node, name, given)
            continue
        socket = node.inputs[name if isinstance(name, int) else name.replace('_', ' ')]
        if isinstance(given, tuple) and isinstance(given[0], bpy.types.Node):
            tree.links.new(given[0].outputs[given[1]], socket)
        else:
            socket.default_value = given
    return node


def add(tree, kind, *inputs, **more):
    return feed(tree, tree.nodes.new('ShaderNode' + kind), *inputs, **more)


def hammered(name, colour):
    """Hammered enamel with shallow dimples of two millimetres. It has chipped off the steel where `wear` is high."""
    made = paint(name, colour, 0.3, Coat_Weight=0.5, Coat_Roughness=0.1)
    tree = made.node_tree
    at = add(tree, 'TexCoord'), 'Object'

    # Spot welds: a round dent near both ends of every rail, on the outside of the sheet.
    pitch, first = CELL_HIGH + RAIL, FOOT + FRAME - RAIL / 2
    side = add(tree, 'SeparateXYZ', at)
    deep = add(tree, 'Math', (side, 'Y'), operation='ABSOLUTE')
    deep = add(tree, 'Math', (deep, 0), 58, operation='SUBTRACT')
    up = add(tree, 'Math', (side, 'Z'), first, operation='SUBTRACT')
    up = add(tree, 'Math', (up, 0), pitch / 2, -pitch / 2, operation='WRAP')
    far = add(tree, 'VectorMath', (add(tree, 'CombineXYZ', (deep, 0), (up, 0)), 0), operation='LENGTH')
    dent = add(tree, 'MapRange', Value=(far, 'Value'), From_Min=1.8, From_Max=4.0, interpolation_type='SMOOTHSTEP')

    # The dimples are cells, pushed about so that no two are alike.
    wobble = add(tree, 'TexNoise', Vector=at, Scale=0.25)
    moved = add(tree, 'MixRGB', 1.0, at, (wobble, 'Color'), blend_type='ADD')
    cells = add(tree, 'TexVoronoi', feature='SMOOTH_F1', Vector=(moved, 0), Scale=0.45, Smoothness=0.3)

    # Chips: large patches decide where the paint has gone, finer noise makes their borders ragged.
    wear = add(tree, 'Attribute', attribute_name='wear')
    patches, ragged = (add(tree, 'TexNoise', Vector=at, Scale=scale) for scale in (0.045, 0.5))
    gone = add(tree, 'Math', (patches, 'Fac'), 4.0, (wear, 'Fac'), operation='MULTIPLY_ADD')
    gone = add(tree, 'Math', (ragged, 'Fac'), 0.8, (gone, 0), operation='MULTIPLY_ADD')
    bare = add(tree, 'MapRange', Value=(gone, 0), From_Min=3.59, From_Max=3.61)
    border = add(tree, 'MapRange', Value=(gone, 0), From_Min=3.55, From_Max=3.585, To_Min=1.0, To_Max=0.35)

    tone = add(tree, 'MapRange', Value=(cells, 'Distance'), From_Min=0.1, From_Max=0.65, To_Min=1.05, To_Max=0.9)
    shade = add(tree, 'Math', (tone, 0), (border, 0), operation='MULTIPLY')
    enamel = add(tree, 'MixRGB', 1.0, (*colour, 1), (shade, 0), blend_type='MULTIPLY')
    seen = add(tree, 'MixRGB', (bare, 0), (enamel, 0), (0.42, 0.42, 0.41, 1))
    shine = add(tree, 'MapRange', Value=(bare, 0), To_Min=0.3, To_Max=0.42)

    dented = add(tree, 'Bump', Strength=0.8, Distance=0.0008, Height=(dent, 0))
    dimpled = add(tree, 'Bump', Strength=0.4, Distance=0.0006, Height=(cells, 'Distance'), Normal=(dented, 0))
    chipped = add(tree, 'Bump', invert=True, Strength=0.6, Distance=0.0002, Height=(bare, 0), Normal=(dimpled, 0))
    feed(tree, tree.nodes['Principled BSDF'], Base_Color=(seen, 0), Metallic=(bare, 0), Roughness=(shine, 0),
         Normal=(chipped, 0), Coat_Normal=(dimpled, 0))
    return made


def smoked(name, clear, milk):
    """Smoked plastic in thin walls, so that nothing behind it looks bent. Each surface lets the share `clear` of the light
    through and scatters the share `milk`."""
    made = paint(name, (0.62, 0.64, 0.65), 0.4)
    tree = made.node_tree
    through = add(tree, 'BsdfTransparent', (clear, clear * 1.01, clear * 1.015, 1))
    body = add(tree, 'MixShader', milk, (through, 0), (tree.nodes['Principled BSDF'], 0))
    gloss = add(tree, 'Math', (add(tree, 'Fresnel', 1.59), 0), (add(tree, 'NewGeometry'), 'Backfacing'), operation='SUBTRACT')
    whole = add(tree, 'MixShader', (gloss, 0), (body, 0), (add(tree, 'BsdfAnisotropic', Roughness=0.12), 0))
    feed(tree, tree.nodes['Material Output'], Surface=(whole, 0))
    return made


green = hammered('green', (0.190, 0.232, 0.200))
pane, edge = smoked('pane', 0.93, 0.025), smoked('edge', 0.4, 0.02)
dark = paint('dark', (0.018, 0.018, 0.019), 0.6)
steel = paint('steel', (0.56, 0.56, 0.55), 0.32, 1.0, grain=0.08, scale=0.6)
wire = paint('wire', (0.60, 0.60, 0.59), 0.26, 1.0, grain=0.05, scale=0.6)
brass = paint('brass', (0.72, 0.50, 0.21), 0.34, 1.0, grain=0.08, scale=0.6)
copper = paint('copper', (0.80, 0.36, 0.23), 0.34, 1.0, grain=0.08, scale=0.6)
black = paint('black', (0.10, 0.10, 0.105), 0.36, 1.0, grain=0.08, scale=0.6)
red = paint('red', (0.50, 0.050, 0.032), 0.6, grain=0.1, scale=0.8)
blue = paint('blue', (0.012, 0.10, 0.46), 0.38, grain=0.05, scale=0.6)
white = paint('white', (0.74, 0.73, 0.69), 0.42, grain=0.05, scale=0.6)

cabinet = handle('cabinet')
cabinet.scale, cabinet.rotation_euler.z = (0.001, 0.001, 0.001), math.radians(-28)


def skin(name, rings, material, parent, caps=(True, True), bevel=0.0):
    """A surface over rings of points. A fourth number in a point is the wear of the paint there."""
    n, mesh = len(rings[0]), bpy.data.meshes.new(name)
    faces = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(rings) - 1) for k in range(n)]
    faces += [tuple(range(n))[::-1]] if caps[0] else []
    faces += [tuple(range((len(rings) - 1) * n, len(rings) * n))] if caps[1] else []
    points = [point for ring in rings for point in ring]
    mesh.from_pydata([point[:3] for point in points], [], faces)
    mesh.attributes.new('wear', 'FLOAT', 'POINT').data.foreach_set('value', [point[3] if len(point) > 3 else 0 for point in points])
    return finish(put(name, mesh, material, parent), bevel, 2)


def outline(wide, high, radius, near=(5, 18)):
    """A rectangle with round corners, counterclockwise. Points on the corners get a 1, the extra ones `near` them a 0."""
    x, y, points = wide / 2 - radius, high / 2 - radius, []
    for cx, cy, a in ((x, -y, 270), (x, y, 0), (-x, y, 90), (-x, -y, 180)):
        turn = math.radians(a)
        points += [(cx + radius * math.cos(turn) + d * math.sin(turn), cy + radius * math.sin(turn) - d * math.cos(turn), 0) for d in reversed(near)]
        points += [(px, py, 1) for px, py in arc((cx, cy), radius, a, a + 90, 8)]
        turn += math.pi / 2
        points += [(cx + radius * math.cos(turn) - d * math.sin(turn), cy + radius * math.sin(turn) + d * math.cos(turn), 0) for d in near]
    return points


def shell():
    """One sheet folded round four corners. At the front it turns inwards, to a frame round the drawers. Below it is a dark base."""
    path = [(7, 75, 0), (1.2, 75, 0.35), (0, 74.4, 0.6), (0, 71, 0), (0, -66, 0), (0, -71.5, 0.3), (0, -72.6, 0.8), (0.75, -74.3, 1), (2.4, -75, 0.8), (3.6, -75, 0.2),
            (FRAME - 1.8, -75, 0.2), (FRAME - 0.5, -74.5, 0.9), (FRAME, -73.2, 0.6), (FRAME, -66, 0), (FRAME, -40, 0)]
    rings = []
    for inset, y, wear in path:
        points = outline(WIDE - 2 * inset, HIGH - 2 * inset, max(5 - inset, 0.8))
        rings.append([(x, y, FOOT + HIGH / 2 + z, wear + 0.25 * corner * wear) for x, z, corner in points])
    skin('shell', rings, green, cabinet, caps=(True, False))
    block('base', (WIDE - 16, 134, FOOT + 1), (0, 0, FOOT / 2 + 0.5), dark, cabinet)


def grid():
    """The wall between the columns and the shelves that the drawers slide on, all with a folded front edge."""
    middle, high = FOOT + HIGH / 2, HIGH / 2 - FRAME + 1
    nose = [(69, -1), (-72, -1), (-73.2, -0.7), (-73.6, 0), (-73.2, 0.7), (-72, 1), (69, 1)]
    skin('post', [[(x * POST / 2, y - 0.6, middle + z) for y, x in nose] for z in (-high, high)], green, cabinet)
    for side in (-1, 1):
        x = side * (POST + CELL_WIDE) / 2
        for row in range(1, ROWS):
            z = FOOT + FRAME + row * (CELL_HIGH + RAIL) - RAIL / 2
            ends = x - CELL_WIDE / 2 - 1, x + CELL_WIDE / 2 + 1
            skin('rail', [[(end, y, z - up * RAIL / 2) for y, up in nose] for end in ends], green, cabinet)
    block('back', (WIDE - 8, 1, HIGH - 8), (0, 70, middle), green, cabinet)


def drawer(column, row):
    """A tray with straight walls. The top of its front is folded out and down, to pull it by. Rows count from the top."""
    wide, top, front = CELL_WIDE - 2, CELL_HIGH - 2, -DEEP / 2
    path = [(2.4, 0), (0.7, 0.7), (0, 2.4), (0, top - 1.6), (0, top - 0.4), (0.4, top), (WALL - 0.4, top), (WALL, top - 0.4), (WALL, top - 1.6),
            (WALL, WALL + 1), (WALL + 1, WALL)]
    tray = skin('drawer', [[(x, y, z) for x, y, corner in outline(wide - 2 * inset, DEEP - 2 * inset, max(3 - inset, 0.8), near=(0.6,))]
                           for inset, z in path], pane, cabinet)
    bend, foot = (front - 6.4, top - 2.6), (front - 9 + WALL / 2, top - 8)
    fold = [(front + 1, top), *arc(bend, 2.6, 90, 180, 8), *arc(foot, WALL / 2, 180, 360, 8),
            *reversed(arc(bend, 2.6 - WALL, 90, 180, 8)), (front + 1, top - WALL)]
    grip = skin('grip', [[(x, y, z + 0.03) for y, z in fold] for x in (1.5 - wide / 2, wide / 2 - 1.5)], pane, tray)
    for thing in (tray, grip):          # along its edges the plastic looks darker, except where the front becomes the grip
        thing.data.materials.append(edge)
        for face in thing.data.polygons:
            x, y, z = face.center
            slant, rim = max(map(abs, face.normal)) < 0.995, z > top - 1.6 and y > front + WALL
            face.material_index = int(slant and z < top - 1.6 or rim) if thing is tray else int(z < foot[1] or len(face.vertices) > 4)
    tray.location = (2 * column - 1) * (POST + CELL_WIDE) / 2, -3, FOOT + FRAME + (ROWS - 1 - row) * (CELL_HIGH + RAIL) + 0.1
    return tray


def aside(thing):
    """Takes a part out of the picture. Copies of it go in."""
    bpy.context.collection.objects.unlink(thing)
    return thing


def turned(name, profile, material, sides=48):
    """A part from the lathe. Radius and height may depend on the angle, as they do in a hexagon."""
    value = lambda number, a: number(a) if callable(number) else number
    turns = [2 * math.pi * k / sides for k in range(sides)]
    rings = [[(value(r, a) * math.cos(a), value(r, a) * math.sin(a), value(z, a)) for a in turns] for r, z in profile]
    hollow = profile[0] == profile[-1]
    return aside(skin(name, rings, material, None, caps=(not hollow, not hollow)))


def hexagon(across, z, up):
    """The outline of a nut at one end: the corners are turned down a little. `up` is 1 at the top and -1 at the bottom."""
    radius = lambda a: across / 2 / math.cos((a + math.pi / 6) % (math.pi / 3) - math.pi / 6)
    return radius, lambda a: z - up * max(radius(a) - across * 0.485, 0) * 0.577


def nut(across, high, bore, material):
    top, low = hexagon(across, high / 2, 1), hexagon(across, -high / 2, -1)
    thread = [(bore + 0.5 * (k % 2), high / 2 - 0.8 - k * 0.75) for k in range(int((high - 1.6) / 0.75) + 1)]
    return turned('nut', [low, top, (across * 0.485, high / 2), (bore + 0.8, high / 2), *thread,
                          (bore + 0.8, -high / 2), (across * 0.485, -high / 2), low], material)


def washer(outer, bore, thick, material):
    ring = [(outer - 0.3, -thick / 2), (outer, -thick / 2 + 0.3), (outer, thick / 2 - 0.3), (outer - 0.3, thick / 2),
            (bore, thick / 2), (bore, -thick / 2)]
    return turned('washer', [*ring, ring[0]], material)


def bolt(across, wide, long, material):
    head, low = across * 0.4, -long / 2
    thread = [(wide / 2 - 0.35 * (k % 2), low + 0.6 + k * 0.6) for k in range(int((long - head) / 0.6) - 1)]
    return turned('bolt', [(wide / 2 - 0.6, low), *thread, (wide / 2, long / 2 - head), (across * 0.485, long / 2 - head),
                           hexagon(across, long / 2 - head, -1), hexagon(across, long / 2, 1), (across * 0.485, long / 2)], material)


def screw(wide, long, material):
    """A screw with a round head and a hexagonal hole for the key."""
    top, neck, head = (long + wide) / 2, (long - wide) / 2, wide * 0.83
    thread = [(wide / 2 - 0.35 * (k % 2), 0.6 - top + k * 0.6) for k in range(int(long / 0.6) - 1)]
    return turned('screw', [(wide / 2 - 0.6, -top), *thread, (wide / 2, neck), (head, neck), (head, top - 0.5), (head - 0.5, top),
                            hexagon(wide * 0.83, top, 0), hexagon(wide * 0.83, top - wide / 2, 0)], material)


def twist_cap(material):
    """A cap that is twisted onto two wires: a hollow cone with ribs."""
    ribs = lambda radius: lambda a: radius + 0.5 * math.cos(12 * a)
    return turned('cap', [(5, -4), (5.6, -11.6), (6.2, -12), (7.3, -12), (7.7, -11.5), (7.7, -7), (7.1, -6.4), (ribs(6.8), -5.6),
                          (ribs(4.9), 8.5), (4.7, 10.4), (3.7, 11.7), (2, 12)], material)


def spring(thick, radius, turns, pitch, material, sides=32, around=8):
    """Bent wire. The first and the last turn lie against the next one."""
    rings, high = [], thick * 2 + pitch * (turns - 2)
    for k in range(turns * sides + 1):
        a, turn = 2 * math.pi * k / sides, k / sides
        up = thick * min(turn, 1) + pitch * min(max(turn - 1, 0), turns - 2) + thick * max(turn - turns + 1, 0) - high / 2
        section = [(radius + thick / 2 * math.cos(b), up - thick / 2 * math.sin(b)) for b in (2 * math.pi * j / around for j in range(around))]
        rings.append([(r * math.cos(a), r * math.sin(a), z) for r, z in section])
    return aside(skin('spring', rings, material, None))


def settle(parts, walls, frames, steps):
    """Lets parts fall until they lie still. Both lists hold pairs: a thing, and the shape that the physics takes it for."""
    scene = bpy.context.scene
    bpy.ops.rigidbody.world_add()
    world = scene.rigidbody_world
    world.collection = bpy.data.collections.new('bodies')
    world.substeps_per_frame, world.solver_iterations, scene.gravity = steps, 40, (0, 0, -3000)
    for kind, things in (('ACTIVE', parts), ('PASSIVE', walls)):
        for thing, shape in things:
            world.collection.objects.link(thing)
            body = thing.rigid_body
            body.type, body.collision_shape, body.use_margin, body.collision_margin = kind, shape, True, 0.02
            body.friction, body.linear_damping, body.angular_damping = 1.0, 0.95, 0.95
    for frame in range(1, frames):
        scene.frame_set(frame)
    places = [(part, part.matrix_world.copy()) for part, shape in parts]
    bpy.ops.rigidbody.world_remove()
    for part, place in places:
        part.matrix_world = place


def pour(heaps):
    """Pours loose parts into drawers. `heaps` lists a drawer, a part, a number, where they fall and how far back they may roll."""
    parts, walls, homes = [], [], {}
    half = CELL_WIDE / 2 - 1 - WALL
    for n, (tray, part, count, middle, back) in enumerate(heaps):
        front = WALL - DEEP / 2 + (3 if back > 0 else 0.3)          # in the full drawer a gap shows between the heap and the front
        x, y, long = n * 200, (front + back) / 2, back - front
        walls += [block('wall', size, at) for size, at in (          # five thick boxes stand in for the thin drawer
            ((2 * half + 40, long + 40, 20), (x, y, WALL - 10)), ((20, long + 40, 900), (x - half - 10, y, 450)),
            ((20, long + 40, 900), (x + half + 10, y, 450)), ((2 * half, 20, 900), (x, front - 10, 450)), ((2 * half, 20, 900), (x, back + 10, 450)))]
        for k in range(count):
            a = 2 * math.pi * (k / 3 + random.random() / 6)
            one = part.copy()
            bpy.context.collection.objects.link(one)
            one.location = x + 13 * math.cos(a), middle + 13 * math.sin(a), 24 + 17 * (k // 3)
            one.rotation_euler = [random.uniform(0, 2 * math.pi) for _ in range(3)]
            parts.append((one, {'washer': 'CYLINDER', 'spring': 'CYLINDER'}.get(part.name, 'CONVEX_HULL')))
            homes[one] = tray, x
    settle(parts, [(wall, 'BOX') for wall in walls], 80, 16)
    for wall in walls:
        bpy.data.objects.remove(wall)
    for part, (tray, x) in homes.items():
        if max((part.matrix_world @ point.co).z for point in part.data.vertices) > CELL_HIGH - 2:          # it would not slide in
            bpy.data.objects.remove(part)
        else:
            part.parent, part.location.x = tray, part.location.x - x


shell()
grid()
drawers = {(column, row): drawer(column, row) for column in (0, 1) for row in range(ROWS)}
near, far = (-32, -8), (-14, DEEP / 2 - WALL)          # behind the closed fronts the parts fill the near half, which is all one sees
pour([(drawers[place], part, count, *room_) for place, part, count, room_ in (
    ((0, 0), screw(6, 24, black), 66, near), ((1, 0), washer(10, 5.2, 1.8, copper), 90, near),
    ((0, 1), washer(5.5, 2.6, 15, white), 84, near), ((1, 1), spring(1.4, 5, 8, 4, wire), 40, near),
    ((0, 3), nut(17, 8.4, 4.6, brass), 122, far), ((1, 2), washer(9.5, 4.5, 2.4, red), 62, near),
    ((0, 2), bolt(13, 8, 30, steel), 33, near), ((1, 3), twist_cap(blue), 37, near))])
drawers[0, 3].location.y = -65.5  # the one with the brass nuts is open

camera((0, 0, 0.131), SIZE, up=15, fill=0.58)
shoot(turntable(), part=0.55)
