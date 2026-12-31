"""HEVM: a robot vacuum with a laser tower, 345 mm across and 96 mm high, as the first ones were.

The project makes random numbers out of the lowest bits of its motion sensor, and drives it without the cloud of its
maker. So the robot itself is the picture. Its front looks at the camera, that is towards -y. Measures are millimetres.
"""
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from studio import *

TOP = 79  # the lid of the robot, the tower stands on it
FRONT = 270  # degrees, where 0 is the right side of the picture
TOWER = 46  # how far the tower stands behind the middle


def soft(corners):
    """A closed line through `corners`, each (x, y) or (x, y, r): with an r the bend begins that far before the corner."""
    line = []
    for n, (x, y, *r) in enumerate(corners):
        if not r:
            line.append((x, y))
            continue
        ends = []
        for px, py, *_ in (corners[n - 1], corners[(n + 1) % len(corners)]):
            part = r[0] / math.dist((px, py), (x, y))
            ends.append((x + (px - x) * part, y + (py - y) * part))
        line += bend(ends[0], (x, y), ends[1], 10)
    return line


def turn(name, section, material, parent, sweep=(0, 360), bevel=0.0, holes=(), at=(0, 0, 0), steps=256):
    """A round part. `section` is one half of the cut through it, (radius, height) in millimetres.

    A section that begins and ends on the axis gives a solid part, any other one a ring. With a smaller `sweep` the ring
    stays open. `holes` are shapes to take out before the edges get their `bevel`.
    """
    line = soft(section)
    solid, whole = line[0][0] == 0, sweep[1] - sweep[0] == 360
    line = line[1:-1] if solid else line
    n, stops = len(line), steps if whole else steps + 1
    points = []
    for s in range(stops):
        a = math.radians(sweep[0] + (sweep[1] - sweep[0]) * s / steps)
        points += [(r * MM * math.cos(a), r * MM * math.sin(a), z * MM) for r, z in line]
    faces = []
    for s in range(steps):
        here, there = s * n, (s + 1) % stops * n
        faces += [(here + i, there + i, there + (i + 1) % n, here + (i + 1) % n) for i in range(n - 1 if solid else n)]
    if solid:
        faces += [[s * n for s in range(stops)], [s * n + n - 1 for s in range(stops)]]
    elif not whole:
        faces += [range(n), range(steps * n, steps * n + n)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], [tuple(face) for face in faces])
    shape = bmesh.new()
    shape.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(shape, faces=shape.faces)
    shape.to_mesh(mesh)
    shape.free()
    thing = put(name, mesh, material, parent)
    if holes:
        cut(thing, holes)
    thing.location = [c * MM for c in at]
    return finish(thing, bevel)


def cut(thing, holes):
    """Takes the shapes in `holes` out of a part, and the shapes out of the scene."""
    bpy.ops.object.select_all(action='DESELECT')
    for hole in holes:
        hole.select_set(True)
    bpy.context.view_layer.objects.active = holes[0]
    bpy.ops.object.convert(target='MESH')
    if len(holes) > 1:
        bpy.ops.object.join()
    tool = bpy.context.object
    bpy.ops.object.transform_apply()
    work = thing.modifiers.new('cut', 'BOOLEAN')
    work.object, work.solver = tool, 'EXACT'
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.modifier_apply(modifier='cut')
    bpy.data.objects.remove(tool)


def flat(name, outline, low, high):
    """A lying plate between two heights, cut along `outline` in the plan. Used as a tool to cut with."""
    plate = slab(name, [(x * MM, y * MM) for x, y in outline], (high - low) * MM)
    plate.rotation_euler, plate.location.z = (0, 0, 0), (high + low) / 2 * MM
    return plate


def pill(length, width, angle, radius):
    """The outline of a slot with round ends that points to the middle of the robot."""
    half = (length - width) / 2
    line = arc((half, 0), width / 2, -90, 90, 10) + arc((-half, 0), width / 2, 90, 270, 10)
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return [((x + radius) * c - y * s, (x + radius) * s + y * c) for x, y in line]


def around(angle, radius, middle=0):
    return radius * math.cos(math.radians(angle)), radius * math.sin(math.radians(angle)) + middle


start()
SIZE = 0.345
room(SIZE)
studio_light(SIZE)


def moulded(name, colour, roughness):
    """Plastic with the fine grain that is etched into its mould."""
    made = paint(name, colour, roughness, grain=0.06, scale=1400)
    bump = made.node_tree.nodes['Bump']
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.6, 0.0006
    return made


white = moulded('white', (0.295, 0.295, 0.29), 0.42)
pale = moulded('pale', (0.225, 0.225, 0.221), 0.42)
grey = moulded('grey', (0.17, 0.172, 0.177), 0.46)
dark = paint('dark', (0.022, 0.022, 0.024), 0.55, grain=0.05, scale=900)
plastic = paint('plastic', (0.12, 0.12, 0.125), 0.4, grain=0.04, scale=1400)
rubber = paint('rubber', (0.032, 0.032, 0.034), 0.7, grain=0.08, scale=700)
glass = paint('glass', (0.008, 0.008, 0.01), 0.12, IOR=1.5)
orange = paint('orange', rgb('#e0602a'), 0.42, grain=0.04, scale=900)
steel = paint('steel', (0.50, 0.50, 0.51), 0.32, 1.0, grain=0.08, scale=900)
bristle = paint('bristle', (0.02, 0.02, 0.022), 0.5)
ink = paint('ink', (0.03, 0.03, 0.032), 0.6)
glow = paint('glow', (0.02, 0.006, 0.002), 0.4, Specular_IOR_Level=0.2, Emission_Color=(1.0, 0.16, 0.02, 1), Emission_Strength=0.9)

robot = handle('robot')

# The lid is one plate. The seam of the dust box, the vents and the wells of the buttons are cut into it. Just below its
# skin lies a dark layer, which one sees in the gaps.
BUTTONS = [(-21, -30), (21, -30)]  # power and home
CAP, GAP, HIGH = 14, 1.8, TOP + 1.4
seam = arc((0, 172), 236, 180, 360, 400) + arc((0, 172), 234, 360, 180, 400)


def vents():
    return [flat('vent', pill(11, 2.2, 90 + 2.7 * n, 151), TOP - 6, TOP + 1) for n in range(-15, 16)]


holes = [flat('seam', seam, TOP - 12, TOP + 1), *vents(), drum('well', 2.6 * MM, 8 * MM, (0, -30 * MM, TOP * MM), sides=48)]
holes += [drum('well', (CAP + GAP) * MM, 8 * MM, (x * MM, y * MM, TOP * MM), sides=128) for x, y in BUTTONS]
turn('lid', [(0, 66), (171.8, 66, 0.8), (172.5, TOP - 0.6, 5.5), (120, TOP), (0, TOP)], white, robot, holes=holes, bevel=0.0004)
turn('layer', [(0, 66.5), (171.3, 66.5, 0.8), (172.1, TOP - 1, 5.3), (120, TOP - 0.4), (0, TOP - 0.4)], dark, robot, holes=vents())
for at in BUTTONS:
    turn('button', [(0, 71), (CAP, 71), (CAP, HIGH, 1.3), (0, HIGH)], pale, robot, at=(*at, 0))
turn('light', [(0, 71), (2.2, 71), (2.2, TOP + 0.6, 0.6), (0, TOP + 0.6)], glow, robot, at=(0, -30, 0), steps=48)

# The signs on the buttons: lines of ink, 1.5 mm wide.
power = [arc((0, -0.8), 6, 128, 412, 60), [(0, 0.4), (0, 7.4)]]
home = [[(-7.4, 0.2), (0, 7), (7.4, 0.2)], [(-5, 2.2), (-5, -6), (5, -6), (5, 2.2)]]
for (x, y), sign in zip(BUTTONS, (power, home)):
    for line in sign:
        mark = tube('sign', [((x + a) * MM, (y + b) * MM, 0) for a, b in line], 0.75 * MM, ink, robot, rounds=8)
        mark.scale.z, mark.location.z = 0.05, HIGH * MM

# Below the lid: a dark inside, the bumper around the front, the shell around the back.
wells = [block('well', (27 * MM, 80 * MM, 150 * MM), (side * 151 * MM, 0, 0)) for side in (-1, 1)]
turn('inside', [(0, 12), (128, 12, 6), (166, 28, 2), (166, 67), (0, 67)], dark, robot, holes=wells)
opening = block('opening', (38 * MM, 30 * MM, 12 * MM), (0, -172 * MM, 46 * MM), bevel=0.0058)
turn('bumper', [(168.8, 62), (172.8, 62, 1.2), (172.2, 26.5, 5), (168, 26, 0.6), (167.4, 28), (168.6, 32)],
     grey, robot, sweep=(FRONT - 84, FRONT + 84), bevel=0.0006, holes=[opening])
turn('eye', [(169, 55), (171.4, 55), (171.4, 37), (169, 37)], glass, robot, sweep=(FRONT - 9, FRONT + 9), steps=32)
turn('shell', [(168.8, 62), (172.4, 62, 1.2), (171.8, 26.5, 5), (168, 26, 0.6), (167.4, 28), (168.6, 32)],
     white, robot, sweep=(FRONT + 85.2, FRONT + 274.8), bevel=0.0006)

# The laser tower: a fixed cage, and in its slot the part that turns.
tower = handle('tower', (0, TOWER * MM, 0))
tower.parent = robot
turn('collar', [(42, TOP - 1), (46.5, TOP - 1), (46.5, TOP + 2.4, 1.4), (42, TOP + 2.4, 0.8)], white, tower)
turn('pit', [(0, TOP - 1), (42.5, TOP - 1), (42.5, TOP + 1), (0, TOP + 1)], dark, tower)
turn('ring', [(38, 91.4), (45.2, 91.4, 0.3), (45.2, 90, 0.5), (38, 90)], orange, tower)
turn('cap', [(0, 91.2), (46, 91.2, 0.6), (46.5, 96, 3), (38.6, 96, 0.3), (38.3, 95.4), (37.9, 95.4), (37.6, 96, 0.3), (0, 96)], white, tower)
for a in (90, 210, 330):
    x, y = around(a, 42.5)
    post = block('post', (2.4 * MM, 2 * MM, 11 * MM), (x * MM, y * MM, 85.5 * MM), dark, tower, bevel=0.0004)
    post.rotation_euler.z = math.radians(a)
laser = handle('laser')
laser.parent = tower
turn('drum', [(0, 80.6), (30, 80.6, 0.5), (30, 89.6, 0.5), (0, 89.6)], dark, laser)
block('face', (46 * MM, 14 * MM, 8.4 * MM), (0, -28 * MM, 85.2 * MM), plastic, laser, bevel=0.0012)
for x, r in ((-12, 3.5), (12, 2.7)):
    drum('barrel', r * MM, 3 * MM, (x * MM, -35 * MM, 85.2 * MM), steel, laser, bevel=0.0004, axis='Y')
    drum('lens', (r - 0.6) * MM, 3.4 * MM, (x * MM, -35 * MM, 85.2 * MM), glass, laser, bevel=0.0006, axis='Y')

# Two driven wheels with ribs, and a small one in front.
wheels = []
for side in (-1, 1):
    wheel = handle('wheel', (side * 151 * MM, 0, 35 * MM))
    wheel.parent = robot
    drum('tyre', 34 * MM, 21 * MM, (0, 0, 0), rubber, wheel, bevel=0.002, axis='X')
    for n in range(30):
        a = 2 * math.pi * n / 30
        rib = block('rib', (20 * MM, 3.4 * MM, 3 * MM), (0, 33.5 * MM * math.cos(a), 33.5 * MM * math.sin(a)), rubber, wheel, bevel=0.0006)
        rib.rotation_euler.x = a + math.pi / 2
    wheels.append((side, wheel))
drum('caster', 13 * MM, 16 * MM, (0, -122 * MM, 13 * MM), rubber, robot, bevel=0.003, axis='X')

# The side brush: three bundles of bristles that lie down on the floor.
random.seed(3)
brush = handle('brush', (98 * MM, -98 * MM, 0))
brush.parent = robot
turn('hub', [(0, 6), (9, 6, 2), (11, 15), (0, 15)], grey, brush)
hairs = bpy.data.curves.new('hairs', 'CURVE')
hairs.dimensions, hairs.bevel_depth, hairs.bevel_resolution = '3D', 0.12 * MM, 2
for arm in (-54, 66, 186):
    for _ in range(110):
        lean, length, lift = random.gauss(0, 4.5), random.gauss(86, 3), random.uniform(0.3, 3)
        a, b = math.radians(arm + lean * 0.3), math.radians(arm + lean - 7)
        root = (9 * math.cos(a), 9 * math.sin(a) + random.uniform(-2, 2), 9 + random.uniform(-1.5, 1.5))
        knee = (45 * math.cos(a), 45 * math.sin(a), 4 + lift)
        tip = (length * math.cos(b), length * math.sin(b), lift)
        points = bend(root, knee, tip, 14)
        line = hairs.splines.new('POLY')
        line.points.add(len(points) - 1)
        for point, place in zip(line.points, points):
            point.co = (*[c * MM for c in place], 1)
put('hairs', hairs, bristle, brush)


def pose(t):
    """The robot turns on the spot, so its wheels roll against each other. The laser goes round twice."""
    laser.rotation_euler.z = 2 * math.tau * t
    for side, wheel in wheels:
        wheel.rotation_euler.x = -side * math.tau * t * 4.3  # 151 mm from the middle, 35 mm high, and a whole number of ribs


robot.rotation_euler.z = math.radians(-16)

camera((0, 0, 0.045), SIZE, up=14, fill=0.72, focus=(0, -0.09, 0.07))
shoot(turntable(pose))
