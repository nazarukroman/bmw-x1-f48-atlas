from collections import Counter
from math import cos, exp, pi, sin

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import geometry as g

def refine_fender(ob):
    data=ob.data
    data.calc_loop_triangles()
    boundaries=Counter(edge for face in data.polygons for edge in face.edge_keys)
    verts=[v.co.copy() for v in data.vertices]
    mids={}
    faces=[]
    normals=[]
    for tri in data.loop_triangles:
        corners=list(tri.vertices)
        ns=[data.corner_normals[i].vector.copy() for i in tri.loops]
        ring=[]
        new_ns=[]
        for i,a in enumerate(corners):
            j=(i+1)%3
            b=corners[j]
            edge=tuple(sorted((a,b)))
            if edge not in mids:
                mid=(verts[a]+verts[b])*.5
                if boundaries[edge]==2:
                    mid-=.35*((mid-verts[a]).dot(ns[i])*ns[i]+(mid-verts[b]).dot(ns[j])*ns[j])
                mids[edge]=len(verts)
                verts.append(mid)
            ring.extend((a,mids[edge]))
            new_ns.extend((ns[i],(ns[i]+ns[j]).normalized()))
        for idx in ((0,1,5),(1,2,3),(3,4,5),(1,3,5)):
            faces.append([ring[i] for i in idx])
            normals.extend(new_ns[i] for i in idx)
    mesh=bpy.data.meshes.new(ob.name+' pressed skin')
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(data.materials[0])
    mesh.update()
    for f in mesh.polygons:f.use_smooth=True
    mesh.normals_split_custom_set(normals)
    ob.data=mesh

def optics(ob,side,finish):
    m=ob.data
    cover=[p for p in m.polygons if m.materials[p.material_index].name=='Optics | clear outer cover']
    verts=[v.co.copy() for v in m.vertices]
    tree=BVHTree.FromPolygons(verts,[list(p.vertices) for p in cover])
    edges={e for p in cover for e in p.edge_keys}
    low=min(abs(verts[i].y) for p in cover for i in p.vertices)
    high=max(abs(verts[i].y) for p in cover for i in p.vertices)
    def point(u,v,depth):
        y=side*(low+(high-low)*u)
        zs=[]
        for a,b in edges:
            v0,v1=verts[a],verts[b]
            if (v0.y<=y<v1.y) or (v1.y<=y<v0.y):
                zs.append(v0.z+(v1.z-v0.z)*(y-v0.y)/(v1.y-v0.y))
        z=min(zs)+(max(zs)-min(zs))*v
        hit=tree.ray_cast((-3,y,z),(1,0,0))[0]
        if hit is None:
            hit=tree.find_nearest(Vector((-2.,y,z)))[0]
        return Vector((hit.x+depth,y,z))
    shell=finish('Optics | internal graphite',(.006,.009,.012),.16,.38)
    principled=shell.node_tree.nodes['Principled BSDF']
    principled.inputs['Specular IOR Level'].default_value=.13
    reflector=finish('Optics | metallised reflector',(.36,.41,.46),.93,.205)
    bright=finish('Optics | prismatic guide',(.72,.78,.71),.20,.245,.56)
    p=bright.node_tree.nodes['Principled BSDF']
    p.inputs['Emission Color'].default_value=(.83,.92,.74,1)
    p.inputs['Emission Strength'].default_value=.7
    lens=finish('Optics | projector glass',(.037,.078,.108),.61,.12,.94)
    dark=finish('Optics | projector cutoff',(.014,.019,.025),.30,.31)
    before=set(bpy.context.scene.objects)
    tray=g.grid('Optical tray',[[point(u,v,.041) for v in g.seq(.032,.98,16)] for u in g.seq(.01,.99,52)],shell)
    for off in (.22,.66):
        for radius,depth,mat,name in [(.95,.028,reflector,'Projector bowl'),(.72,.021,dark,'Projector lip'),
                                       (.59,.016,lens,'Convex projection lens')]:
            rows=[]
            for a in g.seq(0,2*pi,64):
                rows.append([point(off+.148*radius*r*cos(a),.64+.288*radius*r*sin(a),
                                   depth-(1-r*r)*(.009 if mat==lens else .003)) for r in [.01,.42,.80,1]])
            g.grid(name,rows,mat)
        path=[(off-.172,.78),(off-.147,.52),(off-.119,.305),(off-.083,.228),
              (off+.087,.227),(off+.128,.30),(off+.162,.54),(off+.166,.752)]
        dense=[]
        for a,b in zip(path,path[1:]):
            dense.extend((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t) for t in g.seq(0,1,7)[:-1])
        dense.append(path[-1])
        for width,depth,mat in [(.0066,.021,reflector),(.0039,.013,bright)]:
            rows=[]
            center=[point(u,v,depth) for u,v in dense]
            for i,pos in enumerate(center):
                tangent=(center[min(i+1,len(center)-1)]-center[max(0,i-1)]).normalized()
                across=tangent.cross(Vector((-1,.5*side,.12))).normalized()
                rows.append([pos+across*width*k+Vector((-.0016*(1-abs(k)),0,0)) for k in (-1,-.64,.64,1)])
            g.grid('Running light ribbon',rows,mat)
        for k in range(13):
            u=off-.105+k*.0165
            g.grid('Fluted reflector',[[point(u+delta+t*.015,v,.027) for delta in (0,.0025)]
                                      for v,t in ((.26,0),(.43,1))],reflector)
    for v,mat in [(.085,reflector),(.922,dark)]:
        g.grid('Lens perimeter reveal',[[point(u,v+dv,.012) for dv in (-.012,.012)] for u in g.seq(.035,.965,72)],mat)
    for obj in [ob]:
        for slot in obj.material_slots:
            if slot.material.name!='Optics | clear outer cover':
                slot.material=shell
    objs=list(set(bpy.context.scene.objects)-before)
    bpy.ops.object.select_all(action='DESELECT')
    for part in objs+[ob]:part.select_set(True)
    bpy.context.view_layer.objects.active=ob
    bpy.ops.object.join()

def tyre_mesh():
    material=bpy.data.materials['Tyre sidewall']
    tread=bpy.data.materials['Tyre tread blocks']
    bands=[(-.087,.244),(-.098,.250),(-.108,.263),(-.114,.281),(-.115,.294),(-.111,.312),
           (-.104,.324),(-.096,.333)]
    for u in g.seq(-.09,.09,60):
        r=.340-.0055*(abs(u)/.09)**3
        bands.append((u,r))
    bands.extend([(-u,r) for u,r in reversed(bands[:8])])
    verts,faces=[],[]
    count=416
    for i,(u,r) in enumerate(bands):
        for j in range(count):
            t=2*pi*j/count
            groove=sum(.0062*exp(-((u-l)/.0025)**4) for l in [-.056,-.018,.020,.059])
            stagger=.29*(int((u+.09)/.035)%2)
            phase=(j/count*52+stagger+abs(u)*4.3)%1
            notch=max(0,1-abs(phase-.55)*6.5)
            fade=min(1,max(0,(r-.313)/.019))
            radius=r-fade*(groove+.0043*notch)
            verts.append((radius*cos(t),u,radius*sin(t)))
        if i:
            for j in range(count):
                a=(i-1)*count+j
                b=(i-1)*count+(j+1)%count
                faces.append((a,a+count,b+count,b))
    data=bpy.data.meshes.new('Tyre carcass and grooved tread')
    data.from_pydata(verts,[],faces)
    data.materials.append(material)
    data.materials.append(tread)
    data.update()
    for f in data.polygons:
        f.use_smooth=True
        f.material_index=int(7<=f.index//count<len(bands)-8)
    uv=data.uv_layers.new(name='UVMap')
    for poly in data.polygons:
        last=poly.index%count==count-1
        for li in poly.loop_indices:
            band,j=divmod(data.loops[li].vertex_index,count)
            turn=1 if last and j==0 else j/count
            uv.uv[li].vector=(turn,band/(len(bands)-1))
    return data

def wheel_face(finish):
    from sheet_metal import contour, skin
    g.GROUP=bpy.context.scene.collection
    before=set(g.GROUP.objects)
    alloy=finish('Rim | diamond cut face',(.60,.63,.65),.86,.245,.54)
    cast=finish('Rim | graphite recess',(.065,.074,.083),.69,.315,.44)
    dark=finish('Rim | deep barrel',(.024,.027,.030),.62,.36)
    black=finish('Roundel | black enamel',(.008,.011,.015),.12,.23,.7)
    white=finish('Roundel | ivory enamel',(.82,.84,.84),.16,.24,.68)
    blue=finish('Roundel | blue enamel',(.018,.23,.51),.24,.22,.7)
    unit=.252/267
    cap_radius=.027
    def depth(x,z):
        r=max(cap_radius, (x*x+z*z)**.5)
        return .083+.032*(r/.252)**1.35-.008*exp(-((r-.076)/.046)**2)
    def point(x,z,d=0):return x,-depth(x,z)-d,z
    def rotate(points,theta):
        return [(x*cos(theta)-z*sin(theta),x*sin(theta)+z*cos(theta)) for x,z in points]
    def aperture(pixel):
        return contour([((x-270)*unit,(270-y)*unit) for x,y in pixel],.19,.008)
    small=aperture([(201,16),(204,49),(217,73),(255,109),(280,109),(322,66),(327,52),(337,15),(290,9),(246,9)])
    large=aperture([(294,187),(296,135),(308,117),(380,45),(399,43),(449,88),(448,99),(409,195),(396,210),(350,228)])
    outer=[(.252*cos(t),.252*sin(t)) for t in g.seq(0,2*pi,180)[:-1]]
    holes=[]
    for i in range(5):
        theta=2*pi*i/5
        for outline in [small,large]:
            ring=rotate(outline,theta)
            holes.append(ring)
            center=Vector((sum(x for x,z in ring)/len(ring),sum(z for x,z in ring)/len(ring)))
            rows=[]
            for x,z in ring+[ring[0]]:
                ray=Vector((x,z))-center
                rows.append([point(*(center+ray*k),d) for k,d in [(1,0),(.985,-.0018),(.95,-.004),
                                                                     (.85,-.014),(.83,-.036),(.88,-.046)]])
            g.grid('Cast pocket wall',rows,cast)
        t=pi/2+pi/5+theta
        c=Vector((.053*cos(t),.053*sin(t)))
        bore=[tuple(c+Vector((.013*cos(a),.013*sin(a)))) for a in g.seq(0,2*pi,28)[:-1]]
        holes.append(bore)
        g.grid('Bolt seat',[[point(x,z,d) for d in [0,-.006,-.016]] for x,z in bore+[bore[0]]],dark)
        for sign in (-1,1):
            path=[(sign*.009,.065),(sign*.010,.127),(sign*.013,.143),(sign*.031,.165),(sign*.093,.229)]
            path=rotate(path,theta)
            g.grid('Spoke flank',[[point(x+cos(theta)*v,z+sin(theta)*v,.0009)
                                   for v in (-.0022,.0022)] for x,z in path],cast)
    enamel_regions=[]
    for i in range(4):
        quadrant=[(0,0)]+[(.017*cos(t),.017*sin(t)) for t in g.seq(i*pi/2,(i+1)*pi/2,20)]
        enamel_regions.append((quadrant,'Enamel quadrant',blue if i%2 else white,g.GROUP))
    cap_edge=[(cap_radius*cos(t),cap_radius*sin(t)) for t in g.seq(0,2*pi,80)[:-1]]
    enamel_regions.append((cap_edge,'Centre roundel',black,g.GROUP))
    skin('Continuous machined face',outer,holes,point,alloy,.018,regions=enamel_regions)
    g.lathe('Rolled rim edge',[(-.105,.251),(-.112,.253),(-.116,.251),(-.114,.248)],'Y',(0,0,0),alloy,144)
    for obj in set(g.GROUP.objects)-before:
        for f in obj.data.polygons:
            if f.normal.y>0 and obj.name.startswith(('Continuous','Enamel','Spoke flank')): f.flip()
    return list(set(g.GROUP.objects)-before)
