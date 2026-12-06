def roundel(name,center,r,axis,sign=1):
    lathe(name+' base',[(0,r*.98),(.002*sign,r),(.003*sign,r*.72),(.003*sign,.001)],axis,center,black,48)
    def pt(t,rho,off):
        a=rho*cos(t); b=rho*sin(t); x,y,z=center
        if axis=='Y': return (x+a,y+sign*off,z+b)
        if axis=='X': return (x+sign*off,y+a,z+b)
        return (x+a,y+b,z+sign*off)
    for k in range(4):
        mesh(name+' quadrant',[pt(k*pi/2,0,.004)]+[pt(t,r*.68,.004) for t in seq(k*pi/2,(k+1)*pi/2,12)],[tuple(range(14))],blue if k%2 else white)
    line(name+' bright ring',[pt(t,r,.003) for t in seq(0,2*pi,48)[:-1]],.0016,chrome,True)

def wheel(axle,s,tag):
    global GROUP
    front_axle=axle==AXLES[0]
    label=('Front' if front_axle else 'Rear')+tag
    groupname='Front corner L' if label=='FrontL' else 'Exterior'
    GROUP=bpy.data.collections[groupname]
    before=set(GROUP.objects)
    half_track=.7805 if front_axle else .781
    center=(axle,s*half_track,HUB)
    radial=lambda u,r,a:(axle+r*cos(a),s*(half_track+u),HUB+r*sin(a))
    tyre=[(-.087,.22),(-.109,.237),(-.114,.274),(-.111,.300),(-.094,.324),(-.074,.337),(-.054,.339),(.054,.339),(.074,.337),(.094,.324),(.111,.300),(.114,.274),(.109,.237),(.087,.22),(-.087,.22)]
    lathe(label+' tyre carcass',[(u*s,r) for u,r in tyre],'Y',center,rubber,112)
    for r in [.236,.245,.294,.301]:
        line(label+' bead',[radial(.1115 if r<.25 else .112,r,t) for t in seq(0,2*pi,96)[:-1]],.00145,tread,True)
    verts=[];faces=[]
    for k in range(85):
        for j in range(5):
            u0=-.083+j*.034
            u1=u0+.030
            a=k*2*pi/85+(.013 if j%2 else 0)
            def track(u):
                return .340-.010*(abs(u)/.086)**3
            start=len(verts)
            for u,d in [(u0,.008),(u0+.007,.002),(u1,.016),(u1,.056),(u1-.008,.063),(u0,.047)]:
                verts.append(radial(u,track(u),a+d))
            faces.append(tuple(start+n for n in range(6)))
    mesh(label+' five tread tracks',verts,faces,tread,False)
    lathe(label+' rim barrel',[(s*u,r) for u,r in [(-.082,.226),(-.082,.207),(.075,.207),(.104,.213),(.114,.226),(.113,.234),(.101,.238),(.097,.226),(-.082,.226)]],'Y',center,alloy)
    lathe(label+' diamond cut rim',[(s*.109,.219),(s*.115,.224),(s*.115,.231),(s*.11,.234)],'Y',center,chrome)
    lathe(label+' vented rotor',[(s*.050,.04),(s*.051,.155),(s*.044,.161),(s*.038,.158),(s*.038,.04)],'Y',center,satin)
    for r in [.132,.143,.152]:
        line(label+' rotor scoring',[radial(.052,r,t) for t in seq(0,2*pi,72)[:-1]],.0011,alloy,True)
    box(label+' caliper',(axle-.127,s*.838,HUB+.050),(.061,.054,.134),satin,.017,(0,.25,0))
    scale=.230/241
    stations=[(38,9,25),(53,5.4,21),(66,6.1,17),(100,6.4,17),(120,7.1,18),(132,10,22),(143,17,31),(162,35,51),(183,56,73),(205,77,94),(218,90,102)]
    def face_depth(r): return .098+.015*(r/.225)**1.5-.016*exp(-((r-.065)/.049)**2)
    for k in range(5):
        angle=pi/2+k*2*pi/5
        def spoke_point(r,t,u):
            return (axle+r*cos(angle)-t*sin(angle),s*(half_track+u),HUB+r*sin(angle)+t*cos(angle))
        for q in [-1,1]:
            flanks=[]; crowns=[]
            for radius,inner,outer in stations:
                r=radius*scale
                for_rows=[(inner-2,-.024),(inner-2,-.006),(inner,.001),(outer,.001),(outer+3,-.007),(outer+6,-.027)]
                flanks.append([spoke_point(r,q*t*scale,face_depth(r)+h) for t,h in for_rows])
                crowns.append([spoke_point(r,q*t*scale,face_depth(r)+.0025) for t in [inner+.5,outer-.8]])
            grid(label+' sculpted fork',flanks,alloy)
            grid(label+' turned face',crowns,satin)
        bolt_angle=angle+pi/5
        hole=radial(.100,.051,bolt_angle)
        lathe(label+' lug counterbore',[(s*.003,.0165),(s*.002,.017),(s*.005,.013),(s*.004,.010),(s*.004,.0001)],'Y',hole,black,28)
        lathe(label+' hex bolt',[(s*.005,.009),(s*.008,.009),(s*.009,.007),(s*.009,.0001)],'Y',hole,satin,6)
        recess=radial(.093,.058,angle)
        lathe(label+' fork dimple',[(0,.006),(s*.003,.0055),(s*.003,.0001)],'Y',recess,black,20)
    lathe(label+' hub casting',[(s*.067,.068),(s*.087,.064),(s*.099,.048),(s*.101,.026),(s*.101,.001)],'Y',center,satin)
    roundel(label+' cap',radial(.102,0,0),.0255,'Y',s)
    stem=radial(.100,.198,-pi/2)
    lathe(label+' inflation valve',[(0,.006),(s*.011,.006),(s*.012,.003)],'Y',stem,black,16)
    wheelroot=pivot('Wheel_'+label,center,set(GROUP.objects)-before)
    wheelroot['axis']='Blender Y / glTF Z'
    wheelroot['identification']='Five Y spokes, catalogue style provisional'

def wrap_face(a,z,d,side,end):
    func=front if end=='front' else rear
    sign=-1 if end=='front' else 1
    seam=end_x(end,z)
    width=side_y(seam,z)
    if a<=.825:
        y=a if a<=.745 else .745+(width-.745)*(a-.745)/.080
        x=func(y,z)
        turn=.92*max(0,(a-.745)/.08)
    else:
        x=seam-sign*(a-.825)*4.8
        y=side_y(x,z)
        turn=1
    angle=turn*pi/2
    outer=min(.899 if end=='rear' else .9104,y+d*sin(angle))
    return (x+sign*d*cos(angle),side*outer,z)

def nose():
    global GROUP
    for side,tag in SIDES:
        GROUP=bpy.data.collections['Exterior']
        fm=lambda a,z,d:(front(a,z)-d-.010,side*a,z)
        kidney=[(.018,.766),(.055,.818),(.175,.842),(.343,.831),(.437,.802),(.449,.754),(.409,.631),(.345,.585),(.118,.572),(.046,.601),(.022,.653)]
        patch('Kidney aperture '+tag,kidney,black,fm,chrome,.016)
        for a in seq(.064,.401,8):
            low=interp(a,[(.04,.625),(.12,.586),(.31,.598),(.36,.612),(.405,.66)])
            high=interp(a,[(.04,.789),(.14,.826),(.31,.82),(.405,.80)])
            line('Kidney blade '+tag,[fm(a-.003,low,.012),fm(a+.002,low+.046,.023),fm(a+.011,high-.035,.020),fm(a+.014,high,.013)],.009,satin,smooth=True)
        vent=[(.48,.497),(.58,.552),(.83,.595),(.848,.552),(.803,.397),(.667,.369),(.516,.397)]
        patch('Side intake '+tag,vent,black,fm,trim,.009)
        for z in [.425,.453,.479]:
            line('Air curtain fin '+tag,[fm(a,z+.026*(a-.54),.009) for a in seq(.555,.793,12)],.006,dark)
        line('Air curtain blade '+tag,[fm(.516,.422,.019),fm(.60,.398,.016),fm(.768,.414,.021),fm(.811,.457,.012)],.012,satin)
        GROUP=bpy.data.collections['Front corner L' if tag=='L' else 'Exterior']
        shape=[(.448,.748),(.468,.795),(.591,.813),(.749,.84),(.852,.884),(.865,.858),(.853,.787),(.812,.723),(.746,.702),(.566,.696),(.482,.712)]
        def optic(a,z,d):
            z-=.041*max(0,(a-.748)/.117)
            return wrap_face(a,z,.012+d,side,'front')
        patch('Headlamp cavity '+tag,shape,dark,optic,black,.012,.009)
        for k,(mid,w,h) in enumerate([(.553,.066,.055),(.724,.082,.063)]):
            z=.757 if k==0 else .776
            outline=[(mid-w*.97,z+h*.36),(mid-w*.75,z-h*.28),(mid-w*.44,z-h*.54),(mid+w*.55,z-h*.54),(mid+w*.95,z-h*.06),(mid+w*.80,z+h*.41)]
            reflector=[(mid-w*.97,z+h*.62),(mid-w*.68,z+h*.84),(mid+w*.72,z+h*.73),(mid+w*.97,z+h*.15),(mid+w*.62,z-h*.70),(mid-w*.58,z-h*.83)]
            patch('Projector reflector '+tag,reflector,alloy,lambda a,b,d:optic(a,b,d+.010),chrome,.002)
            for n in range(16):
                q=mid-w*.79+n*w*.10
                line('Projector flute '+tag,[optic(q,z-.006,.017),optic(q+.006,z-.021,.022)],.0013,chrome)
            line('LCI hexagonal light guide '+tag,[optic(a,b,.025) for a,b in outline],.0054,led)
            for width,offset,finish in [(.043,.012,chrome),(.036,.018,dark),(.029,.022,alloy)]:
                ring_profile=[(mid+width*cos(v),z+.008+width*.63*sin(v)) for v in seq(0,2*pi,36)[:-1]]
                patch('Projector barrel '+tag,ring_profile,finish,lambda a,b,d:optic(a,b,offset+d),bulge=.003)
            ring=[optic(mid+.035*cos(v),z+.024*sin(v),.019) for v in seq(0,2*pi,48)[:-1]]
            line('Projector bezel '+tag,ring,.0035,chrome,True)
            patch('Projector lens '+tag,[(mid+.031*cos(v),z+.020*sin(v)) for v in seq(0,2*pi,24)[:-1]],projector_glass,lambda a,b,d:optic(a,b,.027+d),bulge=.013)
        for a,z in [(.505,.783),(.663,.806),(.785,.829)]:
            line('Optical shield '+tag,[optic(a-.019,z-.008,.023),optic(a-.009,z+.002,.026),optic(a+.023,z+.005,.025)],.003,chrome)
        line('Lamp lower bright trim '+tag,[optic(a,z,.014) for a,z in [(.482,.719),(.564,.701),(.734,.711),(.792,.729),(.825,.758)]],.004,satin)
        line('Headlamp eyebrow '+tag,[optic(a,z,.021) for a,z in [(.469,.795),(.602,.813),(.752,.837),(.845,.873)]],.006,satin)
        patch('Lamp outer lens '+tag,shape,lens,lambda a,z,d:optic(a,z,.032+d),bulge=.007)
    GROUP=bpy.data.collections['Exterior']
    fm=lambda a,z,d:(front(a,z)-.013-d,a,z)
    patch('Lower air dam',[(-.51,.345),(-.427,.451),(-.296,.476),(.296,.476),(.427,.451),(.51,.345),(.445,.295),(-.445,.295)],black,fm,trim,.012)
    for z in [.337,.363,.391,.420]:
        line('Radiator screen',[fm(y,z,.007) for y in seq(-.417,.417,40)],.0045,dark)
    for y in seq(-.40,.40,26):
        line('Radiator uprights',[fm(y,.329,.005),fm(y,.424,.005)],.0028,trim)
    patch('Front skid insert',[(-.59,.302),(-.453,.337),(.453,.337),(.59,.302),(.51,.266),(-.51,.266)],satin,lambda a,z,d:fm(a,z,d+.011))
    patch('Front plate carrier',[(-.262,.558),(.262,.558),(.262,.452),(-.262,.452)],dark,fm)
    roundel('Bonnet badge',(bonnet_edge(0)+.057,0,deckpoint(bonnet_edge(0)+.057,0)[2]+.006),.038,'Z')

def tail():
    global GROUP
    GROUP=bpy.data.collections['Exterior']
    for s,tag in SIDES:
        rm=lambda a,z,d:(rear(a,z)+.011+d,s*a,z)
        lamp=[(.382,.900),(.469,.914),(.70,.927),(.82,.967),(.865,.955),(.86,.846),(.793,.798),(.695,.790),(.432,.813)]
        def tailmap(a,z,d):
            return wrap_face(a,z,.015+d,s,'rear')
        patch('Tail lamp '+tag,lamp,red,tailmap,black,.008,.008)
        guide=[(.419,.841),(.647,.828),(.736,.837),(.791,.856),(.838,.932)]
        line('Tail light L guide '+tag,[tailmap(a+(b-a)*t,z+(h-z)*t,.018) for (a,z),(b,h) in zip(guide,guide[1:]) for t in seq(0,1,14)],.011,redled)
        line('Tailgate shut line '+tag,[rm(.716,.904,.010),rm(.729,.742,.010),rm(.71,.65,.010),rm(.62,.576,.010),rm(.02,.564,.01)],.004,black,smooth=True)
        patch('Rear reflector '+tag,[(.635,.50),(.819,.525),(.801,.494),(.664,.474)],red,rm)
    rm=lambda a,z,d:(rear(a,z)+.013+d,a,z)
    patch('Rear valance',[(-.85,.396),(-.68,.44),(-.43,.411),(.43,.411),(.68,.44),(.85,.396),(.80,.27),(.53,.243),(-.53,.243),(-.80,.27)],trim,rm)
    patch('Rear skid insert',[(-.55,.317),(-.45,.372),(.45,.372),(.55,.317),(.49,.265),(-.49,.265)],satin,lambda a,z,d:rm(a,z,d+.011))
    patch('Hatch number plate recess',[(-.29,.87),(.29,.87),(.257,.733),(-.257,.733)],dark,rm)
    roundel('Hatch badge',(rear(0,.945)+.005,0,.945),.039,'X')
    for a in [-.75,-.38,.38,.75]:
        line('Parking sensor',[rm(a+.011*cos(t),.546+.011*sin(t),.001) for t in seq(0,2*pi,24)[:-1]],.0018,trim,True)
for axle in AXLES:
    for s,tag in SIDES: wheel(axle,s,tag)
nose()
tail()
