import json
from math import cos, sin, tau

import numpy as np
from mathutils import Matrix, Vector
import bpy

def add_inspection_scene(main, pieces, calibration, crop, photo):
    name='Front corner | photo and reflections'
    if bpy.data.scenes.get(name): return bpy.data.scenes[name]
    scene=bpy.data.scenes.new(name)
    scene.world=main.world
    scene.unit_settings.system='METRIC'
    scene.render.engine='CYCLES'
    scene.cycles.samples=16
    scene.cycles.use_denoising=True
    scene.render.film_transparent=True
    scene.view_settings.view_transform=main.view_settings.view_transform
    for obj in main.objects:
        if obj.name in pieces or obj.type=='LIGHT':scene.collection.objects.link(obj)
    target=Vector((-1.40,-.77,.59))
    orbit=bpy.data.objects.new('Inspection orbit',None)
    scene.collection.objects.link(orbit)
    orbit.location=target
    orbit.empty_display_size=.08
    camera=bpy.data.objects.new('Corner | photo 01',bpy.data.cameras.new('Corner lens'))
    scene.collection.objects.link(camera)
    camera.parent=orbit
    camera.location=Vector(calibration['eye'])-target
    camera.rotation_euler=Matrix([calibration[k] for k in ('right','up','back')]).transposed().to_euler()
    left,top,right,bottom=crop
    width,height=right-left,bottom-top
    px,py=calibration['principal']
    camera.data.sensor_fit='HORIZONTAL'
    camera.data.shift_x=(width/2-px+left)/width
    camera.data.shift_y=(py-top-height/2)/width
    image=bpy.data.images.load(str(photo),check_existing=True)
    image.pack()
    image.filepath='//corner-photo.jpg'
    bg=camera.data.background_images.new()
    bg.image=image
    bg.display_depth='FRONT'
    camera.data.show_background_images=True
    scene.camera=camera
    scene.render.resolution_x,scene.render.resolution_y=width*4,height*4
    scene.render.resolution_percentage=100
    scene.frame_end=61
    return scene


def frame_orbit(scene, calibration, crop, output_path):
    camera = scene.camera
    orbit = camera.parent
    pivot = np.array(orbit.location)
    eye = np.array(calibration['eye']) - pivot
    basis = np.array([calibration['right'], -np.array(calibration['up']), -np.array(calibration['back'])])
    vertices = []
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        coords = np.empty(3 * len(obj.data.vertices), dtype=np.float32)
        obj.data.vertices.foreach_get('co', coords)
        transform = np.array(obj.matrix_world)
        vertices.append(coords.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3] - pivot)
    vertices = np.vstack(vertices)
    left, top, right, bottom = crop
    size = np.array([right-left, bottom-top])
    focal = calibration['focal']
    px, py = calibration['principal']
    width, height = size
    original_shift = np.array([(width/2-px+left)/width, (py-top-height/2)/width])

    def bounds(angle):
        rotation = np.array([[cos(angle), -sin(angle), 0], [sin(angle), cos(angle), 0], [0, 0, 1]])
        view = (vertices @ rotation - eye) @ basis.T
        pixels = focal * view[:, :2] / view[:, 2:]
        low, high = pixels.min(axis=0), pixels.max(axis=0)
        return ((high-low)/size).max(), (high+low)/2

    initial_extent, initial_center = bounds(0)
    samples = []
    for index in range(144):
        extent, center = bounds(tau*index/144)
        scale = initial_extent / extent
        samples.append(np.round([scale, *(center*scale-initial_center)], 6))
    output_path.write_text(json.dumps({'target': pivot.tolist(), 'samples': np.array(samples).tolist()}, separators=(',', ':'))+'\n')
    camera.data.animation_data_clear()
    orbit.animation_data_clear()
    backdrop = camera.data.background_images[0]
    for frame, opacity in [(1, .3), (2, 0)]:
        backdrop.alpha = opacity
        backdrop.keyframe_insert('alpha', frame=frame)
    for i in range(scene.frame_end):
        angle = i*.02
        index = angle*len(samples)/tau
        low = int(index)
        scale, dx, dy = samples[low] + (index-low)*(samples[(low+1) % len(samples)]-samples[low])
        orbit.rotation_euler.z=angle
        orbit.keyframe_insert('rotation_euler',index=2,frame=i+1)
        camera.data.lens = focal*36/width*scale
        camera.data.shift_x = original_shift[0] + dx/width
        camera.data.shift_y = original_shift[1] - dy/width
        for field in ['lens', 'shift_x', 'shift_y']:
            camera.data.keyframe_insert(field, frame=i+1)
    scene.frame_set(1)
