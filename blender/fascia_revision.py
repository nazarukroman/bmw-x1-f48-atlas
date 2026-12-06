from math import cos, pi, sin
import bpy
import geometry as g
from sheet_metal import contour, dense_path, pressed_edge, skin

KIDNEY = contour([(.012,.772),(.019,.803),(.060,.834),(.157,.844),(.306,.839),
                  (.397,.823),(.442,.798),(.452,.759),(.439,.706),(.402,.634),
                  (.365,.601),(.284,.585),(.116,.581),(.048,.597),(.022,.633)],.24)
LAMP = contour([(.451,.763),(.466,.798),(.550,.808),(.700,.837),(.842,.872),
                (.921,.885),(.938,.874),(.926,.848),(.873,.785),(.812,.740),
                (.749,.713),(.652,.707),(.567,.710),(.513,.717),(.478,.735)],.16)
VENT = contour([(.485,.426),(.530,.475),(.634,.535),(.777,.585),(.868,.598),(.893,.585),
                (.869,.527),(.858,.451),(.852,.363),(.817,.320),(.641,.324),(.577,.357)],.21)
LOWER = contour([(-.482,.322),(-.445,.363),(-.374,.431),(-.304,.473),(.304,.473),(.374,.431),
                 (.445,.363),(.482,.322),(.418,.295),(.277,.284),(-.277,.284),(-.418,.295)],.24)

def edge(name,path,fn,d,width,mat):
    return g.line(name,[fn(a,z,d) for a,z in path],width,mat,True)

def face(name,path,fn,d,mat):
    return skin(name,path,[],lambda a,z:fn(a,z,d),mat,.028)

def badge(name,fn):
    ring=[(cos(a),sin(a)) for a in g.seq(0,2*pi,80)[:-1]]
    g.mesh(name+' enamel',[fn(x,z,.001) for x,z in ring],[tuple(range(len(ring)))],g.black,False)
    g.line(name+' chrome rim',[fn(x,z,.003) for x,z in ring],.0018,g.chrome,True)
    from wheel_revision import enamel
    enamel(name+' print',lambda x,y:fn(x,y,.004))

def projector(name,mid,height,span,fn):
    rows=[]
    for rad,depth in [(1,-.018),(.90,-.022),(.72,-.035),(.52,-.049),(.22,-.055)]:
        rows.append([fn(mid+span*rad*cos(t),height+.038*rad*sin(t),depth) for t in g.seq(0,2*pi,56)])
    g.grid('Projector reflector '+name,rows,g.chrome)
    ring=[(mid+span*.63*cos(t),height+.026*sin(t)) for t in g.seq(0,2*pi,52)[:-1]]
    g.patch('Projector optical lens '+name,ring,g.projector_glass,lambda a,z,d:fn(a,z,-.023+d),g.dark,.0025,.014)
    brow = dense_path([(mid-span*.90,height+.020),(mid-span*.49,height+.034),(mid+span*.57,height+.034),(mid+span*.88,height+.022)],.012)
    g.line('Projector upper mask '+name,[fn(a,z,-.006) for a,z in brow],.005,g.alloy)
    guide = dense_path([(mid-span*.81,height+.022),(mid-span*.97,height+.006),(mid-span*.72,height-.022),
                        (mid-span*.47,height-.033),(mid+span*.48,height-.033),(mid+span*.86,height-.020),
                        (mid+span*.99,height+.009),(mid+span*.83,height+.020)],.009)
    for d,r,m in [(-.009,.008,g.chrome),(-.001,.0047,g.led)]:
        g.line('LCI light guide '+name,[fn(a,z,d) for a,z in guide],r,m)
    shield=contour([(mid-span*.62,height+.004),(mid-span*.42,height+.022),(mid+span*.38,height+.026),
                    (mid+span*.66,height+.014),(mid+span*.57,height+.008),(mid+span*.18,height+.008),
                    (mid-span*.35,height+.001)],.23,.006)
    g.patch('Projector cutoff shield '+name,shield,g.dark,lambda a,z,d:fn(a,z,-.005+d),bulge=.002)
    for j in range(18):
        x=mid+span*(-.68+1.36*j/17)
        g.line('Optical flute '+name,[fn(x,height-.031,-.002),fn(x+.0046,height-.021,-.005)],.0009,g.chrome)

def grille_blades(fn,tag):
    from sheet_metal import Profile
    bottom=Profile([(.032,.644),(.076,.605),(.155,.596),(.285,.600),(.348,.613),(.391,.655),(.422,.711)])
    top=Profile([(.032,.790),(.080,.819),(.16,.830),(.30,.826),(.374,.817),(.422,.792)])
    for j,base in enumerate(g.seq(.052,.407,7)):
        rows=[]
        for v in g.seq(0,1,26):
            a=base+.017*v-.009*sin(pi*v)
            z=bottom(base)*(1-v)+top(base)*v
            depth=-.013+.026*sin(pi*v)**.73
            rows.append([fn(a+dx,z,depth+d) for dx,d in [(-.012,-.038),(-.008,-.005),(-.004,.001),(.002,.003),(.006,.0005),(.009,-.008),(.009,-.045),(-.012,-.038)]])
        vane=g.grid('Kidney vane '+tag,rows,g.dark)
        vane.data.materials.append(g.satin)
        vane.data.materials.append(g.chrome)
        for f in vane.data.polygons:
            section=f.index%7
            f.material_index=2 if section in (2,3) else int(section in (1,4))

def nose(face_point,sided,top,group,bonnet):
    group('Exterior')
    def whole(a,z,d=0):
        x,y,z=face_point(abs(a),z,d)
        return x,y if a>=0 else -y,z
    upper=[(a,top(abs(a))) for a in g.seq(1,-1,140)]
    base=[(a,.258+.015*abs(a)**1.5+.019*abs(a)**8) for a in g.seq(-1,1,140)]
    outer=base+dense_path([base[-1],upper[0]])[1:-1]+upper+dense_path([upper[-1],base[0]])[1:-1]
    holes=[LOWER]+[[(s*a,z) for a,z in path] for s in [-1,1] for path in [KIDNEY,LAMP,VENT]]
    wing=[(.817,.99),(.817,.84),(.834,.772),(.864,.737),(.940,.717),(1.02,.652),(1.02,.99)]
    regions=[([(s*a,z) for a,z in wing],'Front wing nose '+tag,g.paint,bpy.data.collections['Front corner L' if tag=='L' else 'Exterior']) for s,tag in [(-1,'L'),(1,'R')]]
    belt=[(0,.472),(.304,.472),(.366,.433),(.444,.357),(.506,.310),(.582,.312),(.652,.322),(.748,.334),(.821,.368),(.877,.351),(1.012,.319)]
    moulding=contour([(-a,z) for a,z in belt[:0:-1]]+belt+[(1.02,.20),(-1.02,.20)],.095)
    regions.append((moulding,'Front lower bumper cladding',g.trim,bpy.data.collections['Exterior']))
    skin('Front bumper and headlight carrier',outer,holes,whole,g.paint,.014,True,regions)
    pressed_edge('Central intake reveal',LOWER,whole,[(1,0),(.987,-.004),(.960,-.018),(.91,-.066)],g.trim)
    face('Radiator shadow',LOWER,whole,-.069,g.black)
    for z,span in [(.310,.37),(.333,.425),(.356,.416),(.379,.397),(.402,.374),(.425,.345),(.448,.31)]:
        g.grid('Radiator louvre',[[whole(y,z+d,h) for d,h in [(-.003,-.043),(0,-.031),(.003,-.029),(.004,-.046)]] for y in g.seq(-span,span,48)],g.dark)
    for y in g.seq(-.30,.30,21):
        g.line('Radiator fin',[whole(y,.302,-.058),whole(y,.459,-.058)],.0017,g.alloy)
    skid=contour([(-.51,.272),(-.458,.301),(-.366,.305),(-.29,.290),(.29,.290),(.366,.305),(.458,.301),(.51,.272),(.41,.253),(-.41,.253)],.15)
    g.patch('Lower satin sill plate',skid,g.satin,lambda a,z,d:whole(a,z,.009+d),bulge=.011)
    pressed_edge('Chin plate rolled edge',skid,whole,[(1,.005),(.978,.011)],g.satin)
    for s,tag in [(-1,'L'),(1,'R')]:
        fn=sided(face_point,s)
        group('Exterior')
        pressed_edge('Kidney bezel '+tag,KIDNEY,fn,[(1,0),(.994,.008),(.979,.013),(.947,.012),(.924,.006),(.912,-.007),(.901,-.023)],g.chrome)
        pressed_edge('Kidney inner duct '+tag,KIDNEY,fn,[(.912,-.007),(.895,-.036),(.89,-.071)],g.dark)
        face('Kidney radiator '+tag,KIDNEY,fn,-.075,g.black)
        grille_blades(fn,tag)
        pressed_edge('Brake duct lip '+tag,VENT,fn,[(1,0),(.991,-.002),(.965,-.008),(.91,-.022),(.82,-.071)],g.paint)
        face('Brake duct back '+tag,VENT,fn,-.075,g.black)
        for j in range(3):
            path=[(.566+j*.020,.394+j*.037),(.65,.368+j*.046),(.761,.365+j*.050),(.840-j*.002,.380+j*.052)]
            g.grid('Air curtain louvre '+tag,[[fn(a,z+dz,-.039+d) for dz,d in [(-.004,-.008),(0,.004),(.005,.006),(.006,-.009)]] for a,z in dense_path(path,.014)],g.dark)
        blade=dense_path([(.491,.425),(.560,.412),(.688,.406),(.785,.415),(.834,.457),(.869,.523)],.009)
        g.grid('Air curtain accent '+tag,[[fn(a,z+dz,d) for dz,d in [(-.010,-.001),(-.003,.004),(.006,.005),(.011,-.006)]] for a,z in blade],g.satin)
        brace=dense_path([(.481,.434),(.494,.410),(.518,.375),(.552,.340),(.599,.311)],.012)
        g.grid('Brake duct diagonal buttress '+tag,[[fn(a+dx,z+dz,d) for dx,dz,d in [(-.022,-.008,-.018),(-.014,.001,.001),(.005,.004,.009),(.019,.006,-.001),(.025,.011,-.017)]] for a,z in brace],g.paint)
        group('Front corner L' if tag=='L' else 'Exterior')
        pressed_edge('Headlamp folded seat '+tag,LAMP,fn,[(1,0),(.993,-.004),(.97,-.015),(.94,-.044)],g.black)
        face('Headlamp rear housing '+tag,LAMP,fn,-.060,g.dark)
        pressed_edge('Headlamp internal bezel '+tag,LAMP,fn,[(.973,-.008),(.94,-.013),(.878,-.021),(.86,-.033)],g.alloy)
        projector(tag+' inboard',.558,.759,.072,fn)
        projector(tag+' outboard',.732,.780,.092,fn)
        blade=contour([(.482,.740),(.529,.721),(.624,.718),(.725,.721),(.794,.743),(.850,.778),(.904,.847),
                       (.891,.845),(.850,.791),(.793,.756),(.717,.729),(.605,.726),(.533,.731)],.21,.008)
        g.patch('Optical lower brightwork '+tag,blade,g.satin,lambda a,z,d:fn(a,z,-.009+d),bulge=.002)
        for j in range(19):
            a=.829+.0034*j
            z=.792+.0026*j
            g.line('Optical side reflector '+tag,[fn(a,z,-.021),fn(a+.011,z+.038,-.034)],.0016,g.alloy)
        brow=dense_path([(.472,.791),(.556,.800),(.683,.822),(.812,.856),(.91,.879)],.010)
        g.grid('Headlamp upper optical mask '+tag,[[fn(a,z+dz,d) for dz,d in [(.001,-.006),(-.003,-.004),(-.011,-.014)]] for a,z in brow],g.satin)
        g.patch('Lamp outer lens '+tag,LAMP,g.lens,lambda a,z,d:fn(a,z,.002+d),bulge=.004)
    group('Exterior')
    plate=contour([(-.255,.559),(.255,.559),(.255,.458),(-.255,.458)],.085)
    registration=g.material('Registration plate | blank',(.205,.211,.212),.28,.38)
    plate_map=lambda a,z,d:(-2.215-d,a,z)
    face('Front plate plinth',plate,plate_map,.006,registration)
    pressed_edge('Front plate plinth rim',plate,plate_map,[(1,-.021),(1,.006),(.98,.010),(.958,.008)],g.dark)
    for a in [-.207,.207]:
        g.ellipse('Plate fastener',plate_map(a,.520,.007),(.0017,.0031,.0031),g.dark)
    center=bonnet(0,.062)
    badge('Bonnet badge',lambda a,b,d:(center[0]+.040*b,center[1]+.040*a,center[2]+.012*b+d+.002))
