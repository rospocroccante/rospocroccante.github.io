"""repo-tidy: three archive boxes. One has its label, the next is just getting one, the last still waits."""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *
from mathutils import noise

HAND = '/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf'  # comes with macOS
WIDE, DEEP, HIGH, BOARD, SKIRT = 180 * MM, 240 * MM, 128 * MM, 2 * MM, 24 * MM


def greyboard(name, colour):
    """Grey board, pressed from old paper: short fibres that lie in all directions, a few darker and lighter."""
    made = paint(name, colour, 0.9, Specular_IOR_Level=0.2)
    tree = made.node_tree
    node, place = tree.nodes['Principled BSDF'], tree.nodes.new('ShaderNodeNewGeometry')
    last = None
    layers = [((25, 25, 25), (0, 0, 0), 0.3, 0.7, 0.95, 1.04), ((260, 1900, 1900), (0.6, 0.5, 0.7), 0.3, 0.7, 0.86, 1.12),
              ((1900, 260, 1900), (0.5, 0.7, 0.4), 0.3, 0.7, 0.86, 1.12), ((330, 1500, 1500), (0.4, 1.0, 2.2), 0.27, 0.33, 0.55, 1.0),
              ((300, 1400, 1400), (2.0, 0.6, 1.1), 0.68, 0.74, 1.0, 1.5)]
    for size, turn, low, high, dark, light in layers:
        lie, noise, ramp, times = (tree.nodes.new('ShaderNode' + kind) for kind in ('Mapping', 'TexNoise', 'MapRange', 'VectorMath'))
        lie.vector_type = 'TEXTURE'
        lie.inputs['Rotation'].default_value, lie.inputs['Scale'].default_value = turn, [1 / v for v in size]
        noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = 1, 2
        for key, value in zip(('From Min', 'From Max', 'To Min', 'To Max'), (low, high, dark, light)):
            ramp.inputs[key].default_value = value
        times.operation = 'MULTIPLY'
        tree.links.new(place.outputs['Position'], lie.inputs['Vector'])
        tree.links.new(lie.outputs['Vector'], noise.inputs['Vector'])
        tree.links.new(noise.outputs['Fac'], ramp.inputs['Value'])
        if last:
            tree.links.new(last, times.inputs[0])
        else:
            times.inputs[0].default_value = colour
        tree.links.new(ramp.outputs['Result'], times.inputs[1])
        last = times.outputs['Vector']
    tree.links.new(last, node.inputs['Base Color'])
    rough, bump = tree.nodes.new('ShaderNodeTexNoise'), tree.nodes.new('ShaderNodeBump')
    rough.inputs['Scale'].default_value, rough.inputs['Detail'].default_value = 700, 6
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.6, 0.2 * MM
    tree.links.new(place.outputs['Position'], rough.inputs['Vector'])
    tree.links.new(rough.outputs['Fac'], bump.inputs['Height'])
    tree.links.new(bump.outputs['Normal'], node.inputs['Normal'])
    return made


def tray(name, size, at, material, parent, upside_down=False):
    """An open box folded from board. `at` is the middle of its closed side."""
    w, d, h = size
    points = [(x * w / 2, y * d / 2, z * h) for z in (0, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], [(3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    thing = put(name, mesh, material, parent)
    thing.location, thing.rotation_euler.x = at, math.pi if upside_down else 0
    fold = thing.modifiers.new('board', 'SOLIDIFY')
    fold.thickness, fold.offset, fold.use_even_offset = BOARD, -1, True
    return finish(thing, bevel=0.8 * MM)


def cap():
    """The metal cap of a box corner that sits in the origin, with the box towards -x, -y and -z."""
    thick, reach = 0.5 * MM, 60 * MM
    thing = block('cap', (reach,) * 3, (thick - reach / 2,) * 3, metal, bevel=2.4 * MM)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=15 * MM, segments=96, ring_count=48)
    ball = bpy.context.object
    cut = thing.modifiers.new('cut', 'BOOLEAN')
    cut.operation, cut.object, cut.solver = 'INTERSECT', ball, 'EXACT'
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(thing.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    mesh.transform(thing.matrix_world)
    bpy.data.objects.remove(thing)
    bpy.data.objects.remove(ball)
    return mesh


def caps(parent, w, d, z, below=False):
    """Four caps for the corners of a box: at the top of a lid, or below at the bottom of a box."""
    for x, y, turn in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        thing = bpy.data.objects.new('cap', CAP)
        bpy.context.collection.objects.link(thing)
        thing.parent, thing.location = parent, (x * w / 2, y * d / 2, z)
        thing.rotation_euler = (0, math.pi / 2, math.radians(turn)) if below else (0, 0, math.radians(turn))


def holder(parent, z):
    """A pressed frame for a card, open at the top, with a rivet on either side."""
    frame = handle('frame', (0, -DEEP / 2, z))
    frame.parent = parent
    lip = [(-49, 29, 0), (-49, -29, 3), (49, -29, 3), (49, 29, 0), (43.5, 29, 2), (43.5, -23.5, 2), (-43.5, -23.5, 2), (-43.5, 29, 2)]
    wall = [(-49, 29, 0), (-49, -29, 3), (49, -29, 3), (49, 29, 0), (48, 29, 0), (48, -28, 2), (-48, -28, 2), (-48, 29, 0)]
    slab('lip', rounded(lip), 1.2 * MM, metal, frame, bevel=0.55 * MM).location.y = -1.6 * MM
    slab('wall', rounded(wall), 1.4 * MM, metal, frame).location.y = -0.7 * MM
    for side in (-1, 1):
        ear = slab('ear', rounded([(-1, -7, 0), (11, -7, 6.5), (11, 7, 6.5), (-1, 7, 0)]), 1.0 * MM, metal, frame, bevel=0.45 * MM)
        ear.location, ear.scale.x = (side * 48 * MM, -0.4 * MM, 0), side
        bpy.ops.mesh.primitive_uv_sphere_add(radius=2.6 * MM, segments=48, ring_count=24, rotation=(math.pi / 2, 0, 0))
        rivet = bpy.context.object
        rivet.data.materials.append(metal)
        rivet.parent, rivet.location, rivet.scale.z = frame, (side * 54 * MM, -0.9 * MM, 0), 0.5
        finish(rivet)
    return frame


def card(words, size):
    """A paper card with its middle in the origin. The outline of the writing is pulled about a little,
    so that no letter comes out twice the same."""
    thing = block('card', (94 * MM, 0.35 * MM, 54 * MM), (0, 0, 0), paper, bevel=0.08 * MM)
    curve = bpy.data.curves.new('writing', 'FONT')
    curve.body, curve.font, curve.size, curve.space_line, curve.resolution_u = words, hand, size * MM, 0.86, 6
    flat = put('flat', curve)
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(flat.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(flat)
    mesh.materials.clear()
    for corner in mesh.vertices:
        at = corner.co / MM
        pull = noise.noise_vector(at / 8) * 0.55 + noise.noise_vector(at / 2.5) * 0.12
        corner.co = corner.co + Vector((pull.x, pull.y, 0)) * MM
    writing = put('writing', mesh, ink, thing)
    writing.location, writing.rotation_euler = (-38 * MM, -0.19 * MM, 5 * MM), (math.pi / 2, math.radians(-1.5), 0)
    return thing


start()
SIZE = 0.39
room(SIZE)
studio_light(SIZE)

grey = greyboard('grey board', rgb('#8b8a85'))
metal = paint('metal', (0.74, 0.55, 0.30), 0.24, 1.0, grain=0.05, scale=300)
paper = paint('paper', rgb('#ece5d3'), 0.85, grain=0.1, scale=1500)
ink = paint('ink', (0.014, 0.022, 0.070), 0.6)
hand = bpy.data.fonts.load(HAND)
folder = paint('folder', rgb('#c9b58c'), 0.8, grain=0.1, scale=900)
CAP = cap()


def box(name, at, turn, lid=0.0):
    """One box, closed or with its lid up by `lid` degrees, and its empty holder."""
    whole = handle(name, at)
    whole.rotation_euler.z = math.radians(turn)
    tray('body', (WIDE, DEEP, HIGH), (0, 0, 0), grey, whole)
    caps(whole, WIDE, DEEP, 0, below=True)
    hinge = handle('hinge', (0, DEEP / 2, HIGH))
    hinge.parent, hinge.rotation_euler.x = whole, math.radians(-lid)
    tray('lid', (WIDE + 5 * MM, DEEP + 5 * MM, SKIRT + BOARD), (0, -DEEP / 2, BOARD + 0.3 * MM), grey, hinge, upside_down=True)
    top = handle('top', (0, -DEEP / 2, 0))
    top.parent = hinge
    caps(top, WIDE + 5 * MM, DEEP + 5 * MM, BOARD + 0.3 * MM)
    return whole, holder(whole, 48 * MM)


STEP = HIGH + BOARD + 0.4 * MM
left, full = box('left', (-99 * MM, -14 * MM, 0), 4, lid=9)
low, waiting = box('low', (94 * MM, 6 * MM, 0), -2)
high, empty = box('high', (97 * MM, 2 * MM, STEP), 2)

dice = random.Random(3)
for n in range(9):  # too many folders, so the lid does not close
    tall = HIGH + dice.uniform(6, 17) * MM
    file = block('folder', (WIDE - 14 * MM, 0.9 * MM, tall - 4 * MM), (dice.uniform(-3, 3) * MM, (-111 + 5.5 * n) * MM, tall / 2 + 2 * MM),
                 paper if n % 3 == 1 else folder, left, bevel=0.3 * MM)
    file.rotation_euler = (math.radians(dice.uniform(-2.5, 0)), math.radians(dice.uniform(-0.6, 0.6)), 0)

done = card('Slides,\nsummer 1987', 17)
done.parent, done.location = full, (0, -0.8 * MM, -0.6 * MM)
new = card('Letters\nto keep', 17)
new.parent = empty


def pose(t):
    """The card goes down into its frame, a little askew at first."""
    out = 1 - t
    new.location = (0, -0.8 * MM, (-0.6 + 26 * out) * MM)
    new.rotation_euler.y = math.radians(1.6 * out)


camera((0, 0, 0.125), SIZE, side=-20, up=13, fill=0.60)
shoot(pose)
