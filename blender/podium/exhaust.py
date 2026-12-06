import math
from pathlib import Path

import bpy

import geometry as g
from rear import OUTLET_FACE, OUTLET_Y, OUTLET_Z


def library_meshes(group, names):
    source = Path(__file__).resolve().parent.parent/'BMW-X1-F48-LCI-v2.blend'
    with bpy.data.libraries.load(str(source)) as (available, selected):
        selected.objects = [n for n in available.objects if names(n)]
    for obj in selected.objects:
        bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    for obj in selected.objects:
        data = bpy.data.meshes.new_from_object(obj.evaluated_get(deps),depsgraph=deps)
        data.transform(obj.matrix_world)
        if obj.name.startswith(('Pressed rear silencer','Silencer end plate','Rolled end seam','Silencer pressing')):
            for v in data.vertices:
                v.co.z=.363+(v.co.z-.307)*.84
        name = obj.name
        bpy.data.objects.remove(obj,do_unlink=True)
        part = bpy.data.objects.new(name,data)
        bpy.context.scene.collection.objects.link(part)
        part.parent = group


def round_shell(name, profile, center, materials, inside, count=80, rake=0):
    x,y,z=center
    verts=[]
    for offset,radius in profile:
        for i in range(count):
            a=i*2*math.pi/count
            u=radius*math.cos(a)
            verts.append((x+offset-rake*math.copysign(1,y)*u,y+u,z+radius*math.sin(a)))
    faces=[(j*count+i,j*count+(i+1)%count,(j+1)*count+(i+1)%count,(j+1)*count+i)
           for j in range(len(profile)-1) for i in range(count)]
    obj=g.mesh(name,verts,faces,materials[0])
    for mat in materials[1:]:
        obj.data.materials.append(mat)
    if len(materials)>1:
        for f in obj.data.polygons:
            if f.index//count>=inside:f.material_index=1
    return obj


def build_exhaust(shell, finish, empty):
    system=empty('Exhaust system',parent=shell)
    library_meshes(system, lambda n: n.startswith(('Front pipe illustrative','Pressed rear silencer shell',
                                                    'Silencer end plate','Rolled end seam','Silencer pressing')))
    stainless=finish('Exhaust | rolled stainless',(.49,.51,.52),.91,.245)
    used=finish('Exhaust | inner wall',(.0055,.0052,.0050),.035,.83)
    used.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.12
    steel=finish('Exhaust | hot formed tube',(.16,.15,.14),.72,.48)
    dark=finish('Exhaust | valve motor',(.035,.035,.036),.23,.56)
    case=bpy.data.objects['Pressed rear silencer shell'].data.materials[0]
    verts,faces=[],[]
    def signed_power(v):
        return math.copysign(abs(v)**.70,v)
    for side in (-1,1):
        for u in g.seq(.178,.422,7):
            offset=len(verts)
            for i,a in enumerate(g.seq(-2.66,-.30,36)):
                fade=math.sin(math.pi*i/36)**.60
                for j,(dy,relief) in enumerate([(-.007,0),(-.003,.0028),(.001,.0038),(.005,.0018),(.008,0)]):
                    x=1.772+(.141+relief*fade)*signed_power(math.cos(a))
                    z=.363+(.106*.84+relief*fade)*signed_power(math.sin(a))
                    verts.append((x,side*u+dy,z))
                    if i and j:
                        k=offset+i*5+j
                        faces.append((k-6,k-5,k,k-1))
    g.mesh('Silencer pressed ribs',verts,faces,case).parent=system
    for sign,tag in [(-1,'L'),(1,'R')]:
        y=sign*OUTLET_Y
        center=(OUTLET_FACE,y,OUTLET_Z)
        pipe=round_shell('Tailpipe_'+tag,[(-.152,.039),(-.121,.043),(-.047,.0455),(-.009,.0467),
                         (-.0024,.047),(0,.0454),(-.0003,.0431),(-.0028,.0413),(-.008,.0406),
                         (-.043,.040),(-.121,.037),(-.153,.033)],center,[stainless,used],7,rake=.08)
        pipe.parent=system
        path=[(1.77,sign*.47,.304),(1.784,sign*.529,.307),(1.823,y,.310),(1.897,y,.315),
              (2.012,y,OUTLET_Z),(OUTLET_FACE-.134,y,OUTLET_Z)]
        elbow=g.line('Silencer outlet bend '+tag,path,.037,steel,smooth=True)
        bpy.context.view_layer.objects.active=elbow
        bpy.ops.object.select_all(action='DESELECT')
        elbow.select_set(True)
        bpy.ops.object.convert(target='MESH')
        elbow.parent=system
        bore=round_shell('Tailpipe bore '+tag,[(-.147,.035),(-.167,.030),(-.195,.007),(-.197,.0002)],
                         center,[used],0)
        bore.parent=system
    pivot=(OUTLET_FACE-.068,OUTLET_Y,OUTLET_Z)
    flap=empty('ExhaustFlap_Right',pivot,system)
    flap['closed_degrees']=0.
    flap['open_degrees']=82.
    blade=round_shell('Exhaust valve plate',[(-.0015,.0001),(-.0015,.0374),(0,.0384),(.002,.0375),(.002,.0001)],
                      (0,0,0),[steel],0)
    blade.parent=flap
    pin=g.box('Valve spindle',(0,0,0),(.006,.097,.006),steel,.0028)
    pin.parent=flap
    motor=g.box('Valve actuator housing',(pivot[0]-.021,pivot[1]+.069,pivot[2]+.023),(.071,.049,.042),dark,.009)
    motor.parent=system
