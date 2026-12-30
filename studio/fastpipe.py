"""fastpipe: the f of its logo, as a plumber builds it. Two iron castings in blue powder coat, bolted together over a gasket."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

# All in millimetres. The logo is 120 units high and one unit is 2 mm here. The middle line of the pipe goes up, round the bend and out.
RISE, BEND, OUT = 120, 52, 60
LONG = RISE + BEND * math.pi / 2 + OUT
PIPE, BORE, FLANGE, CROSS = 24, 18.5, 40, 56  # radii: outside, inside, the flanges at both ends, the pair that crosses the f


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


def middle(way):
    """A place on the middle line of the pipe, and the direction in which the line runs there."""
    turn = min(max(way / MM - RISE, 0) / BEND, math.pi / 2)
    past = max(way / MM - RISE - BEND * math.pi / 2, 0)
    x, z = BEND - BEND * math.cos(turn) + past, min(way / MM, RISE) + BEND * math.sin(turn)
    return Vector((x, 0, z)) * MM, Vector((math.sin(turn), 0, math.cos(turn)))


def skin(way, radius, angle):
    """A point `radius` away from the middle line. Seen from the open end, the angle goes round the pipe."""
    place, along = middle(way)
    return place + radius * (math.cos(angle) * Vector((along.z, 0, -along.x)) + math.sin(angle) * Vector((0, 1, 0)))


def turned(name, outline, material, parent=None, bent=False, sides=192):
    """A turned piece: a closed outline of (way, radius) around the z axis, or around the middle line of the pipe if `bent`."""
    long = []
    for (way, radius), (on, wide) in zip(outline, outline[1:] + outline[:1]):  # short steps, so that it can follow the bend
        steps = max(1, math.ceil(abs(on - way) / (2.5 * MM))) if bent else 1
        long += [(way + (on - way) * n / steps, radius + (wide - radius) * n / steps) for n in range(steps)]
    points, count = [], len(long)
    for a in (2 * math.pi * n / sides for n in range(sides)):
        points += [skin(way, radius, a) if bent else (radius * math.cos(a), radius * math.sin(a), way) for way, radius in long]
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
    return thing


def seat(way, parent):
    """A handle on the middle line of the pipe, with its z axis along the line."""
    place, along = middle(way * MM)
    thing = handle('seat', place)
    thing.rotation_euler, thing.parent = along.to_track_quat('Z', 'Y').to_euler(), parent
    return thing


def cut(thing, tool, how='DIFFERENCE'):
    """Cuts the shape of the tool out of the thing for good. The new faces get the material of the tool."""
    bpy.context.view_layer.update()
    less = thing.modifiers.new('cut', 'BOOLEAN')
    less.operation, less.object, less.solver, less.material_mode = how, tool, 'EXACT', 'TRANSFER'
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.modifier_apply(modifier='cut')
    bpy.data.objects.remove(tool)


def ring(count, radius, shift=0.0):
    """Places at equal distances on a circle."""
    return [(radius * MM * math.cos(a), radius * MM * math.sin(a), 0) for a in (2 * math.pi * (n + shift) / count for n in range(count))]


def coated(name, seam, chips):
    """Blue powder coat on cast iron. The sand of the mould shows through it, and so does the seam where its two halves met.

    `seam` is the direction of that seam in degrees. `chips` are the places where the coat has come off: way, radius, angle and size.
    """
    blue, iron = rgb('#0f4fd0'), (0.30, 0.295, 0.29)
    made = paint(name, blue, 0.38, Coat_Roughness=0.16)
    tree, whole = made.node_tree, made.node_tree.nodes['Principled BSDF'].inputs
    place = node(tree, 'TexCoord', 'Object')
    sand = node(tree, 'TexNoise', Vector=place, Scale=850, Detail=3)
    lumps = node(tree, 'TexNoise', Vector=place, Scale=60, Detail=2)
    beside = node(tree, 'VectorMath', 'Value', operation='DOT_PRODUCT', i0=place, i1=(-math.sin(math.radians(seam)), math.cos(math.radians(seam)), 0))
    ridge = node(tree, 'MapRange', Value=node(tree, 'Math', operation='ABSOLUTE', i0=beside),
                 From_Min=1.0 * MM, From_Max=0.2 * MM, interpolation_type='SMOOTHSTEP')
    ridge = node(tree, 'Math', operation='MULTIPLY', i0=ridge, i1=node(tree, 'MapRange', Value=lumps, From_Min=0.35, From_Max=0.6, To_Min=0.3))
    ragged = place
    for scale, push in ((330, 0.005), (1300, 0.0016)):  # a chip has corners, so its outline is bent twice
        off = node(tree, 'VectorMath', operation='SUBTRACT', i0=node(tree, 'TexVoronoi', 'Color', Vector=place, Scale=scale), i1=(0.5, 0.5, 0.5))
        ragged = node(tree, 'VectorMath', operation='MULTIPLY_ADD', i0=off, i1=(push, push, push), i2=ragged)
    bare = 0.0
    for way, radius, angle, size in chips:
        far = node(tree, 'VectorMath', 'Value', operation='DISTANCE', i0=ragged, i1=skin(way * MM, radius * MM, math.radians(angle)))
        bare = node(tree, 'Math', operation='MAXIMUM', i0=bare, i1=node(tree, 'MapRange', Value=far, From_Min=size * MM, From_Max=(size - 0.15) * MM))
    height = node(tree, 'Math', operation='MULTIPLY_ADD', i0=sand, i1=0.00016, i2=node(tree, 'Math', operation='MULTIPLY', i0=lumps, i1=0.0007))
    height = node(tree, 'Math', operation='MULTIPLY_ADD', i0=ridge, i1=0.0004, i2=height)
    height = node(tree, 'Math', operation='MULTIPLY_ADD', i0=bare, i1=-0.0002, i2=height)
    tree.links.new(node(tree, 'Bump', Height=height, Strength=1, Distance=1), whole['Normal'])
    tree.links.new(node(tree, 'Mix', 'Result', data_type='RGBA', Factor=bare, A=(*blue, 1), B=(*iron, 1)), whole['Base Color'])
    for socket, coat, metal in (('Metallic', 0, 0.7), ('Roughness', 0.38, 0.55), ('Coat Weight', 0.45, 0)):
        tree.links.new(node(tree, 'MapRange', Value=bare, To_Min=coat, To_Max=metal), whole[socket])
    return made


def lathe(name, colour, roughness, deep):
    """Turned steel: rings around the z axis, `deep` metres deep, and the light lies on it in a fan."""
    made = paint(name, colour, roughness, 1.0, Anisotropic=0.6)
    tree, whole = made.node_tree, made.node_tree.nodes['Principled BSDF'].inputs
    flat = node(tree, 'VectorMath', operation='MULTIPLY', i0=node(tree, 'TexCoord', 'Object'), i1=(1, 1, 0))
    out = node(tree, 'CombineXYZ', X=node(tree, 'VectorMath', 'Value', operation='LENGTH', i0=flat))
    rings = node(tree, 'TexNoise', Vector=out, Scale=1000, Detail=2)
    tree.links.new(node(tree, 'Bump', Height=rings, Strength=1, Distance=deep), whole['Normal'])
    tree.links.new(node(tree, 'Tangent', direction_type='RADIAL', axis='Z'), whole['Tangent'])
    return made


start()
SIZE = 0.21
room(SIZE)
studio_light(SIZE)

steel = lathe('turned steel', (0.50, 0.495, 0.49), 0.30, 0.00005)
zinc = paint('zinc', (0.66, 0.66, 0.64), 0.30, 1.0, grain=0.08, scale=900)
iron = paint('iron', (0.10, 0.095, 0.09), 0.75, 0.4, grain=0.15, scale=700)
rubber = paint('rubber', (0.028, 0.028, 0.03), 0.75, grain=0.10, scale=900)

f = handle('f')

# The straight piece below and the bend above. Each has a flange at both ends, with a hollow corner where it meets the pipe.
FACE, GASKET = 1.0, 2.4
CROSS_AT = 94.2  # the middle of the gasket
low, high = CROSS_AT - GASKET / 2 - FACE, CROSS_AT + GASKET / 2 + FACE
spool = turned('spool', rounded([
    (0, BORE, 0.5), (0, FLANGE, 1.5), (13, FLANGE, 1.5), (13, PIPE, 6),
    (low - 12, PIPE, 6), (low - 12, CROSS, 1.5), (low, CROSS, 1.0), (low, BORE, 0)]),
    coated('coat below', -52, [
        (0, 40, -58, 2.6), (13, 40, -96, 1.8), (13, 40, -20, 2.2), (low - 12, 56, -74, 2.8), (low - 12, 56, -120, 1.6)]), f, bent=True)
elbow = turned('elbow', rounded([
    (high, BORE, 0), (high, CROSS, 1.0), (high + 12, CROSS, 1.5), (high + 12, PIPE, 6), (LONG - 19, PIPE, 6), (LONG - 19, FLANGE, 1.5),
    (LONG - FACE, FLANGE, 1.0), (LONG - FACE, BORE, 0)]),
    coated('coat above', 0, [
        (high + 12, 56, -103, 3.0), (high + 12, 56, -96, 1.2), (high + 12, 56, -30, 2.0),
        (LONG - FACE, 40, -112, 2.4), (LONG - 19, 40, -78, 1.8)]), f, bent=True)

# The flange faces are turned bare, so that the gasket seals.
for way in (low, high - FACE):
    finish(turned('face', rounded([(0, BORE, 0), (0, CROSS - 0.8, 0.2), (FACE, CROSS - 0.8, 0.2), (FACE, BORE, 0)]), steel, seat(way, f)))
finish(turned('gasket', rounded([(0, BORE, 0), (0, CROSS + 0.5, 0.6), (GASKET, CROSS + 0.5, 0.6), (GASKET, BORE, 0)]),
              rubber, seat(CROSS_AT - GASKET / 2, f)))
mouth = seat(LONG - FACE, f)
face = turned('face', rounded([
    (0, BORE, 0), (0, FLANGE - 0.6, 0.2), (FACE, FLANGE - 0.6, 0.2), (FACE, 27, 0), (FACE + 1.6, 27, 0.4), (FACE + 1.6, BORE, 0.6)]), steel, mouth)

# Nothing is bolted to the two ends, so their holes are empty.
for x, y, _ in ring(6, 33.2, 0.5):
    for thing, at in ((spool, seat(6, f)), (elbow, seat(LONG - 10, f)), (face, mouth)):
        cut(thing, drum('drill', 3.7 * MM, 30 * MM, (x, y, 0), iron, at, sides=48))
for thing in (spool, elbow, face):
    finish(thing)


def hexagon(name, across, tall):
    """A nut or the head of a bolt: six flat sides, and its corners are turned off."""
    corner = across / math.sqrt(3)
    thing = turned(name, rounded([(0, 0.01, 0), (0, corner, 0), (tall, corner, 0), (tall, 0.01, 0)]), zinc, sides=6)
    edge = 0.12 * across
    cut(thing, turned('turning', rounded([
        (0, 0.01, 0), (0, 0.47 * across, 0), (edge, 0.62 * across, 0), (tall - edge, 0.62 * across, 0), (tall, 0.47 * across, 0), (tall, 0.01, 0)]),
        zinc), 'INTERSECT')
    return thing


# Eight bolts hold the two pieces together: head and washer below, washer, nut and a bit of thread above.
dice = random.Random(8)
nut, head = hexagon('nut', 13, 6.5), hexagon('head', 13, 5.3)
teeth = [point for n in range(4) for point in ((6.6 + 1.25 * n, 3.4, 0), (7.2 + 1.25 * n, 4.0, 0))]
thread = turned('thread', rounded([(0, 0.01, 0), (0, 3.4, 0), *teeth, (11.6, 3.3, 0.3), (11.6, 0.01, 0)]), zinc, sides=48)
for x, y, _ in ring(8, 43, 0.25):
    for way, over in ((high + 12, 1), (low - 12, -1)):
        bolt = handle('bolt', (x, y, 0))
        bolt.parent = seat(way, f)
        bolt.rotation_euler = (0 if over > 0 else math.pi, 0, dice.uniform(0, 6.3))
        drum('washer', 8 * MM, 1.6 * MM, (0, 0, 0.8 * MM), zinc, bolt, bevel=0.3 * MM, sides=64)
        for part, up in ((nut, 1.6), (thread, 1.6 + dice.uniform(-1, 0.2))) if over > 0 else ((head, 1.6),):
            piece = finish(put(part.name, part.data, None, bolt), 0.15 * MM if part is not thread else 0)
            piece.location.z = up * MM
for part in (nut, head, thread):
    part.hide_render = True


def pose(t):
    """It turns on its foot. The open end comes to the front."""
    f.rotation_euler.z = math.radians(2 - 56 * t)


camera((0.024, 0, 0.105), SIZE, up=13, fill=0.6)
shoot(pose)
