import json
import sys
from math import cos, sin, radians
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
OUT=HERE/'review'
OUT.mkdir(exist_ok=True)
sys.path.insert(0,str(HERE))
from corner_scene import add_inspection_scene, frame_orbit
main=bpy.data.scenes.get('BMW X1 | exterior and cabin') or bpy.context.scene
bpy.context.window.scene=main
scene=main
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
cameras=json.loads((HERE/'cameras.json').read_text())
corner_names={'Front fender L','Front arch L','Headlamp L','TyreFrontLeft','AlloyFrontLeft','BrakeFrontLeft'}
meshes=[obj for obj in scene.objects if obj.type=='MESH']

cabin_names={'Cabin trim','Steering wheel','Electronic selector','Door inner panel','Cabin air vents','Seat upholstery','Door window controls'}
cabin_names.update(o.name for o in meshes if o.name.startswith(('Door decorative trim','PassengerDoor')))
def parts(name):
    root=bpy.data.objects[name]
    return [root,*root.children_recursive]


def set_visible(visible):
    for ob in meshes:ob.hide_render=not visible(ob)

def render(name,w,h):
    scene.render.resolution_x,scene.render.resolution_y=w,h
    scene.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)

def aim(eye,target,lens):
    camera=bpy.data.objects['Inspection camera']
    camera.location=eye
    camera.rotation_euler=(Vector(target)-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=lens
    scene.camera=camera

def camera_for(name,c):
    name='Photo | '+name
    ob=bpy.data.objects.get(name)
    if not ob:
        ob=bpy.data.objects.new(name,bpy.data.cameras.new(name))
        scene.collection.objects.link(ob)
    ob.location=c['eye']
    ob.rotation_euler=Matrix([c['right'],c['up'],c['back']]).transposed().to_euler()
    w,h=c['size']
    cx,cy=c['principal']
    ob.data.sensor_fit='HORIZONTAL'
    ob.data.sensor_width=36
    ob.data.lens=c['focal']*36/w
    ob.data.shift_x,ob.data.shift_y=(w/2-cx)/w,(cy-h/2)/w
    ob.data.display_size=.14
    return ob

def export(mode, selected):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in selected:
        obj.select_set(True)
    path=HERE.parent.parent/'public/models/inspection'
    path.mkdir(parents=True,exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path/(mode+'.glb')),export_format='GLB',use_selection=True,use_active_scene=True,
            export_extras=True,export_animations=False,export_cameras=False,export_lights=False,
            export_tangents=mode in ('exterior','corner','cabin','underfloor','tyre'),export_image_format='WEBP',export_image_quality=91)

def underfloor_parts():
    result=parts('Underfloor study')+parts('Brakes')
    for axle in ('Front','Rear'):
        for side in ('Left','Right'):
            result.extend(parts('Wheel'+axle+side))
    return result

if 'proportions' in args:
    from inspection_views import render_views
    render_views(scene,bpy.data.objects['Inspection camera'],OUT,cabin_names)
if 'envelope' in args:
    import numpy as np
    path=Path(args[args.index('envelope')+1])
    np.save(path,[tuple(o.matrix_world@v.co) for o in meshes for v in o.data.vertices])
if 'export' in args or 'tyre' in args:
    export('tyre',[bpy.data.objects['TyreFrontLeft']])
if 'export' in args:
    export('exterior',[o for o in scene.objects if o.type in ('MESH','EMPTY')])
    export('corner',[o for o in meshes if o.name in corner_names])
    export('cabin',[o for o in meshes if o.name in cabin_names])
    exhaust_parts=parts('Exhaust system')
    export('exhaust',exhaust_parts)
    shelf=bpy.data.objects['Parcel shelf']
    shelf.rotation_euler.y=-.69
    bpy.context.view_layer.update()
    export('cargo',parts('Luggage compartment'))
    shelf.rotation_euler.y=0
    bpy.context.view_layer.update()
    floor_parts=underfloor_parts()
    export('underfloor',floor_parts+exhaust_parts)
if 'render' in args:
    for name,config in cameras.items():
        camera=camera_for(name,config)
        scene.camera=camera
        render('match-'+name,*(v*2 for v in config['size']))
if 'render' in args or 'wheel-posters' in args:
    scene.camera=camera_for('front-quarter',cameras['front-quarter'])
    set_visible(lambda ob:ob.name in corner_names)
    render('match-corner',1920,1080)
    set_visible(lambda ob:True)
    aim((-5.4,-6.1,2.0),(-.06,0,.72),60)
    render('exterior',1120,680)
if 'render' in args:
    set_visible(lambda ob:ob.name in cabin_names)
    aim((.60,-.12,1.29),(-.69,.00,.94),31)
    render('cabin',960,600)
    fill=bpy.data.lights.new('Rear console softbox','AREA')
    fill.shape='RECTANGLE'
    fill.size,fill.size_y,fill.energy=.28,.19,1.35
    softbox=bpy.data.objects.new(fill.name,fill)
    scene.collection.objects.link(softbox)
    softbox.location=(.53,-.15,.78)
    target=Vector((.290,0,.555))
    softbox.rotation_euler=(target-softbox.location).to_track_quat('-Z','Y').to_euler()
    aim((.581,-.006,.665),target,29)
    render('rear-console',828,528)
    bpy.data.objects.remove(softbox,do_unlink=True)
    set_visible(lambda ob:True)
    aim((4.32,-1.75,.91),(2.05,-.09,.45),65)
    render('bumper',1160,600)
    set_visible(lambda ob:ob.name in cabin_names)
    aim((-.297,-.483,1.147),(-.333,-.698,.809),45)
    render('window-switches',880,516)
    set_visible(lambda ob:ob.name in {'Door inner panel','Door window controls'} or ob.name.startswith('Door decorative trim front L'))
    aim((.33,.47,1.27),(-.215,-.718,.841),46)
    render('door-panel',880,516)
    set_visible(lambda ob:ob.name in cabin_names and not ob.name.startswith('Door decorative trim front L'))
    aim((.48,-.56,1.24),(.96,.045,.766),25)
    render('rear-seat',880,516)
    set_visible(lambda ob:ob in parts('Luggage compartment'))
    bpy.data.objects['Parcel shelf'].rotation_euler.y=-.69
    bpy.context.view_layer.update()
    aim((3.13,.16,1.37),(1.63,0,.826),34)
    render('boot-floor',900,590)
    bpy.data.objects['Parcel shelf'].rotation_euler.y=0
    bpy.context.view_layer.update()
    set_visible(lambda ob:ob in parts('Exhaust system'))
    aim((3.26,-1.37,1.04),(1.70,0,.328),38)
    render('rear-silencer',900,590)
    set_visible(lambda ob:ob.name in corner_names)
    target=Vector((-1.435,-.65,.58))
    for i,angle in enumerate((-151,-140,-129,-118,-107,-96)):
        t=radians(angle)
        aim(target+Vector((3.6*cos(t),3.6*sin(t),.68)),target,68)
        render('sweep-'+str(i),800,550)
if 'render' in args or 'tyre-poster' in args:
    tyre=bpy.data.objects['TyreFrontLeft']
    set_visible(lambda ob:ob==tyre)
    centre=tyre.matrix_world.translation
    aim(centre+Vector((1.18,-.89,.46)),centre,47)
    render('tyre',1440,1120)
    aim(centre+Vector((.732,0,.022)),centre,55)
    render('tread',1080,1080)
    badge=centre+Vector((0,0,.275))
    aim(badge+Vector((0,-.479,.062)),badge,32)
    render('sidewall',1440,800)
if 'render' in args or 'underfloor-poster' in args:
    visible=set(underfloor_parts()+parts('Exhaust system'))
    set_visible(lambda ob:ob in visible)
    aim((.71,-1.75,-5.48),(.02,0,.31),43)
    lamps=[]
    for pos,energy in [((-.8,-2,-3.8),235),((1.7,2,-1.8),125)]:
        light=bpy.data.lights.new('Workshop fill','AREA')
        light.size,light.energy=3.8,energy
        lamp=bpy.data.objects.new(light.name,light)
        scene.collection.objects.link(lamp)
        lamp.location=pos
        lamp.rotation_euler=(Vector((.0,0,.28))-lamp.location).to_track_quat('-Z','Y').to_euler()
        lamps.append(lamp)
    render('underfloor',1440,944)
    for lamp in lamps:
        bpy.data.lights.remove(lamp.data,do_unlink=True)
    set_visible(lambda ob:True)
if 'rear-sweep' in args:
    from math import tan
    target=Vector((2.05,-.09,.45))
    direction=Vector((1,-.73,.20)).normalized()*1.80
    w,h=1104,486
    lens=36/(2*tan(radians(34)/2)*w/h)
    lights={o:o.matrix_world.copy() for o in scene.objects if o.type=='LIGHT'}
    for title,angle,light_angle in [('quarter',0,0),('profile',-.72,0),('light',0,1.0)]:
        yaw=Matrix.Rotation(angle,3,'Z')
        turn=Matrix.Rotation(light_angle,4,'Z')
        for o,matrix in lights.items():
            o.matrix_world=turn@matrix
        aim(target+yaw@direction,target,lens)
        render('bumper-blender-'+title,w,h)
    for o,matrix in lights.items():
        o.matrix_world=matrix

if 'save' in args:
    from inspection_views import add_front_bumper_scene
    photos=Path(args[args.index('save')+1])
    for name,c in cameras.items():
        camera=camera_for(name,c)
        camera.data.background_images.clear()
        image=bpy.data.images.get(name+'.jpg') or bpy.data.images.load(str(photos/(name+'.jpg')),check_existing=True)
        if not image.packed_file:image.pack()
        image.filepath='//references/'+name+'.jpg'
        bg=camera.data.background_images.new()
        bg.image=image
        bg.frame_method='CROP'
        bg.alpha=.45
        camera.data.show_background_images=True
        camera['reference_size_px']=c['size']
    set_visible(lambda ob:True)
    aim((-5.4,-6.1,2.0),(-.06,0,.72),60)
    scene.render.resolution_x,scene.render.resolution_y=1280,720
    bpy.ops.object.select_all(action='DESELECT')
    scene.name='BMW X1 | exterior and cabin'
    add_front_bumper_scene(scene)
    profile_name='Side profile | xDrive20i 2022'
    profile=bpy.data.scenes.get(profile_name) or scene.copy()
    profile.name=profile_name
    profile.use_fake_user=True
    profile.camera=bpy.data.objects['Photo | profile']
    profile.render.resolution_x,profile.render.resolution_y=cameras['profile']['size']
    rear=bpy.data.scenes.get('Rear bumper | xDrive20i') or scene.copy()
    rear.name='Rear bumper | xDrive20i'
    rear.use_fake_user=True
    rear_camera=bpy.data.objects.get('Rear bumper inspection camera')
    if not rear_camera:
        rear_camera=bpy.data.objects.new('Rear bumper inspection camera',bpy.data.cameras.new('Rear bumper inspection camera'))
        rear.collection.objects.link(rear_camera)
    rear_camera.location=(4.32,-1.75,.91)
    rear_camera.rotation_euler=(Vector((2.05,-.09,.45))-rear_camera.location).to_track_quat('-Z','Y').to_euler()
    rear_camera.data.lens=65
    rear.camera=rear_camera
    rear.render.resolution_x,rear.render.resolution_y=1160,600
    photo_config=json.loads((HERE.parent.parent/'public/inspection/corner-camera.json').read_text())
    inspection=add_inspection_scene(scene,corner_names,cameras['front-quarter'],photo_config['crop'],HERE.parent.parent/'public/inspection/corner-photo.jpg')
    bpy.context.window.scene=inspection
    frame_orbit(inspection,cameras['front-quarter'],photo_config['crop'],HERE.parent.parent/'public/inspection/corner-orbit.json')
    inspection.camera.data.show_background_images = False
    photo_image = inspection.camera.data.background_images[0].image
    screen = bpy.context.screen
    photo_area = next((area for area in screen.areas if area.type == 'IMAGE_EDITOR' and area.spaces.active.image == photo_image), None)
    if photo_area is None:
        main_view = next(area for area in screen.areas if area.type == 'VIEW_3D')
        existing = set(screen.areas)
        with bpy.context.temp_override(area=main_view, region=next(region for region in main_view.regions if region.type == 'WINDOW')):
            bpy.ops.screen.area_split(direction='VERTICAL', factor=.37)
        photo_area = next(area for area in screen.areas if area not in existing)
        photo_area.type = 'IMAGE_EDITOR'
        photo_area.spaces.active.image = photo_image
        photo_area.spaces.active.show_region_ui = False
        photo_area.spaces.active.show_region_toolbar = False
        with bpy.context.temp_override(area=photo_area, region=next(region for region in photo_area.regions if region.type == 'WINDOW')):
            bpy.ops.image.view_zoom_ratio(ratio=.75)
    bpy.context.workspace.name = 'Front corner comparison'
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            view = area.spaces.active
            view.region_3d.view_perspective='CAMERA'
            view.region_3d.view_camera_zoom=12
            view.shading.type='MATERIAL'
            view.shading.use_scene_lights=True
            view.shading.use_scene_world=True
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'BMW-X1-F48-xDrive20i.blend'),compress=True)

if 'proof' in args:
    scene=bpy.data.scenes['Front corner | photo and reflections']
    bpy.context.window.scene=scene
    for i in range(6):
        scene.frame_set(1+12*i)
        render('paired-orbit-'+str(i),scene.render.resolution_x,scene.render.resolution_y)

if 'turntable' in args:
    folder = Path(args[args.index('turntable')+1]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    scene = bpy.data.scenes['Front corner | photo and reflections']
    bpy.context.window.scene = scene
    for frame in range(1, scene.frame_end+1):
        scene.frame_set(frame)
        render(str(folder/f'blender-{frame-1:02}'), scene.render.resolution_x, scene.render.resolution_y)
