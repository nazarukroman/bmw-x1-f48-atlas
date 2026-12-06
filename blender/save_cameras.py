import bpy
import json
import sys
from pathlib import Path
from mathutils import Matrix

root=Path(bpy.data.filepath).resolve().parent
archive=Path(sys.argv[sys.argv.index('--')+1])
source=json.loads((root/'review/cameras.json').read_text())
scene=bpy.context.scene
group=bpy.data.collections.get('Control cameras')
if not group:
    group=bpy.data.collections.new('Control cameras')
    scene.collection.children.link(group)
for view,config in source.items():
    name='Match | '+view
    camera=bpy.data.objects.get(name)
    if not camera:
        camera=bpy.data.objects.new(name,bpy.data.cameras.new(name))
        group.objects.link(camera)
    camera.location=config['eye']
    camera.rotation_euler=Matrix([config['right'],config['up'],config['back']]).transposed().to_euler()
    camera.data.sensor_fit='HORIZONTAL'
    camera.data.sensor_width=36
    camera.data.lens=config['lens_mm']
    camera.data.shift_x,camera.data.shift_y=config['shift']
    camera.data.display_size=.18
    camera['reference_size_px']=config['reference_size']
    camera['reference_file']=config['file']
    image_name='Reference | '+view
    image=bpy.data.images.get(image_name)
    if image is None:
        image=bpy.data.images.load(str(archive/config['file']))
        image.name=image_name
        image.pack()
        image.filepath='//references/'+Path(config['file']).name
    camera.data.background_images.clear()
    backdrop=camera.data.background_images.new()
    backdrop.image=image
    backdrop.alpha=.45
    camera.data.show_background_images=True
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(root/'BMW-X1-F48-LCI.blend'),compress=True)
