FRONT=-2.2001
REAR=2.2058
AXLES=(-1.355,1.315)
HUB=.340
SIDES=[(-1,'L'),(1,'R')]

def end_width(x):
    return interp(x,[(-2,.823),(-1.70,.878),(-1.35,.907),(-.90,.891),(0,.882),(.93,.895),(1.36,.91),(1.85,.897),(2.1,.856)])

def shoulder(x):
    return interp(x,[(-2,.815),(-1.73,.89),(-1.25,.944),(-.82,.987),(-.32,1.013),(.7,1.052),(1.5,1.085),(2.1,1.068)])

def side_y(x,z):
    ridge=shoulder(x)
    return end_width(x)+interp(z-ridge,[(-1,-.077),(-.71,-.054),(-.54,-.015),(-.39,-.020),(-.26,-.012),(-.12,.000),(-.063,-.004),(0,-.036),(.1,-.052)])

def bottom(x):
    z=.277
    for a in AXLES:
        d=abs(x-a)
        if d<.397:
            z=max(z,HUB+sqrt(max(0,.397**2-d*d)))
    return z

def front(y,z):
    u=min(.999,abs(y)/side_y(-1.98,z))
    curve=.236*(1-sqrt(1-u*u))
    recess=.024*exp(-((abs(y)-.59)/.16)**2-((z-.44)/.14)**2)
    return FRONT+curve+recess+interp(z,[(.23,.085),(.30,.032),(.43,0),(.54,.008),(.65,.036),(.77,.050),(.90,.085)])

def rear(y,z):
    u=min(.999,abs(y)/side_y(2.04,z))
    return REAR-.151*(1-sqrt(1-u*u))-interp(z,[(.22,.08),(.34,.015),(.52,0),(.65,.021),(.91,.050),(1.10,.077)])

def end_x(which,z):
    x=-1.94 if which=='front' else 2.01
    for _ in range(4):
        y=side_y(x,z)
        x=(front if which=='front' else rear)(y,z)
    return x

def deckpoint(x,t):
    z=shoulder(x)
    return (x,t*side_y(x,z),z+.055*(1-t*t)+.017*exp(-((abs(t)-.67)/.11)**2))

def bonnet_edge(t):
    x=-2.1
    for _ in range(5):
        _,y,z=deckpoint(x,t)
        x=front(y,z)
    return x

def hull():
    collection('Exterior')
    for s,tag in SIDES:
        spans=[('Front fender',-2,-.799),('Front door',-.799,.305),('Rear door',.305,1.094),('Quarter panel',1.094,2.07)]
        for name,a,b in spans:
            target='Front corner L' if tag=='L' and name=='Front fender' else 'Exterior'
            global GROUP
            GROUP=bpy.data.collections.get(target) or collection(target)
            xx=set(seq(a,b,48))
            for axle in AXLES:
                xx.update(axle+.397*cos(t) for t in seq(0,pi,70) if a<axle+.397*cos(t)<b)
                for d in [-.3971,.3971]:
                    if a<axle+d<b: xx.add(axle+d)
            rows=[]
            for x in sorted(xx):
                z0,z1=bottom(x),shoulder(x)
                row=[]
                for f in seq(0,1,28):
                    z=z0+(z1-z0)*f
                    xx1=x
                    if a==-2: xx1+=(end_x('front',z)-a)*max(0,1-(x-a)/.24)**2
                    if b==2.07: xx1+=(end_x('rear',z)-b)*max(0,1-(b-x)/.24)**2
                    row.append((xx1,s*side_y(xx1,z),z))
                rows.append(row)
            grid(name+' '+tag,rows,paint,s==1)
        for axle,label in zip(AXLES,['Front','Rear']):
            GROUP=bpy.data.collections['Front corner L' if tag=='L' and label=='Front' else 'Exterior']
            rows=[]
            for t in seq(-.16,pi+.16,78):
                row=[]
                for rad,inset in [(.40,-.013),(.391,.004),(.378,.007),(.368,.002),(.365,-.026),(.365,-.15)]:
                    x=axle+rad*cos(t); z=HUB+rad*sin(t)
                    row.append((x,s*(side_y(x,z)+inset),z))
                rows.append(row)
            grid(label+' arch return '+tag,rows,trim)
        GROUP=bpy.data.collections['Exterior']
        for axle in AXLES:
            lining=[]
            for t in seq(-.13,pi+.13,66):
                row=[]
                for y in seq(.54,.857,12):
                    radius=.365+.010*sin((y-.54)/.317*pi)
                    row.append((axle+radius*cos(t),s*y,HUB+radius*sin(t)))
                lining.append(row)
            grid('Wheelhouse lining '+tag,lining,trim)
        grid('xLine rocker '+tag,[[(x,s*(side_y(x,.29)+d),z) for d,z in [(-.015,.327),(.004,.316),(.010,.284),(-.012,.261),(-.065,.252)]] for x in seq(-.96,.92,30)],trim)
        line('Satin sill '+tag,[(x,s*(side_y(x,.29)+.012),.278+.024*sin(pi*(x+.92)/1.80)**.7) for x in seq(-.92,.879,36)],.014,satin)
        for x1,z1,lower in [(-.797,shoulder(-.797),-.77),(.305,shoulder(.305),.286),(1.095,shoulder(1.095),.915)]:
            pts=[(x1,z1),(x1+.008,.85),((x1+lower)/2,.59),(lower,.397),(lower-.018,.34)]
            if x1>1: pts=[(1.16,z1),(1.15,.90),(1.07,.79),(.998,.72),(.928,.55),(.899,.37)]
            line('Panel gap '+tag,[(x,s*(side_y(x,z)+.002),z) for (a,h),(b,j) in zip(pts,pts[1:]) for t in seq(0,.999,12) for x,z in [(a+(b-a)*t,h+(j-h)*t)]],.0034,black)
        for x in [.10,.997]:
            z=shoulder(x)-.104
            ellipse('Handle recess '+tag,(x,s*side_y(x,z),z),(.091,.010,.025),dark)
            ellipse('Painted pull '+tag,(x-.004,s*(side_y(x,z)+.001),z+.007),(.086,.013,.014),paint)
    GROUP=bpy.data.collections['Exterior']
    for name,t0,t1 in [('Bonnet',-.77,.77),('Bonnet shoulder R',.775,1),('Bonnet shoulder L',-1,-.775)]:
        if name.endswith('L'): GROUP=bpy.data.collections['Front corner L']
        grid(name,[[deckpoint(x,t) for t in seq(t0,t1,32) for x in [bonnet_edge(t)+(cowl(t)-bonnet_edge(t))*u]] for u in seq(0,1,32)],paint)
        GROUP=bpy.data.collections['Exterior']
    for label,fn,top in [('Front',front,.82),('Rear',rear,1.075)]:
        rows=[]
        for t in seq(-1,1,90):
            ztop=deckpoint(bonnet_edge(t),t)[2] if label=='Front' else 1.083+.021*(1-t*t)
            row=[]
            for v in seq(0,1,34):
                z=.259+(ztop-.259)*v
                x=end_x(label.lower(),z)
                y=t*side_y(x,z)
                row.append((fn(y,z),y,z))
            rows.append(row)
        if label=='Rear':
            split=13
            grid('Rear bumper skin',[r[:split+1] for r in rows],paint)
            grid('Tailgate skin',[r[split:] for r in rows[7:-7]],paint)
            grid('Rear quarter return L',[r[split:] for r in rows[:8]],paint)
            grid('Rear quarter return R',[r[split:] for r in rows[-8:]],paint)
        else:
            grid('Front bumper skin',rows,paint,True)
    upper_body()

def cowl(t):
    return -.91+.125*abs(t)**2

def pane_y(x,z):
    return .857-.235*(z-shoulder(x))-.028*((x-.47)/1.7)**2

def upper_body():
    global GROUP
    roofline=[(-.37,1.455),(-.24,1.502),(.01,1.543),(.41,1.556),(1.04,1.554),(1.49,1.533),(1.72,1.486)]
    windows=[('Front',[(-.747,1.010),(-.648,1.158),(-.33,1.422),(-.17,1.481),(.235,1.503),(.26,1.042)]),('Rear',[(.315,1.043),(.288,1.505),(.95,1.501),(1.045,1.477),(1.11,1.102),(.97,1.077)]),('Quarter',[(1.157,1.112),(1.076,1.473),(1.393,1.448),(1.595,1.370),(1.72,1.274),(1.674,1.215),(1.45,1.143)])]
    for s,tag in SIDES:
        mp=lambda x,z,d:(x,s*(pane_y(x,z)+d),z)
        rails=[
            [(-.807,.982),(-.720,1.158),(-.38,1.438),(-.235,1.519),(-.145,1.515),(-.313,1.439),(-.641,1.159),(-.752,1.002)],
            [(-.29,1.481),(-.235,1.519),(.03,1.552),(1.09,1.548),(1.47,1.517),(1.74,1.443),(1.68,1.369),(1.42,1.463),(1.04,1.515),(.04,1.516)],
            [(1.40,1.465),(1.736,1.453),(2.019,1.158),(2.072,1.046),(1.25,1.051),(1.02,1.061),(1.46,1.13),(1.73,1.229),(1.745,1.289),(1.65,1.374)],
            [(-.80,.97),(1.99,1.043),(1.45,1.128),(1.03,1.064),(.10,1.014),(-.75,1.014)]
        ]
        for n,rail in enumerate(rails): patch('Pillar stamping '+tag+str(n),rail,paint,mp)
        for x0,x1,xt,zt in [(.228,.324,.271,1.512),(1.102,1.159,1.04,1.494)]:
            patch('Pillar applique '+tag,[(x0,1.043),(x1,1.048),(xt+.035,zt),(xt-.036,zt)],black,mp)
        surround=[(-.767,1.009),(-.66,1.173),(-.328,1.451),(-.17,1.49),(.03,1.518),(1.04,1.518),(1.426,1.467),(1.648,1.376),(1.756,1.272),(1.7,1.204),(1.44,1.126),(1.02,1.064),(.10,1.014)]
        line('Daylight moulding '+tag,[mp(a,b,.004) for a,b in rounded(surround,.12,5)],.008,satin,True)
        for name,points in windows:
            patch(name+' lateral glass '+tag,points,glass,lambda x,z,d:mp(x,z,.014+d),black,.005,.003)
        line('Roof carrier '+tag,[(x,s*(.645-.025*((x-.6)/1.2)**2),z+.016) for x,z in roofline],.018,satin,smooth=True)
        for x in [-.26,1.52]:
            box('Roof carrier foot '+tag,(x,s*.63,interp(x,roofline)+.022),(.14,.048,.034),black)
        line('Mirror pedestal '+tag,[(-.686,s*.817,1.042),(-.654,s*.924,1.067)],.029,black)
        ellipse('Mirror housing '+tag,(-.649,s*.956,1.095),(.113,.091,.055),paint)
        ellipse('Mirror glazing '+tag,(-.552,s*.958,1.094),(.011,.075,.043),chrome)
        line('Mirror repeater '+tag,[(-.73,s*.982,1.086),(-.692,s*1.028,1.081),(-.624,s*1.043,1.081)],.0045,led,smooth=True)
    def screen(t,v):
        a=cowl(t); b=-.31+.067*t*t
        x=a+(b-a)*v-.014*(1-t*t)*sin(pi*v)
        z=deckpoint(a,t)[2]+.012
        top=1.539-.051*t*t
        return (x,t*(.836-.100*v),z+(top-z)*v+.013*(1-t*t)*sin(pi*v))
    def backlight(t,v):
        return (2.126-.087*t*t+(-.425+.040*t*t)*v,t*(.815-.098*v),1.096+.406*v+.034*(1-t*t))
    for name,func in [('Windshield',screen),('Tailgate glass',backlight)]:
        grid(name,[[func(t,v) for t in seq(-1,1,42)] for v in seq(0,1,24)],glass)
        for v in [0,1]: line(name+' transverse seal',[func(t,v) for t in seq(-1,1,40)],.012,black)
        for t in [-1,1]: line(name+' edge',[func(t,v) for v in seq(0,1,24)],.020,paint)
    def roof(t,u):
        a=screen(t,1); b=backlight(t,1)
        return (a[0]+(b[0]-a[0])*u,t*(.735-.013*u),a[2]*(1-u)+b[2]*u+(.046-.012*t*t)*sin(pi*u)**.71)
    grid('Stamped roof',[[roof(t,u) for t in seq(-1,1,42)] for u in seq(0,1,44)],paint)
    grid('Panoramic roof',[[tuple(Vector(roof(t,u))+Vector((0,0,.004))) for t in seq(-.82,.82,32)] for u in seq(.11,.86,32)],glass)
    line('Roof glass divider',[tuple(Vector(roof(t,.51))+Vector((0,0,.006))) for t in seq(-.82,.82,32)],.009,black)
    for t in [-.49,.44]:
        line('Wiper blade',[tuple(Vector(screen(q,.09+.013*cos(q*pi)))+Vector((-.006,0,.011))) for q in seq(t-.41,t+.40,18)],.008,black)
    grid('Tail spoiler',[[tuple(Vector(backlight(t,1))+Vector((.085*u,0,.018+.022*sin(pi*u)))) for t in seq(-1,1,40)] for u in seq(0,1,8)],paint)
    line('Rear wiper',[(2.104,-.25,1.17),(2.10,-.155,1.181),(2.10,.21,1.192)],.009,black)
