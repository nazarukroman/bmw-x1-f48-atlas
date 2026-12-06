import bpy
from pathlib import Path
from collections import defaultdict
import numpy as np
from mathutils import Matrix

ROOT=Path(bpy.data.filepath).resolve().parent
DEST=ROOT.parent/'public/models/study'
DEST.mkdir(parents=True,exist_ok=True)
MODES={
    'exterior':['Exterior','Front corner L','Exhaust'],
    'corner':['Front corner L'],
    'cabin':['Cabin'],
    'cargo':['Cargo'],
    'engine':['Engine bay'],
    'underfloor':['Underfloor','Exhaust'],
    'exhaust':['Exhaust'],
}

if bpy.context.scene.get('body_revision') == 2:
    MODES['exterior'] = ['Exterior','Front corner L','Cabin','Exhaust']

def export_modes():
    scene=bpy.context.scene
    deps=bpy.context.evaluated_depsgraph_get()
    for mode,names in MODES.items():
        staging=bpy.data.collections.new('Export')
        scene.collection.children.link(staging)
        groups=defaultdict(list)
        pivots={}
        for name in names:
            for src in sorted(bpy.data.collections[name].objects,key=lambda o:o.name):
                if src.type not in {'MESH','CURVE'}: continue
                ev=src.evaluated_get(deps)
                data=bpy.data.meshes.new_from_object(ev,depsgraph=deps)
                if data.uv_layers:
                    data.uv_layers.active.name='UVMap'
                else:
                    data.uv_layers.new(name='UVMap')
                layer=data.uv_layers.active
                layer.active_render=True
                textured=any(mat and mat.use_nodes and any(node.type=='TEX_IMAGE' for node in mat.node_tree.nodes) for mat in data.materials)
                if not textured:
                    layer.uv.foreach_set('vector',np.zeros(len(layer.uv)*2,dtype=np.float32))
                obj=bpy.data.objects.new('Export '+src.name,data)
                staging.objects.link(obj)
                obj.matrix_world=src.matrix_world.copy()
                parent=src.parent
                label=parent.name if parent else name
                if parent: pivots[label]=parent
                if name=='Front corner L' and not parent:
                    if src.name.startswith(('Headlamp','Lamp ','Projector','LCI ','Optical ','Lamp lower')): label='Headlamp_L'
                    else: label='Fender_L'
                groups[label].append(obj)
        for label,objects in groups.items():
            bpy.ops.object.select_all(action='DESELECT')
            for obj in objects: obj.select_set(True)
            main=objects[0]
            bpy.context.view_layer.objects.active=main
            bpy.ops.object.join()
            pivot=pivots.get(label)
            origin=pivot.matrix_world.copy() if pivot else Matrix.Identity(4)
            main.data.transform(origin.inverted()@main.matrix_world)
            main.matrix_world=origin
            main.data.name='Mode '+mode+' '+label
            main.name='export__'+label
            if pivot:
                for key in pivot.keys(): main[key]=pivot[key]
        bpy.ops.object.select_all(action='DESELECT')
        for obj in staging.objects: obj.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(DEST/(mode+'.glb')),export_format='GLB',use_selection=True,export_apply=True,export_extras=True,export_animations=False,export_cameras=False,export_lights=False,export_yup=True)
        for obj in list(staging.objects): bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.collections.remove(staging)
    import json,struct
    for mode in MODES:
        file=DEST/(mode+'.glb')
        raw=file.read_bytes()
        size=struct.unpack_from('<I',raw,12)[0]
        doc=json.loads(raw[20:20+size])
        for node in doc['nodes']:
            node['name']=node.get('name','').removeprefix('export__')
        rest=bytearray(raw[20+size:])
        uv_accessors={index for item in doc['meshes'] for prim in item['primitives'] for key,index in prim['attributes'].items() if key.startswith('TEXCOORD_')}
        for index in uv_accessors:
            uv=doc['accessors'][index]
            view=doc['bufferViews'][uv['bufferView']]
            values=np.ndarray((uv['count'],2),dtype='<f4',buffer=rest,offset=8+view.get('byteOffset',0)+uv.get('byteOffset',0),strides=(view.get('byteStride',8),4))
            values[:]=np.rint(values*16384)/16384
            if 'min' in uv: uv['min']=values.min(axis=0).tolist()
            if 'max' in uv: uv['max']=values.max(axis=0).tolist()
        metadata=json.dumps(doc,separators=(',',':')).encode()
        metadata+=b' '*((-len(metadata))%4)
        file.write_bytes(struct.pack('<4sIIII',b'glTF',2,20+len(metadata)+len(rest),len(metadata),0x4e4f534a)+metadata+rest)
previous_frame=bpy.context.scene.frame_current
try:
    bpy.context.scene.frame_set(1)
    export_modes()
finally:
    bpy.context.scene.frame_set(previous_frame)
