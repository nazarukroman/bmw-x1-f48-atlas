import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()
names = [
    'Body trim',
    'Front fender R',
    'Front bumper cover',
    'Rear bumper shoulder',
    'Front arch R',
    'Headlamp R',
    'Rear bumper painted return',
    'Driver door trim.001',
    'Front fender L',
    'Front arch L',
    'Headlamp L',
]
trees = []
for name in names:
    obj = scene.objects[name]
    mesh = obj.data
    world = [obj.matrix_world @ v.co * 1000 for v in mesh.vertices]
    spatial = BVHTree.FromPolygons(world, [list(f.vertices) for f in mesh.polygons])
    trees.append((spatial, mesh))


def sweep(x, z, axis, span, side=1, y=0, top=False):
    results = []
    ray = (0, 0, -1) if top else (0, -side, 0)
    for offset in np.arange(-span, span, 0.05):
        point = [x, y if top else side * 1100, 1800 if top else z]
        point[axis] += offset
        nearest = float('inf')
        sample = ('', 0)
        for tree, data in trees:
            hit, _, index, distance = tree.ray_cast(point, ray)
            if index is None or distance >= nearest:
                continue
            nearest = distance
            material = data.materials[data.polygons[index].material_index].name
            sample = (material, hit[2] if top else hit[1] * side)
        results.append(sample)
    return results


def longest(data, valid):
    run = best = 0
    for mat, y in data:
        run = run + 1 if valid(mat, y) else 0
        best = max(best, run)
    return round(best * 0.05, 2)


def evaluate(tag, rows, match):
    widths = [longest(row, match) for row in rows]
    return {
        'tag': tag,
        'values': widths,
        'median': round(float(np.median(widths)), 2),
        'min': min(widths),
        'max': max(widths),
    }


def at_door(rows):
    return [sweep(x, z, 0, 7, side) for x, z in rows for side in [-1, 1]]


def seal(mat, _depth):
    return mat in ['Weather seal', 'Arch | textured polymer']


results = []
results.append(
    evaluate(
        'Door leading edge',
        at_door([(-835, 475), (-855, 681), (-858, 820), (-849, 897), (-839, 940), (-821, 987), (-797, 1032)]),
        seal,
    )
)
results.append(
    evaluate(
        'B pillar',
        at_door(
            [(172, 475), (167, 681), (169, 820), (181, 897), (191, 940), (202, 987), (216, 1032), (230, 1064)]
        ),
        seal,
    )
)
results.append(
    evaluate(
        'Rear door',
        at_door(
            [
                (1140, 820),
                (1167, 897),
                (1183, 940),
                (1194, 987),
                (1198, 1032),
                (1195, 1064),
                (1190, 1080),
                (1187, 1094),
            ]
        ),
        seal,
    )
)
results.append(
    evaluate(
        'Brightwork B',
        at_door([(236, 1078), (237, 1081), (238, 1084), (239, 1087), (240, 1090)]),
        lambda mat, y: mat != 'xLine | anodised window frame',
    )
)
results.append(
    evaluate('Brightwork rear', at_door([(1166, 1149), (1165, 1152), (1164, 1155), (1163, 1158)]), seal)
)
results.append(
    evaluate(
        'Roof centre',
        [sweep(1587, 0, 0, 6, y=y, top=True) for y in [-440, -305, -128, 0, 128, 305, 440]],
        lambda mat, y: mat != 'CarPaint',
    )
)
front = [
    sweep(np.interp(z, [1056, 1060, 1070, 1080, 1090], [-779, -775, -765, -753, -741]), z, 0, 5, side)
    for z in range(1056, 1091, 2)
    for side in [-1, 1]
]
results.append(evaluate('A pillar deep or missed rays', front, lambda mat, y: mat == ''))


def side_misses(xz):
    return [sweep(x, z, 2, 9, side) for x, z in xz for side in [-1, 1]]


rear = side_misses(
    [
        (x, np.interp(x, [1550, 1631, 1719, 1782, 1833, 1869, 1896], [768, 784, 802, 816, 833, 857, 887]))
        for x in range(1555, 1896, 5)
    ]
)
results.append(evaluate('Rear deep or missed rays', rear, lambda mat, y: y < 700))
results.append(evaluate('Rear flange projected width', rear, lambda mat, y: mat == 'Panel | recessed flange'))
results.append(
    evaluate(
        'Front deep or missed rays',
        side_misses(
            [(x, np.interp(x, [-1580, -1544, -1504], [851, 827, 790])) for x in range(-1580, -1503, 2)]
        ),
        lambda mat, y: y < 800,
    )
)
for item in results:
    print(item['tag'], item['min'], item['median'], item['max'])
Path(sys.argv[sys.argv.index('--') + 1]).write_text(json.dumps(results, indent=2) + '\n')
