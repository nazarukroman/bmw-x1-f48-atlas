import json
import sys
from itertools import pairwise
from math import cos, exp, hypot, pi, radians, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()
objects = scene.objects
target = Path(sys.argv[sys.argv.index('--') + 1])
report = {}
if any(len(objects['Wheel liner ' + side].data.polygons) != 21 for side in 'LR'):
    raise ValueError('Expected the F48 donor liners before wheelhouse detailing')


def saturate(x):
    return min(1, max(0, x))


def material(name, color, metal, rough):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    bs = mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*color, 1)
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    return mat


def grain(mat, name, felt):
    rng = np.random.default_rng(4615 if felt else 5181)
    size = 384
    noise = rng.standard_normal((size, size))
    coarse = rng.standard_normal((size, size))
    for step in (1, 2, 4, 8, 16):
        coarse = sum(np.roll(coarse, k, axis=d) for d in (0, 1) for k in (-step, 0, step)) / 6
    coarse /= coarse.std()
    fiber = noise + np.roll(noise, (1, 1), (0, 1)) * 0.5 + np.roll(noise, (-1, 1), (0, 1)) * 0.36
    value = (1 + (0.20 if felt else 0.11) * fiber + (0.098 if felt else 0.055) * coarse).clip(0.30, 1.85)
    pixels = np.ones((size, size, 4), dtype=np.float32)
    rgb = value[:, :, None] * np.array(mat.diffuse_color[:3])
    pixels[:, :, :3] = 1.055 * rgb ** (1 / 2.4) - 0.055
    img = bpy.data.images.new(name, width=size, height=size, alpha=False)
    img.file_format = 'PNG'
    img.pixels.foreach_set(pixels.ravel())
    img.update()
    img.pack()
    nodes = mat.node_tree.nodes
    tex = nodes.new('ShaderNodeTexImage')
    tex.location = (-450, 240)
    tex.image = img
    mat.node_tree.links.new(tex.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])


polymer = material('Wheelhouse | moulded splash guard', (0.018, 0.020, 0.023), 0, 0.69)
liner = material('Wheelhouse | needle felt', (0.024, 0.026, 0.029), 0, 0.91)
lip = material('Wheelhouse | rolled edge', (0.009, 0.011, 0.013), 0, 0.58)
steel = material('Wheelhouse | sealed strut tower', (0.033, 0.037, 0.044), 0.26, 0.52)
seat = material('Wheelhouse | isolator', (0.010, 0.011, 0.012), 0, 0.80)
pin = material('Wheelhouse | expanding rivet', (0.021, 0.023, 0.026), 0.05, 0.44)
zinc = material('Wheelhouse | phosphate nut', (0.086, 0.088, 0.090), 0.48, 0.44)
grain(polymer, 'F48 splash guard grain', False)
grain(liner, 'F48 pressed felt fibres', True)


def blend(x):
    t = saturate(x)
    return t * t * (3 - 2 * t)


def band(q, lo, hi, fade):
    return blend((q - lo) / fade) * blend((hi - q) / fade)


def bump(x):
    return exp(-x * x)


def tree(name):
    obj = objects[name]
    return BVHTree.FromPolygons(
        [obj.matrix_world @ v.co for v in obj.data.vertices], [list(p.vertices) for p in obj.data.polygons]
    )


class Shell:
    def __init__(self, name, side):
        self.obj = objects[name]
        self.side = side
        self.vertices = []
        self.faces = []
        self.mats = []
        self.uv = []
        self.smooth = []

    def point(self, v, uv=(0, 0)):
        self.vertices.append(Vector((v[0], v[1] * self.side, v[2])) * 0.001)
        self.uv.append(uv)
        return len(self.vertices) - 1

    def face(self, ids, mat, reverse=False, smooth=True):
        self.faces.append(tuple(reversed(ids)) if reverse != (self.side < 0) else tuple(ids))
        self.mats.append(mat)
        self.smooth.append(smooth)

    def surface(self, lines, materials, reverse=False, loop=False, scale=268):
        prev = None
        last = None
        for i, row in enumerate(lines):
            row = [Vector(p) for p in row]
            indices = []
            if not i:
                arc = 0
            else:
                arc += (row[len(row) // 2] - last[len(row) // 2]).length
            span = 0
            for j, p in enumerate(row):
                if j:
                    span += (p - row[j - 1]).length
                indices.append(self.point(p, (arc / scale, span / scale)))
            if prev:
                for j in range(0 if loop else 1, len(indices)):
                    self.face((prev[j - 1], indices[j - 1], indices[j], prev[j]), materials[j - 1], reverse)
            prev = indices
            last = row

    def cap(self, start, size, material, reverse):
        for i in range(1, size // 2):
            self.face(
                [start + i, start + i + 1, start + size - i, start + (size - i + 1) % size],
                material,
                reverse,
                False,
            )
        self.face([start + size // 2, start + size // 2 + 1, start + size // 2 + 2], material, reverse, False)

    def turn(self, origin, axis, profile, mat, count=24, faceted=False):
        n = Vector(axis).normalized()
        x = n.orthogonal().normalized()
        y = n.cross(x)
        rings = []
        for radius, h in profile:
            center = Vector(origin) + h * n
            rings.append(
                [
                    self.point(center + radius * (cos(i * 2 * pi / count) * x + sin(i * 2 * pi / count) * y))
                    for i in range(count)
                ]
            )
        for a, b in pairwise(rings):
            for i in range(count):
                self.face((a[i - 1], a[i], b[i], b[i - 1]), mat, smooth=not faceted)
        for ring, end, reverse in [(rings[0], profile[0][1], True), (rings[-1], profile[-1][1], False)]:
            hub = self.point(Vector(origin) + end * n)
            for i in range(count):
                self.face((hub, ring[i - 1], ring[i]), mat, reverse, False)

    def clip(self, p, normal, metal=False):
        self.turn(p, normal, [(12, -4.5), (12.3, 0.6), (11.6, 1.9), (9, 2.3)], seat, 20)
        if metal:
            self.turn(p, normal, [(8.6, 1.8), (8.9, 2.6), (8.2, 3.3)], zinc, 16)
            self.turn(p, normal, [(5.8, 3.1), (5.8, 6), (5, 6.8)], zinc, 6, True)
        else:
            self.turn(p, normal, [(8.2, 1.8), (8.4, 3), (7.2, 3.7), (4, 4)], pin, 16)
            self.turn(p, normal, [(3.2, 3.7), (3.2, 4.5), (2.7, 4.9)], seat, 12)

    def finish(self):
        obj = self.obj
        mesh = obj.data
        old = len(mesh.polygons)
        inv = obj.matrix_world.inverted()
        mesh.clear_geometry()
        mesh.materials.clear()
        mesh.from_pydata([inv @ v for v in self.vertices], [], self.faces)
        if mesh.validate(verbose=True) or any(len(poly.vertices) > 4 for poly in mesh.polygons):
            raise ValueError(obj.name)
        mats = list(dict.fromkeys(self.mats))
        for mat in mats:
            mesh.materials.append(mat)
        for i, f in enumerate(mesh.polygons):
            f.material_index = mats.index(self.mats[i])
            f.use_smooth = self.smooth[i]
        uv = mesh.uv_layers.active or mesh.uv_layers.new(name='Wheelhouse')
        tex = np.array([self.uv[i] for face in self.faces for i in face], dtype=np.float32)
        uv.data.foreach_set('uv', tex.ravel())
        mesh.update()
        return {'facesBefore': old, 'facesAfter': len(mesh.polygons)}


front_angles = np.arange(-15, 201, 5)
front_radius = [
    429,
    418,
    411,
    407,
    404,
    403,
    405,
    407,
    411,
    416,
    423,
    429,
    435,
    440,
    444,
    445,
    443,
    440,
    436,
    432,
    428,
    426,
    425,
    425,
    426,
    427,
    429,
    430,
    431,
    433,
    433,
    430,
    425,
    420,
    414,
    409,
    405,
    403,
    401,
    402,
    409,
    417,
    425,
    436,
]
front_y = [
    846,
    858,
    871,
    879,
    881,
    883,
    887,
    891,
    894,
    896,
    898,
    900,
    901,
    901,
    902,
    903,
    904,
    904,
    904,
    904,
    904,
    903,
    903,
    902,
    901,
    900,
    900,
    899,
    898,
    897,
    895,
    893,
    891,
    889,
    888,
    886,
    883,
    881,
    878,
    869,
    857,
    848,
    838,
    832,
]
front_clips = [(18, 808), (47, 692), (63, 730), (110, 691), (132, 824), (155, 761), (183, 803)]
rear_clips = [(13, 778), (41, 727), (71, 786), (107, 735), (135, 806), (166, 730)]


def radial(cx, a, y, r):
    return Vector((cx + cos(radians(a)) * r, y, 340 + sin(radians(a)) * r))


def front_section(a):
    lip_r = float(np.interp(a, front_angles, front_radius))
    edge = float(np.interp(a, front_angles, front_y)) - 21
    arch = sin(radians(a)) ** 2
    pocket = blend((23 - abs(a - 80.5)) / 10)
    sweep = bump((a - 80.5) / 15)
    inner = 550 + 89 * blend((15 - a) / 18) + 24 * arch + 81 * pocket - 19 * bump((a - 116) / 11)
    depth = 377 + 14 * arch + 37 * sweep - 9 * bump((a - 133) / 11)
    start = 211 + 73 * blend((18 - a) / 15) + 29 * arch + 11 * bump((a - 118) / 26)
    start += (depth - 12 - start) * blend((25 - abs(a - 80.5)) / 13)
    inner += 8 * band(a, 19, 60, 11) - 15 * band(a, 133, 171, 8)
    cheek = 14 * bump((a - 45) / 12) + 17 * bump((a - 121) / 12)
    shoulder = depth - start
    wall = [
        (inner - 8, start + 3),
        (inner - 7, start),
        (inner - 2, start - 1),
        (inner + 1, start + 1),
        (inner + 3, start + shoulder * 0.16),
        (inner + 4 + cheek * 0.38, start + shoulder * 0.4),
        (inner + 4 + cheek, start + shoulder * 0.66),
        (inner + 6 + cheek * 0.84, start + shoulder * 0.81),
        (inner + 10 + cheek * 0.55, start + shoulder * 0.90),
        (inner + 17 + cheek * 0.32, start + shoulder * 0.96),
        (inner + 26, depth),
    ]
    return wall, edge, lip_r, depth


def recess(a, y, clips):
    return sum(8 * bump((hypot((a - q) * 6.94, y - u) - 7) / 16) for q, u in clips if abs(a - q) < 8)


def front_height(a, y):
    wall, edge, lip_r, depth = front_section(a)
    first = wall[-1][0]
    t = saturate((y - first) / (edge - first))
    r = depth + 3 * t + (lip_r - 10 - depth - 3) * blend((t - 0.19) / 0.85)
    r -= 9 * band(a, 18, 61, 9) * band(y, 664, 783, 29)
    r += 7 * band(a, 26, 58, 6) * band(y, 682, 768, 18)
    r -= 5 * band(a, 5, 74, 15) * bump((y - 805 + 6 * cos(radians(a * 4))) / 10)
    r -= 5 * band(a, 94, 138, 9) * bump((y - 810) / 13)
    r += 5 * band(a, 28, 57, 9) * band(y, 772, 797, 11)
    r -= 11 * band(a, 109, 150, 8) * band(y, 629, 692, 18)
    r -= 4 * bump((a - 127 - 0.018 * (y - 747)) / 0.65) * band(y, 608, 861, 30)
    r -= recess(a, y, front_clips)
    return r


def front_guard(s):
    rows = []
    for a in np.linspace(-15, 195, 169):
        wall, edge, r, _ = front_section(a)
        first = wall[-1][0]
        widths = np.linspace(first, edge - 17, 21)
        section = wall[:-1] + [(y, front_height(a, y)) for y in widths]
        section.extend(
            [
                (edge - 11, r - 9),
                (edge - 7, r - 8),
                (edge - 5, r - 6),
                (edge - 4, r - 3),
                (edge - 3, r + 1),
                (edge - 1, r + 3),
                (edge + 5, r + 4),
                (edge + 8, r + 7),
                (edge + 7, r + 11),
            ]
        )
        rows.append([radial(-1355, a, y, h) for y, h in section])
    s.surface(rows, [lip] * 3 + [polymer] * 29 + [lip] * 7)
    sole = []
    for v in rows[-1][10:34]:
        x, y, z = v
        sole.append(
            [
                (x, y, z),
                (x - 1, y, z - 3),
                (x - 4, y, z - 5),
                (x - 10, y, z - 6),
                (x - 16, y, z - 6),
                (x - 21, y, z - 4),
                (x - 22, y, z + 2),
            ]
        )
    s.surface(sole, [lip] * 6, True)
    for a, y in front_clips:
        s.clip(
            radial(-1355, a, y, front_height(a, y)),
            Vector((-cos(radians(a)), 0, -sin(radians(a)))),
            a in (63, 110),
        )
    for i in range(7):
        t = 159 + i * 3.65
        rows = []
        for y in (635, 639, 646, 665, 700, 749, 784, 799, 805, 809):
            w = band(y, 635, 809, 14)
            section = []
            for u, h in [
                (-1.65, -3),
                (-1.32, 0),
                (-0.20, 5.5),
                (0.83, 12),
                (1.07, 12.2),
                (1.18, 10.8),
                (1.25, 2),
                (1.27, -3),
            ]:
                a = t + u - 0.010 * (y - 730)
                section.append(radial(-1355, a, y, front_height(a, y) - w * (h + 3) + 3))
            rows.append(section)
        s.surface(rows, [polymer] * 4 + [lip] * 3, True)


def rear_height(a, y, left, right):
    start, h0 = left
    end, h1 = right
    t = saturate((y - start) / (end - start))
    h = h0 + (h1 - h0) * t
    h -= band(a, 12, 176, 19) * (
        4.5 * bump((y - 802 - 13 * cos(radians(2 * a))) / 11)
        + 3 * bump((y - 723 + 22 * sin(radians(3 * a))) / 15)
    )
    h += band(a, 46, 152, 31) * 3 * band(y, 733, 803, 19)
    h -= band(y, 693, 837, 16) * sum(
        bump((a - i - 0.012 * (y - 729)) / 1.38) * 9.5 for i in [39, 65, 97, 127, 153]
    )
    h -= recess(a, y, rear_clips)
    return h


def rear_guard(s):
    obj = s.obj
    mesh = obj.data
    vertices = [obj.matrix_world @ v.co * 1000 for v in mesh.vertices]
    if len(vertices) != 3053:
        raise ValueError('Expected closed rear liners from the F48 exterior pass')
    for v in vertices[:28]:
        s.point((v.x, v.y * s.side, v.z))
    for f in mesh.polygons:
        if f.material_index == 0:
            s.face(f.vertices[:], mesh.materials[0], s.side < 0, f.use_smooth)
    old = np.array(vertices[28:]).reshape(121, 25, 3)
    origin = objects['WheelRear' + ('Right' if s.side > 0 else 'Left')].matrix_world.translation
    x = origin.x * 1000
    radii = np.hypot(old[:, :, 0] - x, old[:, :, 2] - 340)
    widths = old[:, :, 1] * s.side
    steps = np.linspace(-12, 198, 121)

    def point(a, j):
        return float(np.interp(a, steps, widths[:, j])), float(np.interp(a, steps, radii[:, j]))

    def height(a, y):
        return rear_height(a, y, point(a, 6), point(a, 9))

    rows = []
    for a in np.linspace(-12, 198, 151):
        row = [point(a, j) for j in range(25)]
        first, last = row[6], row[9]
        length = last[0] - first[0]
        bridge = []
        back = []
        for y in np.linspace(first[0], last[0], 20):
            h = rear_height(a, y, first, last)
            bridge.append((y, h))
            back.append((y, h + 6 - 2 * blend((y - first[0]) / length)))
        section = row[:6] + bridge + row[10:17] + back[::-1] + row[21:]
        rows.append([radial(x, a, y, r) for y, r in section])
    root = len(s.vertices)
    s.surface(rows, [liner] * 27 + [lip] * 6 + [liner] * 24, loop=True)
    s.cap(root, 57, liner, True)
    s.cap(len(s.vertices) - 57, 57, liner, False)
    for a, y in rear_clips:
        s.clip(radial(x, a, y, height(a, y)), Vector((-cos(radians(a)), 0, -sin(radians(a)))), False)


def front_tower(s):
    axis = Vector((0.155609, -0.382646, 0.910696)).normalized()
    center = Vector((-1286.359, 505.717, 747.494))
    s.turn(center, axis, [(61, 27.7), (65, 28.4), (66, 30.2), (64, 31)], seat, 52)
    s.turn(
        center,
        axis,
        [
            (65, 30.8),
            (68, 28),
            (70, 22),
            (71, 3),
            (74, -1),
            (79, -3),
            (84, -2),
            (88, 1),
            (96, 11),
            (107, 22),
            (124, 35),
            (150, 45),
            (167, 49),
            (173, 54),
        ],
        steel,
        64,
    )
    rows = []
    for a in np.linspace(14, 166, 105):
        section = []
        for r in [
            164,
            185,
            220,
            240,
            255,
            266,
            275,
            285,
            301,
            316,
            330,
            340,
            352,
            364,
            378,
            387,
            394,
            401,
            411,
            431,
            453,
            472,
        ]:
            x, _, z = radial(-1355, a, 0, r)
            inset = bump(((x + 1286) - (z - 747) * 0.16) / 117)
            y = 380 + 99 * (1 - inset) - 0.12 * (z - 620)
            y += 12 * band(a, 25, 61, 5) * bump((r - 302) / 12) + 18 * band(a, 36, 58, 7) * bump((r - 356) / 17)
            y += 22 * bump((abs(x + 1294) - 133) / 16) * band(r, 222, 399, 33)
            y += 92 * blend((r - 401) / 70)
            section.append((x, y, z))
        rows.append(section)
    s.surface(rows, [steel] * (len(rows[0]) - 1))


def fit_rear_floor_ends():
    obj = objects['Cabin trim']
    mesh = obj.data
    inv = obj.matrix_world.inverted()

    def clashes():
        return {
            key: len(tree(key).overlap(tree(obj.name)))
            for key in (
                'TyreRearLeft',
                'TyreRearRight',
                'Rear wheelhouse closing flange',
                'Rear wheelhouse closing flange.001',
            )
        }

    baseline = clashes()
    changed = []
    for face in mesh.polygons:
        if mesh.materials[face.material_index].name != 'Salon_black':
            continue
        for index in face.vertices:
            vertex = mesh.vertices[index]
            p = obj.matrix_world @ vertex.co
            if 0.998 < p.x < 1.06 and 0.635 < abs(p.y) < 0.732 and 0.478 < p.z < 0.497:
                delta = p.x - (0.936 - 0.25 * (abs(p.y) - 0.64))
                p.x -= delta
                p.z -= delta * 0.1515
                vertex.co = inv @ p
                changed.append(index)
    mesh.update()
    result = {'cornerVertices': len(changed), 'before': baseline, 'after': clashes()}
    report['rearArchFloorReturns'] = result
    if len(changed) != 21 or any(result['after'].values()):
        raise ValueError(result)


def check(s, axle, wheel):
    result = s.finish()
    obj = s.obj
    bv = tree(obj.name)
    tyre = 'Tyre' + axle + wheel
    other = [tyre, 'Alloy' + axle + wheel, 'Brake' + axle + wheel, axle + ' upright and hub ' + wheel[0]]
    if axle == 'Rear':
        other.append('Cabin trim')
    if axle == 'Front':
        other += [
            'Front MacPherson struts',
            'Front steering rack and rods',
            'Front wishbones and ball joints',
            'Headlamp ' + wheel[0],
        ]
    else:
        other += ['Rear springs and dampers', 'Rear trailing arms', 'Rear transverse links']
    result['overlaps'] = {name: len(bv.overlap(tree(name))) for name in other}
    t = objects[tyre]
    result['minTyreVertexGapMm'] = round(
        1000 * min(bv.find_nearest(t.matrix_world @ v.co)[3] for v in t.data.vertices), 2
    )
    contacts = bv.overlap(tree('Front MacPherson struts')) if axle == 'Front' else []
    seat_hits = [i for i, j in contacts if obj.data.materials[obj.data.polygons[i].material_index] == seat]
    result['strutMountContactFacePairs'] = len(seat_hits)
    if len(seat_hits) != len(contacts) or bool(seat_hits) != (axle == 'Front'):
        raise ValueError(result)
    if (
        any(value for key, value in result['overlaps'].items() if key != 'Front MacPherson struts')
        or result['minTyreVertexGapMm'] < 7
    ):
        raise ValueError(result)
    report[obj.name] = result


fit_rear_floor_ends()
for wheel, side in [('Right', 1), ('Left', -1)]:
    front = Shell('Wheel liner ' + wheel[0], side)
    front_guard(front)
    front_tower(front)
    check(front, 'Front', wheel)

    rear = Shell('Rear wheelhouse closing flange' + ('.001' if side > 0 else ''), side)
    rear_guard(rear)
    check(rear, 'Rear', wheel)


bpy.context.view_layer.update()
print('WHEELHOUSES', json.dumps(report))
Path(sys.argv[-1]).write_text(json.dumps(report, indent=2) + '\n')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target.resolve()), compress=True, relative_remap=False)
