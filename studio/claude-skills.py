"""Claude skills: a few index cards on a ring. The red pencil strikes out the sentence that says nothing."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *
from mathutils import Matrix

WIDE, HIGH, THICK = 127 * MM, 76 * MM, 0.3 * MM
HOLE = Vector((-56 * MM, 30.5 * MM, 0))
TYPEWRITER = '/System/Library/Fonts/Supplemental/Courier New.ttf'  # comes with macOS
LINES = ('The pump failed at noon.', 'It was a game-changing moment.', 'We replaced the valve.')
LEFT, STEP = -52.5, 3.5  # where a line begins, and the way from one letter to the next, in millimetres
dice = random.Random(5)


def mottle(material, size, turn, low, high, dark, light, coordinates='Object'):
    """Makes a plain colour uneven, with a noise that can be stretched into fibres."""
    tree = material.node_tree
    colour = tree.nodes['Principled BSDF'].inputs['Base Color']
    place = tree.nodes.new('ShaderNodeTexCoord')
    lie, noise, ramp, times = (tree.nodes.new('ShaderNode' + kind) for kind in ('Mapping', 'TexNoise', 'MapRange', 'VectorMath'))
    lie.vector_type = 'TEXTURE'
    lie.inputs['Rotation'].default_value, lie.inputs['Scale'].default_value = turn, [1 / v for v in size]
    noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 1, 3
    for key, value in zip(('From Min', 'From Max', 'To Min', 'To Max'), (low, high, dark, light)):
        ramp.inputs[key].default_value = value
    times.operation = 'MULTIPLY'
    if colour.links:
        tree.links.new(colour.links[0].from_socket, times.inputs[0])
    else:
        times.inputs[0].default_value = colour.default_value[:3]
    tree.links.new(place.outputs[coordinates], lie.inputs['Vector'])
    tree.links.new(lie.outputs['Vector'], noise.inputs['Vector'])
    tree.links.new(noise.outputs['Fac'], ramp.inputs['Value'])
    tree.links.new(ramp.outputs['Result'], times.inputs[1])
    tree.links.new(times.outputs['Vector'], colour)
    return material


def stock(name, colour):
    """Card: matt, with short fibres."""
    made = paint(name, colour, 0.88, grain=0.06, scale=1300, Specular_IOR_Level=0.25)
    mottle(made, (30, 30, 30), (0, 0, 0), 0.3, 0.7, 0.965, 1.02)
    mottle(made, (300, 1800, 1800), (0, 0, 0.6), 0.3, 0.7, 0.965, 1.03)
    return ruled(mottle(made, (1500, 280, 1500), (0, 0, 0.3), 0.27, 0.32, 0.86, 1.0))


def ruled(material):
    """The printed lines of an index card: pale blue ones, and a red one below the head."""
    tree = material.node_tree
    colour = tree.nodes['Principled BSDF'].inputs['Base Color']
    place, split = tree.nodes.new('ShaderNodeTexCoord'), tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(place.outputs['Object'], split.inputs['Vector'])
    for tint, middle, every in ((rgb('#9db9cf'), 0, 7 * MM), (rgb('#cf7f78'), 24.5 * MM, 1)):
        away, fold, thin, mix = (tree.nodes.new('ShaderNode' + kind) for kind in ('Math', 'Math', 'MapRange', 'Mix'))
        away.operation, away.inputs[1].default_value = 'SUBTRACT', middle
        fold.operation, fold.inputs[1].default_value = 'PINGPONG', every / 2
        for key, value in zip(('From Min', 'From Max', 'To Min', 'To Max'), (0.10 * MM, 0.17 * MM, 0.85, 0.0)):
            thin.inputs[key].default_value = value
        mix.data_type = 'RGBA'
        tree.links.new(split.outputs['Y'], away.inputs[0])
        tree.links.new(away.outputs['Value'], fold.inputs[0])
        tree.links.new(fold.outputs['Value'], thin.inputs['Value'])
        tree.links.new(thin.outputs['Result'], mix.inputs['Factor'])
        tree.links.new(colour.links[0].from_socket, mix.inputs['A'])
        mix.inputs['B'].default_value = (*tint, 1)
        tree.links.new(mix.outputs['Result'], colour)
    return material


def blank():
    """One flat card with round corners and a punched hole, with enough points in it to bend."""
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=80, y_subdivisions=48, size=1)
    thing = bpy.context.object
    for corner in thing.data.vertices:
        corner.co = corner.co.x * WIDE, corner.co.y * HIGH, 0
    solid = thing.modifiers.new('thick', 'SOLIDIFY')
    solid.thickness, solid.offset = THICK, 1
    w, h, r = WIDE / 2 - 0.1 * MM, HIGH / 2 - 0.1 * MM, 3 * MM
    outline = [p for n, (x, y) in enumerate(((w, h), (-w, h), (-w, -h), (w, -h)))
               for p in arc((x - math.copysign(r, x), y - math.copysign(r, y)), r, 90 * n, 90 * n + 90, 10)]
    cutter = slab('cutter', outline, 10 * MM)
    punch = cutter.data.splines.new('POLY')
    ring = arc(HOLE[:2], 3.2 * MM, 0, 360, 48)[:-1]
    punch.points.add(len(ring) - 1)
    for point, (x, y) in zip(punch.points, ring):
        point.co = (x, y, 0, 1)
    punch.use_cyclic_u = True
    cutter.rotation_euler = (0, 0, 0)
    bpy.ops.object.select_all(action='DESELECT')
    cutter.select_set(True)
    bpy.context.view_layer.objects.active = cutter
    bpy.ops.object.convert(target='MESH')
    cut = thing.modifiers.new('cut', 'BOOLEAN')
    cut.operation, cut.object, cut.solver = 'INTERSECT', cutter, 'EXACT'
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mesh.materials.clear()
    bpy.data.objects.remove(thing)
    bpy.data.objects.remove(cutter)
    return mesh


def curl(x, y, left, right):
    """How far a used card stands up at its lower left and its upper right corner."""
    a = max(0.0, (-x / WIDE - y / HIGH) - 0.64) / 0.36
    b = max(0.0, (x / WIDE + y / HIGH) - 0.62) / 0.38
    return left * a ** 2 + right * b ** 2


def patchy(name, colour, roughness, size, low, high):
    """Pigment on card: the paper shows through where it is thin."""
    made = paint(name, colour, roughness, Specular_IOR_Level=0.1)
    tree = made.node_tree
    place, grit, ramp, mix = (tree.nodes.new('ShaderNode' + kind) for kind in ('TexCoord', 'TexNoise', 'MapRange', 'MixShader'))
    grit.inputs['Scale'].default_value, grit.inputs['Detail'].default_value = size, 3
    for key, value in zip(('From Min', 'From Max', 'To Min', 'To Max'), (low, high, 0.0, 0.96)):
        ramp.inputs[key].default_value = value
    tree.links.new(place.outputs['Object'], grit.inputs['Vector'])
    tree.links.new(grit.outputs['Fac'], ramp.inputs['Value'])
    tree.links.new(ramp.outputs['Result'], mix.inputs['Fac'])
    tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs['BSDF'], mix.inputs[1])
    tree.links.new(tree.nodes['Principled BSDF'].outputs['BSDF'], mix.inputs[2])
    tree.links.new(mix.outputs['Shader'], tree.nodes['Material Output'].inputs['Surface'])
    return made


def text(body, face, size, material=None, parent=None):
    """Flat letters, a little fatter than the font, because a ribbon bleeds into the card."""
    curve = bpy.data.curves.new('letter', 'FONT')
    curve.body, curve.font, curve.size, curve.offset = body, face, size, 0.12 * MM
    return put('letter', curve, material, parent)


def width(body, face):
    """How wide a text is at size 1."""
    thing = text(body, face, 1)
    bpy.context.view_layer.update()
    wide = thing.dimensions.x
    bpy.data.objects.remove(thing)
    return wide


def typed(line, y, parent):
    """A typed line. Each key has its own small fault, and no two strokes are equally hard."""
    for n, letter in enumerate(line):
        if letter != ' ':
            fault = faults.setdefault(letter, (dice.gauss(0, 0.07), dice.gauss(0, 0.10)))
            key = text(letter, courier, size, dice.choice(inks), parent)
            key.location = ((LEFT + STEP * n + fault[0]) * MM, (y + fault[1] + dice.gauss(0, 0.05)) * MM, TOP + 0.02 * MM)
            key.rotation_euler.z = math.radians(dice.gauss(0, 0.6))


def pencil(length):
    """A pencil along x with its tip in the origin. Where the sharpener met the six sides, the paint ends in arches."""
    flat, lead, slope, sides = 3.45, 1.65, math.tan(math.radians(10.5)), 240
    cut = [0, 0.04, 0.12, 0.25, 0.45, 0.8, 1.5, 3, 5, 7]
    cut += [lead / slope - 0.02, lead / slope + 0.02, 11, 13, 15, 16.5] + [17 + 0.08 * n for n in range(44)]
    cut += [24, 40, 70, length - 14, length - 9.02, length - 9, length - 7, length - 6.98, length - 2]
    cut += [length - 1.4 * (1 - math.sin(math.radians(a))) for a in range(0, 91, 10)]
    chips = [dice.uniform(-0.12, 0.12) for _ in range(sides)]
    points, faces, kinds = [], [], []

    def cone(s, n=0):
        blunt = 0.42 * math.sqrt(1 - (1 - min(s / 0.5, 1)) ** 2)
        return max(blunt, slope * s + 0.3) if s > 0.5 else blunt

    def side(n):
        return min(flat / math.cos((2 * math.pi * n / sides + math.pi / 6) % (math.pi / 3) - math.pi / 6), 3.82)

    for s in cut:
        end = max(0.0, s - (length - 1.4)) / 1.4
        for n in range(sides):
            r = min(side(n), cone(s)) - 1.2 * (1 - math.sqrt(max(0.0, 1 - end * end)))
            a = 2 * math.pi * n / sides
            points.append((s * MM, r * math.sin(a) * MM, -r * math.cos(a) * MM))
    for k in range(len(cut) - 1):
        middle = (cut[k] + cut[k + 1]) / 2
        for n in range(sides):
            m = (n + 1) % sides
            faces.append((k * sides + n, k * sides + m, (k + 1) * sides + m, (k + 1) * sides + n))
            bare = cone(middle) < side(n + 0.5) + chips[n] * slope * 2
            kinds.append(0 if middle < lead / slope - 0.01 * 0 and bare else 1 if bare else 3 if length - 9 < middle < length - 7 else 2)
    faces += [tuple(reversed(range(sides))), tuple(range(len(points) - sides, len(points)))]
    kinds += [0, 2]
    mesh = bpy.data.meshes.new('pencil')
    mesh.from_pydata(points, [], faces)
    thing = put('pencil', mesh)
    for kind in (red_lead, wood, lacquer, band):
        mesh.materials.append(kind)
    mesh.polygons.foreach_set('material_index', kinds)
    return finish(thing)


start()
SIZE = 0.13
room(SIZE)
studio_light(SIZE)

white = stock('white card', rgb('#eae4d4'))
tints = [stock('blue card', rgb('#c3d3dc')), white, stock('yellow card', rgb('#ecdca4')), white, stock('pink card', rgb('#e3c0b6')), white]
inks = [patchy(f'ribbon {n}', (v, v, v * 1.1), 0.8, 2600, low, low + 0.14) for n, (v, low) in enumerate(((0.012, 0.22), (0.018, 0.27), (0.03, 0.32)))]
courier, faults = bpy.data.fonts.load(TYPEWRITER), {}
size = STEP * MM * 10 / (width('n' * 11, courier) - width('n', courier))
steel = paint('steel', (0.66, 0.65, 0.63), 0.2, 1.0, grain=0.05, scale=700)
lacquer = paint('lacquer', (0.55, 0.012, 0.014), 0.3, grain=0.04, scale=500, Coat_Weight=0.8, Coat_Roughness=0.07)
band = paint('band', (0.80, 0.78, 0.72), 0.3, Coat_Weight=0.8, Coat_Roughness=0.07)
red_lead = paint('red lead', (0.52, 0.018, 0.020), 0.5, grain=0.15, scale=2500)
wood = mottle(paint('wood', rgb('#d8ac7c'), 0.7, grain=0.1, scale=1500), (250, 5200, 5200), (0, 0, 0), 0.35, 0.65, 0.78, 1.12)
mottle(wood, (4000, 300, 300), (0, 0, 0), 0.3, 0.7, 0.93, 1.05)

stack = handle('stack')
stack.rotation_euler = (0, 0, math.radians(11))
flat = blank()
TURNS = (-9, 5, -5.5, 2.5, -2, 0)
GAP = 0.25 * MM
for n, degrees in enumerate(TURNS):
    mesh = flat.copy()
    for corner in mesh.vertices:
        corner.co.z += curl(corner.co.x, corner.co.y, (0.8 + 1.0 * n) * MM, (0.5 + 0.6 * n) * MM)
    page = put('card', mesh, tints[n], stack)
    turn = Matrix.Rotation(math.radians(degrees), 4, 'Z')
    page.location = HOLE - turn @ HOLE + Vector((0, 0, n * (THICK + GAP) + 1 * MM))
    page.rotation_euler.z = math.radians(degrees)
    finish(page)
TOP = page.location.z + THICK
for n, line in enumerate(LINES):
    typed(line, 14.6 - 14 * n, stack)

bpy.ops.mesh.primitive_torus_add(major_radius=14 * MM, minor_radius=1.25 * MM, major_segments=160, minor_segments=32)
ring = bpy.context.object
ring.data.materials.append(steel)
ring.parent = stack
out = Vector((-0.75, 1, 0)).normalized()
ring.location = HOLE + out * 14 * MM + Vector((0, 0, 4 * MM))
ring.rotation_mode = 'AXIS_ANGLE'
ring.rotation_axis_angle = (math.radians(14), *out)
finish(ring)

path = [(-52.6, 0.6), (-53.2, 0.9), (-53.6, 1.4), (-53.5, 1.9)]  # the hand lands with a small hook
path += [(x, 2.0 + 0.7 * math.sin(x / 15 + 0.6) + 0.2 * math.sin(x / 4.7)) for x in (-53.1 + 0.5 * n for n in range(212))]
strikes = []
for wide, low, high in ((0.98, 0.46, 0.62), (0.62, 0.37, 0.57)):  # a grainy edge around a firm middle
    line = tube('strike', [(x * MM, y * MM, 0) for x, y in path], wide * MM, patchy('red pencil', (0.50, 0.010, 0.014), 0.85, 5200, low, high), stack, rounds=4)
    line.location.z, line.scale.z = TOP + (0.05 - 0.02 * wide) * MM, 0.04
    for n, point in enumerate(line.data.splines[0].points):  # the hand does not press evenly
        point.radius = min(1, 0.35 + n / 9) * (0.88 + 0.12 * math.sin(n / 7.3) + 0.07 * math.sin(n / 2.9))
    strikes.append(line.data)
tool = pencil(112)
tool.parent = stack


def pose(t):
    """The pencil goes along the line and leaves its red behind it."""
    done = 0.04 + 0.96 * (1 - (1 - t) ** 1.95)
    for line in strikes:
        line.bevel_factor_end = done
    x, y = path[int(done * (len(path) - 1))]
    tool.location = (x * MM, (y - 3.6) * MM, TOP + 3.45 * MM)
    tool.rotation_euler.z = math.radians(-84 - 17 * t)


camera((-0.002, -0.012, 0), SIZE, side=0, up=46, fill=0.60, fstop=13)
shoot(pose, exposure=-0.45)
