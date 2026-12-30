"""The photo studio that every picture of the site is taken in: one camera, one grey room, one kind of light.

Lengths are metres. `size` is the length of the thing in front of the camera. The room and the lamps grow with it, so a
motor of 3 cm and a robot of 35 cm get the same soft light.

A scene builds its thing and hands `shoot` a function `pose(t)`. On the site `t` follows the pointer from the left edge
of the picture, 0, to the right edge, 1. At 0.5 the thing stands as in the still picture.
"""
import json
import math
import os
import sys
import time
import urllib.request

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
MM = 0.001
WIDE = (2880, 1400)
FRAMES = 31


def options(**given):
    """name=value pairs after `--` on the command line, over the ones given here."""
    asked = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    for pair in asked:
        name, value = pair.split('=', 1)
        given[name] = type(given[name])(value) if given.get(name) is not None else value
    return given


def start():
    """An empty scene with Cycles on the graphics card."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for device in prefs.devices:
        device.use = device.type == 'METAL'
    scene.cycles.device = 'GPU'
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_use_gpu = True
    scene.cycles.max_bounces = 10
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = 'Khronos PBR Neutral'  # keeps the colour of a painted thing
    world = bpy.data.worlds.new('world')
    scene.world = world
    ambient(0.0)
    return scene


def ambient(strength, colour=(1, 1, 1)):
    """Light from everywhere, without a picture."""
    sky = bpy.context.scene.world.node_tree.nodes['Background']
    sky.inputs['Color'].default_value = (*colour, 1)
    sky.inputs['Strength'].default_value = strength


def rgb(code):
    """'#b8f03a' as the linear numbers that Blender counts in."""
    parts = (int(code[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)


def paint(name, colour, roughness=0.5, metallic=0.0, grain=0.0, scale=400.0, **more):
    """A plain material. `more` holds other inputs of the Principled node by name, with _ for a space.

    `grain` breaks up the shine a little, as fingers and moulds do. Nothing real is perfectly even.
    """
    made = bpy.data.materials.new(name)
    tree = made.node_tree
    node = tree.nodes['Principled BSDF']
    node.inputs['Base Color'].default_value = (*colour, 1)
    node.inputs['Roughness'].default_value = roughness
    node.inputs['Metallic'].default_value = metallic
    for key, value in more.items():
        node.inputs[key.replace('_', ' ')].default_value = value
    if grain:
        place, noise = tree.nodes.new('ShaderNodeTexCoord'), tree.nodes.new('ShaderNodeTexNoise')
        spread, bump = tree.nodes.new('ShaderNodeMapRange'), tree.nodes.new('ShaderNodeBump')
        noise.inputs['Scale'].default_value, noise.inputs['Detail'].default_value = scale, 6
        spread.inputs['To Min'].default_value = max(0.0, roughness - grain)
        spread.inputs['To Max'].default_value = min(1.0, roughness + grain)
        bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = grain, 0.0001
        tree.links.new(place.outputs['Object'], noise.inputs['Vector'])
        tree.links.new(noise.outputs['Fac'], spread.inputs['Value'])
        tree.links.new(spread.outputs['Result'], node.inputs['Roughness'])
        tree.links.new(noise.outputs['Fac'], bump.inputs['Height'])
        tree.links.new(bump.outputs['Normal'], node.inputs['Normal'])
    return made


def put(name, mesh, material=None, parent=None):
    """Adds a mesh or a curve to the scene."""
    thing = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(thing)
    if material:
        mesh.materials.append(material)
    if parent:
        thing.parent = parent
    return thing


def handle(name='handle', at=(0, 0, 0)):
    """An empty object to move others by."""
    thing = bpy.data.objects.new(name, None)
    thing.location = at
    bpy.context.collection.objects.link(thing)
    return thing


def finish(thing, bevel=0.0, segments=4, angle=0.6):
    """Smooth sides, and edges as round as `bevel`. A real thing has no knife edges, and the light shows it."""
    if bevel:
        soft = thing.modifiers.new('bevel', 'BEVEL')
        soft.width, soft.segments, soft.limit_method, soft.angle_limit = bevel, segments, 'ANGLE', angle
        soft.harden_normals = True
    bpy.ops.object.select_all(action='DESELECT')
    thing.select_set(True)
    bpy.context.view_layer.objects.active = thing
    bpy.ops.object.shade_auto_smooth(angle=angle)
    return thing


def drum(name, radius, height, at=(0, 0, 0), material=None, parent=None, bevel=0.0, sides=128, axis='Z'):
    """A round bar with its middle in `at`."""
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=height, vertices=sides)
    thing = bpy.context.object
    thing.name, thing.location = name, at
    thing.rotation_euler = {'X': (0, math.pi / 2, 0), 'Y': (math.pi / 2, 0, 0), 'Z': (0, 0, 0)}[axis]
    if material:
        thing.data.materials.append(material)
    if parent:
        thing.parent = parent
    return finish(thing, bevel)


def block(name, size, at=(0, 0, 0), material=None, parent=None, bevel=0.0):
    """A box with its middle in `at`."""
    bpy.ops.mesh.primitive_cube_add(size=1)
    thing = bpy.context.object
    thing.name, thing.location = name, at
    for corner in thing.data.vertices:
        corner.co = [c * s for c, s in zip(corner.co, size)]
    if material:
        thing.data.materials.append(material)
    if parent:
        thing.parent = parent
    return finish(thing, bevel)


def slab(name, outline, thick, material=None, parent=None, bevel=0.0, rounds=8):
    """A flat piece cut along `outline`, a list of (x, z), standing up with its middle at y = 0. The bevel stays inside."""
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions, curve.fill_mode = '2D', 'BOTH'
    curve.extrude, curve.bevel_depth, curve.bevel_resolution, curve.offset = thick / 2 - bevel, bevel, rounds, -bevel
    line = curve.splines.new('POLY')
    line.points.add(len(outline) - 1)
    for point, (x, z) in zip(line.points, outline):
        point.co = (x, z, 0, 1)
    line.use_cyclic_u = True
    thing = put(name, curve, material, parent)
    thing.rotation_euler = (math.pi / 2, 0, 0)
    return thing


def tube(name, points, radius, material=None, parent=None, rounds=24, ends=True):
    """A round pipe along a line of points."""
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps = '3D', radius, rounds, ends
    line = curve.splines.new('POLY')
    line.points.add(len(points) - 1)
    for point, place in zip(line.points, points):
        point.co = (*place, 1)
    line.use_smooth = True
    return put(name, curve, material, parent)


def arc(middle, radius, start_at, end_at, steps=48):
    """Points of a circle, angles in degrees, counterclockwise from the right."""
    x, y = middle
    angles = (math.radians(start_at + (end_at - start_at) * n / steps) for n in range(steps + 1))
    return [(x + radius * math.cos(a), y + radius * math.sin(a)) for a in angles]


def bend(a, b, c, steps=32):
    """Points of a quadratic curve from `a` to `c`, pulled towards `b`."""
    return [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r for p, q, r in zip(a, b, c)) for t in (n / steps for n in range(steps + 1))]


def rounded(corners, steps=8):
    """A closed outline through (x, y, cut) in millimetres. `cut` is how far from the corner the rounding starts."""
    outline = []
    for n, (x, y, cut) in enumerate(corners):
        here, before, after = Vector((x, y)), Vector(corners[n - 1][:2]), Vector(corners[(n + 1) % len(corners)][:2])
        if cut:
            outline += bend(here + (before - here).normalized() * cut, here, here + (after - here).normalized() * cut, steps)
        else:
            outline.append(here)
    return [(x * MM, y * MM) for x, y in outline]


def room(size, grey=0.45):
    """A floor that bends into a wall, so that there is no line between them."""
    wide, deep, high, curve = 60 * size, 14 * size, 30 * size, 9 * size
    outline = [(-30 * size, 0.0), (deep - curve, 0.0)]
    outline += [(deep - curve + curve * math.sin(a), curve - curve * math.cos(a)) for a in (math.pi / 2 * n / 48 for n in range(1, 49))]
    outline.append((deep, high))
    points = [(x, y, z) for x in (-wide, wide) for y, z in outline]
    n = len(outline)
    mesh = bpy.data.meshes.new('room')
    mesh.from_pydata(points, [], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)])
    for face in mesh.polygons:
        face.use_smooth = True
    return put('room', mesh, paint('room', (grey, grey, grey * 1.015), roughness=0.75))


def look_at(thing, point):
    thing.rotation_euler = (Vector(point) - thing.location).to_track_quat('-Z', 'Y').to_euler()


def softbox(name, at, aim, width, height, watts, colour=(1, 1, 1)):
    """A flat lamp. The camera does not see it, shiny things do."""
    lamp = bpy.data.lights.new(name, 'AREA')
    lamp.shape, lamp.size, lamp.size_y = 'RECTANGLE', width, height
    lamp.energy, lamp.color = watts, colour
    thing = bpy.data.objects.new(name, lamp)
    thing.location = at
    bpy.context.collection.objects.link(thing)
    look_at(thing, aim)
    thing.visible_camera = False
    return thing


def studio_light(size, power=1.0, wall=0.62):
    """Daylight from a large window above and behind, a weak answer from the front left, a bright edge on the right.

    The wall gets a lamp of its own, so that it stays even where the name of the project is written over it.
    """
    watts = 100 * size * size * power
    aim = (0, 0, 0.3 * size)
    ambient(0.08 * power, (0.96, 0.98, 1.0))
    return {
        'window': softbox('window', (-1.5 * size, 1.6 * size, 5 * size), aim, 5 * size, 4 * size, 7.5 * watts),
        'answer': softbox('answer', (-5 * size, -5 * size, 3 * size), aim, 4 * size, 4 * size, 2.0 * watts),
        'edge': softbox('edge', (5 * size, 1.5 * size, 2 * size), aim, 0.8 * size, 4 * size, 1.6 * watts),
        'wall': softbox('wall', (0, 2 * size, 13 * size), (0, 14 * size, 9 * size), 40 * size, 3 * size, 95 * wall * watts),
    }


def camera(aim, size, side=0.0, up=10.0, fill=0.58, low=0.07, lens=90, fstop=11.0, focus=None):
    """A full frame camera that looks at `aim` from `side` degrees to the right and `up` degrees above.

    A thing as long as `size` fills the part `fill` of the picture's height, and sits `low` below its middle, because
    the name of the project stands above it. The lens is shifted for that, so upright lines stay upright.
    `fstop` counts for a thing of 30 cm. A smaller one gets a smaller hole, or half of it would be blurred.
    """
    data = bpy.data.cameras.new('camera')
    data.sensor_fit, data.sensor_width, data.sensor_height, data.lens = 'VERTICAL', 36, 36, lens
    data.clip_start, data.clip_end = 0.001, 1000
    away = size / (36 / lens * fill)
    turn, rise = math.radians(side), math.radians(up)
    at = Vector(aim) + away * Vector((math.sin(turn) * math.cos(rise), -math.cos(turn) * math.cos(rise), math.sin(rise)))
    thing = bpy.data.objects.new('camera', data)
    thing.location = at
    bpy.context.collection.objects.link(thing)
    look_at(thing, aim)
    data.shift_y = low
    data.dof.use_dof = True
    data.dof.aperture_fstop, data.dof.aperture_blades = fstop * 0.3 / size, 9
    data.dof.focus_distance = (Vector(focus or aim) - at).length
    bpy.context.scene.camera = thing
    return thing


def shoot(pose=lambda t: None, exposure=0.0):
    """Takes the pictures that the command line asks for.

    out=still.png [t=0.5] [scale=1] [samples=192]   one picture, or several with t=0,0.5,1: still-0.png, still-1.png ...
    reel=folder [scale=0.5556] [samples=96]         all the frames, 00.png to 30.png
    """
    asked = options(out='still.png', reel='', t='0.5', scale=0.0, samples=0)
    scene = bpy.context.scene
    scale = asked['scale'] or (0.5556 if asked['reel'] else 1.0)
    scene.render.resolution_x, scene.render.resolution_y = (2 * round(side * scale / 2) for side in WIDE)
    scene.render.resolution_percentage = 100
    scene.cycles.samples = asked['samples'] or (96 if asked['reel'] else 192)
    scene.view_settings.exposure = exposure
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = 'PNG', 'RGB'
    begun = time.time()
    if asked['reel']:
        jobs = [(n / (FRAMES - 1), os.path.join(asked['reel'], f'{n:02}.png')) for n in range(FRAMES)]
    else:
        poses, (path, end) = [float(t) for t in asked['t'].split(',')], os.path.splitext(asked['out'])
        jobs = [(t, f'{path}-{n}{end}' if len(poses) > 1 else path + end) for n, t in enumerate(poses)]
    for t, path in jobs:
        pose(t)
        scene.render.filepath = os.path.abspath(path)
        bpy.ops.render.render(write_still=True)
    print(f'{len(jobs)} taken in {time.time() - begun:.1f} s')


def fetch(address, path, wait):
    """Copies a file from the web, unless it is there. A download that stops half way leaves only a .part file."""
    if os.path.exists(path):
        return
    ask = urllib.request.Request(address, headers={'User-Agent': 'studio/1.0'})
    with urllib.request.urlopen(ask, timeout=wait) as answer, open(path + '.part', 'wb') as out:
        out.write(answer.read())
    os.replace(path + '.part', path)


def haven(name, kind='2k', maps=('Diffuse', 'nor_gl', 'Rough')):
    """Paths of the maps of a texture from polyhaven.com (CC0), fetched once into textures/. For an HDRI: maps=('hdri',)."""
    folder = os.path.join(HERE, 'textures', name)
    os.makedirs(folder, exist_ok=True)
    listing = os.path.join(folder, 'files.json')
    fetch(f'https://api.polyhaven.com/files/{name}', listing, wait=30)
    with open(listing) as text:
        files = json.load(text)
    found = {}
    for part in maps:
        made = files[part][kind]
        made = made.get('jpg') or made.get('exr') or made.get('hdr') or made.get('png')
        path = os.path.join(folder, made['url'].rsplit('/', 1)[1])
        fetch(made['url'], path, wait=120)
        found[part] = path
    return found
