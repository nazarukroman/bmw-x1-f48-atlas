import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()
objects = scene.objects
tank = 'Fuel tank and straps'
ties = 'Rear tunnel cross ties'
carrier = 'Rear axle carrier'
covers = 'Rear silencer insulation'


def region(name, lo, hi):
    ob = objects[name]
    pts = [ob.matrix_world @ v.co * 1000 for v in ob.data.vertices]
    faces = [list(f.vertices) for f in ob.data.polygons if lo <= f.vertices[0] < hi]
    return BVHTree.FromPolygons(pts, faces)


def verify_source():
    expected = {carrier: 2168, ties: 444, tank: 2508, covers: 1968}
    for key, count in expected.items():
        mesh = objects[key].data
        if len(mesh.vertices) != count or mesh.color_attributes.get('Finish') is None:
            raise ValueError(f'Expected the F48 wheelhouse revision of {key}')


def part(name):
    return region(name, 0, len(objects[name].data.vertices))


def overlap(a, b):
    return len(a.overlap(b))


def audit(plates, braces, crossbar):
    shields = part(covers)
    straps = part(tank)

    return {
        'carrierPlateSelfIntersections': [overlap(p, p) for p in plates],
        'braceSelfIntersections': [overlap(b, b) for b in braces],
        'crossbarSelfIntersections': overlap(crossbar, crossbar),
        'crossbarToExhaustPairs': overlap(crossbar, part('Front pipe illustrative')),
        'braceToCrossbarPairs': [overlap(b, crossbar) for b in braces],
        'braceToCoverPairs': [overlap(b, shields) for b in braces],
        'braceToTankPairs': [overlap(b, straps) for b in braces],
        'tankToCoverPairs': overlap(straps, shields),
        'plateToHalfshaftPairs': [
            overlap(p, part('Rear halfshaft ' + side)) for p, side in zip(plates, 'LR', strict=True)
        ],
        'plateToLinkPairs': [overlap(p, part('Rear transverse links')) for p in plates],
    }


def replace_sections(name, cut, sections, flat_strip=None):
    obj = objects[name]
    mesh = obj.data
    assert not mesh.has_custom_normals
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    targets = [bm.verts[i] for block in cut for i in block]
    color = bm.verts.layers.color['Finish']
    inverse = obj.matrix_world.inverted()
    groups = []
    for finish, rows in sections:
        mat = mesh.materials.find(finish)
        assert mat >= 0
        profiles = []
        for row in rows:
            points = []
            for point, rgb in row:
                v = bm.verts.new(inverse @ (Vector(point) * 0.001))
                v[color] = tuple(channel / 255 for channel in rgb) + (1.0,)
                points.append(v)
            profiles.append(points)
        faces = []
        for offset, profile in enumerate(profiles[1:]):
            prev = profiles[offset]
            for j in range(len(profile)):
                face = bm.faces.new((prev[j - 1], profile[j - 1], profile[j], prev[j]))
                face.material_index = mat
                face.smooth = j != flat_strip
                faces.append(face)
        vertices = [v for row in profiles for v in row]
        for end in (profiles[0], profiles[-1]):
            center = bm.verts.new(sum((v.co for v in end), Vector()) / len(end))
            vertices.append(center)
            center[color] = tuple(sum(channel) / len(end) for channel in zip(*(v[color] for v in end)))
            for j, point in enumerate(end):
                cap = bm.faces.new((end[j - 1], point, center))
                cap.material_index = mat
                cap.smooth = False
                faces.append(cap)
        bmesh.ops.recalc_face_normals(bm, faces=faces)
        assert all(e.is_manifold for face in faces for e in face.edges)
        groups.append(vertices)
    bmesh.ops.delete(bm, geom=targets, context='VERTS')
    bm.verts.index_update()
    spans = [(min(v.index for v in g), max(v.index for v in g) + 1) for g in groups]
    bm.to_mesh(mesh)
    bm.free()
    if mesh.validate(verbose=True):
        raise ValueError(name)
    mesh.update()
    rebuilt = [region(name, *limits) for limits in spans]
    core = region(name, 0, spans[0][0])
    if not all(overlap(section, core) for section in rebuilt):
        raise ValueError(f'Detached section on {name}')
    return rebuilt


def gussets(side):
    stations = [
        (557, 1035, 1046),
        (552, 1035, 1054),
        (538, 1044, 1073),
        (520, 1056, 1090),
        (508, 1063, 1098),
        (490, 1071, 1106),
        (386, 1115, 1147),
        (352, 1130, 1160),
        (334, 1140, 1170),
        (319, 1154, 1184),
        (307, 1172, 1201),
        (281, 1211, 1235),
        (264, 1238, 1255),
        (257, 1250, 1259),
        (255, 1254, 1258),
    ]
    for y, a, b in stations:
        k = min(1.45, (b - a) * 0.21)
        ring = [
            (a + k, 343),
            (b - k, 343),
            (b - 0.32 * k, 343.38),
            (b, 344.3),
            (b, 350),
            (a, 350),
            (a, 344.3),
            (a + 0.32 * k, 343.38),
        ]
        yield [((x, side * y, z), (32, 36, 39) if z < 345 else (23, 26, 29)) for x, z in ring]


def move_ring(mesh, index, count, center):
    points = [mesh.vertices[k] for k in range(index, index + count)]
    offset = Vector(center) * 0.001 - sum((pt.co for pt in points), Vector()) / count
    for pt in points:
        pt.co += offset


def fit_ends():
    support = objects[carrier].data
    tank_mesh = objects[tank].data
    for i, sign in enumerate((-1, 1)):
        start = 1084 * i
        move_ring(support, start + 132, 12, (1110, sign * 338, 366))
        move_ring(support, start + 144, 12, (1080, sign * 442, 354))
        for j in range(3):
            move_ring(tank_mesh, 872 + 1104 * i + 112 * j, 8, (1073, sign * (432 - 15 * j), 397))
    support.update()
    tank_mesh.update()


def set_levels(mesh, start, counts, levels):
    i = start
    for count, level in zip(counts, levels, strict=True):
        for k in range(i, i + count):
            mesh.vertices[k].co.z = level * 0.001
        i += count


def raise_part(mesh, start, count, offset):
    for index in range(start, start + count):
        mesh.vertices[index].co.z += offset * 0.001


def bridge():
    section = [
        (-23, 8),
        (-21.8, 10.8),
        (-19, 12),
        (19, 12),
        (21.8, 10.8),
        (23, 8),
        (23, 4),
        (21.8, 1.2),
        (19, 0),
        (-19, 0),
        (-21.8, 1.2),
        (-23, 4),
    ]
    stations = [
        (-223, 202.7),
        (-174, 202.7),
        (-171, 201.8),
        (-167, 198.5),
        (-159, 189.7),
        (-155, 187),
        (-150, 186),
        (-144, 185.8),
        (-133, 185.9),
        (-120, 186.9),
        (-90, 190.7),
        (-64, 192),
        (-10, 192.3),
        (75, 194.4),
        (112, 197.6),
        (146, 201.5),
        (164, 202.7),
        (223, 202.7),
    ]
    for y, bottom in stations:
        yield [((982 + dx, y, bottom + dz), (112, 115, 114) if dz <= 4 else (87, 90, 89)) for dx, dz in section]


def seat_crossbar(rail):
    for i, sign in enumerate((-1, 1)):
        move_ring(rail, 60 + i * 192, 12, (989, sign * 197, 226))
        set_levels(rail, 156 + i * 192, [6], [206])
        set_levels(rail, 192 + i * 192, [6], [205])


def separate_layers():
    guard = objects[covers].data
    belt = objects[tank].data
    rail = objects[ties].data
    seat_crossbar(rail)
    for i in range(2):
        shield_base = 960 * i
        strap_base = 1104 * i
        set_levels(guard, shield_base, [30] * 4, [202.5, 203.8, 205.5, 206.8])
        for root in (120, 192):
            set_levels(guard, shield_base + root, [18] * 4, [198.5, 199.8, 202.2, 203.7])
        raise_part(guard, shield_base + 264, 180, 5.5)
        for rib in range(4):
            set_levels(belt, strap_base + 240 + 72 * rib, [18] * 4, [212.4, 215, 227, 233])
        for j, delta in enumerate([0, 2, 10, 11.5, 11.5, 8, 0, 0]):
            raise_part(belt, strap_base + 528 + j * 12, 12, delta)
        raise_part(belt, strap_base + 624, 24, 11.5)
        raise_part(belt, strap_base + 648, 36, 13.5)
        set_levels(rail, 204 + 192 * i, [12] * 4, [201.2, 204, 228, 232])
    for mesh in (guard, belt, rail):
        mesh.update()


def diagonal(sign):
    a = Vector((982, sign * 197, 0))
    b = Vector((505, sign * 669, 0))
    along = (b - a).normalized()
    across = Vector((-along.y, along.x, 0))
    span = (b - a).length
    stations = [
        (-17, 13, 194.8, 202, 0),
        (-16, 17, 194.5, 202.5, 0),
        (-12, 21, 194.5, 202.5, 0),
        (10, 21.5, 194.5, 202.5, 0),
        (23, 21.5, 194.5, 200, 0),
        (37, 21, 193.5, 197, 0.5),
        (53, 21, 191, 195.4, 1),
        (76, 21, 190.3, 195.4, 1),
        (span - 68, 21, 190.3, 195.4, 1),
        (span - 47, 21, 191, 195.4, 1),
        (span - 30, 21, 192, 196, 0.5),
        (span - 19, 21.5, 193.5, 198, 0),
        (span - 8, 21.5, 193.5, 201, 0),
        (span + 13, 21, 193.5, 201, 0),
        (span + 17, 17, 193.5, 201, 0),
        (span + 18, 13, 193.9, 200.6, 0),
    ]
    for d, width, low, high, rib in stations:
        center = a + along * d
        section = [
            (-1, low + 1.3),
            (-0.975, low + 0.48),
            (-0.91, low),
            (-0.78, low),
            (-0.70, low - 0.4 * rib),
            (-0.61, low - 2.3 * rib),
            (-0.53, low - 2.8 * rib),
            (0.53, low - 2.8 * rib),
            (0.61, low - 2.3 * rib),
            (0.70, low - 0.4 * rib),
            (0.78, low),
            (0.91, low),
            (0.975, low + 0.48),
            (1, low + 1.3),
            (1, high - 1),
            (0.96, high - 0.2),
            (0.91, high),
            (-0.91, high),
            (-0.96, high - 0.2),
            (-1, high - 1),
        ]
        ring = []
        for fraction, z in section:
            point = center + across * (width * fraction) + Vector((0, 0, z))
            tint = (48, 52, 55) if abs(fraction) < 0.7 else (34, 37, 40)
            if z >= high - 1:
                tint = (23, 26, 28)
            ring.append((point, tint))
        yield ring


verify_source()
report = {
    'before': audit(
        [region(carrier, k, k + 72) for k in (1012, 2096)],
        [region(ties, k, k + 48) for k in (84, 276)],
        region(ties, 0, 60),
    )
}
fit_ends()
separate_layers()
steel = 'F48 | E-coated steel'
plates = replace_sections(
    carrier, [range(k, k + 72) for k in (1012, 2096)], [(steel, gussets(-1)), (steel, gussets(1))], flat_strip=5
)
*braces, crossbar = replace_sections(
    ties,
    [range(60), range(84, 132), range(276, 324)],
    [(steel, diagonal(-1)), (steel, diagonal(1)), ('F48 | Alloy casting', bridge())],
)
bpy.context.view_layer.update()
report['after'] = audit(plates, braces, crossbar)
for key, counts in report['after'].items():
    if any(counts if isinstance(counts, list) else [counts]):
        raise ValueError(f'Unexpected intersections in {key}: {counts}')
target, output = sys.argv[sys.argv.index('--') + 1 :]
Path(output).write_text(json.dumps(report, indent=2) + '\n')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(Path(target).resolve()), compress=True, relative_remap=False)
