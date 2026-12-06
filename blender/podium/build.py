import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import geometry as g
from surfaces import optics, refine_fender, tyre_mesh, wheel_face
from cockpit import shift_selector, size_display, steering
from nose import form_bumper, seat_guard
from panels import cabin_vents, fit_surface, intake_trim
from rear import curve, make_rear
from exhaust import build_exhaust
from trim_details import cargo_area, door_brightwork, passenger_doors, seat_details, window_switches

SCALE = 2.67 / 6.37
OFFSET = Vector((-1.355 + 3.32 * SCALE, 0, .340 + .16 * SCALE))
TO_METRES = Matrix.Translation(OFFSET) @ Matrix.Diagonal((SCALE, SCALE * .963, SCALE, 1))
SOURCE = ROOT / 'public/models/f48-lci.glb'
MASTER = HERE / 'BMW-X1-F48-xDrive20i.blend'
ORIGIN = 'Ddiaz Design, 2020 BMW X1 xDrive 18d, Sketchfab, CC BY-NC-SA 4.0'

def bsdf(material):
    return material.node_tree.nodes.get('Principled BSDF')

def finish(name, color, metal, roughness, coat=0, alpha=1):
    material = bpy.data.materials.get(name) or g.material(name, color, metal, roughness, coat)
    node = bsdf(material)
    for key, value in [('Base Color', (*color, 1)), ('Metallic', metal), ('Roughness', roughness),
                       ('Coat Weight', coat), ('Coat Roughness', .147), ('Alpha', alpha),
                       ('Transmission Weight', 0)]:
        node.inputs[key].default_value = value
    material.diffuse_color = (*color, alpha)
    return material

def parent_object(obj, parent):
    world = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_world = world

def empty(name, location=(0, 0, 0), parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.empty_display_size = .08
    obj.location = location
    obj.parent = parent
    bpy.context.view_layer.update()
    return obj

def part_mesh(name, source, polygons, space, parent):
    indices = {}
    vertices, faces, normals, uvs = [], [], [], []
    material_ids, materials = {}, []
    mat_indices = []
    layers = source.uv_layers.active
    norm = space.to_3x3().inverted().transposed()
    for poly, mat in polygons:
        face = []
        for i in poly.loop_indices:
            loop = source.loops[i]
            v = loop.vertex_index
            if v not in indices:
                indices[v] = len(vertices)
                vertices.append(space @ source.vertices[v].co)
            face.append(indices[v])
            normals.append((norm @ source.corner_normals[i].vector).normalized())
            if layers:
                uvs.append(tuple(layers.uv[i].vector))
        faces.append(face)
        if mat not in material_ids:
            material_ids[mat] = len(materials)
            materials.append(mat)
        mat_indices.append(material_ids[mat])
    if not name.startswith(('Front fender ', 'Front arch ', 'Headlamp ', 'Wheel liner ')):
        vertices, normals = fit_surface(vertices, normals, [index for face in faces for index in face])
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    for mat in materials:
        data.materials.append(mat)
    for poly, index in zip(data.polygons, mat_indices):
        poly.material_index = index
        poly.use_smooth = True
    if uvs:
        layer = data.uv_layers.new(name='UVMap')
        layer.uv.foreach_set('vector', np.asarray(uvs, dtype=np.float32).ravel())
    data.normals_split_custom_set(normals)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    parent_object(obj, parent)
    return obj

def islands(mesh):
    neighbours = {}
    roots = list(range(len(mesh.polygons)))
    def root(i):
        while i != roots[i]:
            roots[i] = roots[roots[i]]
            i = roots[i]
        return i
    points = [tuple(round(x, 5) for x in v.co) for v in mesh.vertices]
    for p in mesh.polygons:
        for a, b in p.edge_keys:
            key = (p.material_index, *sorted((points[a], points[b])))
            previous = neighbours.setdefault(key, p.index)
            roots[root(previous)] = root(p.index)
    groups = defaultdict(list)
    for p in mesh.polygons:
        groups[root(p.index)].append(p)
    return groups.values()

def source_body():
    bpy.ops.import_scene.gltf(filepath=str(SOURCE))
    shell, cabin = bpy.data.objects['Exterior'], bpy.data.objects['Cabin']
    door, brakes = bpy.data.objects['DriverDoor'], bpy.data.objects['Brakes']
    donor_door_pivot = TO_METRES @ door.matrix_world.translation
    donor_objects = [(bpy.data.objects[n], TO_METRES @ bpy.data.objects[n].matrix_world.copy())
                     for n in ['ExteriorSurface','CabinSurface','DriverDoorSurface','BrakesSurface']]
    door.parent = shell
    door.location = donor_door_pivot
    bpy.context.view_layer.update()
    paint = finish('CarPaint', (.064, .071, .085), .64, .285, .95)
    finish('glass_D', (.106,.131,.143), .08,.125,.6,.34)
    finish('Panorama', (.048,.062,.066), .15,.16,.7,.62)
    lens = finish('Optics | clear outer cover', (.073,.097,.108), .03,.115,.63,.040)
    finish('black_Shine', (.021,.024,.028), .17,.34,.35)
    finish('black_Light', (.020,.024,.028), .46,.29)
    finish('chrome_R', (.47,.52,.57), .95,.175)
    trim = finish('xLine | brushed insert', (.47,.49,.51), .77,.33)
    arch = finish('Arch | textured polymer', (.021,.023,.026), .025,.57)
    privacy = finish('Glass | rear privacy', (.024,.033,.041), .07,.108,.65,.67)
    seal = finish('Tail lamp | dark surround', (.046,.005,.009), .20,.35,.32)
    rear_cover = finish('Tail lamp | transparent ruby cover', (.115,.008,.012), .03,.14,.48,.15)
    rear_clear = finish('Tail lamp | clear prism strip', (.35,.38,.40), .48,.30,.4)
    finish('Back_black_bamper', (.022,.025,.029), .06,.48,.10)
    finish('XLineIntake',(.020,.023,.027),.24,.44)
    finish('red_glass',(.24,.004,.008),.10,.185,.83,.71)
    rear_guide=finish('Back_lights_emisive',(.82,.054,.010),.06,.28,.27)
    bsdf(rear_guide).inputs['Emission Color'].default_value=(1,.108,.022,1)
    bsdf(rear_guide).inputs['Emission Strength'].default_value=1.55
    upper=finish('emiss_red_2',(.34,.006,.008),.18,.27,.34)
    bsdf(upper).inputs['Emission Color'].default_value=(.52,.007,.011,1)
    bsdf(upper).inputs['Emission Strength'].default_value=.40
    for material in (upper,rear_guide):
        for socket in ('Base Color','Emission Color','Alpha'):
            input=bsdf(material).inputs[socket]
            for link in list(input.links):material.node_tree.links.remove(link)
    guide = finish('Optics | running light', (.84,.89,.79), .17,.22,.34)
    bsdf(guide).inputs['Emission Color'].default_value = (.92,.98,.82,1)
    bsdf(guide).inputs['Emission Strength'].default_value = .92
    for n, c, r in [('front_seat',(.40,.40,.415),.57),('back_seat',(.40,.40,.415),.57),
                    ('Torpeda',(.63,.64,.65),.53),('doors',(.6,.60,.61),.59),
                    ('steering_wheel',(.65,.65,.66),.49),('Tonel',(.65,.65,.66),.46)]:
        mat = bpy.data.materials[n]
        bsdf(mat).inputs['Metallic'].default_value = 0
        bsdf(mat).inputs['Roughness'].default_value = r
        node = next((node for node in mat.node_tree.nodes if node.type=='TEX_IMAGE'),None)
        if node and n in ('Torpeda','doors','front_seat','back_seat'):
            image = node.image.copy()
            image.name = n + ' | xLine charcoal'
            w, h = image.size
            pixels = np.empty(w*h*4,dtype=np.float32)
            image.pixels.foreach_get(pixels)
            rgb = pixels.reshape(h,w,4)[:,:,:3]
            rgb *= c
            if n in ('Torpeda','doors'):
                blue = (rgb[:,:,2] > rgb[:,:,0]*1.42+.018) & (rgb[:,:,2] > rgb[:,:,1]*1.18)
                grey = rgb[:,:,1].copy()
                rgb[blue] = np.stack((grey, grey*.70, grey*.66),axis=2)[blue]
            if n == 'Torpeda':
                nav = bpy.data.images.load(str(ROOT/'blender/textures/display-map.png'))
                x0,x1 = (round(v*w/1024) for v in (769,987))
                y0,y1 = (round(v*h/1024) for v in (21,103))
                nav.scale(x1-x0,y1-y0)
                tile = np.array(nav.pixels[:],dtype=np.float32).reshape(y1-y0,x1-x0,4)
                rgb[y0:y1,x0:x1] = tile[:,::-1,:3] * .9
            image.pixels.foreach_set(pixels)
            image.update()
            image.filepath_raw = '//'+n+'-charcoal.png'
            image.file_format = 'PNG'
            image.pack()
            node.image = image
    for obj, space in donor_objects:
        mesh = obj.data
        if obj.name == 'BrakesSurface':
            bpy.data.objects.remove(obj,do_unlink=True)
            continue
        target = {'CabinSurface':cabin,'DriverDoorSurface':door,'ExteriorSurface':shell}[obj.name]
        groups = defaultdict(list)
        world = np.array([tuple(space @ v.co) for v in mesh.vertices])
        for faces in islands(mesh):
            indices = [i for f in faces for i in f.vertices]
            low, high = world[indices].min(axis=0), world[indices].max(axis=0)
            x,y,z=low
            X,Y,Z=high
            material = mesh.materials[faces[0].material_index]
            n = material.name
            parent = target
            label = {'CabinSurface':'Cabin trim','DriverDoorSurface':'Driver door trim','ExteriorSurface':'Body trim'}[obj.name]
            side = 'L' if Y < 0 else 'R'
            if target==cabin and n=='steering_wheel' and Y-y>.32:
                continue
            if target==cabin and n=='Tonel' and -.43<x<-.395 and -.27<X<-.24 and Z>.75:
                continue
            if target==door and n in ('doors','Salon_black'):
                label='Door inner panel'
            if n=='doors' and ((-.63<x<-.595 and -.018<X<.010 and .958<z<.977 and 1.001<Z<1.013)
                               or (.37<x<.40 and .98<X<1.011 and 1.012<z<1.031 and Z>1.051)):
                label='Door decorative trim '+('front ' if x<0 else 'rear ')+side
                material=finish('Door | piano black fascia',(.015,.017,.020),.18,.235,.52)
            if n=='CarPaint' and -.99<x<.34 and X<.99 and X-x>.47 and z<.34 and Z<.438:
                material=arch
            if target == shell:
                if n=='XLineIntake' and X < -1.83 and Z < .61:
                    continue
                if n in ('Chrome_S','glass_D') and X < -1.90 and z>.40 and Z<.46:
                    continue
                if n=='black_Shine' and X<-2.09 and .56<z<.65 and Z>.79 and Y-y<.04:
                    normal_matrix=space.to_3x3().inverted().transposed()
                    for face in faces:
                        normal=(normal_matrix@face.normal).normalized()
                        groups[parent,label].append((face,trim if normal.x<-.80 else material))
                    continue
                if -.72 < x < -.45 and X < -.45 and Y < -.80 and z > 1.05:
                    parent, label = door, 'Driver door trim'
                if n=='glass_D' and x>.32 and z>1.04 and Z<1.53:
                    material=privacy
                if n=='Back_lights_texture':
                    material=seal
                if n=='red_glass' and x>1.6 and z>.88:
                    material=rear_cover
                if n=='glass_D' and x>1.6 and .91<z<.95 and Z<1.0:
                    material=rear_clear
                if n=='red_glass' and x>1.9 and Z<.72:
                    continue
                if n=='Chrome_S' and x>1.9 and Z<.72:
                    continue
                if x>2.15 and .52<z and Z<.59 and n in ('CarPaint','black_Shine'):
                    continue
                if ((n in ('badges','black_Shine') and x>1.75 and Z<.39)
                    or (n=='Emblema_texture' and .28<z<.33 and Z<.40)):
                    continue
                if n=='CarPaint' and -1.87<x<-1.75 and -.95<X<-.70 and z<.42:
                    if Z>.98:
                        label = 'Front fender '+side
                    else:
                        label,material = 'Front arch '+side,arch
                elif n=='CarPaint' and .8<x<.88 and X>1.72 and Z<.86:
                    material = arch
                elif n=='CarPaint' and x>2.07 and Z<.43:
                    continue
                elif n=='CarPaint' and 1.50<x<1.62 and X>2.22 and z<.27 and Z<.95:
                    label='Rear bumper shoulder'
                elif x<-1.53 and X<-1.50 and z>.69 and Z<.92 and (Y<-.35 or y>.35):
                    label = 'Headlamp '+side
                    if n=='glass_D': material=lens
                    if n in ('Ligh_Lt','Front_lights_emmisive'):material=guide
                elif n=='chassis' and -1.82<x<-1.77 and -.89<X<-.84:
                    label='Wheel liner '+side
                elif n=='Back_black_bamper':
                    continue
            groups[parent,label].extend((p,material) for p in faces)
        for (parent,label), polygons in groups.items():
            part_mesh(label, mesh, polygons, space, parent)
        bpy.data.objects.remove(obj,do_unlink=True)
    g.GROUP=bpy.context.scene.collection
    for side,sign in [('L',-1),('R',1)]:
        refine_fender(bpy.data.objects['Front fender '+side])
        optics(bpy.data.objects['Headlamp '+side],sign,finish)
    return shell, door, cabin, brakes, trim

def make_wheel(brakes):
    with bpy.data.libraries.load(str(HERE.parent/'BMW-X1-F48-LCI-v2.blend')) as (src, dst):
        dst.objects = [n for n in src.objects if n=='Wheel_FrontL' or n.startswith('FrontL ')]
    parts = [o for o in dst.objects if o and o.type in ('CURVE','MESH')]
    pivot = bpy.data.objects['Wheel_FrontL']
    bpy.context.scene.collection.objects.link(pivot)
    for obj in parts:
        bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    finish('Tyre sidewall', (.029,.030,.032), .015,.68)
    finish('Tyre tread blocks', (.023,.024,.025), 0,.79)
    bright = finish('Rim | machined aluminium',(.70,.72,.73),.87,.235,.53)
    pocket = finish('Rim pocket back',(.075,.080,.088),.66,.315,.4)
    finish('Wheel | graphite pockets',(.084,.087,.092),.68,.315,.37)
    components=defaultdict(list)
    deps=bpy.context.evaluated_depsgraph_get()
    for obj in sorted(parts,key=lambda o:o.name):
        name=obj.name
        stationary=any(x in name for x in ('rotor','caliper','pad spring','wear trace'))
        if not (stationary or any(x in name for x in ('wheel bolt','rim barrel','inflation valve'))):
            bpy.data.objects.remove(obj,do_unlink=True)
            continue
        group = 'Brake' if stationary else 'Alloy'
        ev=obj.evaluated_get(deps)
        data=bpy.data.meshes.new_from_object(ev,depsgraph=deps)
        data.transform(Matrix.Translation(-pivot.matrix_world.translation) @ obj.matrix_world)
        if 'rim barrel' in name:
            for v in data.vertices:
                v.co.x*=1.075
                v.co.z*=1.075
        if 'wheel bolt' in name:
            for v in data.vertices:v.co.y+=.026
        local=bpy.data.objects.new(name+' copy',data)
        bpy.context.scene.collection.objects.link(local)
        components[group].append(local)
        bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.objects.remove(pivot,do_unlink=True)
    components['Alloy'].extend(wheel_face(finish))
    prototypes={}
    for label, objs in components.items():
        bpy.ops.object.select_all(action='DESELECT')
        for obj in objs:obj.select_set(True)
        bpy.context.view_layer.objects.active=objs[0]
        bpy.ops.object.join()
        prototypes[label]=objs[0].data
        bpy.data.objects.remove(objs[0],do_unlink=True)
    prototypes['Tyre']=tyre_mesh()
    for axle, x in [('Front',-1.355),('Rear',1.315)]:
        track = 1.561 if axle == 'Front' else 1.562
        for side, y in [('Left',-track/2),('Right',track/2)]:
            hub=empty('Wheel'+axle+side,(x,y,.340))
            for label, data in prototypes.items():
                ob=bpy.data.objects.new(label+axle+side,data)
                bpy.context.scene.collection.objects.link(ob)
                if label=='Brake':
                    ob.parent=brakes
                    ob.location=hub.location
                else:
                    ob.parent=hub
                if side=='Right':ob.rotation_euler.z=math.pi

def xline(shell, trim):
    g.GROUP=bpy.context.scene.collection
    for side in [-1,1]:
        profile=[(-.835,.222,.221,.865),(-.786,.233,.220,.873),(-.717,.252,.221,.879),
                 (-.620,.266,.221,.883),(-.445,.273,.222,.886),(.425,.274,.222,.889),
                 (.598,.271,.222,.888),(.690,.259,.221,.884),(.763,.243,.220,.878),(.833,.222,.221,.868)]
        rows=[]
        for x in g.seq(profile[0][0],profile[-1][0],96):
            top,bottom,lateral=(curve(x,[(p[0],p[j]) for p in profile]) for j in (1,2,3))
            row=[(x,side*(lateral+dy),bottom+(top-bottom)*t) for t,dy in
                 [(1,-.014),(.995,-.005),(.92,-.001),(.68,.002),(.43,.003),(.22,.002),(.055,-.001),(0,-.007),(0,-.016)]]
            rows.append(row)
        sill=g.grid('xLine sill',rows,trim,side<0)
        sill.parent=shell
        carrier=g.grid('Lower sill cladding', [[(x,side*(u+dy),z) for dy,z in
            [(-.035,.234),(-.006,.231),(0,.216),(-.008,.205),(-.044,.204)]]
            for x,u in [(-.91,.849),(-.81,.872),(-.64,.887),(.61,.889),(.82,.880),(.90,.859)]],
            bpy.data.materials['Arch | textured polymer'],side<0)
        carrier.parent=shell
    arch_trim=bpy.data.materials['Arch | textured polymer']
    backing=finish('Intake | shadowed duct',(.005,.007,.008),0,.85)
    bsdf(backing).inputs['Specular IOR Level'].default_value=.13
    center=g.grid('Radiator shadow panel',[[(-2.068+.085*t*t,.51*t,h) for h in (.24,.51)]
                                          for t in g.seq(-1,1,36)],backing)
    center.parent=shell
    for h in (.302,.346,.389):
        bar=g.grid('Lower intake louvre', [[(-2.125+.087*t*t+dx,.465*t,h+dz)
                    for dx,dz in [(.032,-.006),(0,-.002),(.001,.004),(.031,.009)]] for t in g.seq(-1,1,32)], arch_trim)
        bar.parent=shell
    for side in [-1,1]:
        kidney=g.grid('Kidney shadow panel',[[(-2.060+.09*t*t,side*(.007+.421*t),z) for z in (.588,.831)]
                                            for t in g.seq(0,1,26)],backing)
        kidney.parent=shell
    intake_trim(shell, trim, arch_trim, backing, finish)
    skid=g.grid('Lower bumper guard',[[(-2.202+.043*t*t+dx,t*(.481-.012*z/.025),.243+.011*t*t+z)
                for dx,z in [(.043,-.009),(.002,0),(0,.006),(.004,.018),(.016,.032),(.058,.033)]]
                for t in g.seq(-1,1,48)],trim,True)
    skid.parent=shell
    seat_guard(bpy.data.objects['Front bumper cover'],skid)
    make_rear(shell,bpy.data.objects['Rear bumper shoulder'],trim,arch_trim,finish)
    build_exhaust(shell,finish,empty)

def studio():
    scene=bpy.context.scene
    scene.world=bpy.data.worlds.new('Inspection studio')
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.16,.175,.20,1)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.55
    for name,pos,w,h,power in [('Roof reflection',(-.4,0,4.2),5,1.45,285),('Left strip',(-.4,-3.65,2.7),5.3,.52,245),
                               ('Right strip',(1.8,3.8,2.5),4.3,1,520),('Front softbox',(-4,-1,1.8),2.7,1.9,320),
                               ('Rear softbox',(4,-.5,2.1),2.6,1.1,290)]:
        data=bpy.data.lights.new(name,'AREA')
        data.shape='RECTANGLE'
        data.size,data.size_y,data.energy=w,h,power
        ob=bpy.data.objects.new(name,data)
        scene.collection.objects.link(ob)
        ob.location=pos
        ob.rotation_euler=(Vector((0,0,.7))-ob.location).to_track_quat('-Z','Y').to_euler()
    camera=bpy.data.objects.new('Inspection camera',bpy.data.cameras.new('Inspection camera'))
    scene.collection.objects.link(camera)
    camera.location=(-5.4,-6.1,2.0)
    camera.rotation_euler=(Vector((-.06,0,.72))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.lens=60
    scene.camera=camera
    scene.render.engine='CYCLES'
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.render.film_transparent=True
    scene.render.resolution_x,scene.render.resolution_y=1120,680
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform='AgX'
    scene.unit_settings.system='METRIC'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
                space.region_3d.view_distance=6.4
                space.region_3d.view_location=(0,0,.70)
                space.shading.type='MATERIAL'
                space.overlay.show_overlays=False

bpy.ops.wm.read_factory_settings(use_empty=True)
g.SCENE=bpy.context.scene
shell, door, cabin, brakes, trim=source_body()
form_bumper(bpy.data.objects['Body trim'], islands)
size_display(bpy.data.objects['Cabin trim'], islands)
make_wheel(brakes)
steering(cabin,finish)
shift_selector(cabin,bpy.data.objects['Cabin trim'],finish)
cabin_vents(cabin, bpy.data.objects['Cabin trim'], finish)
xline(shell,trim)
for panel in list(bpy.context.scene.objects):
    if panel.name.startswith('Door decorative trim '):
        door_brightwork(panel,panel.parent,finish)
window_switches(door,bpy.data.objects['Door inner panel'],finish)
seat_details(cabin,bpy.data.objects['Cabin trim'],finish)
cargo_area(cabin,finish,empty)
passenger_doors(bpy.data.objects['Cabin trim'], islands)
studio()
bpy.context.scene['source']=ORIGIN
bpy.context.scene['target']='BMW X1 F48 LCI xDrive20i 2022, xLine photo reference'
bpy.ops.file.pack_all()
bpy.ops.object.select_all(action='DESELECT')
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(MASTER),compress=True)
