import bpy
from pathlib import Path
from mathutils import Vector
base=Path(bpy.data.filepath).resolve().parent
scene=bpy.context.scene
camera=scene.camera
views={
    'seats':((-.63,-1.44,1.34),(.55,.02,.76),37,['Cabin']),
    'selector':((.15,-.30,1.10),(-.004,-.012,.677),47,['Cabin']),
    'rear-bench':((.67,-1.56,1.26),(1.17,.02,.77),39,['Cabin']),
    'floor-overview':((3.4,-2.4,-4.6),(.04,0,.28),44,['Underfloor','Exhaust']),
}
for name,(eye,target,lens,visible) in views.items():
    for group in bpy.data.collections:
        group.hide_render=group.name!='Studio' and group.name not in visible
    bpy.data.objects['Cyclorama'].hide_render=name=='floor-overview'
    camera.location=eye
    camera.rotation_euler=(Vector(target)-Vector(eye)).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=lens
    scene.render.filepath=str(base/'renders'/(name+'.png'))
    bpy.ops.render.render(write_still=True)
