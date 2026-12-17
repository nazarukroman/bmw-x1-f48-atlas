import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np

source = Path(bpy.data.filepath)
target = Path(sys.argv[sys.argv.index('--') + 1])
results = {'source': hashlib.sha256(source.read_bytes()).hexdigest()}
if source.resolve() == target.resolve():
    raise ValueError('Choose a new path for the output')
if results['source'] != 'a925b284d6eaf0c39c4abe9f838a1d732976cf11d5436246c127a25d9631231f':
    raise ValueError('Use the original master from ea370fa')
scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()


def vectors(collection, key):
    data = np.empty((len(collection), 3), np.float32)
    collection.foreach_get(key, data.ravel())
    return data.astype(np.float64)


def indices(collection, key):
    data = np.empty(len(collection), np.int32)
    collection.foreach_get(key, data)
    return data


def fade(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def guard():
    mesh = scene.objects['Lower bumper guard'].data
    before = (vectors(mesh.vertices, 'co') * 1000.0).reshape(213, 15, 3)
    after = before.copy()
    s = np.abs(np.linspace(-1, 1, 213))
    centre = 1.0 - fade((s - 0.57) / 0.43)
    channel = 1.0 - fade((np.abs(s * 486.0 - 226.0) - 65.0) / 13.0)
    channel += 1.0 - fade((s * 486.0 - 67.0) / 13.0)
    nose = -2159.2 + 12.2 * s * s
    crest = 266.0 + 10.0 * s * s
    ridge = np.array([9.0, 3.0, 1.0, 0.0, 0.1, 0.8])
    height = np.array([-10.0, -5.0, -3.0, 0.0, 2.8, 5.0])
    recess = 2.2 * channel[:, None] * np.array([0.0, 0.24, 0.58, 0.92, 1.0, 0.8])
    after[:, 4:10, 0] = nose[:, None] + ridge + recess
    after[:, 4:10, 2] = crest[:, None] + height
    after[:, 4:10] = before[:, 4:10] + (after[:, 4:10] - before[:, 4:10]) * centre[:, None, None]
    after[:, 10:12, 0] += centre[:, None] * np.array([1.8, 0.9])
    after[:, 2:4, 2] += centre[:, None] * np.array([2.0, 4.0])
    after[:, 2:4, 0] += centre[:, None] * np.array([6.0, 6.5])
    after[:, 1, 0] += centre * 4.0
    mesh.vertices.foreach_set('co', (after / 1000).astype(np.float32).ravel())
    for row in range(212):
        mesh.polygons[row * 14 + 2].material_index = 1
        mesh.polygons[row * 14 + 3].material_index = 1
    mesh.update()
    results['guard'] = {
        'units': 'mm',
        'leading_x': [round(float(a[:, :, 0].min()), 2) for a in (before, after)],
        'maximum_shift': round(float(np.linalg.norm(after - before, axis=2).max()), 2),
        'end_shift': float(np.max(np.abs(after[[0, -1]] - before[[0, -1]]))),
    }


def polish(points, normals, radius, angle):
    origin = points.min(axis=0)
    cells = np.floor((points - origin) / (np.asarray(radius) * 2.6)).astype(np.int32)
    groups = {}
    for i, key in enumerate(cells):
        groups.setdefault(tuple(key), []).append(i)
    smooth = normals.copy()
    offsets = np.indices((3, 3, 3)).reshape(3, -1).T - 1
    for key, values in groups.items():
        region = [i for kk in offsets + key for i in groups.get(tuple(kk), [])]
        xyz = points[region]
        normal = normals[region]
        for start in range(0, len(values), 48):
            index = values[start : start + 48]
            p = points[index]
            n = normals[index]
            delta = xyz[None] - p[:, None]
            scaled = delta / radius
            distance = np.einsum('ijk,ijk->ij', scaled, scaled)
            bend = np.maximum(0.0, 1.0 - n @ normal.T)
            weight = np.exp(-0.5 * distance - bend / (angle * angle))
            weight *= fade((6.76 - distance) / 2.0)
            weight /= weight.sum(axis=1, keepdims=True)
            tangent = np.eye(3)[np.argmin(np.abs(n), axis=1)]
            first = unit(np.cross(n, tangent))
            basis = np.stack((first, np.cross(n, first)), axis=2)
            plane = (delta @ basis) / np.min(radius)
            xy = np.concatenate((np.ones((*plane.shape[:2], 1)), plane), axis=2)
            lhs = xy.transpose(0, 2, 1) * weight[:, None, :]
            fit = np.linalg.solve(lhs @ xy + np.diag((0, 0.025, 0.025)), lhs @ normal)
            smooth[index] = unit(fit[:, 0, :])
    return smooth


def encoded_normals(mesh):
    result = np.empty((len(mesh.loops), 2), dtype=np.int32)
    mesh.attributes['custom_normal'].data.foreach_get('value', result.ravel())
    return result


def surfaces():
    selections = {
        'Front bumper cover': [('front', (40.0, 55.0, 24.0), 0.112)],
        'Body trim': [('hood', (94.0, 37.0, 56.0), 0.079), ('doors', (90.0, 32.0, 16.0), 0.082)],
        'Driver door trim.001': [('doors', (90.0, 32.0, 16.0), 0.082)],
        'Front fender L': [('wing', (59.0, 35.0, 24.0), 0.110)],
        'Front fender R': [('wing', (59.0, 35.0, 24.0), 0.110)],
    }
    for name, filters in selections.items():
        mesh = scene.objects[name].data
        xyz = vectors(mesh.vertices, 'co') * 1000.0
        vi = indices(mesh.loops, 'vertex_index')
        paint = indices(mesh.polygons, 'material_index') == mesh.materials.find('CarPaint')
        mask = np.repeat(paint, indices(mesh.polygons, 'loop_total'))
        mixed = np.zeros(len(xyz), dtype=bool)
        mixed[vi[~mask]] = True
        mask &= ~mixed[vi]
        original = vectors(mesh.corner_normals, 'vector')
        changed = original.copy()
        edited = np.zeros(len(vi), dtype=bool)
        position = xyz[vi]
        x, y, z = position.T
        u = np.abs(y - 0.625)
        nx, ny, nz = original.T
        out = np.sign(y - 0.625) * ny
        areas = {}
        for area, radius, angle in filters:
            if area == 'hood':
                amount = fade((nz - 0.72) / 0.21) * fade((z - 800.0) / 45.0) * fade((-x - 990) / 68)
                amount *= fade((790.0 - u) / 85.0) * fade((x + 2165) / 128.0)
            elif area == 'doors':
                amount = fade((out - 0.77) / 0.16) * fade((z - 397.0) / 78.0) * fade((1120.0 - z) / 105.0)
                amount *= fade((x + 890.0) / 75.0) * fade((1280.0 - x) / 130.0)
                amount *= fade((np.hypot(x - 1356.0, z - 344.0) - 445.0) / 90.0)
                amount *= 1.0 - fade((z - 877.0 - x * 0.076) / 45.0) * fade(
                    (1050.0 + x * 0.076 - z) / 45.0
                ) * fade((u - 874) / 9.0)
            elif area == 'wing':
                amount = fade((out - 0.56) / 0.20) * fade((z - 405.0) / 85.0) * fade((1103.0 - z) / 50.0)
                amount *= fade((x + 1800) / 140.0) * fade((-x - 810.0) / 55.0)
            elif area == 'front':
                amount = fade((-nx + out - 0.45) / 0.28) * fade((z - 302.0) / 95.0) * fade((761.0 - z) / 72.0)
                amount *= fade((x + 2190) / 66.0) * fade((-x - 1680) / 155.0)
            else:
                raise ValueError(area)
            rows = np.flatnonzero(mask & (amount > 0.0))
            edited[rows] = True
            coords = np.c_[position[rows], original[rows] * 150.0]
            packed, mapping = np.unique(np.round(coords, 2), axis=0, return_inverse=True)
            points, normals = packed[:, :3], unit(packed[:, 3:])
            smoothed = polish(points, normals, radius, angle)
            change = smoothed[mapping] - original[rows]
            delta = np.linalg.norm(change, axis=1)
            strength = amount[rows] * (1.0 + (delta / 0.067) ** 5) ** (-0.2)
            changed[rows] = unit(original[rows] + change * strength[:, None])
            areas[area] = rows
        raw = encoded_normals(mesh)
        mesh.normals_split_custom_set(changed.tolist())
        revised = encoded_normals(mesh)
        raw[edited] = revised[edited]
        mesh.attributes['custom_normal'].data.foreach_set('value', raw.ravel())
        mesh.update()
        applied = vectors(mesh.corner_normals, 'vector')
        if np.max(np.abs(applied[~edited] - original[~edited])) > 1e-6:
            raise ValueError(f'Normals changed outside the selection on {name}')
        if np.max(np.linalg.norm(applied - changed, axis=1)) > np.radians(0.2):
            raise ValueError(f'Unexpected split normal on {name}')
        for area, rows in areas.items():
            chord = np.linalg.norm(applied[rows] - original[rows], axis=1)
            deg = np.degrees(2.0 * np.arcsin(chord * 0.5))
            if deg.max() > 4.0:
                raise ValueError(f'Excessive change on {name} / {area}')
            results[name + ' / ' + area] = {
                'corners': len(rows),
                'median_degrees': round(float(np.median(deg)), 4),
                'max_degrees': round(float(deg.max()), 4),
            }


guard()
surfaces()
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, relative_remap=False)
results['result'] = hashlib.sha256(target.read_bytes()).hexdigest()
target.with_suffix('.json').write_text(json.dumps(results, indent=2) + '\n')
