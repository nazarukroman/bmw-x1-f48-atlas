import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector, geometry
from mathutils.bvhtree import BVHTree

import geometry as g


OUTLET_Y = .555
OUTLET_Z = .316
OUTLET_FACE = 2.185
CUT_HEIGHT = .614
WHEEL_END = 1.12
SIDE_JOIN_X = 1.832
SIDE_JOIN_Z = .393


def curve(x, keys):
    if x <= keys[0][0]:
        return keys[0][1]
    for i, ((a, va), (b, vb)) in enumerate(zip(keys, keys[1:])):
        if x > b:
            continue
        slope = (vb-va)/(b-a)
        def tangent(j):
            if j == 0 or j == len(keys)-1:
                return 0 if keys[j][0] == 0 else slope
            p, q, r = keys[j-1:j+2]
            left, right = (q[1]-p[1])/(q[0]-p[0]), (r[1]-q[1])/(r[0]-q[0])
            return 2*left*right/(left+right) if left*right > 0 else 0
        t = (x-a)/(b-a)
        return (1-t)**2*((1+2*t)*va+t*(b-a)*tangent(i)) + t*t*((3-2*t)*vb+(t-1)*(b-a)*tangent(i+1))
    return keys[-1][1]


def ordered_ring(edges):
    neighbours = {}
    for e in edges:
        a, b = e.verts
        neighbours.setdefault(a, []).append(b)
        neighbours.setdefault(b, []).append(a)
    assert all(len(n) == 2 for n in neighbours.values())
    start = next(iter(neighbours))
    ring, previous, current = [], None, start
    while not ring or current != start:
        ring.append(current)
        following = next(v for v in neighbours[current] if v != previous)
        previous, current = current, following
    assert len(ring) == len(neighbours)
    return ring


def fair_reflector_socket(bm, sign):
    seed = min((v for v in bm.verts if v.is_boundary), key=lambda v: (v.co.y-sign*.70)**2+(v.co.z-.691)**2)
    rim, stack = set(), [seed]
    while stack:
        v = stack.pop()
        if v not in rim:
            rim.add(v)
            stack.extend(e.other_vert(v) for e in v.link_edges if e.is_boundary)
    assert all(.59 < sign*v.co.y < .82 and .67 < v.co.z < .71 for v in rim), [tuple(v.co) for v in rim]
    region = set()
    for _ in range(2):
        region.update(f for v in rim for f in v.link_faces)
        rim.update(v for f in region for v in f.verts)
    boundary = {e for f in region for e in f.edges if any(adj not in region for adj in e.link_faces)}
    ring = ordered_ring(boundary)
    yz = np.array([(v.co.y, v.co.z) for v in ring])
    centre = yz.mean(axis=0)
    scale = np.ptp(yz, axis=0)
    def basis(p):
        y, z = (np.asarray(p)-centre)/scale
        return [1,y,z,y*y,y*z,z*z]
    poly = [Vector(p) for p in yz]
    extent = np.ptp(yz, axis=0)
    extra = [Vector((y,z)) for y in np.linspace(min(yz[:,0]), max(yz[:,0]), max(3,int(extent[0]/.015)))
             for z in np.linspace(min(yz[:,1]), max(yz[:,1]), max(3,int(extent[1]/.012)))]
    verts, _, triangles, sources, _, _ = geometry.delaunay_2d_cdt(poly+extra, [], [list(range(len(poly)))], 2, .000001)
    coeff = np.linalg.lstsq(np.array([basis(p) for p in yz]), np.array([v.co.x for v in ring]), rcond=None)[0]
    residual = np.array([v.co.x for v in ring]) - np.array([basis(p) for p in yz]) @ coeff
    bmesh.ops.delete(bm, geom=list(region), context='FACES')
    mapped = []
    for p, ids in zip(verts, sources):
        known = next((i for i in ids if i < len(ring)), None)
        if known is not None:
            mapped.append(ring[known])
        else:
            distances = ((yz - np.array(p))**2).sum(axis=1)
            weights = 1 / np.maximum(distances, 1e-12)**1.5
            x = np.dot(basis(p),coeff) + np.dot(weights,residual)/weights.sum()
            mapped.append(bm.verts.new((x,p.x,p.y)))
    for tri in triangles:
        face = bm.faces.new([mapped[i] for i in tri])
        face.normal_update()
        if face.normal.x < 0:
            face.normal_flip()
        face.smooth = True
    bmesh.ops.delete(bm, geom=[v for v in mapped if v.is_valid and not v.link_faces], context='VERTS')


def original_surface(mesh):
    mesh.calc_loop_triangles()
    triangles=[tuple(tri.vertices) for tri in mesh.loop_triangles]
    points=[v.co.copy() for v in mesh.vertices]
    normals=[tuple(mesh.corner_normals[i].vector.copy() for i in tri.loops) for tri in mesh.loop_triangles]
    tree=BVHTree.FromPolygons(points,triangles,all_triangles=True)
    def normal(point):
        hit,_,index,_=tree.find_nearest(point)
        a,b,c=(points[i] for i in triangles[index])
        return geometry.barycentric_transform(hit,a,b,c,*normals[index]).normalized()
    return tree,normal


def shoulder_skin(tree,side):
    terms=[(i,j) for i in range(5) for j in range(3-i//2)]
    def basis(y,z):
        u=(side*y-.705)/.12
        h=(z-.69)/.075
        return [u**i*h**j for i,j in terms]
    rows,depths=[],[]
    for u in g.seq(.577,.827,42):
        for z in (.646,.653,.661,.667,.719,.728,.738,.752):
            p,n,_,_=tree.ray_cast(Vector((2.56,side*u,z)),Vector((-1,0,0)))
            if p is not None and n.x>.40 and p.x>1.89:
                rows.append(basis(p.y,z))
                depths.append(p.x)
    coeff=np.linalg.lstsq(np.array(rows),np.array(depths),rcond=None)[0]
    def shape(y,z):
        return float(coeff@basis(y,z))
    return shape


def easing(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)


def cut_bumper(shoulder, tree, normal):
    source_normals=[c.vector.copy() for c in shoulder.data.corner_normals]
    attr=shoulder.data.attributes.new('shoulder shading','FLOAT_VECTOR','CORNER')
    attr.data.foreach_set('vector',np.asarray(source_normals,dtype=np.float32).ravel())
    bm = bmesh.new()
    bm.from_mesh(shoulder.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=.000008)
    for sign in (-1, 1):
        fair_reflector_socket(bm, sign)
    bmesh.ops.bisect_plane(bm, geom=[*bm.verts,*bm.edges,*bm.faces], dist=.000001,
                           plane_co=(0,0,CUT_HEIGHT), plane_no=(0,0,1), clear_inner=True)
    seam = sorted([tuple(v.co) for v in bm.verts if abs(v.co.z-CUT_HEIGHT)<.00001],
                  key=lambda v: math.atan2(v[1],v[0]-1.26))
    assert len(seam)>35
    skins={side:shoulder_skin(tree,side) for side in (-1,1)}
    def correction(x,y,z):
        shape=skins[1 if y>0 else -1]
        u=abs(y)
        w=easing((u-.563)/.034)*easing((.831-u)/.020)*easing((z-.641)/.032)*easing((.750-z)/.033)
        if not w or x<1.89:
            return 0,x,Vector((1,0,0))
        depth=shape(y,z)
        w*=easing((.062-abs(depth-x))/.025)
        eps=.00013
        ny=(shape(y-eps,z)-shape(y+eps,z))/(2*eps)
        nz=(shape(y,z-eps)-shape(y,z+eps))/(2*eps)
        return w,depth,Vector((1,ny,nz)).normalized()
    for v in bm.verts:
        x,y,z=v.co
        weight,depth,_=correction(x,y,z)
        v.co.x+=weight*(depth-x)
    bm.normal_update()
    bm.to_mesh(shoulder.data)
    bm.free()
    data=shoulder.data
    data.update()
    attr=data.attributes['shoulder shading']
    restored=[]
    for loop in data.loops:
        v=data.vertices[loop.vertex_index]
        x,y,z=v.co
        n=attr.data[loop.index].vector.copy()
        influence,_,smooth=correction(x,y,z)
        if n.length<.1:
            n=normal(v.co)
        if influence:
            n=n.normalized().lerp(smooth,influence).normalized()
        restored.append(n.normalized())
    data.attributes.remove(attr)
    data.normals_split_custom_set(restored)
    return seam


def wheel_edge(z):
    points = [(.252,1.725,.743),(.276,1.726,.775),(.308,1.724,.797),(.345,1.720,.809),
              (.380,1.715,.817),(.432,1.706,.825),(.445,1.702,.827),(.472,1.736,.847),
              (.514,1.734,.852),(.570,1.713,.859),(.631,1.681,.866)]
    return [g.interp(z, [(p[0],p[k]) for p in points]) for k in (1,2)]


def wheelhouse_skin(tree, point):
    x,y,z=point
    weight=easing((1.95-x)/.108)*easing((z-.323)/.060)*easing((CUT_HEIGHT-z)/.012)
    if weight == 0:
        return point
    side=1 if y>0 else -1
    sample_x=max(x,wheel_edge(z)[0]+.055)
    hit,normal,_,_=tree.ray_cast(Vector((sample_x,side*1.2,z)),Vector((0,-side,0)))
    if hit is None or normal.y*side<.55:
        return point
    surface_y=hit.y-(x-hit.x)*normal.x/normal.y
    return (x,y+weight*(surface_y-y),z)


def section_mesh(bm, origin, axis, **limits):
    return bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],dist=1e-7,
                                  plane_co=origin,plane_no=axis,**limits)


def original_wrap(shell, data, normal, paint, polymer, band_z):
    bm=bmesh.new()
    bm.from_mesh(data)
    section_mesh(bm,(SIDE_JOIN_X,0,0),(1,0,0),clear_outer=True)
    section_mesh(bm,(0,0,CUT_HEIGHT),(0,0,1),clear_outer=True)
    section_mesh(bm,(0,0,SIDE_JOIN_Z),(0,0,1),clear_inner=True)
    slope=(band_z-.492)/(SIDE_JOIN_X-1.715)
    section_mesh(bm,(SIDE_JOIN_X,0,band_z),(-slope,0,1))
    for f in bm.faces:
        p=f.calc_center_median()
        f.material_index=int(p.z < band_z+slope*(p.x-SIDE_JOIN_X))
    data.materials.clear()
    data.materials.append(paint)
    data.materials.append(polymer)
    bm.to_mesh(data)
    bm.free()
    data.update()
    data.normals_split_custom_set([normal(data.vertices[l.vertex_index].co) for l in data.loops])
    wrap=bpy.data.objects.new('Rear bumper wheel arch returns',data)
    shell.users_collection[0].objects.link(wrap)
    wrap.parent=shell
    return wrap


def match_section_edges(bm, wrap, plane, offset, along):
    positions=sorted({round(v.co[along],7) for v in wrap.data.vertices if abs(v.co[plane]-offset)<1e-6})
    for e in list(bm.edges):
        if not e.is_boundary or any(abs(v.co[plane]-offset)>1e-6 for v in e.verts):
            continue
        start,end=sorted(e.verts,key=lambda v:v.co[along])
        for value in positions:
            if start.co[along]+1e-6<value<end.co[along]-1e-6:
                t=(value-start.co[along])/(end.co[along]-start.co[along])
                _,start=bmesh.utils.edge_split(e,start,t)
                e=next(edge for edge in start.link_edges if end in edge.verts[:])


def cut_wrap_opening(obj, tree, normal, wrap=None):
    data=obj.data
    shading=data.attributes.new('Wrap shading','FLOAT_VECTOR','CORNER')
    shading.data.foreach_set('vector',np.array([n.vector[:] for n in data.corner_normals],dtype=np.float32).ravel())
    bm=bmesh.new()
    bm.from_mesh(data)
    section_mesh(bm,(SIDE_JOIN_X,0,0),(1,0,0))
    near=[f for f in bm.faces if f.calc_center_median().x<SIDE_JOIN_X]
    region=set(near).union(e for f in near for e in f.edges).union(v for f in near for v in f.verts)
    bmesh.ops.bisect_plane(bm,geom=list(region),dist=1e-7,plane_co=(0,0,SIDE_JOIN_Z),plane_no=(0,0,1))
    removed=[f for f in bm.faces if f.calc_center_median().x<SIDE_JOIN_X and f.calc_center_median().z>SIDE_JOIN_Z]
    bmesh.ops.delete(bm,geom=removed,context='FACES')
    def joint(p):
        return (abs(p.x-SIDE_JOIN_X)<1e-5 and p.z>SIDE_JOIN_Z-1e-5) or (abs(p.z-SIDE_JOIN_Z)<1e-5 and p.x<SIDE_JOIN_X)
    if wrap:
        match_section_edges(bm,wrap,0,SIDE_JOIN_X,2)
        match_section_edges(bm,wrap,2,SIDE_JOIN_Z,0)
        for v in bm.verts:
            if joint(v.co):
                x,y,z=v.co
                side=1 if y>0 else -1
                hit,n,_,_=tree.ray_cast(Vector((x,side*1.2,z)),Vector((0,-side,0)))
                if hit is not None and side*n.y>.45:
                    v.co.y=hit.y
    bm.to_mesh(data)
    bm.free()
    data.update()
    stored=data.attributes['Wrap shading']
    normals=[]
    for loop in data.loops:
        p=data.vertices[loop.vertex_index].co
        n=stored.data[loop.index].vector
        normals.append(normal(p) if wrap and joint(p) else n.normalized())
    data.attributes.remove(stored)
    data.normals_split_custom_set(normals)


def plan_at(s, z, x, y):
    blend = max(0, (s-.88)/(WHEEL_END-.88))**2
    end_x,end_y = wheel_edge(z)
    return (x + blend*(end_x-1.715), y + blend*(end_y-.852), z)


def face_plan(s):
    x = curve(s, [(0,2.243),(.20,2.239),(.38,2.230),(.47,2.218),(.555,2.198),
                  (.63,2.169),(.70,2.129),(.77,2.068),(.82,2.004),(.94,1.892),(WHEEL_END,1.715)])
    y = curve(s, [(0,0),(.70,.70),(.77,.767),(.82,.801),(.94,.839),(WHEEL_END,.852)]) if s>.70 else s
    return x,y


def bottom_height(s):
    offset = abs(s-OUTLET_Y)
    if offset < .060:
        return OUTLET_Z + .055*math.sqrt(max(0, 1-(offset/.060)**2))
    return curve(s, [(0,.316),(.38,.313),(.475,.303),(.485,.303),(.495,.316),
                     (.615,.316),(.625,.301),(.65,.299),(.71,.287),(.88,.270),(WHEEL_END,.252)])


def apron_top(s):
    return curve(s,[(0,.470),(.32,.470),(.395,.472),(.43,.478),(.502,.477),(.553,.466),
                    (.596,.449),(.64,.414),(.676,.371),(.71,.321),(.75,.304),(.94,.287),(WHEEL_END,.269)])


def outer_face(s, z, dx=0, dy=0):
    x,y=face_plan(s)
    return plan_at(s,z,x+dx*min(1,(WHEEL_END-s)/.16), y+dy*min(1,(WHEEL_END-s)/.16))


def apron_point(s, t):
    top, bottom = apron_top(s), bottom_height(s)
    z = (1-t)*top+t*bottom
    shoulder = curve(s,[(0,-.020),(.40,-.018),(.555,-.012),(.69,-.008),(.76,-.020),(.94,-.032),(WHEEL_END,0)])
    foot = curve(s,[(0,-.075),(.38,-.063),(.46,-.041),(.495,-.019),(.525,-.032),(.555,-.046),(.583,-.032),(.615,-.005),
                    (.675,-.007),(.75,-.030),(.91,-.027),(WHEEL_END,0)])
    base=curve(s,[(0,.316),(.38,.313),(.48,.303),(.625,.302),(.65,.299),(.71,.287),(.88,.270),(WHEEL_END,.252)])
    depth=min(1,max(0,(top-z)/(top-base)))
    roll=math.sin(depth*math.pi)*.014*min(1,max(0,(.76-s)/.06))
    return outer_face(s,z,(1-depth)*shoulder+depth*foot+roll,-.022*depth*min(1,max(0,(s-.70)/.20)))


def make_rear(shell, shoulder, trim, polymer, finish):
    tree,original_normal=original_surface(shoulder.data)
    flank=shoulder.data.copy()
    seam = cut_bumper(shoulder,tree,original_normal)
    paint = bpy.data.materials['CarPaint']
    apron = finish('Rear apron | graphite satin',(.030,.034,.040),.19,.38,.23)
    lens = finish('Reflector | ruby prisms',(.25,.003,.006),.18,.29,.39)
    gasket = finish('Reflector | black gasket',(.013,.014,.016),.02,.50)
    recess = finish('Rear parking sensor | seal',(.017,.019,.021),.02,.59)
    angle = lambda x,y: math.atan2(y,x-1.26)
    registration=[(0,0),(angle(2.20,.28),.28),(angle(2.185,.43),.43),(angle(2.156,.555),.555),
                  (angle(2.13,.625),.625),(angle(2.102,.70),.70),(angle(2.055,.77),.77),
                  (angle(2.017,.800),.82),(angle(1.90,.83),.94)]
    positive=registration+[(angle(*seam[-1][:2]),WHEEL_END)]
    negative=registration+[(angle(seam[0][0],-seam[0][1]),WHEEL_END)]
    anchors=sorted([(math.copysign(g.interp(abs(angle(x,y)),positive if y>=0 else negative),y),x,y) for x,y,z in seam])
    samples=set(g.seq(-WHEEL_END,WHEEL_END,180)+[p[0] for p in anchors])
    for sign in (-1,1):
        samples.update(sign*(OUTLET_Y+.060*math.sin(a)) for a in g.seq(-math.pi/2,math.pi/2,64))
        samples.update(sign*v for v in (.485,.495,.615,.625,.710,.750))
    samples=sorted(set(round(v,7) for v in samples))
    sx=[(p[0],p[1]) for p in anchors]
    sy=[(p[0],p[2]) for p in anchors]
    def band(s):
        return curve(s,[(0,.596),(.38,.596),(.455,.593),(.50,.582),(.56,.553),(.617,.529),
                        (.67,.521),(.76,.520),(.82,.516),(.94,.507),(WHEEL_END,.492)])
    def signed(p,side):
        return (p[0],side*p[1],p[2])
    painted,upper,lower=[],[],[]
    paint_normals=[]
    for u in samples:
        s,side=abs(u),1 if u>=0 else -1
        top=Vector((g.interp(u,sx),g.interp(u,sy),CUT_HEIGHT))
        h=band(s)
        edge=Vector(signed(outer_face(s,h,-.010),side))
        radial=Vector((top.x-1.26,top.y,0)).normalized()
        origin=Vector((1.26,0,CUT_HEIGHT+.004))+radial*1.6
        above=tree.ray_cast(origin,-radial)[0]
        n=original_normal(top)
        dr=-n.z/max(.2,n.dot(radial))
        if above is not None:
            dr=max(-2.4,min(2.4,((above-top).dot(radial))/.004))
        tangent=radial*dr*(h-CUT_HEIGHT)
        tangent.z=h-CUT_HEIGHT
        exit_tangent=(edge-top)*.62
        exit_tangent.z=h-CUT_HEIGHT
        row=[]
        for t in (0,.12,.26,.44,.63,.82,.94,1):
            p=top*((1+2*t)*(1-t)**2)+tangent*(t*(1-t)**2)+edge*(t*t*(3-2*t))+exit_tangent*(t*t*(t-1))
            row.append(tuple(p))
        painted.append(row)
        paint_normals.append(n)
        a=Vector(signed(apron_point(s,0),side))
        row=[]
        for t, offset in [(0,-.001),(.014,.000),(.036,.002),(.16,.007),(.42,.0142),(.72,.005),
                          (.954,-.001),(.980,-.003),(1,0)]:
            p=edge.lerp(a,t); p.x+=offset*min(1,max(0,(1.10-s)/.27))
            row.append(tuple(p))
        upper.append(row)
        row=[signed(apron_point(s,t),side) for t in (0,.02,.05,.11,.22,.40,.61,.80,.94,1)]
        ridge=max(0,min(1,(.735-s)/.06))
        for j,t in enumerate((0,.02,.05,.11,.22,.40,.61,.80,.94,1)):
            x,y,z=row[j]
            row[j]=(x+ridge*curve(t,[(0,0),(.02,.003),(.05,.006),(.11,.007),(.4,.001),(1,0)]),y,z)
        lip=Vector(row[-1])
        row.extend([tuple(lip+Vector((-.004,0,.0015))),tuple(lip+Vector((-.024,0,.004))),
                    tuple(lip+Vector((-.073,0,.014)))])
        lower.append(row)
    for sheet,columns in [(painted,len(painted[0])),(upper,len(upper[0])),(lower,10)]:
        ends=[sheet[0].copy(),sheet[-1].copy()]
        for i,s in enumerate(samples):
            weight=easing((abs(s)-.92)/.20)
            if not weight:
                continue
            side=1 if s>0 else -1
            end=ends[1 if side>0 else 0]
            for j in range(columns):
                x,y,z=sheet[i][j]
                ex,ey=wheel_edge(end[j][2])
                if abs(end[j][2]-CUT_HEIGHT)<.00001:
                    continue
                sheet[i][j]=(x+(ex-end[j][0])*weight,y+(side*ey-end[j][1])*weight,z)
    for i,u in enumerate(samples):
        if abs(u)<=.82:
            continue
        for sheet in (painted,upper):
            sheet[i]=[wheelhouse_skin(tree,p) for p in sheet[i]]
        row=lower[i]
        old_edge_y=row[9][1]
        row[:10]=[wheelhouse_skin(tree,p) for p in row[:10]]
        shift=row[9][1]-old_edge_y
        row[10:]=[(x,y+shift,z) for x,y,z in row[10:]]
    def fair_grid(name,rows,material,params,top_normals=None):
        pts=np.asarray(rows)
        uniform=np.linspace(samples[0],samples[-1],449)
        def along(data,locations):
            return np.stack([np.column_stack([np.interp(locations,samples,data[:,j,k]) for k in range(3)])
                             for j in range(data.shape[1])],axis=1)
        regular=along(pts,uniform)
        radii=np.arange(-6,7)
        kernel=np.exp(-.5*(radii/2.4)**2)
        padded=np.pad(regular,((6,6),(0,0),(0,0)),mode='edge')
        smooth=sum(w*padded[i:i+len(regular)] for i,w in enumerate(kernel))/kernel.sum()
        tangent=np.gradient(smooth,uniform,axis=0)
        tangent=np.stack([np.column_stack([np.interp(samples,uniform,tangent[:,j,k]) for k in range(3)])
                          for j in range(pts.shape[1])],axis=1)
        normals=np.cross(np.gradient(pts,params,axis=1),tangent)
        normals/=np.maximum(np.linalg.norm(normals,axis=2,keepdims=True),1e-12)
        if top_normals:
            normals[:,0]=np.asarray(top_normals)
        obj=g.grid(name,rows,material,True)
        obj.data.normals_split_custom_set_from_vertices(normals.reshape(-1,3).tolist())
        obj.parent=shell
        return obj
    paint_skin=fair_grid('Rear bumper painted return',painted,paint,[0,.12,.26,.44,.63,.82,.94,1],paint_normals)
    black_skin=fair_grid('Rear bumper textured valance',upper,polymer,[0,.014,.036,.16,.42,.72,.954,.980,1])
    band_line=sorted((row[-1][0],row[-1][2]) for row in painted if row[-1][1]<-.80)
    wrap=original_wrap(shell,flank,original_normal,paint,polymer,g.interp(SIDE_JOIN_X,band_line))
    for obj in (paint_skin,black_skin):
        cut_wrap_opening(obj,tree,original_normal,wrap)
    skin=fair_grid('Rear apron xLine',lower,apron,[0,.02,.05,.11,.22,.40,.61,.80,.94,1,1.03,1.14,1.43])
    for i,side in [(0,-1),(-1,1)]:
        contour=painted[i]+upper[i][1:]+lower[i][1:10]
        flange=g.grid('Rear wheelhouse closing flange',[[p,(p[0]-.010,p[1]-side*.026,p[2])] for p in contour],
                       polymer,side>0)
        flange.parent=shell
        cut_wrap_opening(flange,tree,original_normal)
    skin.data.materials.append(polymer)
    n=len(lower[0])-1
    for face in skin.data.polygons:
        if abs((samples[face.index//n]+samples[face.index//n+1])/2)>.725 or face.index%n>=10:
            face.material_index=1
    skin.parent=shell
    def guard_point(y,t):
        s=abs(y)
        high=curve(s,[(0,.415),(.24,.414),(.343,.412),(.370,.408),(.384,.400),(.396,.384),
                       (.415,.350),(.430,.326),(.435,.320)])
        low=.317+.0017*(s/.435)**10
        z=high*(1-t)+low*t
        f=max(0,min(1,(apron_top(s)-z)/(apron_top(s)-bottom_height(s))))
        rib=.0053*math.exp(-((s-.211)/.032)**2)-.0017*math.exp(-((s-.267)/.026)**2)
        x=apron_point(s,f)[0]+.006+.004*math.sin(math.pi*t)+rib*math.sin(math.pi*t*.65)
        return (x,y,z)
    rows=[[guard_point(y,t) for t in g.seq(0,1,18)] for y in g.seq(-.435,.435,140)]
    g.grid('Rear xLine satin guard',rows,trim,True).parent=shell
    outer=[row[0] for row in rows]+rows[-1][1:]+[row[-1] for row in reversed(rows[:-1])]+list(reversed(rows[0][1:-1]))
    rim=[[p,(p[0]-.002,p[1]*1.001,.366+(p[2]-.366)*1.014),
           (p[0]-.009,p[1]*1.002,.366+(p[2]-.366)*1.022)] for p in outer]
    g.grid('Guard rolled perimeter',rim+[rim[0]],trim).parent=shell
    for side in (-1,1):
        for name,lo,hi,depth,half,mat in [('Rear reflex recess',.617,.803,.001,.014,gasket),
                                         ('Rear reflex lens',.622,.798,.003,.0105,lens)]:
            rows=[]
            for s in g.seq(lo,hi,54):
                t=(s-lo)/(hi-lo)
                height=half*(.38+.62*max(0,math.sin(math.pi*t))**.55)
                z=band(s)-height-.002
                x,y,_=outer_face(s,z,-.009)
                rows.append([(x+depth+.0015*(1-k*k),side*y,z+k*height) for k in (-1,-.74,.52,1)])
            g.grid(name,rows,mat,side<0).parent=shell
    black=bpy.data.objects['Rear bumper textured valance']
    for side in (-1,1):
        for y,z in [(.324,.55),(.749,.457)]:
            rows=[]
            for a in g.seq(0,2*math.pi,36):
                row=[]
                for radius,depth in [(.013,.0002),(.012,.001),(.010,.0008),(.009,.0001),(.0002,.0001)]:
                    u=side*y+radius*math.cos(a)
                    h=z+radius*math.sin(a)
                    ok,p,_,_=black.ray_cast(Vector((2.55,u,h)),Vector((-1,0,0)))
                    assert ok
                    row.append((p.x+depth,u,h))
                rows.append(row)
            sensor=g.grid('Rear parking sensor',rows,polymer)
            sensor.data.materials.append(recess)
            for f in sensor.data.polygons:
                if f.index%4==1:f.material_index=1
            sensor.parent=shell
