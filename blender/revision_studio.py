import bpy
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'review' / 'body-v2'
OUT.mkdir(parents=True, exist_ok=True)
SHOTS = {
    'three-quarter': ((-4.7, -5.65, 2.17), (-.03, 0, .78), 50),
    'profile': ((-.04, -9.2, 1.44), (0, 0, .8), 63),
    'lamp': ((-2.93,-1.68,1.01),(-1.990,-.673,.788),74),
    'wheel': ((-1.58,-2.72,.60),(-1.355,-.82,.351),68),
    'corner': ((-3.57, -3.34, 1.34), (-1.40, -.65, .6), 68),
}

def studio(scene):
    for group in bpy.data.collections:
        group.hide_render = False
    floor = bpy.data.materials['Studio floor'].node_tree.nodes.get('Principled BSDF')
    floor.inputs['Base Color'].default_value = (.022, .024, .028, 1)
    floor.inputs['Roughness'].default_value = .52
    lights = [('Overhead', (-3.8, 1.8, 5.6), 5, 2.0, 650),
              ('Side strip', (-.1, -4.2, 3.8), 6.2, 1.65, 610),
              ('Rim', (3.8, 2.3, 3.6), 3.7, 1.6, 740),
              ('Door reflection', (1,-5.4,1.9), 4.8, 1.75, 70),
              ('Front reflection', (-4.8,-1.3,2.1), 1.55, 3.15, 120)]
    for name, pos, width, height, watts in lights:
        ob = bpy.data.objects.get(name)
        if ob is None:
            data=bpy.data.lights.new(name,'AREA')
            data.shape='RECTANGLE'
            ob=bpy.data.objects.new(name,data)
            bpy.data.collections['Studio'].objects.link(ob)
        ob.location = pos
        ob.rotation_euler = (Vector((0, 0, .7)) - ob.location).to_track_quat('-Z', 'Y').to_euler()
        ob.data.size, ob.data.size_y, ob.data.energy = width, height, watts
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .31
    scene.view_settings.view_transform = 'AgX'
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.film_transparent = False
    scene.render.resolution_x, scene.render.resolution_y = 1280, 780
    scene.render.resolution_percentage = 100

def aim(scene, view):
    camera = bpy.data.objects['Inspection camera']
    pos, target, focal = SHOTS[view]
    camera.location = pos
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = focal
    camera.data.shift_x = camera.data.shift_y = 0
    scene.camera = camera
    return camera

def review():
    scene = bpy.context.scene
    args = sys.argv[sys.argv.index('--') + 1:]
    label, *shots = args
    for view in shots:
        studio(scene)
        for name in ['Cyclorama', 'Cyclorama cove']:
            bpy.data.objects[name].hide_render = False
        if view.startswith('photo-'):
            scene.camera = bpy.data.objects['Match | ' + view[6:]]
            w, h = scene.camera['reference_size_px']
            scene.render.resolution_x, scene.render.resolution_y = w * 2, h * 2
            scene.render.film_transparent = True
            for name in ['Cyclorama', 'Cyclorama cove']:
                bpy.data.objects[name].hide_render = True
        else:
            aim(scene, 'corner' if view.startswith('module') else view)
        if view.startswith('module'):
            for group in bpy.data.collections:
                group.hide_render = group.name not in {'Front corner L', 'Studio'}
            if view.endswith('raking'):
                ob = bpy.data.objects['Side strip']
                ob.location = (-3.8, -2.4, 1.25)
                ob.rotation_euler = (Vector((-1.4, -.7, .5)) - ob.location).to_track_quat('-Z', 'Y').to_euler()
                ob.data.size, ob.data.size_y, ob.data.energy = 1.5, .3, 160
                bpy.data.lights['Overhead'].energy = 290
        if label == 'trial':
            scene.cycles.samples = 6
            scene.render.resolution_percentage = 68
        scene.render.filepath = str(OUT / (label + '-' + view + '.png'))
        bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    review()
