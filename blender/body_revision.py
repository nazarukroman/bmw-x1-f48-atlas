import bpy
import sys
from math import cos, exp, hypot, pi, sin, sqrt
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import geometry as g
from sheet_metal import Profile, contour, dense_path, pressed_edge, skin
from revision_studio import aim, studio

FRONT, REAR = -1.775, 1.795
AXLES = (-1.355, 1.315)
SIDES = ((-1, 'L'), (1, 'R'))
OUT = ROOT / 'BMW-X1-F48-LCI-v2.blend'
BELT = Profile([(-2.2,.850),(FRONT,.919),(-1.35,.956),(-.78,1.015),(.2,1.043),(1.18,1.084),(1.62,1.096),(REAR,1.091),(2.21,1.075)])
WIDTH = Profile([(FRONT,.877),(-1.42,.896),(-.78,.877),(.12,.869),(.74,.878),(1.36,.900),(1.65,.896),(REAR,.888)])
BODYSIDE = Profile([(-.90,-.087),(-.72,-.063),(-.60,-.034),(-.44,-.032),(-.30,-.010),(-.15,.007),(-.095,.014),(-.075,.012),(-.045,-.013),(0,-.038)])
SIDE_CUT = [Profile([(.275,-.789),(.36,-.824),(.58,-.833),(.82,-.813),(1.02,-.77)]),
            Profile([(.275,.192),(.38,.204),(.60,.220),(.86,.249),(1.10,.269)]),
            Profile([(.275,.861),(.37,.879),(.54,.924),(.69,1.025),(.80,1.12),(.94,1.175),(1.09,1.186)])]
SILL_RISE = Profile([(-1.03,.027),(-.73,.008),(.11,.025),(.72,.069),(1.06,.083)])
FRONT_X = Profile([(0,-2.150),(.27,-2.150),(.48,-2.13),(.66,-2.088),(.78,-2.043),(.855,-1.990),(.92,-1.916),(1,FRONT)])
FRONT_Y = Profile([(0,0),(.45,.45),(.67,.664),(.78,.765),(.86,.821),(.93,.858),(1,.877)])
FRONT_SWEEP = Profile([(.24,0),(.51,0),(.63,.034),(.74,.101),(.83,.198),(.90,.230),(.96,.235)])
FACE_CROWN = Profile([(.246,.052),(.30,.006),(.37,-.012),(.425,-.026),(.49,-.050),(.54,-.024),(.61,.001),(.70,.003),(.78,-.010),(.89,.013),(.94,.019)])
TOP = Profile([(0,.852),(.22,.858),(.41,.843),(.47,.831),(.65,.843),(.78,.865),(.91,.909),(1,BELT(FRONT+.235))])
ROOF = Profile([(-.25,1.501),(-.13,1.527),(.12,1.546),(.62,1.553),(1.12,1.546),(1.48,1.521),(1.68,1.484)])
GLAZING = Profile([(0,.0),(.075,.018),(.35,.061),(.64,.088),(1,.128)])
X_COWL, X_HEADER, X_HATCH, X_REAR_HEADER = -.781, -.25, 2.067, 1.68

def group(name):
    g.GROUP = bpy.data.collections[name]

def parent(parts, name):
    pivot = bpy.data.objects[name]
    for ob in parts:
        world = ob.matrix_world.copy()
        ob.parent = pivot
        ob.matrix_parent_inverse = pivot.matrix_world.inverted()
        ob.matrix_basis = world

def side_width(x,z):
    d = z - BELT(x)
    flare = max(exp(-((hypot((x-ax)*.97,z-.34)-.438)/.095)**2) for ax in AXLES)
    sill = .397 + SILL_RISE(x)
    door_weight = exp(-((x-.02)/.96)**6)
    tail_taper = .102 * max(0,min(1,(x-REAR)/(X_HATCH-REAR)))**1.55
    return (WIDTH(x) - .009 - tail_taper + BODYSIDE(d) + .022*flare/(1+exp((z-.779)/.031)) +
            door_weight*(.005*exp(-((z-sill)/.053)**2)-.020*exp(-((z-sill-.102)/.145)**2)))

def face_point(a,z,depth=0):
    a = max(0, min(1,a))
    width = FRONT_Y(a) + (side_width(FRONT+FRONT_SWEEP(z),z)-WIDTH(FRONT))*a**3
    x = FRONT_X(a) + FACE_CROWN(z)*(1-a**4) + FRONT_SWEEP(z)*a**3
    x -= .034*exp(-((a-.76)/.16)**2-((z-.594)/.068)**2)
    x += .029*exp(-((a-.79)/.16)**2-((z-.463)/.11)**2)
    x -= .017*exp(-((a-.52)/.076)**2-((z-.394)/.09)**2)
    around = ProfileTurn(a)
    return x-depth*cos(around), width+depth*sin(around), z

ProfileTurn = Profile([(0,0),(.45,.06),(.7,.30),(.81,.64),(.90,1.09),(1,pi/2)])

def sided(fn,s):
    def mapped(a,z,d=0):
        x,y,h = fn(a,z,d)
        return x,s*y,h
    return mapped

def cowl(t):
    x = X_COWL-.138*(1-t*t)
    return x, t*side_width(X_COWL,BELT(X_COWL)), BELT(X_COWL)+.031*(1-t*t)

def bonnet(t,u):
    a = abs(t)
    x,y,z = face_point(a,TOP(a))
    end_x,end_y,end_z = cowl(a)
    x = x*(1-u)+end_x*u
    front_station = FRONT+FRONT_SWEEP(TOP(1))
    side_x = front_station*(1-u)+X_COWL*u
    outer = BELT(side_x)
    y = y*(1-u) + end_y*u + (side_width(side_x,outer)
                              -(side_width(front_station,BELT(front_station))*(1-u)+end_y*u))*a**3
    edge_delta = outer - (TOP(1)*(1-u)+BELT(X_COWL)*u)
    z = z*(1-u)+end_z*u + edge_delta*a*a
    ridge_at = .475+.305*u
    ridge = .014*exp(-((a-ridge_at)/.10)**2)-.007*exp(-((a-ridge_at+.095)/.13)**2)
    ridge += .021*(1-exp(-(1-a)/.067))
    return x, (1 if t>=0 else -1)*y, z+(ridge+.030*(1-a*a))*sin(pi*u)**.8

def top_edge(a,b,fn,step=.025):
    return [(x,fn(x)) for x in g.seq(a,b,max(2,round(abs(b-a)/step)))]

def arch_path(a,b):
    points = [(a,.292)]
    for axle in AXLES:
        if a < axle-.414 and axle+.414 < b:
            points.extend(dense_path([points[-1],(axle-.414,.292),(axle-.414,.342)],.03)[1:])
            points.extend((axle-.414*cos(t),.342+.413*sin(t)) for t in g.seq(0,pi,80)[1:])
            points.append((axle+.414,.292))
    return points + dense_path([points[-1],(b,.292)],.035)[1:]

def build_sides():
    for s,tag in SIDES:
        side = lambda x,z,d=0: (x,s*(side_width(x,z)+d),z)
        bounds = [lambda z:FRONT+FRONT_SWEEP(z), *SIDE_CUT, lambda z:REAR]
        labels = ['Front fender','Front door','Rear door','Quarter panel']
        for i,name in enumerate(labels):
            group('Front corner L' if i==0 and tag=='L' else 'Exterior')
            part_start = set(g.GROUP.objects)
            def seam(index):
                dx = (.0022 if index==i else -.0022) if 0<index<4 else 0
                x = bounds[index](1)+dx
                for _ in range(4):
                    x = bounds[index](BELT(x))+dx
                zs = g.seq(.292,BELT(x),36)
                return [(bounds[index](z)+dx,z) for z in zs]
            left,right = seam(i),seam(i+1)
            upper = top_edge(right[-1][0],left[-1][0],BELT)
            lower = arch_path(left[0][0],right[0][0])
            boundary = lower[:-1]+right[:-1]+upper[:-1]+left[::-1][:-1]
            if i in (1,2):
                sill=[(-1.1,.350),(-.75,.353),(.03,.353),(.62,.368),(1.22,.378),(1.23,.237),(-1.1,.237)]
                bands=[(sill,name+' lower moulding '+tag,g.trim,g.GROUP)]
            else:
                bands=[]
            lo=min(x for x,z in boundary)-.004
            hi=max(x for x,z in boundary)+.004
            rows=[[(x,BELT(x)-h) for x in g.seq(lo,hi,max(2,round((hi-lo)/.021)))] for h in
                  [.007,.015,.025,.035,.046,.056,.065,.074,.081,.089,.097,.107,.118,.132,.150,.175,.203,.24]]
            skin(name+' '+tag, boundary, [], side, g.paint,.025,s==1,bands,rows)
            for path in [left, right]:
                if path[0][0] in [FRONT,REAR]:
                    continue
                g.grid(name+' folded edge '+tag,[[side(x,z,d) for d in [0,-.0025,-.010]] for x,z in path],g.paint)
            if i in [1,2]:
                x = .105 if i==1 else 1.003
                h = BELT(x)-.102
                well = contour([(x-.087,h+.008),(x-.063,h+.027),(x+.043,h+.024),
                                (x+.084,h+.007),(x+.064,h-.019),(x-.050,h-.021)],.38)
                g.patch('Handle bowl '+tag,well,g.dark,lambda a,b,d:side(a,b,.002+d),bulge=.002)
                handle = []
                for t in g.seq(-1,1,28):
                    w = max(.15,(1-t*t)**.52)
                    handle.append([side(x+.084*t,h+.007+.012*w*cos(r),.006+(.007+.008*sin(r))*w)
                                   for r in g.seq(0,2*pi,14)])
                g.grid('Painted pull '+tag,handle,g.paint)
                parent(set(g.GROUP.objects)-part_start,'Door_'+('Front' if i==1 else 'Rear')+tag)
        for idx,ax in enumerate(AXLES):
            group('Front corner L' if idx==0 and tag=='L' else 'Exterior')
            for label,section,material in [
                ('Wheel arch moulding',[(.416,-.002),(.414,.001),(.405,.006),(.385,.008),(.373,.004),(.368,-.005),(.367,-.027)],g.trim),
                ('Wheelhouse liner',[(.368,-.023),(.371,-.065),(.373,-.22)],g.black)]:
                rows=[]
                for angle in g.seq(-.133,pi+.133,100):
                    rows.append([side(ax+r*cos(angle),.342+r*sin(angle),offset) for r,offset in section])
                g.grid(label+' '+str(idx)+' '+tag,rows,material)
        group('Exterior')
        for title,section,material in [
            ('Rocker cladding',[(.365,-.005),(.351,.005),(.318,.012),(.283,.015),(.246,-.006),(.246,-.075)],g.trim),
            ('Satin rocker blade',[(.315,.012),(.318,.018),(.303,.032),(.28,.043),(.265,.029),(.264,.013)],g.satin)]:
            rows=[]
            for u in g.seq(0,1,80):
                x=-.953+1.864*u
                taper=min(1,u/.093,(1-u)/.13)
                taper=max(.015,taper*taper*(3-2*taper) if taper<1 else 1)
                rows.append([side(x,.278+(z-.278)*taper+.009*sin(pi*u),delta*taper) for z,delta in section])
            g.grid(title+' '+tag,rows,material)
    group('Exterior')
    for name,a,b in [('Bonnet',-.818,.818),('Wing top L',-1,-.821),('Wing top R',.821,1)]:
        group('Front corner L' if name.endswith('L') else 'Exterior')
        ob=g.grid(name,[[bonnet(t,u) for t in g.seq(a,b,64 if name=='Bonnet' else 20)] for u in g.seq(0,1,58)],g.paint)
        if name=='Bonnet':
            parent([ob],'Bonnet_Hinge')

def glazing_width(x,z):
    z0 = BELT(x)
    y0 = side_width(x,z0)
    return y0 - GLAZING(max(0,(z-z0)/max(.38,ROOF(x)-z0)))

def roof(t,u):
    x = X_HEADER-.076*(1-t*t)+(X_REAR_HEADER-X_HEADER+.098*(1-t*t))*u
    side_x=X_HEADER+(X_REAR_HEADER-X_HEADER)*u
    edge_z=ROOF(side_x)
    return x,t*glazing_width(side_x,edge_z),edge_z+.037*(1-t*t)

def glazing(t,v,rear=False):
    if rear:
        start=(X_HATCH+.065*(1-t*t),t*glazing_width(X_HATCH,BELT(X_HATCH)),BELT(X_HATCH)+.020*(1-t*t))
    else:
        start=cowl(t)
    end=roof(t,1 if rear else 0)
    x,y,z=(a*(1-v)+b*v for a,b in zip(start,end))
    side_x = (X_HATCH if rear else X_COWL)*(1-v)+(X_REAR_HEADER if rear else X_HEADER)*v
    edge_z = BELT(X_HATCH if rear else X_COWL)*(1-v)+ROOF(X_REAR_HEADER if rear else X_HEADER)*v
    y = t*glazing_width(side_x,edge_z)
    return x + (.010 if rear else -.010)*(1-t*t)*sin(pi*v), y, z+.013*(1-t*t)*sin(pi*v)

DLO = [(-.725,1.039),(-.636,1.161),(-.337,1.414),(-.20,1.481),(-.067,1.507),
       (.32,1.521),(.97,1.519),(1.29,1.493),(1.53,1.432),(1.707,1.343),(1.779,1.266),
       (1.726,1.202),(1.51,1.151),(1.17,1.111),(.8,1.087),(.16,1.058),(-.47,1.032)]
WINDOW = contour(DLO,.27)
LOWER_WINDOW = Profile([(-.725,1.039),(-.47,1.032),(.16,1.058),(.8,1.087),(1.17,1.111),(1.51,1.151),(1.72,1.202)])
UPPER_WINDOW = Profile([(-.725,1.039),(-.636,1.161),(-.337,1.414),(-.20,1.481),(-.067,1.507),(.32,1.521),(.97,1.519),(1.29,1.493),(1.53,1.432),(1.707,1.343)])
def build_greenhouse():
    group('Exterior')
    g.grid('Crowned roof panel',[[roof(t,u) for t in g.seq(-1,1,44)] for u in g.seq(0,1,66)],g.paint)
    pano = g.material('Panoramic solar glass',(.012,.016,.020),.26,.16,.72)
    g.grid('Panoramic roof',[[tuple(Vector(roof(t,u))+Vector((0,0,.0016))) for t in g.seq(-.84,.84,38)] for u in g.seq(.073,.879,50)],pano)
    g.line('Roof divider',[tuple(Vector(roof(t,.51))+Vector((0,0,.003))) for t in g.seq(-.84,.84,36)],.0035,g.black)
    for rear,name in [(False,'Windshield'),(True,'Tailgate glass')]:
        before=set(g.GROUP.objects)
        g.grid(name,[[glazing(t,v,rear) for t in g.seq(-1,1,54)] for v in g.seq(0,1,34)],g.glass,not rear)
        for v in (0,1):
            g.line(name+' bonded edge',[glazing(t,v,rear) for t in g.seq(-1,1,52)],.0065,g.black)
        for t in (-1,1):
            g.line(name+' side seal',[glazing(t,v,rear) for v in g.seq(0,1,34)],.0055,g.black)
            for label,lo,hi,delta,material in [('ceramic edge',.947,1,.0025,g.black),('pillar return',.976,1.002,.0045,g.paint)]:
                g.grid(name+' '+label,[[tuple(Vector(glazing(t*w,v,rear))+Vector(((1 if rear else -1)*delta,0,delta*.5))) for w in g.seq(lo,hi,4)] for v in g.seq(0,1,36)],material)
        for vstart,vend in [(0,.035),(.966,1)]:
            g.grid(name+' ceramic border',[[tuple(Vector(glazing(t,v,rear))+Vector(((1 if rear else -1)*.003,0,.0015))) for t in g.seq(-.982,.982,52)] for v in g.seq(vstart,vend,3)],g.black)
        if rear:
            g.grid('Tail spoiler',[[tuple(Vector(roof(t,1))+Vector((.128*u,0,.008+.015*sin(pi*u)-.016*u))) for t in g.seq(-1,1,48)] for u in g.seq(0,1,10)],g.paint)
            g.line('Rear wiper',[tuple(Vector(glazing(t,.14+.02*t,True))+Vector((.013,0,.005))) for t in g.seq(-.37,.30,24)],.008,g.black)
            parent(set(g.GROUP.objects)-before,'Tailgate_Hinge')
        else:
            for lo,hi in [(-.88,-.05),(-.18,.79)]:
                g.line('Wiper blade',[tuple(Vector(glazing(t,.07+.025*(hi-t)))+Vector((-.007,0,.006))) for t in g.seq(lo,hi,32)],.0065,g.black)
    for s,tag in SIDES:
        window_map = lambda x,z,d=0:(x,s*(glazing_width(x,z)+d),z)
        perimeter = top_edge(X_COWL,X_HATCH,BELT)+dense_path([(X_HATCH,BELT(X_HATCH)),(X_REAR_HEADER,ROOF(X_REAR_HEADER))])[1:-1]+top_edge(X_REAR_HEADER,X_HEADER,ROOF)+dense_path([(X_HEADER,ROOF(X_HEADER)),(X_COWL,BELT(X_COWL))])[1:-1]
        skin('Cant rail and quarter stamping '+tag,perimeter,[WINDOW],window_map,g.paint,.035,s==1)
        g.line('Window surround gasket '+tag,[window_map(x,z,.001) for x,z in WINDOW],.0105,g.black,True)
        g.line('Satin daylight moulding '+tag,[window_map(x,z,.007) for x,z in WINDOW],.0050,g.satin,True)
        def glass_domain(index):
            xl = [.263,1.14]
            xu = [.232,1.036]
            def post(i,sign):
                l,u=xl[i]+sign,xu[i]+sign
                return dense_path([(l,LOWER_WINDOW(l)),(u,UPPER_WINDOW(u))],.022)
            if index==0:
                b=post(0,-.039)
                return contour([(-.721,1.041),(-.632,1.164),(-.334,1.413),(-.195,1.480),(-.067,1.506),b[-1],b[0],(-.469,1.033)],.11)
            if index==1:
                a,b=post(0,.035),post(1,-.021)
                return a + top_edge(a[-1][0],b[-1][0],UPPER_WINDOW)[1:-1] + b[::-1] + top_edge(b[0][0],a[0][0],LOWER_WINDOW)[1:-1]
            a=post(1,.021)
            return contour([a[0],a[-1],(1.29,1.492),(1.53,1.432),(1.706,1.342),(1.776,1.266),(1.722,1.205),(1.51,1.152)],.16)
        for i,label in enumerate(['Front','Rear','Quarter']):
            path=glass_domain(i)
            ob=skin(label+' lateral glass '+tag,path,[],lambda x,z:window_map(x,z,-.004),g.glass,.048,s==1)
            seal=g.line(label+' lateral glass seal '+tag,[window_map(x,z,-.001) for x,z in path],.004,g.black,True)
            if i<2: parent([ob,seal],'Door_'+label+tag)
        for l,u,w in [(.263,.232,.046),(1.14,1.036,.028)]:
            rows=[]
            for v in g.seq(0,1,26):
                rows.append([window_map(l*(1-v)+u*v+d,LOWER_WINDOW(l+d)*(1-v)+UPPER_WINDOW(u+d)*v,-.006) for d in g.seq(-w,w,6)])
            g.grid('Gloss pillar applique '+tag,rows,g.dark)
        rail=[]
        base=[]
        for u in g.seq(.036,.972,86):
            v=(u-.036)/.936
            tip=max(.065,min(1,v/.075,(1-v)/.105))
            tip=tip*tip*(3-2*tip)
            x,y,z=roof(s*.893,u)
            lift=.013*sin(pi*v)**.66
            rail.append([(x,y+s*dy*tip,z+.001+(.88*dz+lift)*tip) for dy,dz in [(-.019,.002),(-.022,.011),(-.017,.023),(-.01,.027),(.012,.026),(.021,.019),(.022,.010),(.017,.004),(-.019,.002)]])
            base.append([(x,y+s*d*tip,z+.0005+.005*tip*h) for d,h in [(-.024,0),(-.021,1),(.021,1),(.024,0)]])
        g.grid('Longitudinal roof carrier '+tag,rail,g.satin)
        g.grid('Roof mounting strip '+tag,base,g.black)
        for u in [.088,.903]:
            center=roof(s*.893,u)
            g.box('Rack saddle '+tag,tuple(Vector(center)+Vector((0,0,.011))),(.16,.035,.024),g.black,.010)
        before=set(g.GROUP.objects)
        g.line('Mirror pedestal '+tag,[(-.695,s*.825,1.044),(-.667,s*.883,1.062),(-.642,s*.936,1.085)],.025,g.black,smooth=True)
        for name,pos,size,mat in [('Mirror undertray',(-.638,s*.974,1.096),(.108,.088,.042),g.black),('Mirror housing',(-.646,s*.973,1.112),(.104,.089,.043),g.paint),('Mirror glazing',(-.540,s*.973,1.107),(.006,.072,.034),g.chrome)]:
            ob=g.ellipse(name+' '+tag,pos,size,mat)
            for vert in ob.data.vertices:
                u=vert.co.y/size[1]*s
                vert.co.x+=.033*u
                vert.co.z+=.005*u
                vert.co.x*=1-.19*u*u
                if name=='Mirror housing' and vert.co.z<-.008:
                    vert.co.z=-.008+(vert.co.z+.008)*.35
        g.line('Mirror repeater '+tag,[(-.740,s*.975,1.097),(-.704,s*1.039,1.095),(-.642,s*1.060,1.092)],.0036,g.satin,smooth=True)
        bpy.context.view_layer.update()
        parent(set(g.GROUP.objects)-before,'Door_Front'+tag)

from fascia_revision import badge, face, nose

TAIL_X = Profile([(0,2.150),(.44,2.146),(.63,2.133),(.78,2.102),(.88,2.045),(.94,1.962),(1,REAR)])
TAIL_Y = Profile([(0,0),(.48,.478),(.68,.668),(.80,.776),(.88,.838),(.94,.866),(1,.888)])
TAIL_CURVE = Profile([(.212,.003),(.28,.009),(.36,.018),(.421,.030),(.455,.007),(.51,.020),(.56,.043),(.611,.047),(.64,.014),(.69,-.009),(.755,-.028),(.843,-.036),(.874,-.015),(.939,-.009),(1.07,-.025)])
TAIL_LAMP = contour([(.356,.895),(.429,.913),(.635,.923),(.757,.951),(.876,.979),(.991,.963),(.979,.911),
                     (.953,.865),(.878,.821),(.777,.807),(.683,.795),(.590,.804),(.419,.821)],.18)
TAIL_BAND = Profile([(0,.430),(.379,.425),(.517,.385),(.635,.365),(.75,.391),(.87,.409),(1,.315)])
TAIL_FOOT = Profile([(0,.211),(.433,.222),(.641,.216),(.799,.245),(.905,.268),(1,.292)])
def tail_point(a,z,d=0):
    a=max(0,min(1,a))
    angle=ProfileTurn(a)
    y=TAIL_Y(a)+(side_width(REAR,z)-.888)*a**3
    x=TAIL_X(a)+(1-a**4)*(TAIL_CURVE(z)+.021*exp(-((z-.570)/.15)**2))
    x-=.030*exp(-((a/.43)**6)-((z-.79)/.074)**4)
    return x+d*cos(angle),y+d*sin(angle),z

def build_tail():
    group('Exterior')
    def whole(a,z,d=0):
        x,y,h=tail_point(abs(a),z,d)
        return x,y if a>=0 else -y,h
    def band(a):return TAIL_BAND(abs(a))
    def foot(a):return TAIL_FOOT(abs(a))
    def shoulder(a):return BELT(REAR)+.003*(1-a*a)
    def section(lo,hi):
        return top_edge(-1,1,lo,.015)+dense_path([(1,lo(1)),(1,hi(1))])[1:-1]+top_edge(1,-1,hi,.015)+dense_path([(-1,hi(-1)),(-1,lo(-1))])[1:-1]
    holes=[[(s*a,z) for a,z in TAIL_LAMP] for s,tag in SIDES]
    outlet_holes=[[(s*(.664+.067*cos(t)),.284+.061*sin(t)) for t in g.seq(0,2*pi,55)[:-1]] for s,tag in SIDES]
    skin('Rear diffuser with exhaust recesses',section(foot,band),outlet_holes,whole,g.trim,.022)
    for hole in outlet_holes:
        pressed_edge('Outlet return',hole,whole,[(1,0),(.979,-.004),(.947,-.024)],g.black)
    hatch=contour([(-.748,1.16),(-.735,.967),(-.690,.810),(-.674,.739),(-.626,.674),(-.556,.625),(-.474,.610),
                   (.474,.610),(.556,.625),(.626,.674),(.674,.739),(.690,.810),(.735,.967),(.748,1.16)],.07)
    skin('Rear bumper stamping',section(band,shoulder),holes,whole,g.paint,.019,
         regions=[(hatch,'Tailgate skin',g.paint,g.GROUP)])
    parent([bpy.data.objects['Tailgate skin']],'Tailgate_Hinge')
    for s,tag in SIDES:
        fn=sided(tail_point,s)
        pressed_edge('Taillight perimeter '+tag,TAIL_LAMP,fn,[(1,0),(.995,-.005),(.959,-.010)],g.black)
        g.patch('Tail lamp '+tag,TAIL_LAMP,g.red,lambda a,z,d:fn(a,z,d-.006),bulge=.009)
        for offset,width in [(0,.009),(.014,.004)]:
            path=dense_path([(.408,.849),(.566,.850),(.685,.844),(.742,.851),(.830,.877),(.917,.925),(.970,.939)],.014)
            g.line('Tail light guide '+tag,[fn(a,z+offset,.006) for a,z in path],width,g.redled)
        seam=dense_path([(.744,1.086),(.735,.967),(.690,.81),(.674,.739),(.626,.674),(.556,.625),(.474,.610),(.04,.609),(0,.609)],.019)
        g.line('Hatch panel gap '+tag,[fn(a,z,.0015) for a,z in seam],.0028,g.black)
        reflector=contour([(.59,.489),(.763,.492),(.864,.512),(.852,.493),(.737,.472),(.623,.470)],.22)
        face('Rear bumper reflector '+tag,reflector,fn,.002,g.red)
    trim=contour([(-.57,.274),(-.512,.328),(-.401,.353),(.401,.353),(.512,.328),(.57,.274),(.472,.244),(-.472,.244)],.27)
    face('Tail satin skid plate',trim,whole,.006,g.satin)
    before=set(g.GROUP.objects)
    plate=contour([(-.252,.834),(.252,.834),(.252,.736),(-.252,.736)],.08)
    face('Rear registration plate support',plate,whole,.007,bpy.data.materials['Registration plate | blank'])
    pressed_edge('Rear registration surround',plate,whole,[(1,0),(1,.010),(.965,.010)],g.dark)
    badge('Hatch badge',lambda a,b,d:whole(.038*a,.945+.038*b,d+.003))
    parent(set(g.GROUP.objects)-before,'Tailgate_Hinge')
    g.grid('Upper tail return',[[tuple(Vector(whole(t,shoulder(t)))*(1-u)+Vector(glazing(t,0,True))*u) for t in g.seq(-1,1,88)] for u in g.seq(0,1,8)],g.paint)

def finish_material(mat,base=None,rough=None,metal=None,alpha=None,coat=None):
    p=mat.node_tree.nodes.get('Principled BSDF')
    for key,value in [('Base Color',(*base,1) if base else None),('Roughness',rough),('Metallic',metal),('Alpha',alpha),('Coat Weight',coat)]:
        if value is not None: p.inputs[key].default_value=value
    if base: mat.diffuse_color=(*base,alpha if alpha is not None else 1)

def rebuild():
    if Path(bpy.data.filepath).resolve() != ROOT/'BMW-X1-F48-LCI.blend':
        raise RuntimeError('Open the original BMW-X1-F48-LCI.blend as the input.')
    for name in ['Exterior','Front corner L']:
        for ob in list(bpy.data.collections[name].objects):
            if ob.type!='EMPTY' and not (ob.parent and ob.parent.name.startswith('Wheel_')):
                bpy.data.objects.remove(ob,do_unlink=True)
    finish_material(g.paint,(.100,.111,.13),.235,.76,coat=.75)
    finish_material(g.glass,(.014,.023,.027),.105,.12,.59,.55)
    finish_material(g.lens,(.035,.048,.055),.080,.10,.082,.20)
    finish_material(g.projector_glass,(.015,.035,.045),.085,.31,coat=.32)
    finish_material(g.trim,(.021,.023,.026),.39,.075)
    finish_material(g.led,(.88,.88,.71),.2,.12)
    g.led.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=.6
    import wheel_revision
    wheel_revision.wheels(parent)
    build_sides()
    build_greenhouse()
    group('Cabin')
    g.box('Rearview mirror housing',(-.431,0,1.34),(.047,.231,.067),g.black,.023,(0,-.12,.10))
    g.line('Interior mirror mount',[(-.48,0,1.404),(-.461,0,1.38),(-.431,0,1.349)],.012,g.black)
    g.box('Windscreen sensor cover',(-.457,0,1.417),(.114,.084,.030),g.trim,.012,(0,-.67,0))
    nose(face_point,sided,TOP,group,bonnet)
    build_tail()
    import json
    from mathutils import Matrix
    camera_config=json.loads((ROOT/'review/body-v2/front-camera.json').read_text())
    match=bpy.data.objects['Match | front-quarter']
    match.location=camera_config['eye']
    match.rotation_euler=Matrix([camera_config[k] for k in ['right','up','back']]).transposed().to_euler()
    match.data.lens=camera_config['lens_mm']
    match.data.shift_x,match.data.shift_y=camera_config['shift']
    scene=bpy.context.scene
    scene['body_revision']=2
    studio(scene)
    cam=aim(scene,'three-quarter')
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                space.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
                space.region_3d.view_location=(-.03,0,.78)
                space.region_3d.view_distance=5.95
                space.region_3d.view_perspective='PERSP'
                space.lens=49
                space.overlay.show_overlays=False
                space.shading.type='MATERIAL'
                space.shading.studio_light='studio.exr'
                space.shading.studiolight_rotate_z=.65
                space.shading.studiolight_background_alpha=0
                space.shading.use_scene_lights=True
                space.shading.use_scene_world=True
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT),compress=True)

if __name__=='__main__':
    rebuild()
