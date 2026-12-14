from math import tau
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout import channels, offset, pitch, tread_half_width

args = sys.argv[sys.argv.index('--') + 1:]
maps, target = map(Path, args)
pitch_lengths = np.tile([38, 35, 36, 40, 42, 37, 35, 39, 36, 41, 42, 37, 34, 40], 4)
pitch_count = len(pitch_lengths)
starts = np.insert(np.cumsum(pitch_lengths), 0, 0) / pitch_lengths.sum()
fractions = np.array([0, .81, 1.28, 1.94, 2.45, 9.5, 18.8, 28.3, 35.55, 36.06, 36.72, 37.19]) / pitch
positions = np.arange(pitch_count * len(fractions))
steps, index = np.divmod(positions, len(fractions))
q = fractions[index]
count = len(q)


def material(name, pattern, roughness, strength):
    mat = bpy.data.materials[name]
    tree = mat.node_tree
    tree.nodes.clear()
    shader = tree.nodes.new('ShaderNodeBsdfPrincipled')
    shader.inputs['Roughness'].default_value = roughness
    shader.inputs['IOR'].default_value = 1.47
    output = tree.nodes.new('ShaderNodeOutputMaterial')
    output.location = (340, 0)
    tree.links.new(shader.outputs[0], output.inputs[0])
    bump = tree.nodes.new('ShaderNodeNormalMap')
    bump.inputs['Strength'].default_value = strength
    bump.location = (-260, -260)
    tree.links.new(bump.outputs[0], shader.inputs['Normal'])
    for kind, socket, y in [('rubber', shader.inputs['Base Color'], 80), ('normal', bump.inputs['Color'], -260)]:
        node = tree.nodes.new('ShaderNodeTexImage')
        node.location = (-600, y)
        file = f'{pattern}-{kind}.png'
        image_name = f'Opera Gold | {pattern} {kind}'
        previous = bpy.data.images.get(image_name)
        if previous and not previous.users:
            bpy.data.images.remove(previous)
        image = bpy.data.images.load(str((maps / file).resolve()))
        image.name = image_name
        if kind == 'normal':
            image.colorspace_settings.name = 'Non-Color'
        image.pack()
        image.filepath = '//tyres/' + file
        node.image = image
        tree.links.new(node.outputs[0], socket)
    return mat


def crown(axial):
    return 340 - 1.35*(axial / 90)**2 - 3.6*(axial / 90)**4


def profile():
    side = [(87, 244), (102, 246), (107.8, 249), (109.3, 252.6), (109.4, 253.5),
            (109, 254.5), (108, 255.8), (108.1, 257.8), (109.4, 261), (111.7, 269),
            (113.5, 277), (114.7, 285), (115, 292), (114.6, 299), (113.7, 305),
            (112.3, 310), (111.8, 311.5), (111.9, 312.1), (111.8, 312.6), (111.1, 313.2),
            (110.8, 314.2), (109.6, 317), (108, 320)]
    shoulder = [(61.25, crown(61.25), 0), (67, crown(67), 0), (71.6, crown(71.6), 0.1),
                (73.5, crown(73.5), 0.36), (75.45, crown(75.45), 4.55), (78, crown(78), 5.5),
                (87, crown(87), 5.85), (93, 334.3, 5.8), (96.5, 333.0, 5.6),
                (100, 330.85, 5.4), (102.9, 328.0, 4.7), (104.9, 325.3, 2.35), (106.5, 322.65, 0.14)]
    section = [(-a, r, 0, 0) for a, r in side]
    shoulder_start = len(section) - 1
    section.extend((-a, r, depth, 0) for a, r, depth in reversed(shoulder))
    for i, center in enumerate(channels):
        for delta, depth in [(-5.55, 0), (-4.93, .09), (-4.52, .57), (-3.28, 6.52),
                              (-2.51, 7.18), (-1.8, 7.29), (1.8, 7.29), (2.51, 7.18),
                              (3.28, 6.52), (4.52, .57), (4.93, .09), (5.55, 0)]:
            axial = center + delta
            exit_cut = max(0, 4.45 - depth) if i == 3 and delta < 0 else 0
            section.append((axial, crown(axial) - depth, exit_cut, max(0, depth - 5.69)))
        if i < 2:
            lands = [-48, -38, -30, -24] if i == 0 else [-10, 0, 10]
            section.extend((x, crown(x), 0, 0) for x in lands)
        if i == 2:
            ramp = [(24, 0), (26.8, .1), (28.65, .72), (30.9, 3.8), (33.5, 4.25),
                    (36, 4.45), (40, 4.45), (44, 4.45), (48, 4.45)]
            section.extend((x, crown(x), d, 0) for x, d in ramp)
    section.extend((a, r, depth, 0) for a, r, depth in shoulder)
    shoulder_end = len(section)
    section.extend((a, r, 0, 0) for a, r in reversed(side))
    liner_start = len(section) - 1
    liner = [(84, 244.3), (82, 248), (83, 254), (94, 265), (101, 277), (103, 293),
             (101, 307), (97, 313), (90, 317), (80, 319), (58, 321)]
    section.extend((a, r, 0, 0) for a, r in liner)
    section.append((0, 322, 0, 0))
    section.extend((-a, r, 0, 0) for a, r in reversed(liner))
    return section, shoulder_start, shoulder_end, liner_start


def ring(axial, radius, depth, indicator, on_tread):
    shift = offset(axial) if on_tread else 0
    shifted = steps + q + shift / pitch
    turns = np.floor(shifted / pitch_count) + np.interp(shifted % pitch_count, np.arange(pitch_count+1), starts)
    theta = turns * tau
    groove = np.array([1, .99, .89, .06, 0, 0, 0, 0, 0, .06, .89, .99])[index]
    bar = (steps % 7 == 3) * ((index == 4) | (index == 5))
    tilt = np.clip((abs(axial) - 94) / 14, 0, .84)
    r = radius - groove * depth * np.sqrt(1 - tilt**2) + bar * indicator
    y = axial - np.sign(axial) * groove * depth * tilt
    uv_turns = starts[steps] + q * (starts[steps + 1] - starts[steps])
    return np.stack([r*np.cos(theta), y, r*np.sin(theta)], axis=-1), uv_turns


def mesh_geometry(name):
    section, start, end, liner = profile()
    points, angles = zip(*(ring(*values, start <= row <= end) for row, values in enumerate(section)))
    pts = np.array(points)
    bands = len(section)
    row = np.arange(bands)[:, None]
    next_row = (row + 1) % bands
    following = (positions + 1) % count
    faces = np.stack([row*count + positions, next_row*count + positions,
                      next_row*count + following, row*count + following], axis=-1)
    materials = np.where(row >= liner, 2, np.where((row >= start) & (row < end), 1, 0))
    section = np.array(section)
    fine = (section[:, 2] > 0)[:, None] | ((section[:, 3] > 0)[:, None] & (steps % 7 == 3))
    coarse = np.array([0, 0, 0, 0, 0, 5, 6, 7, 12, 12, 12, 12])[index]
    collapse = np.where(fine, positions, (steps*len(fractions) + coarse) % count)
    vertex = row*count + collapse
    faces = vertex.ravel()[faces]
    used = np.unique(vertex)
    ids = np.searchsorted(used, faces)
    distinct = ids != np.roll(ids, 1, axis=2)
    valid = distinct.sum(axis=2) >= 3
    polygons = [face[mask].tolist() for face, mask in zip(ids[valid], distinct[valid])]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata((pts.reshape(-1, 3)[used]/1000).tolist(), [], polygons)
    mesh.materials.append(material('Tyre sidewall', 'sidewall', .56, .9))
    mesh.materials.append(material('Tyre tread blocks', 'tread', .685, 1))
    mesh.materials.append(bpy.data.materials['Tyre | sidewall rib'])
    mesh.polygons.foreach_set('material_index', np.broadcast_to(materials, valid.shape)[valid].astype('int32'))
    mesh.polygons.foreach_set('use_smooth', np.ones(len(mesh.polygons), dtype=bool))
    uv = mesh.uv_layers.new(name='UVMap')
    coords = np.zeros((bands, count, 4, 2), dtype='float32')
    angles = np.array(angles).reshape(-1)
    for i, mat in enumerate(materials[:, 0]):
        vertex = faces[i]
        rows = vertex // count
        if mat == 1:
            coords[i, :, :, 0] = .5 + section[rows, 0] / (2*tread_half_width)
            phase = ((steps + q)[vertex % count] - steps[:, None]) % pitch_count
            coords[i, :, :, 1] = (steps[:, None] % 2 + phase) / 2
        else:
            sign = -1 if i < start else 1
            u = (.5 + sign * (angles[vertex] - .25)) % 1
            crossing = np.ptp(u, axis=1) > .5
            u[crossing] = np.where(u[crossing] < .5, u[crossing]+1, u[crossing])
            coords[i, :, :, 0] = u
            coords[i, :, :, 1] = ((section[rows, 1] - 244) / 76 + (sign == -1)) * .5 if mat == 0 else (rows - liner) % bands / (bands - liner)
    loops = coords[valid][distinct[valid]]
    assert loops.min() >= -1e-5 and loops.max() <= 1.00001, (loops.min(), loops.max())
    uv.uv.foreach_set('vector', np.clip(loops, 0, 1).ravel())
    mesh.update()
    if mesh.validate():
        raise ValueError('Invalid tyre geometry')
    return mesh


scene = bpy.data.scenes['BMW X1 | exterior and cabin']
tyres = [scene.objects['Tyre'+axle+side] for axle in ('Front', 'Rear') for side in ('Left', 'Right')]
previous = tyres[0].data
assert all(obj.data == previous for obj in tyres) and previous.users == len(tyres)
name = previous.name
mesh = mesh_geometry('Opera Gold')
for obj in tyres:
    obj.data = mesh
bpy.data.meshes.remove(previous)
mesh.name = name
mesh['pattern'] = 'Kumho Opera Gold 235/45 ZR18 98W'
mesh['pitch_count_estimate'] = pitch_count
mesh['outer_radius_mm'] = 340
print('shared tyre', len(mesh.vertices), len(mesh.polygons), mesh.users)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(target.resolve()), compress=True, relative_remap=False)
