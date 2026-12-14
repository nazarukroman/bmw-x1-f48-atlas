import json
import sys
from math import cos, pi, radians, sin
from pathlib import Path

import bmesh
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
if objects['Rear wheelhouse closing flange'].data.materials.find('Wheelhouse | charcoal felt') >= 0:
    raise ValueError('Use the pre-review master as input. The wheelhouses are already fitted.')


def saturate(x):
    return min(1, max(0, x))


def material(name, color, metal, rough, coat=0, gloss=0.16, emission=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    mat.diffuse_color = (*color, 1)
    bs = mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*color, 1)
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Coat Weight'].default_value = coat
    bs.inputs['Coat Roughness'].default_value = gloss
    if emission:
        bs.inputs['Emission Color'].default_value = (*emission[0], 1)
        bs.inputs['Emission Strength'].default_value = emission[1]
    return mat


def slot(mesh, mat):
    index = mesh.materials.find(mat.name)
    if index < 0:
        index = len(mesh.materials)
        mesh.materials.append(mat)
    return index


def tree(name):
    obj = objects[name]
    return BVHTree.FromPolygons(
        [obj.matrix_world @ v.co for v in obj.data.vertices], [list(p.vertices) for p in obj.data.polygons]
    )


def grid(bm, rows, materials, reverse=False, wrap=False):
    previous = []
    for points in rows:
        vs = [bm.verts.new(co) for co in points]
        if previous:
            for i in range(0 if wrap else 1, len(vs)):
                corners = (previous[i - 1], vs[i - 1], vs[i], previous[i])
                f = bm.faces.new(corners[::-1] if reverse else corners)
                f.material_index = materials[i - 1]
                f.smooth = True
        previous = vs


def fit_pan():
    ob = objects['Floor pan']
    before = tree(ob.name)
    inv = ob.matrix_world.inverted()
    moved = []
    for v in ob.data.vertices:
        p = ob.matrix_world @ v.co
        x, y, z = p * 1000
        if x < 1930 or abs(y) < 612 or z > 469:
            continue
        t = saturate((x - 1930) / 128)
        shift = (61 if z < 325 else 56) * t
        p.x -= shift * 0.001
        if z < 325:
            p.z += (0.022 - 0.015 * saturate((z - 283.5) / 39)) * t
        v.co = inv @ p
        moved.append(shift)
    ob.data.update()
    after = tree(ob.name)
    panels = ['Rear bumper textured valance', 'Rear apron xLine', 'Rear bumper painted return']
    report['rearFloor'] = {'adjustedVertices': len(moved), 'maxLongitudinalShiftMm': round(max(moved), 2)}
    for name in panels:
        surface = tree(name)
        report['rearFloor'][name] = [len(before.overlap(surface)), len(after.overlap(surface))]
        assert not after.overlap(surface), name


def rear_liners():
    felt = material('Wheelhouse | charcoal felt', (0.0057, 0.0068, 0.008), 0, 0.89)
    edge = material('Wheelhouse | return', (0.010, 0.012, 0.014), 0.02, 0.64)
    table = [-10, 0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200]
    radius = [
        397,
        400,
        402,
        404,
        412,
        422,
        432,
        436,
        432,
        426,
        422,
        422,
        424,
        430,
        430,
        424,
        416,
        406,
        400,
        400,
        410,
        424,
    ]
    outer = [
        812,
        830,
        842,
        853,
        862,
        870,
        877,
        882,
        886,
        889,
        891,
        891,
        892,
        892,
        892,
        890,
        887,
        882,
        874,
        862,
        851,
        840,
    ]
    report['rearLiners'] = {}
    for side, suffix, wheel in [(-1, '', 'Left'), (1, '.001', 'Right')]:
        obj = objects['Rear wheelhouse closing flange' + suffix]
        mesh = obj.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        liner = slot(mesh, felt)
        lip = slot(mesh, edge)
        rows = []
        origin = objects['WheelRear' + wheel].matrix_world.translation
        for angle in np.linspace(-12, 198, 121):
            a = radians(angle)
            r = float(np.interp(angle, table, radius))
            y = float(np.interp(angle, table, outer))
            inner = 640 + 18 * max(0, -cos(a)) ** 4 + 3 * saturate((angle - 169) / 12)
            depth = 368 + 34 * sin(a) ** 2
            bottom = 295 + 17 * max(0, -cos(a)) ** 5
            section = [
                (inner - 3, bottom),
                (inner, bottom - 2),
                (inner + 1, bottom + 7),
                (inner + 2, depth - 32),
                (inner + 6, depth - 21),
                (inner + 16, depth - 12),
                (inner + 34, depth - 6),
                (inner + 54, depth - 4),
                (y - 56, r - 17),
                (y - 33, r - 13),
                (y - 18, r - 9),
                (y - 14, r - 6),
                (y - 11, r - 1),
                (y - 10, r + 6),
                (y - 11, r + 10),
                (y - 18, r + 10),
                (y - 21, r + 2),
                (y - 37, r - 5),
                (y - 57, r - 9),
                (inner + 52, depth + 3),
                (inner + 29, depth),
                (inner + 10, depth - 6),
                (inner - 2, depth - 15),
                (inner - 5, depth - 29),
                (inner - 6, bottom + 6),
            ]
            rows.append(
                [
                    origin
                    + Vector((dist * cos(a) * 0.001, side * width * 0.001 - origin.y, dist * sin(a) * 0.001))
                    for width, dist in section
                ]
            )
        old = len(bm.verts)
        grid(bm, rows, [lip if i in range(11, 16) else liner for i in range(len(rows[0]))], side < 0, True)
        bm.verts.ensure_lookup_table()
        for start in (old, len(bm.verts) - len(rows[0])):
            cap = list(bm.verts[start : start + len(rows[0])])
            for i in range(1, 12):
                bm.faces.new([cap[i], cap[i + 1], cap[25 - i], cap[(26 - i) % 25]]).material_index = liner
            bm.faces.new(cap[12:15]).material_index = liner
        bm.verts.index_update()
        new = [f for f in bm.faces if f.material_index in (liner, lip)]
        bmesh.ops.recalc_face_normals(bm, faces=new)
        bv = BVHTree.FromPolygons([v.co for v in bm.verts], [[v.index for v in f.verts] for f in new])
        hits = {}
        for other in [
            'TyreRear' + wheel,
            'AlloyRear' + wheel,
            'Rear springs and dampers',
            'Rear trailing arms',
            'Rear transverse links',
            'Rear silencer insulation',
            'Pressed rear silencer shell',
            'Rear upright and hub ' + wheel[0],
        ]:
            count = len(bv.overlap(tree(other)))
            hits[other] = count
        tyre = objects['TyreRear' + wheel]
        gap = min(bv.find_nearest(tyre.matrix_world @ v.co)[3] for v in tyre.data.vertices)
        report['rearLiners'][wheel] = {
            'overlaps': hits,
            'minTyreVertexGapMm': round(gap * 1000, 2),
            'selfCrossings': len(bv.overlap(bv)),
        }
        assert not any(hits.values()) and gap > 0.007 and not bv.overlap(bv), report
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()


fit_pan()
rear_liners()


def metalwork():
    material('xLine | brushed insert', (0.255, 0.278, 0.304), 0.84, 0.33, 0.085)
    material('xLine | polished perimeter', (0.437, 0.454, 0.477), 0.976, 0.103, 0.18, 0.092)
    blade = material('Grille | chromed vane', (0.355, 0.374, 0.395), 0.98, 0.125, 0.11, 0.09)
    shoulder = material('Grille | inner bevel', (0.068, 0.073, 0.081), 0.96, 0.173)
    return_face = material('xLine | satin underside', (0.105, 0.119, 0.132), 0.84, 0.35, 0.06)
    guard = material('xLine | rear satin aluminium', (0.418, 0.442, 0.462), 0.608, 0.35, 0.097)
    for name in ['Rear xLine satin guard', 'Guard rolled perimeter']:
        mesh = objects[name].data
        index = mesh.materials.find('xLine | brushed insert')
        assert index >= 0
        mesh.materials[index] = guard
    for name in ['xLine sill', 'xLine sill.001']:
        mesh = objects[name].data
        shade = slot(mesh, return_face)
        for face in mesh.polygons:
            if face.index % 11 >= 7:
                face.material_index = shade
    mesh = objects['Active air flap'].data
    face_index = mesh.materials.find('xLine | brushed insert')
    assert face_index >= 0
    bevel = slot(mesh, shoulder)
    mesh.materials[face_index] = blade
    polygons = [f for f in mesh.polygons if f.material_index == face_index]
    assert len(polygons) == 2268
    vertices = {v for poly in polygons for v in poly.vertices}
    centers = [0.0585 + 0.0482 * i for i in range(7)]
    crown = []
    for i in vertices:
        point = mesh.vertices[i].co
        if min(abs(abs(point.y) - c) for c in centers) < 0.0001:
            crown.append(i)
            point.x -= 0.00124 * saturate((point.z - 0.57) / 0.034) * saturate((0.829 - point.z) / 0.04)
    for i, face in enumerate(polygons):
        if i % 6 in (0, 5):
            face.material_index = bevel
    mesh.update()
    report['vaneCrownVertices'] = len(crown)
    assert len(crown) == 14 * 28


metalwork()


def local_mesh(mesh, remove):
    normals = np.empty((len(mesh.loops), 3), dtype=np.float32)
    mesh.corner_normals.foreach_get('vector', normals.reshape(-1))
    bm = bmesh.new()
    bm.from_mesh(mesh)
    ids = bm.loops.layers.int.new('source_loop')
    bm.faces.ensure_lookup_table()
    for index, face in enumerate(bm.faces):
        start = mesh.polygons[index].loop_start
        for j, loop in enumerate(face.loops):
            loop[ids] = start + j + 1
    old = [face for face in bm.faces if remove(face)]
    if old:
        bmesh.ops.delete(bm, geom=old, context='FACES')

    def finish():
        bm.normal_update()
        bm.to_mesh(mesh)
        bm.free()
        keys = mesh.attributes['source_loop']
        lookup = np.empty(len(mesh.loops), dtype=np.int32)
        keys.data.foreach_get('value', lookup)
        mesh.attributes.remove(keys)
        retained = lookup > 0
        split = np.zeros((len(mesh.loops), 3), dtype=np.float32)
        split[retained] = normals[lookup[retained] - 1]
        mesh.normals_split_custom_set(split)
        mesh.update()
        report[mesh.name] = {
            'replacedFaces': len(old),
            'originalCorners': int(retained.sum()),
            'addedCorners': int((~retained).sum()),
        }

    return bm, finish


def lamp_surface(mesh, name):
    return BVHTree.FromPolygons(
        [v.co for v in mesh.vertices],
        [list(f.vertices) for f in mesh.polygons if f.material_index == mesh.materials.find(name)],
    )


def guide_finish(name, strength):
    mat = material(name, (0.3, 0.001, 0.002), 0.19, 0.21, 0.41, 0.094, ((1, 0.01, 0.01), strength))
    w, h = 512, 128
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h)[:, None] + 0.5) / h
    cut = np.clip(np.minimum(v, 1 - v) * 8, 0, 1)
    diffusion = np.exp(-(((v - 0.47) / 0.351) ** 2))
    focus = np.exp(-(((u - 0.645) / 0.19) ** 2))
    light = (0.22 + 0.76 * diffusion) * (0.76 + 0.24 * focus)
    flutes = 1 - 0.125 * np.cos(2 * pi * (u * 64 - 0.3 * v)) ** 6
    edge = np.exp(-(((v - 0.09) / 0.018) ** 2)) + 0.64 * np.exp(-(((v - 0.91) / 0.012) ** 2))
    power = light * flutes * (0.31 + 0.69 * cut) + 0.102 * edge
    rgba = np.ones((h, w, 4), np.float32)
    rgba[:, :, 0] = 0.071 + 0.92 * power
    rgba[:, :, 1] = 0.0006 + 0.008 * power**2 + 0.057 * (power * focus) ** 3
    rgba[:, :, 2] = 0.002 + 0.002 * power + 0.004 * edge
    if not strength:
        rgba[:, :, :3] *= [0.68, 0.22, 0.45]
    tex = bpy.data.images.new(name + ' | light distribution', w, h, alpha=False)
    rgba[:, :, :3] = np.where(
        rgba[:, :, :3] > 0.0031308, 1.055 * rgba[:, :, :3] ** (1 / 2.4) - 0.055, rgba[:, :, :3] * 12.92
    )
    tex.pixels.foreach_set(rgba.reshape(-1))
    tex.update()
    tex.pack()
    tree = mat.node_tree
    bs = tree.nodes.get('Principled BSDF')
    im = tree.nodes.new('ShaderNodeTexImage')
    im.location = (bs.location.x - 380, bs.location.y)
    im.image = tex
    im.extension = 'EXTEND'
    tree.links.new(im.outputs['Color'], bs.inputs['Base Color'])
    if strength:
        tree.links.new(im.outputs['Color'], bs.inputs['Emission Color'])
    return mat


def path_point(knots, t):
    pos = t * (len(knots) - 1)
    k = min(int(pos), len(knots) - 2)
    f = pos - k
    a, b = knots[k : k + 2]
    prev = knots[max(k - 1, 0)]
    post = knots[min(k + 2, len(knots) - 1)]
    return tuple(
        x + (y - x) * f * f * (3 - 2 * f) + 0.5 * f * (1 - f) * ((1 - f) * (y - p) + f * (x - q))
        for p, x, y, q in zip(prev, a, b, post)
    )


def rear_optics():
    mesh = objects['Body trim'].data
    glass = lamp_surface(mesh, 'Tail lamp | transparent ruby cover')
    transparent = lamp_surface(mesh, 'Tail lamp | clear prism strip')
    red = material('Tail lamp | transparent ruby cover', (0.122, 0.0014, 0.002), 0.13, 0.101, 0.91, 0.063)
    red.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.298
    material('Tail lamp | dark surround', (0.075, 0.001, 0.002), 0.49, 0.201, 0.57, 0.11)
    clear = material('Tail lamp | clear prism strip', (0.27, 0.284, 0.29), 0.18, 0.135, 0.87, 0.08)
    clear.surface_render_method = 'BLENDED'
    clear.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.242
    main = slot(mesh, guide_finish('Back_lights_emisive', 0.62))
    top = slot(mesh, guide_finish('emiss_red_2', 0.07))
    side_strip = slot(mesh, guide_finish('Tail lamp | side reflex', 0))
    garnet = slot(mesh, material('Tail lamp | plated pockets', (0.17, 0.002, 0.004), 0.64, 0.198, 0.37))
    bevel = slot(mesh, material('Tail lamp | separator', (0.013, 0.0007, 0.0012), 0.38, 0.23, 0.36))
    prism = slot(mesh, material('Tail lamp | fluted silver', (0.33, 0.347, 0.361), 0.91, 0.132, 0.26))
    prism_edge = slot(mesh, material('Tail lamp | moulded return', (0.15, 0.164, 0.179), 0.79, 0.24, 0.3))
    windows = {-1: [], 1: []}
    for face in mesh.polygons:
        if face.material_index == mesh.materials.find(clear.name):
            points = [mesh.vertices[i].co for i in face.vertices]
            edges = [(1000 * (abs(p.y) - p.x + 2.2), 1000 * p.z) for p in points]
            windows[1 if face.center.y > 0 else -1].append(list(zip(edges, edges[1:] + edges[:1])))
    bm, finish = local_mesh(
        mesh, lambda face: face.material_index in (main, top) and face.calc_center_median().z < 1.2
    )
    uv = bm.loops.layers.uv.active

    def build_side(side):
        direction = Vector((-1, -side, 0)).normalized()

        def locate(u, z, depth, surface=glass):
            x = 2.54
            origin = (x, side * (x - 2.2 + 0.001 * u), 0.001 * z)
            hit = surface.ray_cast(origin, direction)[0]
            if hit is None:
                raise ValueError((side, u, z, depth))
            return hit + direction * (depth * 0.001)

        def band(index, knots, lo=0, hi=1, depth=5.0):
            prev = None
            section = [
                (-0.03, 2.4),
                (0, 1.56),
                (0.027, 0.93),
                (0.08, 0.44),
                (0.24, 0.16),
                (0.5, 0),
                (0.73, 0.12),
                (0.944, 0.54),
                (0.99, 1.2),
                (1.035, 2.45),
            ]
            for t in np.linspace(0, 1, (len(knots) - 1) * 8 + 1):
                u0, z0, u1, z1 = path_point(knots, t)
                row = []
                for v, dd in section:
                    u = u0 + (u1 - u0) * v
                    z = z0 + (z1 - z0) * v
                    co = locate(u, z, depth + dd)
                    row.append((bm.verts.new(co), (lo + (hi - lo) * t, max(0.005, min(v, 0.995)))))
                if prev:
                    for j in range(1, len(row)):
                        quad = [prev[j - 1], row[j - 1], row[j], prev[j]]
                        if side < 0:
                            quad.reverse()
                        poly = bm.faces.new([q[0] for q in quad])
                        poly.smooth = True
                        poly.material_index = bevel if j in (1, 9) else index
                        for loop, (_, coords) in zip(poly.loops, quad):
                            loop[uv].uv = coords
                prev = row

        band(
            main,
            [
                (479, 974, 480, 978),
                (491, 967, 493, 979),
                (527, 961, 532, 982),
                (584, 961, 588, 987),
                (656, 965, 662, 993),
                (728, 967, 728, 997),
            ],
            0,
            0.355,
            4.25,
        )
        band(
            main,
            [
                (748, 967, 748, 998),
                (809, 970, 802, 1001),
                (867, 972, 858, 1003),
                (924, 973, 909, 1006),
                (971, 974, 943, 1011),
                (1013, 977, 966, 1020),
                (1040, 984, 988, 1034),
                (1069, 999, 1012, 1050),
                (1103, 1020, 1033, 1063),
                (1130, 1042, 1053, 1068),
                (1148, 1060, 1068, 1070),
                (1151, 1065, 1074, 1070),
            ],
            0.366,
            1,
            7.3,
        )
        band(
            top,
            [
                (456, 997, 455, 1001),
                (478, 1000, 478, 1008),
                (550, 1010, 550, 1020),
                (642, 1021, 643, 1030),
                (728, 1030, 728, 1040),
            ],
            0,
            0.35,
            4.1,
        )
        band(
            top,
            [
                (749, 1032, 749, 1043),
                (781, 1038, 784, 1050),
                (816, 1050, 817, 1065),
                (860, 1060, 860, 1078),
                (917, 1065, 914, 1084),
                (993, 1067, 992, 1088),
                (1075, 1069, 1076, 1090),
                (1144, 1065, 1149, 1089),
                (1192, 1066, 1198, 1084),
                (1246, 1068, 1249, 1077),
                (1271, 1066, 1274, 1071),
            ],
            0.36,
            1,
            4.3,
        )
        band(
            side_strip,
            [
                (1065, 931, 1085, 945),
                (1104, 938, 1112, 968),
                (1154, 956, 1146, 995),
                (1203, 983, 1171, 1024),
                (1240, 1008, 1188, 1038),
                (1267, 1031, 1231, 1043),
                (1283, 1046, 1267, 1049),
            ],
            0,
            1,
            4.35,
        )
        for knots in [
            [(468, 983, 465, 994), (551, 990, 550, 1005), (656, 998, 647, 1018), (727, 1002, 727, 1025)],
            [
                (749, 1004, 749, 1027),
                (813, 1007, 813, 1044),
                (874, 1009, 876, 1057),
                (928, 1013, 923, 1060),
                (968, 1028, 971, 1061),
                (1001, 1053, 1018, 1062),
            ],
        ]:
            rows = []
            for t in np.linspace(0, 1, (len(knots) - 1) * 12):
                u0, z0, u1, z1 = path_point(knots, t)
                rows.append(
                    [
                        locate(u0 + (u1 - u0) * s, z0 + (z1 - z0) * s, 6 + dd + 0.6 * (len(rows) % 2))
                        for s, dd in [(0, 1), (0.12, 0.4), (0.58, 0), (0.92, 0.36), (1, 2)]
                    ]
                )
            grid(bm, rows, [bevel, garnet, garnet, bevel], side < 0)
        for a, b in [(495, 725), (749, 1098)]:
            rows = []
            for u in np.linspace(a, b, round((b - a) / 3.35) * 2 + 1):
                zs = []
                for face in windows[side]:
                    for x, y in face:
                        if min(x[0], y[0]) <= u < max(x[0], y[0]):
                            zs.append(x[1] + (u - x[0]) * (y[1] - x[1]) / (y[0] - x[0]))
                bottom, ceiling = min(zs), max(zs)
                row = []
                for j in range(13):
                    z = bottom + (ceiling - bottom) * (0.004 + 0.992 * j / 12)
                    d = 3.05 - 0.85 * (j % 2) - 0.82 * (len(rows) % 2)
                    row.append(locate(u, z, d, transparent))
                rows.append(row)
            grid(bm, rows, [prism_edge if j in (0, 3, 8, 11) else prism for j in range(12)], side < 0)

    for side in (-1, 1):
        build_side(side)
    for face in bm.faces:
        if face.material_index in (prism, prism_edge):
            face.smooth = False
    finish()


rear_optics()


def headlamp_surface(mesh, side):
    lid = [f for f in mesh.polygons if mesh.materials[f.material_index].name == 'Optics | clear outer cover']
    vertices = [v.co.copy() for v in mesh.vertices]
    glass = BVHTree.FromPolygons(vertices, [list(p.vertices) for p in lid])
    segments = {edge for f in lid for edge in f.edge_keys}
    vals = [abs(vertices[i].y) for f in lid for i in f.vertices]

    def lens(t, h, depth):
        y = side * (min(vals) + (max(vals) - min(vals)) * t)
        cuts = []
        for i, j in segments:
            a, b = vertices[i], vertices[j]
            if min(a.y, b.y) <= y < max(a.y, b.y):
                cuts.append(a.z + (b.z - a.z) * (y - a.y) / (b.y - a.y))
        z = min(cuts) + h * (max(cuts) - min(cuts))
        hit = glass.ray_cast((-3, y, z), (1, 0, 0))[0]
        if not hit:
            raise ValueError((side, t, h))
        return (hit.x + depth, y, z)

    return lens


def front_optics():
    material(
        'Optics | prismatic guide', (0.64, 0.702, 0.681), 0.16, 0.215, 0.52, 0.103, ((0.97, 1, 0.93), 0.68)
    )
    material('Optics | metallised reflector', (0.295, 0.32, 0.35), 0.936, 0.154, 0.25, 0.105)
    material('Optics | projector glass', (0.027, 0.044, 0.056), 0.52, 0.095, 0.79, 0.055)
    material('Optics | brow diffuser', (0.36, 0.388, 0.417), 0.54, 0.17, 0.3)
    material('Optics | clear outer cover', (0.097, 0.126, 0.141), 0.112, 0.071, 0.83, 0.057)
    for side, label in [(-1, 'L'), (1, 'R')]:
        mesh = objects['Headlamp ' + label].data
        lens = headlamp_surface(mesh, side)

        def etching(face):
            return (
                face.material_index == 2
                and all(len(v.link_faces) == 1 for v in face.verts)
                and max(v.co.y for v in face.verts) - min(v.co.y for v in face.verts) < 0.001
            )

        bm, finish = local_mesh(mesh, etching)
        cut = slot(mesh, material('Optics | bright facet', (0.605, 0.649, 0.674), 0.982, 0.094, 0.23, 0.091))
        satin = slot(mesh, material('Optics | mask return', (0.114, 0.124, 0.136), 0.87, 0.192, 0.28))
        ribs = slot(mesh, material('Optics | refractor edges', (0.445, 0.456, 0.426), 0.77, 0.159, 0.41, 0.096))
        cold = slot(mesh, material('Optics | coated lens', (0.082, 0.119, 0.137), 0.7, 0.081, 0.92, 0.052))
        silver = mesh.materials.find('Optics | metallised reflector')
        globe = mesh.materials.find('Optics | projector glass')
        black = mesh.materials.find('Optics | projector cutoff')
        lip = []
        for t in np.linspace(0.053, 0.921, 97):
            end = saturate((t - 0.739) / 0.19) ** 2
            height = 1 - 0.85 * end
            profile = [
                (0.053, 0.008),
                (0.077, 0.005),
                (0.097, 0.0038),
                (0.123, 0.0041),
                (0.149, 0.0061),
                (0.154, 0.0045),
                (0.174, 0.005),
                (0.182, 0.012),
            ]
            lip.append([lens(t, 0.092 + height * (h - 0.092) + 0.052 * end, d) for h, d in profile])
        grid(bm, lip, [black, satin, silver, silver, cut, cut, satin], side > 0)
        for u in (0.224, 0.658):
            housing = []
            for theta in np.linspace(0, 2 * pi, 64, endpoint=False):
                a, b = cos(theta), sin(theta)
                du = 0.076 * np.sign(a) * abs(a) ** 0.83
                dv = 0.122 * np.sign(b) * abs(b) ** 0.83
                section = [
                    (1.145, 0.009),
                    (1.062, 0.0061),
                    (1.026, 0.006),
                    (1, 0.005),
                    (0.978, 0.0045),
                    (0.93, 0.0056),
                    (0.89, 0.0061),
                    (0.78, 0.00485),
                    (0.636, 0.00372),
                    (0.506, 0.0029),
                    (0.433, 0.00255),
                    (0.311, 0.0021),
                    (0.172, 0.00178),
                    (0.004, 0.0016),
                ]
                housing.append([lens(u + du * r, 0.593 + dv * r, d) for r, d in section])
            grid(
                bm,
                housing,
                [satin, black, cut, silver, satin, black, globe, globe, globe, cold, cold, cold, cold],
                side > 0,
            )
            for j in range(18):
                a = u - 0.104 + j * 0.0115
                height = 0.141 - 0.033 * abs((j - 8.5) / 8.5) ** 2
                rows = []
                for s in [0, 0.088, 0.48, 0.91, 1]:
                    t = a + 0.036 * s
                    h = 0.273 + height * s + 0.021 * abs((j - 8.5) / 8.5) ** 4
                    rows.append(
                        [
                            lens(t + dt, h, d)
                            for dt, d in [(-0.0016, 0.016), (0, 0.0117), (0.00115, 0.0112), (0.0026, 0.016)]
                        ]
                    )
                grid(bm, rows, [satin, ribs, silver], side < 0)
            rows = []
            for t in np.linspace(u - 0.097, u + 0.104, 33):
                r = (t - u) / 0.104
                rows.append(
                    [
                        lens(t, 0.414 + 0.054 * r * r + h, d)
                        for h, d in [
                            (-0.017, 0.016),
                            (-0.012, 0.009),
                            (0.006, 0.007),
                            (0.011, 0.0065),
                            (0.016, 0.012),
                        ]
                    ]
                )
            grid(bm, rows, [black, satin, cut, silver], side > 0)
        finish()


front_optics()


for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        view = area.spaces.active
        view.region_3d.view_perspective = 'PERSP'
        view.region_3d.view_rotation = Vector((5.4, 6.1, -1.4)).to_track_quat('-Z', 'Y')
        view.region_3d.view_location = (0, 0, 0.79)
        view.region_3d.view_distance = 5.45
        view.overlay.show_overlays = False
        view.lens = 52
        view.shading.type = 'MATERIAL'

bpy.context.view_layer.update()
print('REVIEW', json.dumps(report))
Path(sys.argv[-1]).write_text(json.dumps(report, indent=2) + '\n')
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target.resolve()), compress=True, relative_remap=False)
