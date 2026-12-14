import json
import sys
from functools import cache
from hashlib import sha256
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()
objects = scene.objects
output = Path(sys.argv[sys.argv.index('--') + 1])
parts = [
    obj for group in ('Underfloor study', 'Exhaust system')
    for obj in objects[group].children_recursive if obj.type == 'MESH'
]
contacts = []
centres = {}


@cache
def tree(name):
    obj = objects[name]
    vertices = [obj.matrix_world @ v.co for v in obj.data.vertices]
    return BVHTree.FromPolygons(vertices, [tuple(f.vertices) for f in obj.data.polygons])


def check_pair(first, second, connected):
    if bool(tree(first).overlap(tree(second))) != connected:
        problem = 'Missing contact' if connected else 'Unexpected intersection'
        raise ValueError(f'{problem} between {first} and {second}')
    if connected:
        contacts.append([first, second])


front = 'Front final drive and PTO'
rear = 'Rear final drive casting'
coupling = 'HOC coupling and hydraulic unit'
shaft = 'Two piece propshaft'
links = {
    'Front': ('Front wishbones and ball joints', 'Front MacPherson struts', 'Front steering rack and rods'),
    'Rear': ('Rear transverse links', 'Rear trailing arms', 'Rear springs and dampers'),
}

for axle, drive in [('Front', front), ('Rear', rear)]:
    for side in ['Left', 'Right']:
        key = axle + side
        centre = objects['Wheel' + key].matrix_world.translation
        centres[key] = [round(v * 1000, 2) for v in centre]
        hub = f'{axle} upright and hub {side[0]}'
        halfshaft = f'{axle} halfshaft {side[0]}'
        for name in (*links[axle], 'Brake' + key, halfshaft):
            check_pair(hub, name, True)
        check_pair(halfshaft, drive, True)
        for obj in parts:
            check_pair(obj.name, 'Tyre' + key, False)
            check_pair(obj.name, 'Alloy' + key, obj.name == hub)

for first, second in [
    ('Front wishbones and ball joints', 'Front axle carrier and mounts'),
    ('Rear transverse links', 'Rear axle carrier'),
    (front, shaft), (shaft, coupling), (coupling, rear),
    ('Front pipe illustrative', 'Pressed rear silencer shell'),
]:
    check_pair(first, second, True)

for name in ['Front pipe illustrative', shaft]:
    for panel in ['Heat shield', 'Floor pan', 'Rear tunnel cross ties', 'Fuel tank and straps']:
        check_pair(name, panel, False)

heights = {
    obj.name: round(min((obj.matrix_world @ v.co).z for v in obj.data.vertices) * 1000, 2)
    for obj in parts
}
for side in ['Left', 'Right']:
    distance = centres['Rear' + side][0] - centres['Front' + side][0]
    if abs(distance - 2670) > 0.1:
        raise ValueError(f'Unexpected wheelbase on {side}: {distance} mm')

result = {
    'sha256': sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
    'scene': scene.name,
    'wheelCentersMm': centres,
    'wheelbaseMm': distance,
    'minimumZmm': heights,
    'contacts': contacts,
    'testedTyrePairs': len(parts) * len(centres),
    'tyreIntersections': 0,
    'alloyContactsOutsideHubs': 0,
    'shieldHitsOnShaftOrExhaustPipe': 0,
}
output.write_text(json.dumps(result, indent=2) + '\n')
print(f'{len(contacts)} contacts, {len(parts)} meshes, lowest point at {min(heights.values())} mm')
