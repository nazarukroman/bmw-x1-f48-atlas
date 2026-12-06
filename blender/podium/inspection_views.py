import json
from pathlib import Path

import bpy
from mathutils import Matrix, Vector


def frame_front_bumper(camera):
    camera.data.shift_x = camera.data.shift_y = 0
    camera.location = (-4.4,2.13,1.18)
    camera.rotation_euler = (Vector((-1.97,0,.57))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens = 49


def add_front_bumper_scene(main):
    name = 'Front bumper | xDrive20i'
    scene = bpy.data.scenes.get(name) or main.copy()
    scene.name = name
    scene.use_fake_user = True
    camera = scene.objects.get('Front bumper inspection camera')
    if camera is None:
        camera = bpy.data.objects.new('Front bumper inspection camera', bpy.data.cameras.new('Front bumper lens'))
        scene.collection.objects.link(camera)
    frame_front_bumper(camera)
    scene.camera = camera
    scene.render.resolution_x, scene.render.resolution_y = 1040,630


def render_views(scene, camera, directory, cabin_names):
    review = Path(__file__).parent/'review'
    meshes = [o for o in scene.objects if o.type == 'MESH']
    def visible(names):
        for obj in meshes:
            obj.hide_render = names is not None and obj.name not in names
    def render(name, width, height):
        scene.render.resolution_x, scene.render.resolution_y = width, height
        scene.render.resolution_percentage = 100
        scene.render.filepath = str(directory/(name+'.png'))
        bpy.ops.render.render(write_still=True)
    def matched(name, filename, size):
        pose = json.loads((review/filename).read_text())
        camera.location = pose['eye']
        camera.rotation_euler = Matrix([pose['right'],pose['up'],pose['back']]).transposed().to_euler()
        w,h = pose['size']
        camera.data.sensor_fit = 'HORIZONTAL'
        camera.data.lens = pose['focal']*36/w
        cx,cy = pose['principal']
        camera.data.shift_x, camera.data.shift_y = (w/2-cx)/w, (cy-h/2)/w
        render(name, *size)
    scene.camera = camera
    visible(None)
    frame_front_bumper(camera)
    render('front-bumper', 1040,630)
    matched('stance', 'stance-camera.json', (1260,945))
    visible(cabin_names)
    matched('dashboard', 'dashboard-camera.json', (960,540))
    camera.data.shift_x = camera.data.shift_y = 0
    for name,door_name,eye,target,lens in (
            ('front-seat','PassengerDoorFront', (-.065,1.62,1.16),(-.055,.27,.84),34),
            ('rear-seat-door','PassengerDoorRear', (.77,1.60,1.19),(.83,.14,.80),32)):
        door = bpy.data.objects.get(door_name)
        if door: door.rotation_euler.z = 1.15
        camera.location = eye
        camera.rotation_euler = (Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
        camera.data.lens = lens
        render(name, 960,600)
        if door: door.rotation_euler.z = 0
    visible(None)
