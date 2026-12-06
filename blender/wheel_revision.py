import bpy
from math import cos, exp, pi, sin
import geometry as g
from sheet_metal import Profile

SHOULDER=Profile([(0,.339),(.054,.339),(.074,.337),(.094,.324),(.111,.300)])

def wheels(parent):
    iron=g.material('Brake rotor | burnished iron',(.159,.153,.142),.72,.38)
    pockets=g.material('Rim pocket back',(.043,.048,.055),.66,.34)
    for axle,which,track in [(-1.355,'Front',.7805),(1.315,'Rear',.781)]:
        for side,tag in [(-1,'L'),(1,'R')]:
            label=which+tag
            pivot=bpy.data.objects['Wheel_'+label]
            g.GROUP=pivot.users_collection[0]
            old=bpy.data.objects.get(label+' five tread tracks')
            if old:bpy.data.objects.remove(old,do_unlink=True)
            for ob in pivot.children:
                if 'vented rotor' in ob.name:
                    ob.data.materials[0]=iron
            before=set(g.GROUP.objects)
            def radial(u,r,t):return axle+r*cos(t),side*(track+u),.340+r*sin(t)
            verts,faces=[],[]
            for k in range(88):
                pitch=2*pi/88
                for j,(left,right) in enumerate([(-.104,-.081),(-.083,-.054),(-.050,-.019),(-.015,.016),(.02,.051),(.055,.082),(.081,.104)]):
                    angle=(k+(.32 if j%2 else 0))*pitch
                    offset=.015 if j<3 else -.015
                    outline=[(left,.003),(left+.004,.000),(right,.004+offset),(right,.049+offset),(right-.004,.054+offset),(left,.051)]
                    start=len(verts)
                    for d in [-.0015,.001]:
                        verts.extend(radial(u,SHOULDER(abs(u))+d,angle+t) for u,t in outline)
                    faces.append(tuple(start+6+i for i in range(6)))
                    for i in range(6):
                        n=(i+1)%6
                        faces.append((start+i,start+n,start+6+n,start+6+i))
            g.mesh(label+' shoulder and tread blocks',verts,faces,g.tread,False)
            for radius,depth in [(.249,.1127),(.303,.1111),(.308,.1092)]:
                g.line(label+' sidewall mould bead',[radial(depth,radius,t) for t in g.seq(0,2*pi,112)[:-1]],.00085,g.tread,True)
            casting(label,axle,side,track,pockets,g.satin)
            brake(label,axle,side,track,iron)
            parent(set(g.GROUP.objects)-before,pivot.name)

def casting(label,axle,side,track,iron,face_material):
    from sheet_metal import contour, skin
    scale=.231/286
    center=(axle,side*track,.340)
    for ob in list(g.GROUP.objects):
        if ob.name.startswith(tuple(label+' '+s for s in ['sculpted fork','turned face','hub casting','fork dimple','barrel pocket edge','diamond cut rim','rotor scoring'])):
            bpy.data.objects.remove(ob,do_unlink=True)
    def projected(x,z,d=0):
        r=(x*x+z*z)**.5
        offset=.090+.020*(r/.231)**1.6-.010*exp(-((r-.078)/.052)**2)
        return axle+x,side*(track+offset+d),.340+z
    def opening(points,angle):
        ring=[]
        for px,py in points:
            x,z=(px-290)*scale,(290-py)*scale
            ring.append((x*cos(angle)-z*sin(angle),z*cos(angle)+x*sin(angle)))
        return contour(ring,.21,.006)
    small=[(228,45),(235,59),(249,81),(277,111),(304,111),(333,79),(346,58),(352,43),(333,37),(246,37)]
    large=[(316,194),(316,163),(323,138),(395,68),(411,57),(438,72),(466,97),(476,113),
           (448,181),(432,210),(412,226),(375,233),(339,211)]
    small_shelf=[(216,18),(226,49),(245,74),(278,111),(302,111),(341,75),(356,49),(365,18),(342,12),(243,12)]
    big_shelf=[(311,198),(310,162),(318,132),(395,52),(411,40),(444,55),(478,86),(491,105),
               (458,184),(442,216),(416,232),(371,241),(338,218)]
    outline=[(.231*cos(t),.231*sin(t)) for t in g.seq(0,2*pi,160)[:-1]]
    holes=[];bores=[]
    for k in range(5):
        angle=k*2*pi/5
        for rim,aperture in [(small_shelf,small),(big_shelf,large)]:
            outer=opening(rim,angle)
            holes.append(outer)
            sub=opening(aperture,angle)
            skin(label+' recess land',outer,[sub],lambda x,z:projected(x,z,-.010),iron,.010,side<0)
            for path,depths in [(outer,[-.001,-.004,-.010]),(sub,[-.010,-.018,-.039])]:
                g.grid(label+' window bevel',[[projected(x,z,d) for d in depths] for x,z in path+path[:1]],iron)
        bolt_angle=pi/2+pi/5+angle
        cx,cz=.051*cos(bolt_angle),.051*sin(bolt_angle)
        bore=[(cx+.0135*cos(t),cz+.0135*sin(t)) for t in g.seq(0,2*pi,24)[:-1]]
        bores.append(bore)
    skin(label+' forged wheel web',outline,holes+bores,lambda x,z:projected(x,z,-.001),iron,.008,side<0)
    center_star=[]
    for k in range(5):
        angle=k*2*pi/5
        for theta,r in [(-pi/5,.061),(-.42,.056),(-.30,.049),(-.19,.045),(0,.046),(.19,.045),(.30,.049),(.42,.056)]:
            t=pi/2+angle+theta
            center_star.append((r*cos(t),r*sin(t)))
    star=contour(center_star,.30,.004)
    skin(label+' machined hub',star,bores,lambda x,z:projected(x,z,.013),face_material,.005,side<0)
    stations=[(36,0,19),(46,4,18),(60,8,19),(118,8.6,20),(142,11,23),(154,16,31),
              (174,33,49),(195,55,72),(215,75,93),(239,97,116),(260,118,137)]
    for k in range(5):
        angle=k*2*pi/5
        for polarity in [-1,1]:
            rows=[]
            for radial,inner,outer in stations:
                row=[]
                for q,h in [(inner-2,.002),(inner,.0095),(inner+2,.011),(outer-2,.011),(outer,.009),(outer+3,.001)]:
                    x,z=q*polarity*scale,radial*scale
                    a,b=x*cos(angle)-z*sin(angle),z*cos(angle)+x*sin(angle)
                    if (r:=(a*a+b*b)**.5)>.23:
                        a,b=a*.23/r,b*.23/r
                    row.append(projected(a,b,h))
                rows.append(row)
            ob=g.grid(label+' diamond cut fork',rows,face_material)
            ob.data.materials.append(iron)
            for f in ob.data.polygons:f.material_index=int(f.index%5 in (0,4))
    g.lathe(label+' rim flange',[(side*.105,.227),(side*.111,.229),(side*.112,.231),(side*.106,.234)],'Y',center,face_material,112)

def enamel(name,point):
    from pathlib import Path
    mat=bpy.data.materials.get('Roundel | printed enamel')
    if mat is None:
        mat=g.material('Roundel | printed enamel',(.73,.75,.77),.31,.25,.55)
        image=bpy.data.images.load(str(Path(__file__).resolve().parent/'textures/roundel-v2.png'))
        image.pack()
        image.filepath='//textures/roundel-v2.png'
        tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
        tex.image=image
        mat.node_tree.links.new(tex.outputs['Color'],mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    circle=[(cos(t),sin(t)) for t in g.seq(0,2*pi,64)[:-1]]
    ob=g.mesh(name,[point(0,0)]+[point(a,b) for a,b in circle],[(0,i+1,1+(i+1)%len(circle)) for i in range(len(circle))],mat,False)
    uv=ob.data.uv_layers.new(name='UVMap')
    coords=[(.5,.5)]+[(.5+x*.498,.5+y*.498) for x,y in circle]
    for i,loop in enumerate(ob.data.loops):uv.data[i].uv=coords[loop.vertex_index]
    return ob

def brake(label,axle,side,track,iron):
    for ob in list(g.GROUP.objects):
        if ob.name.startswith((label+' vented rotor',label+' caliper',label+' cap quadrant',label+' cap bright ring',label+' hex bolt')):
            bpy.data.objects.remove(ob,do_unlink=True)
    center=(axle,side*track,.340)
    def point(u,r,t):return axle+r*cos(t),side*(track+u),.340+r*sin(t)
    iron_face=g.material('Rotor | swept steel',(.19,.185,.171),.76,.46)
    caliper=g.material('Brake caliper | cast grey',(.11,.114,.118),.40,.55)
    for radius,width,offset,material in [(.158,.060,.051,iron_face),(.096,.058,.054,iron),(.165,.006,.044,iron)]:
        g.grid(label+' annular rotor face',[[point(offset,r,t) for r in [radius-width,radius]] for t in g.seq(0,2*pi,104)],material)
    for j in range(10):
        r=.104+j*.0054
        g.line(label+' swept wear trace',[point(.0513,r,t) for t in g.seq(0,2*pi,120)[:-1]],.00026,iron,True)
    for i in range(5):
        bolt_angle=pi/2+pi/5+i*2*pi/5
        center_bolt=point(.100,.051,bolt_angle)
        g.lathe(label+' wheel bolt',[(side*.001,.0089),(side*.005,.0095),(side*.0065,.0077),(side*.0065,.0002)],'Y',center_bolt,iron,6)
    outline=[(-.164,.084),(-.148,.110),(-.123,.116),(-.106,.105),(-.112,.064),(-.100,.036),
             (-.106,-.002),(-.127,-.022),(-.152,-.013),(-.167,.017),(-.169,.044)]
    g.patch(label+' caliper bridge',outline,caliper,lambda x,z,d:(axle+x,side*(track+.073+d),.34+z),bulge=.012)
    for x,z in [(-.14,.084),(-.142,.013)]:
        g.lathe(label+' caliper pin',[(0,.009),(.004*side,.007),(.005*side,.001)],'Y',(axle+x,side*(track+.08),.34+z),iron,12)
    g.line(label+' pad spring',[(axle+x,side*(track+.087),.34+z) for x,z in [(-.147,.078),(-.131,.070),(-.133,.036),(-.150,.026)]],.0016,g.satin)
    enamel(label+' centre cap print',lambda x,z:(axle-side*x*.0255,side*(track+.110),.34+z*.0255))
