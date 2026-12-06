import bpy
import math
from math import sin, cos, pi, sqrt, exp
from mathutils import Vector
from pathlib import Path

BASE = Path(__file__).resolve().parent
SCENE = bpy.context.scene
GROUP = None

def collection(name):
    global GROUP
    GROUP = bpy.data.collections.new(name)
    SCENE.collection.children.link(GROUP)
    return GROUP

def material(name, color, metal=0, rough=.4, coat=0, emission=0, alpha=1):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, alpha)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    for key, value in [('Base Color', (*color,1)), ('Metallic',metal), ('Roughness',rough), ('Coat Weight',coat), ('Coat Roughness',.16), ('Alpha',alpha), ('Emission Color',(*color,1)), ('Emission Strength',emission)]:
        p.inputs[key].default_value = value
    return m

def link(o, name, mat=None):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    GROUP.objects.link(o)
    o.name = name
    if mat:
        o.data.materials.append(mat)
    return o

def mesh(name, vertices, faces, mat, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    o = bpy.data.objects.new(name,data)
    link(o,name,mat)
    for f in data.polygons:
        f.use_smooth = smooth
    return o

def grid(name, rows, mat, reverse=False):
    n=len(rows[0])
    faces=[(i*n+j,(i+1)*n+j,(i+1)*n+j+1,i*n+j+1) for i in range(len(rows)-1) for j in range(n-1)]
    return mesh(name,[p for row in rows for p in row],[f[::-1] for f in faces] if reverse else faces,mat)

def seq(a,b,n):
    return [a+(b-a)*i/n for i in range(n+1)]

def interp(x, keys):
    if x <= keys[0][0]: return keys[0][1]
    for (a,p),(b,q) in zip(keys,keys[1:]):
        if x<=b: return p+(q-p)*(x-a)/(b-a)
    return keys[-1][1]

def line(name, points, radius, mat, closed=False, smooth=False):
    c=bpy.data.curves.new(name,'CURVE')
    c.dimensions='3D'
    c.resolution_u=8
    c.bevel_depth=radius
    c.bevel_resolution=2
    if smooth:
        s=c.splines.new('BEZIER')
        s.bezier_points.add(len(points)-1)
        for b,p in zip(s.bezier_points,points):
            b.co=p
            b.handle_left_type=b.handle_right_type='AUTO'
    else:
        s=c.splines.new('POLY')
        s.points.add(len(points)-1)
        for b,p in zip(s.points,points): b.co=(*p,1)
    s.use_cyclic_u=closed
    return link(bpy.data.objects.new(name,c),name,mat)

def rounded(points, fraction=.15, steps=5):
    out=[]
    for i,p in enumerate(points):
        b=Vector(p)
        a=b.lerp(Vector(points[i-1]),fraction)
        c=b.lerp(Vector(points[(i+1)%len(points)]),fraction)
        for t in seq(0,1,steps):
            out.append(tuple((1-t)**2*a+2*t*(1-t)*b+t*t*c))
    return out

def patch(name, points, mat, mapper, rim=None, radius=.008, bulge=0):
    outline=rounded(points,.16,5)
    cx=sum(p[0] for p in points)/len(points)
    cy=sum(p[1] for p in points)/len(points)
    dense=[]
    for i,a in enumerate(outline):
        b=outline[(i+1)%len(outline)]
        count=max(1,math.ceil(math.dist(a,b)/.035))
        dense.extend((a[0]+(b[0]-a[0])*j/count,a[1]+(b[1]-a[1])*j/count) for j in range(count))
    outline=dense
    n=len(outline)
    verts=[mapper(cx,cy,bulge)]
    rings=seq(.125,1,7)
    for t in rings:
        verts.extend(mapper(cx+(a-cx)*t,cy+(b-cy)*t,bulge*(1-t*t)) for a,b in outline)
    faces=[(0,1+j,1+(j+1)%n) for j in range(n)]
    faces += [(1+k*n+j,1+(k+1)*n+j,1+(k+1)*n+(j+1)%n,1+k*n+(j+1)%n) for k in range(len(rings)-1) for j in range(n)]
    ob=mesh(name,verts,faces,mat)
    if rim: line(name+' seal',[mapper(a,b,.002) for a,b in outline],radius,rim,True)
    return ob

def box(name, pos, size, mat, rad=.015, rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    o=link(bpy.context.object,name,mat)
    for v in o.data.vertices:
        for i in range(3): v.co[i]*=size[i]
    if rad:
        mod=o.modifiers.new('Edge radii','BEVEL')
        mod.width=min(rad,min(size)*.495)
        mod.segments=4
        o.modifiers.new('Panel normals','WEIGHTED_NORMAL')
    o.rotation_euler=rot
    return o

def ellipse(name, pos, size, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36,ring_count=16,location=pos)
    o=link(bpy.context.object,name,mat)
    for v in o.data.vertices:
        for i in range(3): v.co[i]*=size[i]
    for f in o.data.polygons: f.use_smooth=True
    return o

def lathe(name,profile,axis,center,mat,n=80):
    def point(u,r,a):
        v,w=r*cos(a),r*sin(a)
        x,y,z=center
        if axis=='Y': return (x+v,y+u,z+w)
        if axis=='X': return (x+u,y+v,z+w)
        return (x+v,y+w,z+u)
    return grid(name,[[point(u,r,t) for t in seq(0,2*pi,n)] for u,r in profile],mat)

def pivot(name, center, children):
    p=link(bpy.data.objects.new(name,None),name)
    p.empty_display_size=.07
    p.location=center
    bpy.context.view_layer.update()
    for child in children:
        child.parent=p
        child.matrix_parent_inverse=p.matrix_world.inverted()
    return p

paint=material('Body | graphite grey metallic',(.078,.087,.109),.74,.28,.65)
black=material('Weather seal',(.011,.013,.016),.02,.53)
trim=material('Grained arch cladding',(.032,.035,.042),.08,.49)
dark=material('Optics | graphite bezel',(.015,.021,.025),.46,.22)
chrome=material('Brightwork | polished aluminium',(.58,.63,.70),.92,.19)
satin=material('xLine | satin silver',(.41,.44,.48),.77,.32)
glass=material('Tinted glass',(.014,.022,.025),.08,.13,.32,alpha=.81)
lens=material('Polycarbonate lens',(.28,.38,.40),.15,.12,.8,alpha=.18)
led=material('DRL phosphor',(.86,.95,.89),.06,.19,.25,1.4)
red=material('Ruby lens',(.38,.006,.012),.28,.23,.7)
redled=material('Tail light guide',(.92,.014,.016),.12,.20,.6,.6)
rubber=material('Tyre sidewall',(.018,.019,.022),.02,.57)
tread=material('Tyre tread blocks',(.025,.026,.027),0,.68)
alloy=material('Wheel | graphite pockets',(.083,.091,.105),.78,.28)
leather=material('Black seat leather',(.031,.032,.036),.02,.45,.12)
carpet=material('Cargo carpet',(.035,.036,.041),0,.86)
blue=material('Roundel blue',(.009,.18,.53),.4,.23)
white=material('Roundel white',(.88,.89,.9),.27,.28)
steel=material('Exhaust stainless',(.30,.28,.245),.74,.42)


projector_glass=material('Projection optics | coated glass',(.051,.115,.151),.46,.10,.9)
