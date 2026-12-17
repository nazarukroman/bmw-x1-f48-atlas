import hashlib
import json
import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

source = Path(bpy.data.filepath)
target = Path(sys.argv[sys.argv.index('--') + 1])
digest = hashlib.sha256(source.read_bytes()).hexdigest()
if source.resolve() == target.resolve():
    raise ValueError('Choose a separate output file')

scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()
mesh = scene.objects['Cabin trim'].data


def cabin_digest():
    state = hashlib.sha256()
    for collection, key, size, dtype in [
        (mesh.vertices, 'co', 3, np.float32),
        (mesh.loops, 'vertex_index', 1, np.int32),
        (mesh.polygons, 'material_index', 1, np.int32),
    ]:
        data = np.empty(len(collection) * size, dtype=dtype)
        collection.foreach_get(key, data)
        state.update(data.tobytes())
    return state.hexdigest()


if cabin_digest() != '9571d6adfa6b4c56d314fd5f3f25612f7392f4b7fa40a4e62b2184bf1b466389':
    raise ValueError('Expected the original cabin mesh without front headrest guides')
seat_centers = (-354.2058, 372.7576)
post_radius = 6.25
spacing = 138
tree = BVHTree.FromPolygons([v.co * 1000 for v in mesh.vertices], [tuple(f.vertices) for f in mesh.polygons])
segments = 20
axis = Vector((0.2, 0, 1)).normalized()
side = Vector((0, 1, 0))
fore = side.cross(axis)
directions = [fore * cos(tau * j / segments) + side * sin(tau * j / segments) for j in range(segments)]
vertices = []
faces = []
materials = []
uvs = []
report = {'source': digest, 'units': 'mm', 'post_diameter': post_radius * 2, 'spacing': spacing, 'posts': []}


def hit(origin, direction):
    point, _, index, _ = tree.ray_cast(origin, direction, 52)
    if point is None or mesh.polygons[index].material_index != mesh.materials.find('front_seat'):
        raise ValueError('Seat surface not found')
    return point


def ring(origin, radius, offset, direction):
    result = []
    for radial in directions:
        start = origin + radial * radius
        start += axis * ((origin.z - start.z) / axis.z)
        point = hit(start, direction * axis)
        if direction == -1 and offset > 0:
            seat_center = min(seat_centers, key=lambda y: abs(y - origin.y))
            tangent = Vector((0.38, 0.10 if origin.y < seat_center else -0.10, -1))
            point = start + axis * (tangent.dot(hit(origin, -axis) - start) / tangent.dot(axis))
        result.append(len(mesh.vertices) + len(vertices))
        vertices.append((point + axis * offset) / 1000)
    return result


def connect(a, b, material, low, high):
    for j in range(segments):
        k = (j + 1) % segments
        faces.append((a[j], a[k], b[k], b[j]))
        u = j / segments
        v = (j + 1) / segments
        uvs.extend(((u, low), (v, low), (v, high), (u, high)))
        materials.append(material)


def sleeve(origin, profile, direction):
    rings = [ring(origin, radius, offset, direction) for radius, offset in profile]
    for i, a in enumerate(rings):
        connect(a, rings[(i + 1) % len(rings)], plastic, i / len(rings), (i + 1) / len(rings))


def post(origin):
    a = ring(origin, post_radius, -10, -1)
    b = ring(origin, post_radius, 10, 1)
    connect(a, b, metal, 0, 1)
    for band, sign in [(a, -1), (b, 1)]:
        center = len(mesh.vertices) + len(vertices)
        vertices.append((hit(origin, sign * axis) + axis * (sign * 10)) / 1000)
        for j in range(segments):
            k = (j + sign) % segments
            faces.append((center, band[j], band[k]))
            uvs.append((0.5, 0.5))
            uvs.extend(
                (0.5 + 0.49 * cos(tau * n / segments), 0.5 + 0.49 * sin(tau * n / segments)) for n in (j, k)
            )
            materials.append(metal)
    sleeve(
        origin,
        [
            (6.1, -3),
            (13.6, -3),
            (13.6, 1.6),
            (13.4, 2.35),
            (12.8, 2.9),
            (10.0, 3.0),
            (9.65, 3.4),
            (9.5, 4.95),
            (8.95, 5.5),
            (6.55, 5.5),
            (6.1, 5.1),
        ],
        -1,
    )
    sleeve(origin, [(6.1, -1.4), (7.9, -1.4), (8.6, -0.8), (8.75, 2.5), (6.1, 2.5)], 1)
    shoulder = hit(origin, -axis)
    cushion = hit(origin, axis)
    gap = (cushion - shoulder).length
    if not 14 < gap < 24:
        raise ValueError('Unexpected headrest clearance')
    report['posts'].append(
        {
            'shoulder': [round(x, 3) for x in shoulder],
            'headrest': [round(x, 3) for x in cushion],
            'gap': round(gap, 3),
        }
    )


def normals():
    data = np.empty((len(mesh.loops), 3), np.float32)
    mesh.corner_normals.foreach_get('vector', data.ravel())
    return data


def append_guides():
    first_vertex = len(mesh.vertices)
    first_face = len(mesh.polygons)
    first_loop = len(mesh.loops)
    original = normals()

    mesh.vertices.add(len(vertices))
    for i, v in enumerate(vertices):
        mesh.vertices[first_vertex + i].co = v
    mesh.loops.add(len(uvs))
    mesh.polygons.add(len(faces))
    cursor = first_loop
    for i, face in enumerate(faces):
        poly = mesh.polygons[first_face + i]
        poly.loop_start = cursor
        poly.material_index = materials[i]
        poly.use_smooth = len(face) == 4
        for index in face:
            mesh.loops[cursor].vertex_index = index
            cursor += 1
    for i, uv in enumerate(uvs):
        mesh.uv_layers.active.uv[first_loop + i].vector = uv
    mesh.update(calc_edges=True)
    if mesh.validate(verbose=True):
        raise ValueError('Invalid geometry')
    current = normals()
    if not np.array_equal(original, current[:first_loop]):
        raise ValueError('Original upholstery normals changed')
    report['added'] = {'vertices': len(vertices), 'faces': len(faces), 'triangles': len(uvs) - 2 * len(faces)}


metal = len(mesh.materials)
mesh.materials.append(bpy.data.materials['Cabin | satin aluminium'])
plastic = len(mesh.materials)
mesh.materials.append(bpy.data.materials['Seat | armrest insert'])
for center in seat_centers:
    for lateral in (-spacing / 2, spacing / 2):
        post(Vector((378, center + lateral, 1162)))
append_guides()
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, relative_remap=False)
report['result'] = hashlib.sha256(target.read_bytes()).hexdigest()
target.with_suffix('.json').write_text(json.dumps(report, indent=2) + '\n')
