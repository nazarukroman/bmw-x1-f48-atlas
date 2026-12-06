import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

import geometry as g


TEXTURES = Path(__file__).resolve().parent.parent / 'textures'
TAU = 2 * math.pi
COS, SIN = math.cos, math.sin
WHEEL_CENTER = Vector((-.382, -.3535, .987))
RIGHT = Vector((0, 1, 0))
NORMAL = Vector((.901, 0, .434)).normalized()
UP = NORMAL.cross(RIGHT)


def wheel_point(u, v, depth):
    return WHEEL_CENTER + RIGHT*u + UP*v + NORMAL*depth


def textured(material, image_name, normal=False):
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    pbr = nodes.get('Principled BSDF')
    tex = nodes.new('ShaderNodeTexImage')
    image = bpy.data.images.load(str(TEXTURES/image_name), check_existing=True)
    tex.image = image
    if normal:
        image.colorspace_settings.name = 'Non-Color'
        decode = nodes.new('ShaderNodeNormalMap')
        links.new(tex.outputs['Color'], decode.inputs['Color'])
        links.new(decode.outputs['Normal'], pbr.inputs['Normal'])
    else:
        links.new(tex.outputs['Color'], pbr.inputs['Base Color'])
    image.pack()
    image.filepath = '//../textures/'+image_name
    return material


def uv_map(obj, coordinates):
    layer = obj.data.uv_layers.new(name='UVMap')
    for i,loop in enumerate(obj.data.loops):
        layer.data[i].uv = coordinates[loop.vertex_index]
    return obj


def join_parts(name, parent, original, active_name):
    parts = sorted(set(g.GROUP.objects)-original,key=lambda ob:ob.name)
    bpy.ops.object.select_all(action='DESELECT')
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active=next(obj for obj in parts if obj.name==active_name)
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.join()
    obj=bpy.context.view_layer.objects.active
    obj.name=name
    world=obj.matrix_world.copy()
    obj.parent=parent
    obj.matrix_world=world
    return obj


def pad(name, outline, depth, thickness, material, uv_tile=None, grain=False, bevel=.065):
    edge=g.rounded(outline,.19,5)
    n=len(edge)
    uc=sum(u for u,v in edge)/n
    vc=sum(v for u,v in edge)/n
    lo,hi=min(u for u,v in edge),max(u for u,v in edge)
    bottom,top=min(v for u,v in edge),max(v for u,v in edge)
    rings=[(1-bevel*.4,depth-thickness),(1,depth-thickness*.55),(1-bevel*.35,depth-.0013),
           (1-bevel,depth),(.70,depth+.00045),(.32,depth+.00085),(.002,depth+.00095)]
    rows,uv=[],[]
    for scale,z in rings:
        row=[]
        for a,b in edge:
            u=uc+(a-uc)*scale
            v=vc+(b-vc)*scale
            row.append(wheel_point(u,v,z))
            if uv_tile is not None:
                s=(u-lo)/(hi-lo)
                t=(v-bottom)/(top-bottom)
                uv.append(((uv_tile%4+.015+.97*s)/4,(2-uv_tile//4+.015+.97*t)/3))
            elif grain:
                uv.append((u/.074,v/.074))
        rows.append(row+[row[0]])
        if uv_tile is not None or grain:
            uv.append(uv[-n])
    area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(edge,edge[1:]+edge[:1]))
    obj=g.grid(name,rows,material,area>0)
    if uv:
        uv_map(obj,uv)
    return obj


def wheel_rim(leather, thread):
    sections=160
    sides=28
    def point(a,b,lift=0):
        thumbs=math.exp(-((abs(math.cos(a))-.936)/.062)**2)*max(0,math.sin(a))
        r=.1705+(.0153+.004*thumbs+lift)*COS(b)
        return wheel_point(r*COS(a),r*SIN(a),(.018+lift)*SIN(b))
    rows=[[point(a,b) for b in g.seq(0,TAU,sides)] for a in g.seq(0,TAU,sections)]
    obj=g.grid('Leather steering rim',rows,leather)
    uv_map(obj,[(i/sections*14,j/sides*1.5) for i in range(sections+1) for j in range(sides+1)])
    verts,faces=[],[]
    for i in range(188):
        for start,end in [(2.56,2.80),(2.80,2.56)]:
            a=i*TAU/188
            p=point(a,start,.00030)
            q=point(a+.020,end,.00030)
            axis=(q-p).normalized()
            v=axis.cross(NORMAL).normalized()*.00040
            w=axis.cross(v)
            idx=len(verts)
            for center in (p,q):
                verts.extend(center+v*COS(j*TAU/5)+w*SIN(j*TAU/5) for j in range(5))
            faces.extend((idx+j,idx+(j+1)%5,idx+5+(j+1)%5,idx+5+j) for j in range(5))
    g.mesh('Inner saddle stitch',verts,faces,thread)


def wheel_text(label,u,v,z,height,material):
    font=bpy.data.curves.new(label,'FONT')
    font.body=label
    font.size=height
    font.align_x='CENTER'
    font.align_y='CENTER'
    obj=bpy.data.objects.new(label,font)
    g.GROUP.objects.link(obj)
    obj.matrix_world=Matrix.Translation(wheel_point(u,v,z))@Matrix((RIGHT,UP,NORMAL)).transposed().to_4x4()
    font.materials.append(material)


def steering(cabin, finish):
    g.GROUP=bpy.context.scene.collection
    original=set(g.GROUP.objects)
    leather=textured(finish('Steering | nappa grain',(.030,.031,.033),.015,.49,.13),
                     'control-leather-normal.png',normal=True)
    surround=finish('Steering | satin spoke trim',(.44,.46,.48),.76,.30,.22)
    soft=finish('Steering | charcoal moulding',(.023,.024,.026),.025,.46,.12)
    thread=finish('Steering | charcoal thread',(.055,.051,.048),0,.74)
    keys=textured(finish('Steering | switch legends',(1,1,1),.035,.41,.14),'steering-switches.png')
    wheel_rim(leather,thread)
    for mirror in (-1,1):
        def shape(points):
            return [(u*mirror,v) for u,v in points]
        rim=[(.052,.030),(.124,.026),(.162,.014),(.175,-.016),(.152,-.048),(.067,-.054)]
        pad('Spoke carrier',shape(rim),.007,.028,soft)
        pad('Brushed multifunction bezel',shape(rim),.010,.012,surround)
        insert=[(.068,.021),(.128,.017),(.153,.009),(.151,-.033),(.075,-.044)]
        pad('Switch surround',shape(insert),.012,.007,soft)
        keypad=[(.092,.002,.029,.016,0 if mirror<0 else 4),
                (.127,-.001,.026,.016,3 if mirror<0 else 5),
                (.092,-.017,.029,.016,1 if mirror<0 else 10),
                (.127,-.019,.026,.015,10 if mirror<0 else 6),
                (.094,-.033,.028,.012,9 if mirror<0 else 7),
                (.127,-.035,.025,.011,2 if mirror<0 else 8)]
        for u,v,w,h,tile in keypad:
            u*=mirror
            outline=[(u-w/2,v-h/2),(u+w/2,v-h/2),(u+w/2,v+h/2),(u-w/2,v+h/2)]
            pad('Multifunction key',outline,.0155,.0042,keys,tile,bevel=.09)
            if tile==10:
                pad('Thumb roller',[(u-w*.32,v-h*.38),(u+w*.32,v-h*.38),
                                    (u+w*.32,v+h*.38),(u-w*.32,v+h*.38)],.017,.003,soft)
                for j in (-2,-1,0,1,2):
                    x=u+j*.0027
                    g.line('Scroll wheel rib',[wheel_point(x,v-h*.24,.0182),wheel_point(x,v+h*.24,.0182)],.00032,thread)
        paddle=shape([(.113,.001),(.133,.016),(.134,.063),(.122,.075),(.102,.069),(.100,.043)])
        pad('Shift paddle',paddle,-.028,.008,surround)
        wheel_text('−' if mirror<0 else '+',mirror*.120,.058,-.026,.009,soft)
    lower=[(-.070,-.049),(.070,-.049),(.036,-.141),(.025,-.161),(-.025,-.161),(-.036,-.141)]
    pad('Lower spoke backing',lower,.005,.025,soft)
    pad('Lower spoke satin U',lower,.008,.012,surround)
    pad('Lower spoke insert',[(-.058,-.051),(.058,-.051),(.028,-.141),(.017,-.148),
                              (-.017,-.148),(-.028,-.141)],.011,.009,soft)
    horn=[(-.082,.027),(-.067,.054),(-.035,.071),(.001,.080),(.039,.068),(.070,.051),(.082,.026),
          (.076,-.035),(.060,-.075),(.037,-.091),(-.001,-.097),(-.039,-.090),(-.062,-.072),(-.077,-.033)]
    pad('Horn pad',horn,.032,.055,leather,grain=True,bevel=.14)
    from wheel_revision import enamel
    for name,radius,z,material in [('Roundel bezel',.0245,.0333,surround),('Roundel seal',.0239,.0340,soft)]:
        ring=[(radius*COS(a),.003+radius*SIN(a)) for a in g.seq(0,TAU,96)[:-1]]
        pad(name,ring,z,.0025,material,bevel=.02)
    enamel('Steering roundel',lambda a,b:wheel_point(a*.0234,.003+b*.0234,.0352))
    wheel_text('AIRBAG',0,-.059,.0333,.0060,thread)
    return join_parts('Steering wheel',cabin,original,'Leather steering rim')


def shift_selector(cabin, console, finish):
    g.GROUP=bpy.context.scene.collection
    original=set(g.GROUP.objects)
    leather=textured(finish('Selector | gaiter leather',(.022,.022,.023),0,.59,.10),
                     'control-leather-normal.png',normal=True)
    seam=finish('Selector | dark stitching',(.050,.047,.046),0,.73)
    silver=finish('Selector | satin side shell',(.43,.46,.48),.81,.27,.25)
    dark=finish('Selector | piano black',(.010,.012,.015),.19,.18,.66)
    dial=textured(finish('Selector | illuminated gate',(1,1,1),.11,.225,.60),'selector-gate.png')
    ivory=finish('Selector | key lettering',(.80,.82,.79),.03,.37)
    center=-.331
    def footprint(a):
        c,s=COS(a),SIN(a)
        return (center+.071*math.copysign(abs(c)**.42,c),.001+.052*math.copysign(abs(s)**.42,s))
    inverse=console.matrix_world.inverted()
    def surface(x,y):
        ok,p,_,_=console.ray_cast(inverse@Vector((x,y,.659)),inverse.to_3x3()@Vector((0,0,-1)))
        if not ok:
            raise ValueError('Missing selector mounting surface')
        return (console.matrix_world@p).z
    angles=g.seq(0,TAU,96)
    edge=[(*footprint(a),surface(*footprint(a))) for a in angles]
    rim_height=max(z for x,y,z in edge)+.0002
    rows=[[(center+(x-center)*k,.001+(y-.001)*k, (z if contact else rim_height)+h) for x,y,z in edge]
          for k,h,contact in [(1,-.004,True),(1,0,False),(.978,.0016,False),(.932,.0022,False),(.918,.0007,False)]]
    g.grid('Recess moulding',rows,dark,True)
    def boot(a,t):
        x,y=footprint(a)
        z=rim_height
        fold=SIN(math.pi*t)*(math.cos(4*a+.6)+.55*math.cos(7*a-t*2))
        k=.939*(1-t)+.225*t-.064*SIN(math.pi*t)+.026*fold
        return (center+(x-center)*k-.010*t,.001+(y-.001)*k,z*(1-t)+.650*t+.005*fold+.0012)
    boot_rows=[[boot(a,t) for a in angles] for t in g.seq(0,1,16)]
    boot_mesh=g.grid('Stitched shifter boot',boot_rows,leather,True)
    uv_map(boot_mesh,[(a/TAU*5,t) for t in g.seq(0,1,16) for a in angles])
    for a in (.73,2.35,3.88,5.49):
        for da in (-.022,.022):
            for i in range(12):
                points=[Vector(boot(a+da,t))+Vector((.0001*COS(a),.0001*SIN(a),.00032))
                        for t in (i/12+.010,i/12+.064)]
                g.line('Gaiter stitch',points,.00030,seam)
    from rear import curve
    sections=[(.642,-.341,.013,.012),(.654,-.340,.015,.014),(.676,-.338,.016,.015),
              (.702,-.337,.019,.017),(.732,-.340,.024,.020),(.755,-.345,.027,.0225),
              (.779,-.353,.025,.022),(.794,-.358,.020,.019),(.800,-.359,.013,.014),(.802,-.359,.002,.002)]
    def section(z):
        return [curve(z,[(r[0],r[i]) for r in sections]) for i in (1,2,3)]
    def face(u,z,offset=0):
        x,rx,ry=section(z)
        return Vector((x+rx*(max(0,1-abs(u)**3))**(1/3)+offset,.001+ry*u,z))
    levels=sorted(set([r[0] for r in sections]+g.seq(.642,.802,65)))
    angles=g.seq(-math.pi,math.pi,96)
    rows=[]; coords=[]
    for z in levels:
        x,rx,ry=section(z)
        row=[]
        for a in angles:
            c,s=COS(a),SIN(a)
            u=math.copysign(abs(s)**(2/3),s)
            row.append((x+rx*math.copysign(abs(c)**(2/3),c),.001+ry*u,z))
            coords.append((.5+.49*u,(z-.675)/.119))
        rows.append(row)
    grip=g.grid('Electronic shift lever',rows,silver,True)
    grip.data.materials.append(dark)
    grip.data.materials.append(dial)
    uv_map(grip,[(max(.002,min(.998,u)),max(.002,min(.998,v))) for u,v in coords])
    for f in grip.data.polygons:
        i,j=divmod(f.index,len(angles)-1)
        a=(angles[j]+angles[j+1])/2
        z=(levels[i]+levels[i+1])/2
        if COS(a)>.34:
            f.material_index=2 if .670<z<.796 else 1
        elif z<.670 or (COS(a)<-.45 and z<.752):
            f.material_index=1
    def button(u,v):
        return face(u*.72,.775+v*.009,.001)
    ring=g.rounded([(-1,-1),(1,-1),(1,1),(-1,1)],.28,6)
    for scale,off,mat in [(1.05,0,silver),(1,.00048,dark)]:
        rows=[[tuple(button(u*scale*k,v*scale*k)+Vector((off+h,0,0))) for u,v in ring+[ring[0]]]
              for k,h in [(1,-.0014),(1,0),(.95,.0004),(.57,.0006),(.001,.0007)]]
        g.grid('Park key',rows,mat,True)
    p=face(0,.775,.00245)
    norm=Vector((1,0,-(face(0,.776).x-face(0,.774).x)/.002)).normalized()
    vertical=norm.cross(RIGHT)
    font=bpy.data.curves.new('Park mark','FONT')
    font.body='P';font.size=.012;font.align_x='CENTER';font.align_y='CENTER'
    mark=bpy.data.objects.new('Park mark',font)
    g.GROUP.objects.link(mark)
    mark.matrix_world=Matrix.Translation(p)@Matrix((RIGHT,vertical,norm)).transposed().to_4x4()
    font.materials.append(ivory)
    return join_parts('Electronic selector',cabin,original,'Electronic shift lever')


def size_display(dashboard, islands):
    mesh = dashboard.data
    housings = []
    for faces in islands(mesh):
        if mesh.materials[faces[0].material_index].name != 'Torpeda':
            continue
        verts = [mesh.vertices[i] for i in {i for face in faces for i in face.vertices}]
        if min(v.co.z for v in verts) > 1 and max(abs(v.co.y) for v in verts) < .31:
            housings.append(verts)
    if len(housings) != 1:
        raise ValueError('Expected one centre display housing')
    verts = housings[0]
    foot = min(v.co.z for v in verts)
    center = (min(v.co.y for v in verts) + max(v.co.y for v in verts)) / 2
    for v in verts:
        v.co.y = .009 + (v.co.y-center)*.715
        v.co.z = foot + (v.co.z-foot)*.715
    mesh.update()
