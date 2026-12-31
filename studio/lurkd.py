"""lurkd: its logo as a sign from a workshop. Lacquered wood, a steel plate as the eyelid, a glass eye that follows the pointer."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

UNIT = 1.1 * MM  # the logo is 120 units wide, the bubble 12 cm high
THICK, HIGH = 25 * MM, 22 * MM  # the board, and how high the tip of the bubble hangs over the floor
ROD = 70  # where the rod stands, in units of the logo
LIME, INK = rgb('#b2ec2c'), rgb('#161c18')


def flat(points):
    """From the logo, where y goes down, to the studio, with the middle of the eyelid in the origin."""
    return [((x - 60) * UNIT, (52 - y) * UNIT) for x, y in points]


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


def turned(name, outline, material, parent=None, sides=128):
    """A turned piece: an open outline of (radius, height), spun around the z axis."""
    count = len(outline)
    turns = [(math.cos(a), math.sin(a)) for a in (2 * math.pi * n / sides for n in range(sides))]
    points = [(r * x, r * y, z) for x, y in turns for r, z in outline]
    faces = [(s * count + i, (s + 1) % sides * count + i, (s + 1) % sides * count + i + 1, s * count + i + 1)
             for s in range(sides) for i in range(count - 1)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    return finish(put(name, mesh, material, parent))


def as_mesh(thing):
    """Turns a curve into a mesh, so that holes can be cut in it."""
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.convert(target='MESH')
    return bpy.context.object


def cut(thing, tool):
    """Takes the shape of the tool out of the thing. The new faces get the paint of the tool."""
    less = thing.modifiers.new('cut', 'BOOLEAN')
    less.operation, less.object, less.solver, less.material_mode = 'DIFFERENCE', tool, 'EXACT', 'TRANSFER'
    tool.hide_render = True
    return thing


def lacquer(name, colour):
    """Paint on wood. The pores of the wood still show in it, and it has not run quite even."""
    made = paint(name, colour, 0.4, Coat_Weight=1.0, Coat_Roughness=0.06)
    tree, whole = made.node_tree, made.node_tree.nodes['Principled BSDF'].inputs
    place = node(tree, 'TexCoord', 'Object')
    bent = node(tree, 'VectorMath', operation='MULTIPLY_ADD',
                i0=node(tree, 'TexNoise', 'Color', Vector=place, Scale=14, Detail=0), i1=(0, 0.012, 0.012), i2=place)
    years = node(tree, 'TexNoise', Vector=node(tree, 'Mapping', Vector=bent, Scale=(5, 170, 170)), Scale=1, Detail=1)
    pores = node(tree, 'TexNoise', Vector=node(tree, 'Mapping', Vector=bent, Scale=(75, 2300, 2300)), Scale=1, Detail=1)
    pores = node(tree, 'MapRange', Value=pores, From_Min=0.60, From_Max=0.70,
                 To_Max=node(tree, 'MapRange', Value=years, From_Min=0.40, From_Max=0.62))
    tree.links.new(node(tree, 'Bump', Height=pores, Strength=1, Distance=-0.00005), whole['Normal'])
    peel = node(tree, 'Bump', Height=node(tree, 'TexNoise', Vector=place, Scale=700, Detail=1), Strength=1, Distance=0.000010)
    run = node(tree, 'Bump', Height=node(tree, 'TexNoise', Vector=place, Scale=70, Detail=1), Strength=1, Distance=0.00022, Normal=peel)
    tree.links.new(node(tree, 'Bump', Height=pores, Strength=1, Distance=-0.000012, Normal=run), whole['Coat Normal'])
    much = node(tree, 'Math', operation='MULTIPLY', i0=pores, i1=0.22)
    tree.links.new(node(tree, 'Mix', 'Result', data_type='RGBA', Factor=much,
                        A=(*colour, 1), B=(*(c * 0.45 for c in colour), 1)), whole['Base Color'])
    return made


def lathe(name, colour, roughness):
    """Turned steel: fine rings around the z axis, and the light lies on it in a fan."""
    made = paint(name, colour, roughness, 1.0, Anisotropic=0.65)
    tree, whole = made.node_tree, made.node_tree.nodes['Principled BSDF'].inputs
    flat = node(tree, 'VectorMath', operation='MULTIPLY', i0=node(tree, 'TexCoord', 'Object'), i1=(1, 1, 0))
    out = node(tree, 'CombineXYZ', X=node(tree, 'VectorMath', 'Value', operation='LENGTH', i0=flat))
    rings = node(tree, 'TexNoise', Vector=out, Scale=2600, Detail=3)
    tree.links.new(node(tree, 'Bump', Height=rings, Strength=1, Distance=0.000012), whole['Normal'])
    tree.links.new(node(tree, 'Tangent', direction_type='RADIAL', axis='Z'), whole['Tangent'])
    return made


def iris():
    """The painted half ball inside the glass, seen along its z axis: pupil, fibres, a darker ring, and black where the iris ends."""
    made = paint('iris', LIME, 0.5, Specular_IOR_Level=0)  # painted on the back of the glass, so it has no shine of its own
    tree = made.node_tree
    place = node(tree, 'VectorMath', operation='MULTIPLY', i0=node(tree, 'TexCoord', 'Object'), i1=(1 / MM, 1 / MM, 0))
    out = node(tree, 'VectorMath', 'Value', operation='LENGTH', i0=place)
    way = node(tree, 'VectorMath', operation='SCALE', i0=node(tree, 'VectorMath', operation='NORMALIZE', i0=place), Scale=13)
    fibre = node(tree, 'TexNoise', Vector=node(tree, 'VectorMath', operation='ADD', i0=way,
                                               i1=node(tree, 'VectorMath', operation='SCALE', i0=place, Scale=0.12)), Scale=1, Detail=4)
    colour = (*LIME, 1)
    for start_at, end_at, value, paint_over in (
            (0.42, 0.72, fibre, (*(c * 0.35 for c in LIME), 1)), (0.60, 0.80, fibre, (0.75, 0.80, 0.16, 1)),
            (14.0, 18.6, out, (0.12, 0.26, 0.01, 1)), (18.4, 18.9, out, (*INK, 1)), (5.6, 5.1, out, (0.002, 0.002, 0.002, 1))):
        much = node(tree, 'MapRange', Value=value, From_Min=start_at, From_Max=end_at, To_Max=0.6 if value is fibre else 1)
        colour = node(tree, 'Mix', 'Result', data_type='RGBA', Factor=much, A=colour, B=paint_over)
    tree.links.new(colour, tree.nodes['Principled BSDF'].inputs['Base Color'])
    return made


def clear_glass():
    """Clear glass that lets the light of the lamps through."""
    made = paint('glass', (1, 1, 1), 0.0, Transmission_Weight=1.0, IOR=1.5)
    tree = made.node_tree
    whole = tree.nodes['Principled BSDF'].outputs['BSDF']
    mix = node(tree, 'MixShader', i0=node(tree, 'LightPath', 'Is Shadow Ray'), i1=whole, i2=node(tree, 'BsdfTransparent'))
    tree.links.new(mix, tree.nodes['Material Output'].inputs['Surface'])
    return made


start()
SIZE = 0.13
room(SIZE)
studio_light(SIZE)

lime = lacquer('lime', LIME)
black = paint('black', INK, 0.42, grain=0.08, scale=2500)
steel = paint('steel', (0.60, 0.60, 0.61), 0.22, 1.0, grain=0.03, scale=1500)
turned_steel = lathe('turned steel', (0.60, 0.60, 0.61), 0.26)
zinc = paint('zinc', (0.70, 0.69, 0.66), 0.30, 1.0, grain=0.08, scale=1500)

sign = handle('sign')
LID = HIGH + 64 * UNIT  # the height of the eyelid over the floor, the tip of the bubble lies 64 units lower
body = handle('body', ((60 - ROD) * UNIT, 0, LID))
body.parent = sign

# The board, with the socket cut out of it.
bubble = [(32, 8), *bend((88, 8), (112, 8), (112, 32)), *bend((112, 72), (112, 96), (88, 96)), (58, 96), (34, 116), (32, 96)]
bubble += [*bend((32, 96), (8, 96), (8, 72)), *bend((8, 32), (8, 8), (32, 8))]
wood = as_mesh(slab('wood', flat(bubble), THICK, lime, body, bevel=2.5 * MM, rounds=8))
hole = as_mesh(slab('hole', arc((0, 0), 16.3 * UNIT, 185, 355, 64), 2 * THICK, black, body))  # its upper edge hides behind the lid
finish(cut(wood, hole), 1.0 * MM, angle=1.0)  # this also breaks the sharp edge at the tip

# The plate, with a notch for the eye. Its top edge is folded forward and makes the lid.
FRONT, SHEET = -THICK / 2, 1.6 * MM
plate = slab('plate', flat([(20, 52), (44, 52), *arc((60, 52), 16, 180, 0), (100, 52), *bend((100, 52), (60, 92), (20, 52))]),
             SHEET, black, body, bevel=0.3 * MM)
plate.location.y = FRONT - SHEET / 2
lid = block('lid', (80 * UNIT, 4.6 * MM, SHEET), (0, FRONT - 2.3 * MM, -SHEET / 2), black, body, bevel=0.35 * MM)
for x, turn in ((-29.5, 0.5), (29.5, -0.9)):
    screw = handle('screw', (x * UNIT, FRONT - SHEET, -4.6 * UNIT))
    screw.rotation_euler, screw.parent = (math.pi / 2, turn, 0), body
    head = drum('head', 2.6 * MM, 1.8 * MM, (0, 0, 0.9 * MM), zinc, screw, bevel=0.8 * MM, sides=64)
    cut(head, block('slot', (6 * MM, 0.7 * MM, 1.6 * MM), (0, 0, 1.9 * MM), zinc, screw))

# The eye: a glass half ball, painted on the inside. Its middle lies in the middle of the notch.
BALL = 24 * MM
eye = handle('eye', (0, FRONT - 1.2 * MM + BALL, -8 * MM))
eye.parent = body
turned('painted', arc((0, 0), BALL - 2 * MM, 0, 89.9, 64), iris(), eye)
glass = turned('glass', arc((0, 0), BALL, 0, 89.9, 64), clear_glass(), eye)
glass.visible_diffuse = False  # daylight reaches the paint through it

# Behind the board a round housing covers the eye, whose edge swings out at the back.
back = handle('back', (0, THICK / 2, -8 * MM))
back.parent, back.rotation_euler = body, (-math.pi / 2, 0, 0)
drum('flange', 33.5 * MM, SHEET, (0, 0, SHEET / 2), black, back, bevel=0.3 * MM, sides=192)
drum('housing', 27 * MM, 14 * MM, (0, 0, 7 * MM), black, back, bevel=2.4 * MM, sides=192)
for around, turn in ((90, 0.4), (210, -0.7), (330, 1.1)):
    way = math.radians(around)
    screw = handle('screw', (30.2 * MM * math.cos(way), 30.2 * MM * math.sin(way), SHEET))
    screw.rotation_euler, screw.parent = (0, 0, turn), back
    head = drum('head', 2.2 * MM, 1.5 * MM, (0, 0, 0.75 * MM), zinc, screw, bevel=0.6 * MM, sides=64)
    cut(head, block('slot', (6 * MM, 0.6 * MM, 1.4 * MM), (0, 0, 1.6 * MM), zinc, screw))

# The stand: a rod with a nut under the wood, and a turned foot.
bottom = LID - 44 * UNIT
drum('rod', 2.5 * MM, bottom + 4 * MM, (0, 0, (bottom + 4 * MM) / 2), steel, sign, sides=64)
drum('washer', 6 * MM, 1.2 * MM, (0, 0, bottom - 0.6 * MM), zinc, sign, bevel=0.25 * MM, sides=64)
drum('nut', 4.6 * MM, 4 * MM, (0, 0, bottom - 3.2 * MM), zinc, sign, bevel=0.4 * MM, sides=6)
drum('foot', 32 * MM, 8 * MM, (0, 0, 4 * MM), turned_steel, sign, bevel=0.9 * MM, sides=256)


def pose(t):
    """While the sign turns, the eye stays on whoever stands in front of it, as long as it can."""
    eye.rotation_euler.z = -math.radians(35) * math.sin(math.tau * t)


eye.rotation_euler.x = math.radians(87)
sign.rotation_euler.z = math.radians(-14)
camera((-0.007, 0, 0.073), 0.141, up=7, fill=0.63)
shoot(turntable(pose), part=0.6)
