from hashlib import sha256
from pathlib import Path
import json
import sys

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

scene = bpy.data.scenes['BMW X1 | exterior and cabin']
bpy.context.window.scene = scene
bpy.context.view_layer.update()
output = Path(sys.argv[sys.argv.index('--')+1])
objects = scene.objects


def surface(obj):
    return BVHTree.FromPolygons([obj.matrix_world @ v.co for v in obj.data.vertices],
                                [tuple(p.vertices) for p in obj.data.polygons])


source = objects['TyreFrontLeft'].data
bm = bmesh.new()
bm.from_mesh(source)
invalid = sum(not edge.is_manifold or not edge.is_contiguous for edge in bm.edges)
tree = BVHTree.FromBMesh(bm)
overlaps = tree.overlap(tree)
volume = bm.calc_volume(signed=True)
bm.free()

maps = [node.image for mat in source.materials for node in mat.node_tree.nodes
        if node.type == 'TEX_IMAGE' and node.image and node.image.name.startswith('Opera Gold')]
results = {
    'sha256': sha256(Path(bpy.data.filepath).read_bytes()).hexdigest(),
    'vertices': len(source.vertices),
    'polygons': len(source.polygons),
    'invalidEdges': invalid,
    'selfIntersections': len(overlaps),
    'volumeLitres': round(volume * 1000, 2),
    'sharedInstances': source.users,
    'maps': {image.name: list(image.size) for image in maps if image.packed_file},
    'wheels': {},
}
for axle in ('Front', 'Rear'):
    for side in ('Left', 'Right'):
        suffix = axle + side
        tyre = objects['Tyre' + suffix]
        rim = objects['Alloy' + suffix]
        assert tyre.data == source and tyre.parent == objects['Wheel' + suffix] == rim.parent
        pos = tyre.matrix_world.translation
        normal = tyre.matrix_world.to_3x3() @ Vector((0, -1, 0))
        mesh = surface(tyre)
        rim_hits = mesh.overlap(surface(rim))
        global_z = [(tyre.matrix_world @ vertex.co).z for vertex in source.vertices]
        results['wheels'][suffix] = {
            'outsideFacesOut': normal.y * pos.y > 0,
            'verticalExtentMm': [round(point * 1000, 3) for point in (min(global_z), max(global_z))],
            'seatedOnRim': bool(rim_hits),
            'brakeContact': bool(mesh.overlap(surface(objects['Brake' + suffix]))),
        }
print(results)
output.write_text(json.dumps(results, indent=2) + '\n')
assert source.users == 4 and len(results['maps']) == 4
assert invalid == 0 and len(overlaps) == 0 and volume > 0
for wheel in results['wheels'].values():
    assert wheel['seatedOnRim'] and not wheel['brakeContact'] and wheel['outsideFacesOut']
    assert wheel['verticalExtentMm'] == [0.0, 680.0]
