import bpy
import json
from pathlib import Path
from mathutils import Matrix

root=Path(bpy.data.filepath).resolve().parent
scene=bpy.context.scene
camera=scene.camera
scene.render.film_transparent=True
scene.render.resolution_percentage=100
for name in ['Cyclorama','Cyclorama cove']:
    bpy.data.objects[name].hide_render=True
for view,config in json.loads((root/'review/cameras.json').read_text()).items():
    w,h=config['reference_size']
    scene.render.resolution_x=w*2
    scene.render.resolution_y=h*2
    camera.location=config['eye']
    camera.rotation_euler=Matrix([config['right'],config['up'],config['back']]).transposed().to_euler()
    camera.data.sensor_fit='HORIZONTAL'
    camera.data.sensor_width=36
    camera.data.lens=config['lens_mm']
    camera.data.shift_x,camera.data.shift_y=config['shift']
    scene.render.filepath=str(root/'renders'/('matched-'+view+'.png'))
    bpy.ops.render.render(write_still=True)
