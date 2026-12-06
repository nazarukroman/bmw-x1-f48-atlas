def cushion(name,pos,size):
    x,y,z=pos; dx,dy,dz=size
    rows=[]
    for a in seq(-pi/2,pi/2,19):
        row=[]
        for t in seq(0,2*pi,48):
            def shaped(v,p): return math.copysign(abs(v)**p,v)
            row.append((x+dx*shaped(cos(a),.54)*shaped(cos(t),.56),y+dy*shaped(cos(a),.54)*shaped(sin(t),.56),z+dz*shaped(sin(a),.57)))
        rows.append(row)
    return grid(name,rows,leather)

def instrument_face(name,center,width,height,filename,mat):
    x,y,z=center
    corners=[(x,y+width/2,z-height/2),(x,y-width/2,z-height/2),(x,y-width/2,z+height/2),(x,y+width/2,z+height/2)]
    face=mesh(name,corners,[(0,1,2,3)],mat,False)
    uv=face.data.uv_layers.new(name='UVMap')
    for i,coord in enumerate([(1,0),(0,0),(0,1),(1,1)]): uv.data[i].uv=coord
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    image=bpy.data.images.load(str(BASE/'textures'/filename))
    image.pack()
    image.filepath='//textures/'+filename
    tex.image=image
    shader=mat.node_tree.nodes.get('Principled BSDF')
    mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Emission Color'])
    shader.inputs['Emission Strength'].default_value=.24

def cabin():
    collection('Cabin')
    box('Cabin floor',(.29,0,.378),(2.7,1.52,.074),carpet)
    for s,tag in SIDES:
        y=s*.39
        cushion('Front seat pan '+tag,(.16,y,.53),(.254,.222,.066))
        for sg in [-1,1]:
            cushion('Thigh bolster '+tag,(.12,y+sg*.18,.578),(.236,.057,.068))
            o=cushion('Upright bolster '+tag,(.395,y+sg*.17,.816),(.077,.055,.223))
        o=cushion('Seat back '+tag,(0,0,0),(.069,.193,.246))
        o.location=(.404,y,.813);o.rotation_euler.y=.17
        for h in [.69,.755,.825,.89]:
            line('Seat seam '+tag,[(.318+.13*(h-.69),y+q,h+.014*(abs(q)/.147)**2) for q in seq(-.147,.147,20)],.0025,black)
        for q in [-.065,.065]:line('Headrest stay '+tag,[(.45,y+q,1.011),(.46,y+q,1.13)],.007,chrome)
        cushion('Front headrest '+tag,(.468,y,1.132),(.06,.14,.082))
        for x,h in [(-.245,.88),(.789,.93)]:
            pos=(x,s*.76,h-.166)
            box('Door card '+tag,pos,(.89,.075,.41),leather,.034)
            line('Door trim spear '+tag,[(x-.38,s*.713,h-.006),(x-.23,s*.708,h+.016),(x+.34,s*.713,h+.030)],.009,satin,smooth=True)
            box('Arm rest '+tag,(x+.055,s*.701,h-.126),(.49,.088,.054),leather,.024)
            line('Door pull '+tag,[(x-.19,s*.704,h-.035),(x-.10,s*.69,h-.052),(x-.054,s*.695,h-.029)],.010,chrome,smooth=True)
        line('Front shoulder belt '+tag,[(.39,s*.731,1.29),(.405,s*.747,.84),(.37,s*.63,.495)],.014,trim)
    cushion('Rear bench',(1.133,0,.542),(.236,.703,.079))
    cushion('Rear backrest',(1.355,0,.785),(.075,.703,.226))
    for y in [-.441,0,.441]:
        cushion('Rear headrest',(1.39,y,1.057),(.058,.127,.070))
    box('Dashboard lower',(-.65,0,.827),(.31,1.52,.205),leather,.068)
    grid('Dashboard padded crash rail',[[(-.90+.53*u,y,.932+.043*sin(pi*u)-.048*abs(y/.78)**3+.051*exp(-((y+.41)/.246)**2)*sin(pi*u)) for y in seq(-.78,.78,56)] for u in seq(0,1,23)],leather)
    box('Instrument binnacle',(-.454,-.403,.918),(.108,.347,.140),black,.053)
    cluster=lambda a,b,d:(-.388+d,a,b)
    for cy in [-.482,-.333]:
        ring=[cluster(cy+.061*cos(t),.925+.060*sin(t),.002) for t in seq(0,2*pi,64)[:-1]]
        line('Dial bezel',ring,.003,satin,True)
        for t in seq(-.21*pi,1.21*pi,18):
            line('Dial graduation',[cluster(cy+r*cos(t),.925+r*sin(t),.004) for r in [.048,.054]],.0015,white)
        line('Instrument needle',[cluster(cy,.925,.006),cluster(cy-.039,.91,.006)],.002,red)
    instrument_face('Cluster dial print',(-.382,-.403,.924),.314,.124,'cluster-face.png',material('Dial silkscreen',(.02,.02,.02),.03,.36))
    wheelcenter=Vector((-.231,-.402,.899))
    def sw(a,b,off=0):
        return tuple(wheelcenter+Vector((off-.28*b,a,b)))
    line('Leather steering rim',[sw(.176*cos(a),.172*sin(a)) for a in seq(0,2*pi,88)[:-1]],.017,leather,True)
    for k,pts in enumerate([[(-.16,.024),(-.055,.012),(-.055,-.048),(-.151,-.032)],[(.16,.024),(.055,.012),(.055,-.048),(.151,-.032)],[(-.076,-.049),(-.046,-.156),(.042,-.156),(.077,-.046)]]):
        patch('Steering spoke '+str(k),pts,satin,lambda a,b,d:sw(a,b,.002+d),bulge=.003)
    ellipse('Airbag pad',tuple(wheelcenter+Vector((.004,0,-.015))),(.047,.089,.081),leather)
    roundel('Steering badge',tuple(wheelcenter+Vector((.050,0,.005))),.024,'X')
    for sg in [-1,1]:
        box('Steering controls',sw(sg*.113,-.008,.008),(.013,.065,.039),black,.007)
        for h in [-.01,.002,.014]: box('Switch toggle',sw(sg*.113,h,.018),(.003,.032,.003),trim,.001)
        line('Column stalk',[(-.319,-.40+sg*.075,.91),(-.329,-.4+sg*.168,.936)],.011,black)
    box('Infotainment surround',(-.605,.02,1.014),(.054,.268,.114),black,.009,(0,-.09,0))
    display=material('Display | dormant blue-black',(.014,.035,.052),.15,.22)
    box('Display active area',(-.575,.02,1.017),(.004,.238,.091),display,.002,(0,-.09,0))
    instrument_face('Navigation pixels',(-.569,.02,1.017),.231,.086,'display-map.png',material('Navigation pixels',(.1,.1,.1),.05,.31))
    line('Dash satin trim',[(-.474,y,.901+.022*abs(y)) for y in seq(-.18,.72,24)],.009,satin)
    for y in [-.658,-.077,.083,.655]:
        box('Air vent bezel',(-.471,y,.864),(.035,.148,.061),satin,.010)
        box('Air vent throat',(-.450,y,.864),(.012,.134,.050),black,.005)
        for h in [-.014,0,.014]: box('Vent vane',(-.440,y,.865+h),(.008,.127,.004),alloy,.002)
    box('Center control stack',(-.431,0,.765),(.11,.328,.115),dark,.018)
    for y in [-.125,.125]:
        lathe('Climate knob',[(0,.021),(.012,.022),(.014,.017),(.014,.001)],'X',(-.376,y,.75),satin,32)
    for y in seq(-.096,.096,7): box('Radio preset',(-.372,y,.789),(.009,.021,.009),black,.003)
    box('Centre tunnel',(.09,0,.56),(.90,.225,.162),leather,.047)
    box('Gloss shifter console',(-.018,0,.648),(.49,.202,.035),dark,.017)
    box('Console armrest',(.355,0,.683),(.296,.204,.083),leather,.039)
    for x in [-.34,-.23]:
        lathe('Cup holder lip',[(0,.047),(.003,.049),(.004,.042),(.001,.040)],'Z',(x,.018,.632),chrome,40)
    shoe=[(-.082,-.038),(-.09,.023),(-.048,.052),(.036,.038),(.068,.004),(.051,-.039)]
    patch('Selector surround',shoe,satin,lambda a,b,d:(a-.09,b-.025,.672+d))
    stem=ellipse('Selector black grip',(-.102,-.027,.721),(.046,.032,.067),dark)
    stem.rotation_euler.y=-.23
    line('Selector chrome spine',[(-.139,-.036,.69),(-.146,-.034,.748),(-.119,-.032,.776),(-.088,-.027,.782)],.005,satin,smooth=True)
    lathe('iDrive rotary dial',[(0,.035),(.013,.036),(.019,.031),(.020,.001)],'Z',(.132,.031,.667),satin,48)
    for y in [-.076,.077]:
        for x in [.015,.054,.093]:box('Console shortcut',(x,y,.672),(.029,.018,.007),black,.003)

def cargo_area():
    collection('Cargo')
    box('Luggage floor',(1.70,0,.601),(.72,1.21,.078),carpet,.027)
    for s,tag in SIDES:
        box('Cargo side liner '+tag,(1.68,s*.62,.78),(.62,.138,.38),carpet,.053)
        ellipse('Wheelhouse lining '+tag,(1.42,s*.576,.696),(.23,.131,.160),carpet)
        box('Luggage lamp '+tag,(1.85,s*.544,.925),(.042,.014,.025),led,.005)
        for x in [1.53,1.98]:
            line('Tie down eye '+tag,[(x-.018,s*.535,.645),(x-.012,s*.535,.668),(x+.015,s*.535,.668),(x+.019,s*.535,.645)],.004,steel)
    lathe('Retractable cargo blind',[(-.58,.032),(.58,.032)],'Y',(1.46,0,.966),trim,48)
    grid('Parcel blind', [[(x,y,.961-.012*(1-(y/.58)**2)) for y in seq(-.58,.58,24)] for x in seq(1.465,1.915,12)],carpet)
    box('Load sill',(2.035,0,.625),(.068,1.12,.038),trim,.012)
    box('Floor hatch pull',(1.973,0,.644),(.077,.118,.008),black,.003)

def powertrain():
    collection('Engine bay')
    box('Engine bay tray',(-1.49,0,.589),(1.05,1.44,.13),black,.049)
    for s,tag in SIDES:
        ellipse('Strut tower '+tag,(-1.30,s*.624,.754),(.177,.129,.080),paint)
        lathe('Tower cap '+tag,[(0,.068),(.018,.058),(.025,.01)],'Z',(-1.30,s*.623,.819),trim,40)
    box('Transverse engine cover',(-1.44,-.100,.762),(.487,.557,.142),trim,.064)
    box('Engine cover inlay',(-1.46,-.1,.835),(.115,.386,.016),alloy,.007)
    for y in seq(-.25,.061,12): box('Cover rib',(-1.46,y,.847),(.075,.010,.006),satin,.002)
    box('Air filter case',(-1.426,.382,.766),(.34,.252,.177),black,.030)
    for x in seq(-1.565,-1.29,11):box('Filter case rib',(x,.381,.852),(.012,.217,.014),trim,.005)
    for i in range(8):
        x=-1.77+i*.025
        lathe('Intake bellows',[(0,.049),(.008,.053),(.016,.049)],'X',(x,.29,.726),black,28)
    line('Intake hose',[(-1.91,.08,.702),(-1.81,.22,.73),(-1.69,.29,.726),(-1.56,.30,.731)],.047,trim,smooth=True)
    box('Coolant reservoir',(-1.658,-.527,.713),(.20,.146,.127),material('Reservoir polymer',(.49,.49,.43),0,.52),.041)
    lathe('Filler cap',[(0,.042),(.017,.041),(.021,.001)],'Z',(-1.656,-.527,.778),black,32)
    lathe('Washer cap',[(0,.035),(.009,.037),(.012,.001)],'Z',(-1.79,-.552,.762),blue,32)
    box('Battery cover',(-1.093,.377,.739),(.187,.262,.149),dark,.023)
    box('Positive terminal',(-1.09,.29,.821),(.050,.056,.031),red,.007)
    box('Bulkhead',(-.979,0,.814),(.076,1.42,.124),trim,.025)
    box('Radiator crossmember',(-1.986,0,.69),(.081,1.38,.105),trim,.024)
    for s,tag in SIDES:
        line('Coolant line '+tag,[(-1.10,s*.46,.745),(-1.23,s*.50,.73),(-1.56,s*.49,.712),(-1.83,s*.411,.659)],.014,black,smooth=True)

def underside():
    collection('Underfloor')
    box('Floor pan',(0,0,.337),(3.46,1.48,.078),trim,.037)
    for s,tag in SIDES:
        box('Longitudinal rail '+tag,(.12,s*.572,.301),(2.36,.108,.081),paint,.025)
        for x in [-.78,-.18,.46,.90]:box('Pressed floor rib '+tag,(x,s*.37,.292),(.043,.41,.025),alloy,.012)
    box('Engine splash panel',(-1.46,0,.285),(.88,1.19,.045),black,.019)
    box('Heat shield',(.42,.048,.29),(2.22,.39,.029),satin,.012)
    collection('Exhaust')
    line('Front pipe illustrative',[(-1.43,-.09,.447),(-1.12,-.12,.33),(-.69,-.10,.257),(-.23,-.063,.246),(.63,-.073,.243),(1.28,-.167,.265),(1.65,-.18,.281)],.030,steel,smooth=True)
    shell=[]
    for y,fac in [(-.52,.72),(-.514,.87),(-.498,.97),(-.47,1),(-.36,1),(-.18,1),(0,1),(.18,1),(.36,1),(.47,1),(.498,.97),(.514,.87),(.52,.72)]:
        row=[]
        for a in seq(0,2*pi,64):
            shape=lambda v:math.copysign(abs(v)**.70,v)
            row.append((1.772+fac*.141*shape(cos(a)),y,.307+fac*.106*shape(sin(a))))
        shell.append(row)
    grid('Pressed rear silencer shell',shell,steel)
    for ring in [shell[0],shell[-1]]:
        mesh('Silencer end plate',ring[:-1],[tuple(range(len(ring)-1))],steel,False)
        line('Rolled end seam',ring[:-1],.0045,satin,True)
    for y in [-.43,-.32,.32,.43]:
        line('Silencer pressing',[(1.758,y+.012,.407),(1.876,y,.378),(1.902,y,.324),(1.88,y,.242),(1.77,y-.009,.209)],.005,satin,smooth=True)
    for s,tag in SIDES:
        line('Outlet elbow '+tag,[(1.777,s*.477,.305),(1.78,s*.594,.286),(1.857,s*.649,.276),(2.075,s*.649,.278)],.037,steel,smooth=True)
        lathe('Round outlet '+tag,[(-.15,.048),(-.04,.052),(.005,.053),(.012,.050),(.010,.045),(-.14,.041)],'X',(2.178,s*.649,.284),chrome,72)
        lathe('Soot sleeve '+tag,[(-.119,.041),(-.012,.045)],'X',(2.178,s*.649,.284),black,64)
    for s,tag in SIDES:
        lathe('Outlet bore shadow '+tag,[(0,.0001),(0,.040)],'X',(2.054,s*.649,.284),black,56)
    box('Valve actuator housing',(2.051,.694,.329),(.075,.063,.056),black,.014)
    center=(2.105,.649,.284)
    butterfly=lathe('Butterfly disc',[(0,.0001),(0,.041),(.002,.042),(.004,.040),(.004,.0001)],'X',center,steel,72)
    pin=line('Spindle',[(center[0],center[1]-.051,center[2]),(center[0],center[1]+.051,center[2])],.0035,chrome)
    flap=pivot('ExhaustFlap_Right',center,[butterfly,pin])
    flap['axis']='Blender local Y / glTF local -Z; demonstration only'
    flap['closed_degrees']=0.0
    flap['open_degrees']=82.0
    for frame,angle in [(1,0),(48,82)]:
        flap.rotation_euler.y=math.radians(angle)
        flap.keyframe_insert(data_path='rotation_euler',index=1,frame=frame)
    SCENE.timeline_markers.new('Demo | Closed',frame=1)
    SCENE.timeline_markers.new('Demo | Open',frame=48)
    SCENE.frame_end=48
    SCENE.frame_set(1)

cabin()
cargo_area()
powertrain()
underside()
