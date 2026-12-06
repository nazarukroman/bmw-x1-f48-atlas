import math

import bpy
import numpy as np
from mathutils import Vector

import geometry as g


def join_meshes(parts, name, parent):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = next(o for o in parts if o.type=='MESH')
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    obj=bpy.context.object
    obj.name=name
    world=obj.matrix_world.copy()
    obj.parent=parent
    obj.matrix_world=world
    return obj


def door_brightwork(panel, parent, finish):
    side=-1 if panel.name.endswith('L') else 1
    silver=finish('Cabin | satin aluminium',(.43,.45,.47),.76,.30)
    red=finish('Door | ambient light guide',(.25,.025,.025),.05,.45)
    inv=panel.matrix_world.inverted()
    coords=[panel.matrix_world@v.co for v in panel.data.vertices]
    xmin,xmax=min(v.x for v in coords),max(v.x for v in coords)
    def sample(x,z):
        ok,p,_,_=panel.ray_cast(inv@Vector((x,side*.42,z)),inv.to_3x3()@Vector((0,side,0)))
        return panel.matrix_world@p if ok else None
    rows,lower=[],[]
    for x in g.seq(xmin+.0003,xmax-.0003,82):
        hits=[pt for z in g.seq(.953,1.069,120) if (pt:=sample(x,z)) is not None]
        if len(hits)<2:
            continue
        top,foot=hits[-1],hits[0]
        h=min(.0035,(top.z-foot.z)*.31)
        bottom=sample(x,top.z-h) or top
        rows.append([(bottom.x,bottom.y-side*.0006,bottom.z),(top.x,top.y-side*.0004,top.z)])
        lower.append([(foot.x,foot.y-side*.0004,foot.z+.0004),(foot.x,foot.y-side*.00045,foot.z+.0016)])
    if len(rows)<10:
        raise ValueError('Door trim contour missing: '+panel.name)
    name=panel.name
    parts=[panel,g.grid('Door trim upper edge',rows,silver,side>0),g.grid('Door trim ambient strip',lower,red,side>0)]
    return join_meshes(parts,name,parent)


def window_switches(door, panel, finish):
    trim=finish('Door | switch bezel',(.021,.024,.026),.06,.47)
    switch=finish('Door | switch caps',(.032,.034,.036),.09,.39)
    marking=finish('Door | switch markings',(.65,.67,.65),.02,.49)
    indicator=finish('Door | isolation indicator',(.12,.29,.063),.08,.48)
    inv=panel.matrix_world.inverted()
    samples=[]
    for x in g.seq(-.410,-.252,12):
        for y in g.seq(-.712,-.684,5):
            expected=.804+.135*(x+.306)-.19*(y+.697)
            ok,pt,_,_=panel.ray_cast(inv@Vector((x,y,expected+.008)),inv.to_3x3()@Vector((0,0,-1)))
            height=(panel.matrix_world@pt).z
            if ok and abs(height-expected)<.006:
                samples.append((x,y,height))
    if len(samples)<30:
        raise ValueError('Window switch mounting plane missing')
    points=np.asarray(samples)
    plane=np.linalg.lstsq(np.column_stack([points[:,:2],np.ones(len(points))]),points[:,2],rcond=None)[0]
    def deck(x,y,offset=0):
        return (x,y,float(plane@[x,y,1])+offset)
    before=set(g.GROUP.objects)
    def key(name,x,y,length,width,height,material):
        polygon=g.rounded([(x-length/2,y-width/2),(x+length/2,y-width/2),
                           (x+length/2,y+width/2),(x-length/2,y+width/2)],.15,5)
        vertices=[deck(px,py,h) for h,scale in [(height-.0018,1),(height,.97)] for a,b in polygon
                  for px,py in [(x+(a-x)*scale,y+(b-y)*scale)]]
        n=len(polygon)
        faces=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]+[tuple(range(n,2*n))]
        return g.mesh(name,vertices,faces,material,False)
    key('Master switch plate',-.333,-.698,.167,.043,.0027,trim)
    for x in (-.316,-.282):
        for y in (-.708,-.688):
            key('Window rocker',x,y,.029,.0165,.0058,switch)
            outline=[(-.004,-.0025),(.003,-.0025),(.004,.0025),(-.004,.0025),(-.004,-.0025)]
            g.line('Window outline',[deck(x+dx,y+dy,.0064) for dx,dy in outline],.00045,marking)
    key('Rear window isolation',-.260,-.698,.012,.033,.0051,switch)
    key('Isolation telltale',-.260,-.710,.004,.002,.006,indicator)
    x,y=-.381,-.698
    disc=[deck(x+.013*math.cos(a),y+.013*math.sin(a),.006) for a in g.seq(0,2*math.pi,32)[:-1]]
    g.mesh('Mirror joystick',disc,[tuple(range(len(disc)))],switch,False)
    for a in g.seq(0,2*math.pi,4)[:-1]:
        points=[deck(x+u*math.cos(a)-v*math.sin(a),y+u*math.sin(a)+v*math.cos(a),.0066)
                for u,v in [(.009,0),(.006,-.0015),(.006,.0015)]]
        g.mesh('Mirror direction',points,[(0,1,2)],marking,False)
    key('Mirror selector',-.353,-.699,.010,.026,.0055,switch)
    return join_meshes(list(set(g.GROUP.objects)-before),'Door window controls',door)


def seat_details(cabin, body, finish):
    leather=finish('Seat | charcoal grain',(.045,.046,.048),.01,.48,.10)
    seam=finish('Seat | inset welt',(.023,.024,.026),.005,.65)
    satin=finish('Seat | pull tab',(.035,.036,.037),.045,.52)
    black=finish('Seat | armrest insert',(.017,.019,.020),.035,.46)
    before=set(g.GROUP.objects)
    def cushion(x,y):
        ok,pt,_,_=body.ray_cast(Vector((x,y,.78)),Vector((0,0,-1)))
        if not ok or pt.z<.45:
            raise ValueError('Seat cushion missing')
        return (x,y,pt.z+.0005)
    for side,cy in [(-1,-.354),(1,.372)]:
        for off in (-.108,.108):
            points=[cushion(x,cy+off*(1-.24*((x+.10)/.27)**2)) for x in g.seq(-.305,.145,40)]
            g.line('Front cushion welt',points,.00105,seam)
        g.line('Front cushion seam',[cushion(-.229-.010*(1-t*t),cy+t*.106) for t in g.seq(-1,1,32)],.00105,seam)
    for cy in (-.394,.394):
        for side in (-1,1):
            path=[]
            for x in g.seq(.58,1.012,32):
                u=(x-.58)/.432
                y=cy+side*(.078+.035*math.sin(u*math.pi))
                ok,p,_,_=body.ray_cast(Vector((x,y,.89)),Vector((0,0,-1)))
                if ok and p.z>.50:path.append((x,y,p.z+.0006))
            if len(path)>4:g.line('Rear cushion welt',path,.00115,seam)
    arm=g.box('Folded rear centre armrest',(.862,.002,.807),(.396,.224,.093),leather,.033)
    arm.rotation_euler.y=.025
    g.box('Armrest cup holder lids',(.788,.002,.851),(.181,.190,.011),black,.006,(0,.025,0))
    for y in (-.044,.048):
        g.box('Armrest sliding cover',(.787,y,.857),(.167,.084,.007),satin,.003,(0,.025,0))
        g.box('Finger recess',(.725,y,.862),(.008,.045,.003),black,.0013)
    return join_meshes(list(set(g.GROUP.objects)-before),'Seat upholstery',cabin)


def cargo_area(cabin, finish, empty):
    cargo=empty('Luggage compartment',parent=cabin)
    carpet=finish('Cargo | moulded carpet',(.016,.017,.019),0,.90)
    rubber=finish('Cargo | rubber tray',(.015,.016,.017),.005,.73)
    ribs=finish('Cargo | raised rubber',(.024,.025,.026),.015,.59)
    metal=finish('Cargo | sill protectors',(.44,.45,.46),.77,.36)
    black=finish('Cargo | sill moulding',(.025,.027,.029),.04,.53)
    lamp=finish('Cargo | lamp lens',(.70,.64,.49),.12,.30)
    before=set(g.GROUP.objects)
    sections=[(1.249,.496,.609),(1.296,.529,.606),(1.40,.525,.605),(1.52,.502,.605),
              (1.66,.511,.605),(1.79,.558,.605),(1.91,.574,.605),(2.047,.525,.609)]
    def width(x):
        return g.interp(x,[(a,b) for a,b,z in sections])
    def floorz(x):
        return g.interp(x,[(a,z) for a,b,z in sections])
    g.grid('Fitted load floor', [[(x,w*u,z-.009+.003*(1-u*u)) for u in g.seq(-1,1,10)]
                                       for x,w,z in sections],carpet)
    for sign in (-1,1):
        rows=[[(x,sign*(w+du),z+dz) for du,dz in [(-.004,-.009),(.003,.015),(.007,.046),(.028,.095),
                             (.058,.151),(.072,.202),(.083,.28),(.078,.316)]] for x,w,z in sections]
        g.grid('Boot wheel housing',rows,carpet,sign<0)
    g.grid('Rubber boot mat',[[(x,(width(x)-.010)*u,floorz(x)) for u in g.seq(-1,1,14)]
                               for x in g.seq(1.255,2.026,44)],rubber)
    verts,faces=[],[]
    for direction in (-1,1):
        for line in range(-33,34):
            points=[]
            for x in g.seq(1.26,2.024,116):
                y=direction*(x-1.64)*.94+line*.032
                if abs(y)<width(x)-.017:
                    points.append((x,y,floorz(x)))
            if len(points)<2:continue
            base=len(verts)
            for x,y,z in points:
                verts.extend([(x,y-.0012,z+.0001),(x,y,z+.0018),(x,y+.0012,z+.0001)])
            for j in range(len(points)-1):
                a=base+j*3
                faces.extend([(a,a+3,a+4,a+1),(a+1,a+4,a+5,a+2)])
    g.mesh('Diamond load mat',verts,faces,ribs)
    for x,w,z in (sections[0],sections[-1]):
        g.line('Mat edge',[(x,y,z+.002) for y in g.seq(-w+.012,w-.012,12)],.002,rubber)
    for sign in (-1,1):
        g.line('Mat side binding',[(x,sign*(w-.010),z+.002) for x,w,z in sections],.002,rubber)
        g.box('Load sill scuff plate',(2.063,sign*.268,.617),(.063,.474,.010),metal,.004)
        for y in g.seq(.056,.482,25):
            g.box('Protector fluting',(2.063,sign*y,.6222),(.050,.0015,.001),black,.0004)
        g.box('Luggage compartment lamp',(1.91,sign*.619,.864),(.039,.012,.022),lamp,.004)
    g.box('Split loading sill',(2.068,0,.605),(.093,1.077,.023),black,.010)
    g.box('Tailgate latch well',(2.061,0,.618),(.041,.046,.005),rubber,.002)
    for low,high in [(-.505,-.111),(-.107,.107),(.111,.505)]:
        rows=[]
        for y in g.seq(low,high,18):
            rows.append([(1.224+.125*k,y,.604+.442*k) for k in (0,.12,.55,.94,1)])
        g.grid('Rear backrest carpet',rows,carpet).parent=cargo
    for side in (-1,1):
        for x in (1.39,1.951):
            y=side*(width(x)-.027)
            g.line('Folding luggage eye',[(x+dx,y+side*dy,.615+dz) for dx,dy,dz in
                   [(-.009,0,0),(-.009,.002,.009),(-.006,.004,.012),(.006,.004,.012),(.009,.002,.009),(.009,0,0)]],.0018,black)
    join_meshes(list(set(g.GROUP.objects)-before),'Boot lining and mat',cargo)
    shelf_origin=(1.348,0,1.025)
    shelf=empty('Parcel shelf',shelf_origin,cargo)
    rows=[]
    for t in g.seq(0,1,32):
        x=.550*t
        w=g.interp(t,[(0,.528),(.15,.552),(.77,.548),(.90,.520),(1,.448)])
        rows.append([(x,w*u,-.012*u*u-.009*t*t) for u in g.seq(-1,1,36)])
    parcel=g.grid('Parcel shelf surface',rows,carpet)
    parcel.parent=shelf
    edge=[row[0] for row in rows]+rows[-1][1:]+[row[-1] for row in reversed(rows[:-1])]+list(reversed(rows[0][1:-1]))
    g.grid('Parcel shelf binding',[[p,(p[0],p[1],p[2]-.013)] for p in edge+[edge[0]]],black).parent=shelf

    return cargo


def passenger_doors(body, islands):
    from mathutils import Matrix
    import bmesh

    source = body.data
    cards = {'Front': set(), 'Rear': set()}
    for faces in islands(source):
        material = source.materials[faces[0].material_index].name
        if material not in ('doors', 'Salon_black'):
            continue
        points = [source.vertices[i].co for i in {i for face in faces for i in face.vertices}]
        if min(v.y for v in points) <= .46:
            continue
        a, b = min(v.x for v in points), max(v.x for v in points)
        if -.72 < a and b < .252:
            cards['Front'].update(f.index for f in faces)
        elif .248 < a and b < 1.108:
            cards['Rear'].update(f.index for f in faces)
    def discard(mesh, skip):
        editable = bmesh.new()
        editable.from_mesh(mesh)
        bmesh.ops.delete(editable, geom=[face for face in editable.faces if skip(face.index)], context='FACES')
        editable.to_mesh(mesh)
        editable.free()
        mesh.update()
    for name, selected in cards.items():
        if not selected:
            raise ValueError('Missing passenger door card: '+name)
        mesh = source.copy()
        discard(mesh, lambda i: i not in selected)
        hinge = Vector((-.70 if name == 'Front' else .252, .766, .68))
        mesh.transform(Matrix.Translation(-hinge))
        door = bpy.data.objects.new('PassengerDoor'+name, mesh)
        for collection in body.users_collection:
            collection.objects.link(door)
        door.parent = body.parent
        door.location = hinge
        bpy.context.view_layer.update()
        for trim in list(body.parent.children):
            if trim.name.startswith('Door decorative trim '+name.lower()+' R'):
                world = trim.matrix_world.copy()
                trim.parent = door
                trim.matrix_world = world
    selected = cards['Front'] | cards['Rear']
    discard(source, selected.__contains__)
