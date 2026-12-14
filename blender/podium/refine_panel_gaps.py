import json
import sys
from itertools import pairwise
from pathlib import Path

import bmesh
import bpy
import numpy as np

scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()
objects = scene.objects
target = Path(sys.argv[sys.argv.index('--') + 1])
report = {}
midplane = 0.625
shadow_name = 'Panel | recessed flange'

if shadow_name in bpy.data.materials:
    raise ValueError('Apply once to the master before panel fitting')

shadow = bpy.data.materials.new(shadow_name)
if not shadow.node_tree:
    shadow.use_nodes = True
shadow.diffuse_color = (0.012, 0.014, 0.017, 1)
bs = shadow.node_tree.nodes['Principled BSDF']
bs.inputs['Base Color'].default_value = shadow.diffuse_color
bs.inputs['Roughness'].default_value = 0.84
bs.inputs['Specular IOR Level'].default_value = 0.15


def unit(v):
    return v / np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def fade(t):
    u = np.clip(t, 0, 1)
    return u * u * (3 - 2 * u)


def curve(s, points, query):
    i = np.clip(np.searchsorted(s, query) - 1, 0, len(s) - 2)
    h = (s[i + 1] - s[i])[..., None]
    u = (query - s[i])[..., None] / h
    d = np.gradient(points, s, axis=0)
    return (
        points[i]
        + (points[i + 1] - points[i]) * u * u * (3 - 2 * u)
        + h * u * (1 - u) * ((1 - u) * d[i] - u * d[i + 1])
    )


def read_vectors(items, name):
    values = np.empty((len(items), 3), np.float32)
    items.foreach_get(name, values.ravel())
    return values.astype(float)


expected_meshes = {
    'Body trim': (119945, 137586),
    'Driver door trim.001': (12749, 22057),
    'Front fender L': (8713, 16019),
    'Front fender R': (8717, 16019),
    'Front bumper cover': (12976, 12434),
    'Rear bumper shoulder': (589, 928),
}


class Panel:
    def __init__(self, name):
        self.name = name
        ob = objects[name]
        self.mesh = mesh = ob.data
        if (len(mesh.vertices), len(mesh.polygons)) != expected_meshes[name]:
            raise ValueError(f'Unexpected source topology for {name}')
        self.matrix = np.array(ob.matrix_world)
        self.start = (
            read_vectors(mesh.vertices, 'co') @ self.matrix[:3, :3].T * 1000 + self.matrix[:3, 3] * 1000
        )
        self.xyz = self.start.copy()
        self.normals = read_vectors(mesh.corner_normals, 'vector')
        self.vertices = np.empty(len(mesh.loops), np.int32)
        mesh.loops.foreach_get('vertex_index', self.vertices)
        self.faces = np.empty(len(mesh.polygons), np.int32)
        mesh.polygons.foreach_get('loop_start', self.faces)
        self.faces = np.append(self.faces, len(mesh.loops))
        self.indices = np.empty(len(mesh.polygons), np.int32)
        mesh.polygons.foreach_get('material_index', self.indices)
        self.paint = mesh.materials.find('CarPaint')
        self.discard = set()
        self.additions = []

    @property
    def shade(self):
        index = self.mesh.materials.find(shadow_name)
        if index < 0:
            index = len(self.mesh.materials)
            self.mesh.materials.append(shadow)
        return index

    def selection(self, start, end):
        return np.unique(self.vertices[self.faces[start] : self.faces[end + 1]])

    def strip(self, rows, normals, materials):
        for a, b, na, nb in zip(rows, rows[1:], normals, normals[1:]):
            for j, mat in enumerate(materials):
                q = np.array([a[j], b[j], b[j + 1], a[j + 1]])
                n = np.array([na[j], nb[j], nb[j + 1], na[j + 1]])
                if np.dot(np.cross(q[1] - q[0], q[-1] - q[0]), n.sum(0)) < 0:
                    q, n = q[::-1], n[::-1]
                self.additions.append((q, n, mat))

    def commit(self):
        mesh = self.mesh
        base = len(mesh.polygons)
        inv = np.linalg.inv(self.matrix[:3, :3])
        origin = self.matrix[:3, 3]
        local = (self.xyz / 1000 - origin) @ inv.T
        mesh.vertices.foreach_set('co', local.astype(np.float32).ravel())
        mesh.polygons.foreach_set('material_index', self.indices)
        mesh.update()
        split = self.normals
        if self.additions or self.discard:
            bm = bmesh.new()
            bm.from_mesh(mesh)
            ids = bm.loops.layers.int.new('seam_loop')
            old = []
            for i, face in enumerate(bm.faces):
                if i in self.discard:
                    old.append(face)
                    continue
                for j, loop in enumerate(face.loops):
                    loop[ids] = self.faces[i] + j
            if old:
                bmesh.ops.delete(bm, geom=old, context='FACES')
            fresh = []
            cache = {}
            for q, n, mat in self.additions:
                ring = []
                for pos in (q / 1000 - origin) @ inv.T:
                    key = tuple(np.round(pos, 8))
                    if key not in cache:
                        cache[key] = bm.verts.new(pos)
                    ring.append(cache[key])
                face = bm.faces.new(ring)
                face.material_index = mat
                face.smooth = True
                for loop, normal in zip(face.loops, n):
                    loop[ids] = len(split) + len(fresh)
                    fresh.append(normal @ self.matrix[:3, :3])
            bm.normal_update()
            bm.to_mesh(mesh)
            bm.free()
            keys = mesh.attributes['seam_loop']
            lookup = np.empty(len(mesh.loops), dtype=np.int32)
            keys.data.foreach_get('value', lookup)
            mesh.attributes.remove(keys)
            split = np.vstack((split, fresh))[lookup]
        mesh.normals_split_custom_set(split.astype(np.float32))
        mesh.update()
        report[self.name] = {
            'moved': int(np.count_nonzero(np.linalg.norm(self.start - self.xyz, axis=1) > 0.001)),
            'oldFaces': base,
            'newFaces': len(mesh.polygons),
        }


body = Panel('Body trim')
bumper = Panel('Rear bumper shoulder')


def rear_joint(side):
    path = np.array(
        [
            [1540, 898.2, 766.1],
            [1631, 890.7, 784.1],
            [1719, 875.1, 801.9],
            [1782, 861.7, 816.1],
            [1833, 848.1, 833.5],
            [1869, 836.3, 857],
            [1896, 824.0, 887.2],
            [1910, 816.4, 909.1],
        ]
    )
    path[:, 1] = midplane + side * (path[:, 1] - midplane)
    key = np.array([1, 0, 0.56])
    s = path @ key
    marks = [s]
    todo = []
    for panel, walls, skin, sign in [
        (
            body,
            [10803, 10804, *range(10807, 10813), 10815, 10816, 10824, 10825],
            [10654, 10657, 10658, 10660, 10669, 10676],
            1,
        ),
        (bumper, [807, 808, *range(811, 821), 823, 824], [447, 449, 451, 453, 462, 464, 466], -1),
    ]:
        if side < 0:
            if sign > 0:
                walls = [i + 424 for i in walls]
                skin = [11068, 11072, 11073, 11074, 11086, 11101]
            else:
                walls = [i - 446 for i in walls]
                skin = [0, 2, 4, 6, 17, 18, 19]
        panel.discard.update(walls)
        edge = np.vstack([panel.start[panel.selection(i, i)] for i in walls])
        edge = np.unique(edge, axis=0)
        edge = edge[side * (edge[:, 1] - curve(s, path, edge @ key)[:, 1]) > -3]
        edge = edge[np.argsort(edge @ key)]
        assert len(edge) == len(skin) + 1, (panel.name, edge)
        knots = edge @ key
        knots[0], knots[-1] = s[0], s[-1]
        marks.append(knots)
        todo.append((panel, edge, knots, skin, sign))

    def section(t):
        point = curve(s, path, t)
        tangent = unit(curve(s, path, t + 0.1) - curve(s, path, t - 0.1))
        normal = unit(
            np.stack(
                [
                    np.interp(t, s, [0.072, 0.123, 0.172, 0.206, 0.226, 0.245, 0.253, 0.26]),
                    np.full_like(t, side),
                    np.interp(t, s, [0.019, 0.059, 0.096, 0.111, 0.119, 0.154, 0.167, 0.18]),
                ],
                axis=-1,
            )
        )
        cross = unit(np.cross(tangent, normal)) * side
        return point, cross, normal

    def rim(t, sign):
        p, c, n = section(t)
        return p + sign * c * 1.42, n

    t = np.unique(np.concatenate(marks + [np.linspace(s[0], s[-1], 46)]))
    for panel, edge, knots, skin, sign in todo:
        q, nn = rim(knots, sign)
        near = (panel.start[:, 0] > 1530) & (panel.start[:, 0] < 1920) & (side * panel.start[:, 1] > 800)
        for orig, point, normal in zip(edge, q, nn):
            v = np.where(near)[0]
            same = v[np.linalg.norm(panel.start[v] - orig, axis=1) < 0.04]
            panel.xyz[same] = point
            mask = np.isin(panel.vertices, same) & (panel.normals[:, 1] * side > 0.85)
            panel.normals[mask] = normal
        for face in skin:
            loops = np.arange(panel.faces[face], panel.faces[face + 1])
            vs = panel.vertices[loops]
            pts = panel.start[vs]
            dist = np.linalg.norm(pts[:, None] - edge, axis=2)
            apex = int(np.argmax(dist.min(1)))
            a, b = dist[(apex + 1) % 3].argmin(), dist[(apex + 2) % 3].argmin()
            assert abs(a - b) == 1
            lo, hi = sorted([knots[a], knots[b]])
            times = t[(t >= lo) & (t <= hi)]
            row, n = rim(times if a < b else times[::-1], sign)
            for i in range(len(row) - 1):
                panel.additions.append(
                    (
                        np.array([panel.xyz[vs[apex]], row[i], row[i + 1]]),
                        np.array([panel.normals[loops[apex]], n[i], n[i + 1]]),
                        panel.paint,
                    )
                )
            panel.discard.add(face)
        p, c, n = section(t)
        c = c * sign
        offsets = [(1.42, 0, 0), (1.18, 0.08, 0.47), (1.06, 0.38, 1.9), (1.1, 2.85, 5.5)]
        rows = np.stack([p + c * u - n * d for u, d, r in offsets], axis=1)
        normals = np.stack([unit(n - c * r) for u, d, r in offsets], axis=1)
        panel.strip(rows, normals, [panel.paint, panel.shade, panel.shade])
    p, c, n = section(t)
    body.strip(np.stack([p + c * x - n * 2.65 for x in [-2.5, 2.5]], 1), np.stack([n, n], 1), [body.shade])


for side in [-1, 1]:
    rear_joint(side)


nose = Panel('Front bumper cover')
wings = [Panel('Front fender L'), Panel('Front fender R')]


def front_joint(side, wing):
    guide = np.array(
        [
            [-1499.6, 902.35, 785.6],
            [-1519.2, 900.96, 805.25],
            [-1539.7, 899.47, 824.14],
            [-1544, 897.72, 827.92],
            [-1559.8, 887.4, 838.15],
            [-1571.9, 879.4, 846.1],
            [-1587, 868.9, 856.45],
            [-1601, 858.9, 865.2],
        ]
    )
    guide[:, 1] = midplane + side * (guide[:, 1] - midplane)
    key = np.array([-1, 0, 1])
    s = guide @ key

    def sample(t):
        local = curve(s, guide, t)
        tangent = unit(curve(s, guide, t + 0.05) - curve(s, guide, t - 0.05))
        normal = unit(
            np.stack(
                [
                    np.interp(t, s, [-0.03, -0.06, -0.095, -0.155, -0.185, -0.192, -0.18, -0.18]),
                    np.full_like(t, side),
                    np.interp(t, s, [0.04, 0.134, 0.24, 0.49, 0.61, 0.64, 0.67, 0.7]),
                ],
                1,
            )
        )
        return local, unit(np.cross(normal, tangent)) * side, normal

    wing.indices[440:464] = wing.shade
    wing.indices[432:440] = wing.mesh.materials.find('Weather seal')
    nose.indices[7665 if side > 0 else 9901] = nose.shade
    bands = [0, 32, 2876] if side > 0 else [3656, 1352, 64]
    for start in bands:
        for i in range(start, start + 16):
            if abs(nose.normals[nose.faces[i] : nose.faces[i + 1], 1].mean()) < 0.58:
                nose.indices[i] = nose.shade

    corner = 36 if side > 0 else 1362
    nose.indices[corner] = nose.paint
    nose.indices[37 if side > 0 else 1361] = nose.paint
    for vertex, x, y, z in [
        (3200 if side > 0 else 4445, -1584.7, 867.8, 852.85),
        (14 if side > 0 else 6, -1587.8, 865.75, 854.72),
        (3201 if side > 0 else 4446, -1584.2, 864.7, 853.22),
    ]:
        assert abs(nose.start[vertex, 0] - x) < 3
        nose.xyz[vertex] = [x, midplane + side * (y - midplane), z]
    for j in [corner, 37 if side > 0 else 1361]:
        loops = np.arange(nose.faces[j], nose.faces[j + 1])
        nose.normals[loops] = sample(nose.xyz[nose.vertices[loops]] @ key)[2]
    for vertex, normal in [
        (5455 if side > 0 else 3277, [-0.25, side * 0.78, 0.58]),
        (5876 if side > 0 else 6631, [-0.18, side * 0.77, 0.61]),
        (14 if side > 0 else 6, [-0.25, side * 0.72, 0.65]),
        (3200 if side > 0 else 4445, [-0.21, side * 0.73, 0.65]),
    ]:
        nose.normals[nose.vertices == vertex] = unit(np.array(normal))
    for panel, sign, landmarks in [
        (
            wing,
            1,
            [
                [-1497.85, 902.44, 786.75],
                [-1518.36, 901, 806.4],
                [-1538.87, 899.57, 825.85],
                [-1540.64, 898.91, 827.14],
                [-1542.41, 898.26, 828.43],
                [-1571.61, 878.64, 847.4],
            ],
        ),
        (
            nose,
            -1,
            [
                [-1511.1, 901.5, 795.5],
                [-1520.1, 900.8, 804.1],
                [-1528, 900.3, 811.7],
                [-1534.4, 899.8, 817.8],
                [-1538.9, 899.4, 822],
                [-1542.3, 898.7, 825.2],
                [-1546.7, 896.3, 828],
                [-1552.2, 892.7, 831.5],
                [-1559.6, 887.7, 836.4],
                [-1569, 881.2, 842.6],
                [-1577.45, 875.31, 848.22],
            ],
        ),
    ]:
        for x, y, z in landmarks:
            d = np.linalg.norm(panel.start - [x, midplane + side * (y - midplane), z], axis=1)
            assert d.min() < 0.26, (side, x, y, z, d.min())
            choose = d < 0.26
            t = panel.start[choose] @ key
            p, c, n = sample(t)
            delta = sign * 1.13 * c
            delta[:, 1] = -side * (delta[:, 0] * n[:, 0] + delta[:, 2] * n[:, 2]) / np.abs(n[:, 1])
            panel.xyz[choose] = p + delta
            loops = np.where(choose[panel.vertices])[0]
            bright = loops[panel.normals[loops, 1] * side > 0.355]
            panel.normals[bright] = n[0]
    gasket = np.array(
        [
            [-1586.6, 865.75, 854.65],
            [-1590.1, 864.1, 856.8],
            [-1594.1, 861.8, 859.55],
            [-1598.6, 858.6, 863.1],
            [-1602, 856, 865.5],
        ]
    )
    gasket[:, 1] = midplane + side * (gasket[:, 1] - midplane)
    spans = np.array([1.2, 3.6, 4, 1.85, 0.3])[:, None]
    rows = np.stack([gasket + [0, -side * 1.4, 1.4], gasket + spans * [0, -side * 0.15, -1]], 1)
    nose.strip(rows, np.broadcast_to(unit(np.array([-0.2, side, 0.6])), rows.shape), [nose.shade])
    border = np.array(
        [
            [-1598.6, 858.6, 863.1],
            [-1604, 856.6, 866.9],
            [-1610, 853.4, 869.3],
            [-1620, 847.4, 873.9],
            [-1630, 841.7, 878.1],
            [-1640, 835.6, 882.45],
            [-1650, 828.8, 886.28],
            [-1660, 822.2, 890.3],
            [-1671, 813.8, 894.6],
        ]
    )
    border[:, 1] = midplane + side * (border[:, 1] - midplane)
    reach = np.array([0.24, 0.87, 1.34, 1.82, 1.8, 1.86, 1.74, 1.31, 0.18])[:, None]
    rows = np.stack([border + reach * [0, -side * 0.9, 0.89], border + reach * [0, side * 0.55, -1.18]], 1)
    nose.strip(rows, np.broadcast_to(unit(np.array([-0.2, side, 0.6])), rows.shape), [nose.shade])
    times = np.linspace(s[0] - 2, s[-2] - 2, 29)
    p, c, n = sample(times)
    rows = np.stack([p + c * x - n * 4.1 for x in [-2.3, 2.3]], 1)
    nose.strip(rows, np.stack([n, n], 1), [nose.shade])


for side, wing in zip([-1, 1], wings):
    front_joint(side, wing)


def fuel_door():
    start = 99205
    skin = body.selection(95000, start - 1)

    def ring(outer):
        strips = []
        for j in range(20):
            opening = j in [0, 3, 6, 8, 10, 12, 14, 15, 16, 17, 19]
            first = start + j * 50 + (0 if outer == opening else 1000)
            strips.append(body.selection(first, first + 49))
        ids = np.intersect1d(skin, np.concatenate(strips))
        x, _, z = body.start[ids].T
        return ids[np.argsort(np.arctan2(z - 1020, x - 1428))]

    a, b = ring(True), ring(False)
    assert len(a) == len(b) == 100
    centre = (body.start[a] + body.start[b]) * 0.5
    loops = slice(body.faces[95000], body.faces[start])
    n = np.zeros_like(body.start)
    np.add.at(n, body.vertices[loops], body.normals[loops])
    normal = unit(unit(n[a]) + unit(n[b]))
    assert np.all(normal[:, 1] > 0.56)
    for _ in range(5):
        prev, nxt = np.roll(centre, 1, 0), np.roll(centre, -1, 0)
        left, right = np.linalg.norm(centre - prev, axis=1), np.linalg.norm(nxt - centre, axis=1)
        mid = prev + (nxt - prev) * (left / (left + right))[:, None]
        step = (mid - centre) * np.minimum(0.6, 18 / (left * right))[:, None]
        centre += step - normal * np.sum(step * normal, axis=1)[:, None]
    for lo, hi, first, last in [
        (10, 19, (1298.2, 944), (1304.1, 935.1)),
        (27, 37, (1545.1, 942.1), (1555.6, 950)),
        (59, 70, (1542.2, 1098.5), (1530, 1105.1)),
        (76, 87, (1321, 1094), (1313.2, 1086.1)),
    ]:
        chord = np.linalg.norm(np.diff(centre[lo : hi + 1, ::2], axis=0), axis=1)
        u = np.r_[0, np.cumsum(chord) / chord.sum()][:, None]
        if lo == 27:
            u[1:, 0] = np.interp(u[1:, 0], [0, u[1, 0], 1], [0, 0.253, 1])
        if lo == 10:
            u[:-1, 0] = np.interp(u[:-1, 0], [0, u[-2, 0], 1], [0, 0.695, 1])
        v = 1 - u
        section = centre[lo : hi + 1]
        flat = v**3 * section[0, ::2] + 3 * v**2 * u * first + 3 * v * u**2 * last + u**3 * section[-1, ::2]
        diff = flat - section[:, ::2]
        ns = normal[lo : hi + 1]
        section[:, ::2] = flat
        section[:, 1] -= np.sum(ns[:, ::2] * diff, axis=1) / ns[:, 1]
    lengths = np.linalg.norm(np.roll(centre, -1, axis=0) - centre, axis=1)
    arc = np.r_[0, np.cumsum(lengths)]
    basis = np.eye(len(a))
    rates = (np.roll(basis, -1, axis=0) - basis) / lengths[:, None]
    turns = rates - np.roll(rates, 1, axis=0)
    weight = np.clip(1 / (lengths + np.roll(lengths, 1)), 0.027, 0.3)
    smooth = np.linalg.solve(basis + turns.T @ (weight[:, None] * turns) * 143, centre[:, ::2])
    diff = smooth - centre[:, ::2]
    offset = np.clip(1.18 / np.maximum(0.01, np.linalg.norm(diff, axis=1)), 0, 1)
    centre[:, ::2] += offset[:, None] * diff
    centre[:, 1] -= offset * (diff * normal[:, ::2]).sum(1) / normal[:, 1]

    intervals = np.maximum(2, np.ceil(lengths / 4.0).astype(int))
    starts = np.r_[0, np.cumsum(intervals)]
    parameters = np.interp(np.arange(starts[-1]), starts, arc)
    extended = np.r_[-lengths[-1], arc, arc[-1] + lengths[0]]

    def sample(values):
        return curve(extended, np.vstack([values[-1], values, values[:2]]), parameters)

    centre = sample(centre)
    normal = unit(sample(normal))
    tangent = unit(unit(centre - np.roll(centre, 1, 0)) + unit(np.roll(centre, -1, 0) - centre))
    radial = unit(np.cross(normal, tangent))
    assert (np.sum(radial[starts[:-1]] * (body.start[a] - body.start[b]), axis=1) > 0).all()
    profile = [
        (1.38, 0, 0),
        (1.18, 0.052, 0.37),
        (1.065, 0.33, 1.45),
        (1.12, 2.15, 5),
        (-1.12, 2.15, -5),
        (-1.065, 0.33, -1.45),
        (-1.18, 0.052, -0.37),
        (-1.38, 0, 0),
    ]
    pos = np.stack([centre + r * radial - d * normal for r, d, k in profile], axis=1)
    ns = np.stack([unit(normal - k * radial) for r, d, k in profile], axis=1)
    body.xyz[a] = pos[starts[:-1], 0]
    body.xyz[b] = pos[starts[:-1], -1]
    body.discard.update(range(start, start + 3000))
    repeat = np.r_[0 : len(pos), 0]
    body.strip(pos[repeat], ns[repeat], [body.paint] + [body.shade] * 5 + [body.paint])
    for ring_ids, col in [(a, 0), (b, -1)]:
        order = {vertex: i for i, vertex in enumerate(ring_ids)}
        count = 0
        for face in range(95000, start):
            ls = np.arange(body.faces[face], body.faces[face + 1])
            vs = body.vertices[ls]
            if sum(index in order for index in vs) != 2:
                continue
            assert len(vs) == 3
            apex = next(j for j, index in enumerate(vs) if index not in order)
            i, j = order[vs[(apex + 1) % 3]], order[vs[(apex + 2) % 3]]
            assert (j - i) % len(a) in [1, len(a) - 1]
            forward = (j - i) % len(a) == 1
            edge = i if forward else j
            seq = np.arange(starts[edge], starts[edge + 1] + 1) % len(pos)
            if not forward:
                seq = seq[::-1]
            for u, v in pairwise(seq):
                q = np.array([body.xyz[vs[apex]], pos[u, col], pos[v, col]])
                n = np.array([body.normals[ls[apex]], ns[u, col], ns[v, col]])
                body.additions.append((q, n, body.paint))
            body.discard.add(face)
            count += 1
        assert count == len(a)
    widths = np.linalg.norm(body.start[a] - body.start[b], axis=1)
    report['flapLandMm'] = {'before': [float(widths.min()), float(widths.max())], 'after': 2.76}


fuel_door()


driver = Panel('Driver door trim.001')


def door_skin(panel, first, rear):
    ids = panel.selection(first, first + 12111)
    x, y, z = panel.start[ids].T

    def line(knots):
        heights, run = np.array(knots).T
        return np.interp(z, heights, run)

    start = line(
        [
            (350, -820),
            (450, -832),
            (605, -849),
            (720, -857),
            (815, -858),
            (880, -853),
            (949, -836.5),
            (1010, -810),
            (1036, -794),
            (1100, -734),
        ]
    )
    middle = line(
        [
            (355, 181),
            (402, 177),
            (500, 171),
            (650, 167),
            (760, 166.5),
            (820, 169),
            (875, 177),
            (923, 187),
            (983, 201),
            (1045, 221),
            (1073, 235),
            (1100, 250),
        ]
    )
    end = line(
        [
            (775, 1121),
            (824, 1140.4),
            (894, 1166.2),
            (942, 1183.6),
            (989, 1194.4),
            (1027, 1198.7),
            (1051, 1197.1),
            (1091, 1187.5),
            (1144, 1168),
            (1166, 1154),
        ]
    )

    def weight(delta):
        return fade((42 - np.abs(delta)) / 31)

    dx = weight(x - middle) * (-0.55 if rear else 0.55)
    if rear:
        dx += weight(x - end) * fade((z - 770) / 45) * 1.02
    else:
        dx -= weight(x - start) * 0.41
    panel.xyz[ids, 0] += dx
    panel.xyz[ids, 1] += (
        np.sign(y) * dx * np.interp(x, [-870, -700, 180, 1060, 1200], [0.015, 0.02, -0.012, -0.046, -0.055])
    )


def belt_moulding(panel, first, rear):
    ids = panel.selection(first - 1420, first + 1847)
    x, y, _ = panel.start[ids].T
    dx = fade((47 - abs(x - 237)) / 37) * (-1.39 if rear else 1.39)
    if rear:
        dx += 2.46 * fade((x - 1110) / 39)
    panel.xyz[ids, 0] += dx
    panel.xyz[ids, 1] -= np.sign(y) * dx * np.interp(x, [220, 700, 1158], [0.004, 0.026, 0.071])
    panel.xyz[ids, 2] += dx * np.interp(x, [220, 700, 1158], [0.067, 0.072, 0.119])


def lower_moulding(panel, first, rear):
    ids = panel.selection(first, first + (81 if rear else 61))
    x, _, z = panel.start[ids].T
    weight = fade((48 - abs(x - 180)) / 31)
    centre = 177.4 + 0.084 * (398 - z)
    panel.xyz[ids, 0] += weight * (centre + (1.76 if rear else -1.76) - x)


def a_pillar(wing, side):
    control = np.array([[-730.08, 785.24, 1108.47], [-756.16, 767.98, 1137.54], [-766.76, 740.25, 1145.96]])
    control[:, 1] = midplane + side * (control[:, 1] - midplane)
    refs = body.start[body.selection(123320, 123415)]
    nearest = curve(np.array([0.0, 6.0, 11.0]), control, np.linspace(0, 11, 46))
    pts = refs[np.linalg.norm(refs[:, None] - nearest, axis=2).min(1) < 5]
    if len(pts) < 16:
        raise ValueError('A-pillar edge is missing')
    step = np.array([4.48, -side * 1.22, 3.32])
    ids = np.where((wing.start[:, 0] > -820) & (wing.start[:, 2] > 1060))[0]
    points = wing.start[ids]
    near = np.linalg.norm(points[:, None] - (pts - step), axis=2).min(1)
    w = fade((32 - near) / 27) * fade((points[:, 2] - 1090) / 19)
    wing.xyz[ids] += (0.393 * w)[:, None] * step
    corner = wing.xyz[ids] - [-734.5, side * 786.275 + midplane, 1103]
    taper = fade((15 - np.linalg.norm(corner, axis=1)) / 12)
    wing.xyz[ids] += taper[:, None] * [3.86, -side * 0.54, 1.46]
    contour = np.array(
        [
            [-793, 783, 1040],
            [-777, 781, 1058],
            [-766, 780, 1070],
            [-753, 778, 1080],
            [-742, 776, 1090],
            [-734, 777, 1102],
        ]
    )
    contour[:, 1] = midplane + side * (contour[:, 1] - midplane)
    rows = np.stack([contour + offset for offset in [[-12, 0, 0], [0, side * 1.7, 0], [9, -side * 8, 0]]], 1)
    wing.strip(rows, np.broadcast_to(unit(np.array([0.23, side, 0.12])), rows.shape), [wing.shade, wing.shade])


for panel, skin, belt, foot, rear in [
    (body, 78924, 107603, 12797, False),
    (driver, 417, 18669, 31, False),
    (body, 62092, 104335, 12495, True),
    (body, 45260, 112840, 12413, True),
]:
    door_skin(panel, skin, rear)
    belt_moulding(panel, belt, rear)
    lower_moulding(panel, foot, rear)

for wing, side in zip(wings, [-1, 1]):
    a_pillar(wing, side)


def roof_joint():
    body.indices[33565:33590] = body.shade
    ids = body.selection(19265, 38888)
    x, y, z = body.start[ids].T
    d = x - 1588
    side = np.sign(y - midplane)
    t = abs(y - midplane) - 0.083 * d - z - 0.000098 * d * d + 1495
    control = np.array(
        [
            (0, 1586.5),
            (250, 1587),
            (420, 1587.9),
            (510, 1588.4),
            (555, 1590.9),
            (592, 1596.8),
            (629, 1609.5),
            (662, 1626),
            (698, 1647.8),
            (719, 1663),
            (753, 1691),
            (786, 1727),
            (830, 1778),
        ]
    )
    joint = curve(control[:, 0], control[:, 1:2], np.clip(t, 0, 830))[:, 0]
    delta = joint - x
    mask = fade((696 - t) / 140) * fade((28 - abs(delta)) / 22)
    move = 0.485 * mask * np.clip(delta / 1.2, -1, 1)
    body.xyz[ids, 0] += move
    body.xyz[ids, 1] -= 0.061 * move * side
    body.xyz[ids, 2] -= (0.144 + 0.000196 * d) * move

    rail = body.selection(8607, 9530)
    x, y, z = body.start[rail].T
    spread = fade((x - 1508) / 78)
    outside = fade((np.abs(y - midplane) - 499) / 17)
    body.xyz[rail, 1] += np.sign(y - midplane) * spread * (6.08 * outside - 1.26 * (1 - outside))
    body.xyz[rail, 0] -= spread * 0.48
    body.xyz[rail, 2] += spread * (1.32 - outside * 0.32)


roof_joint()

for panel in [body, bumper, nose, driver, *wings]:
    panel.commit()
bpy.context.view_layer.update()
print('REVIEW', json.dumps(report))
Path(sys.argv[-1]).write_text(json.dumps(report, indent=2) + '\n')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target.resolve()), compress=True, relative_remap=False)
