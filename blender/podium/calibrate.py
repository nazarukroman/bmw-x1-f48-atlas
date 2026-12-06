import json
import sys
from scipy.spatial import ConvexHull
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares

ROOT = Path(__file__).resolve().parent
POINTS = {
    'front axle':(-1.355,-.890,.340), 'rear axle':(1.315,-.890,.340),
    'front contact':(-1.355,-.781,.002), 'rear contact':(1.315,-.781,.002),
    'front badge':(-2.090,0,.877), 'rear badge':(2.1797,0,1.055),
    'grille':(-2.112,-.424,.708), 'light end':(-1.580,-.858,.885),
    'light inside':(-2.078,-.445,.734), 'cowl':(-.877,-.722,1.054), 'roof glass':(-.230,-.611,1.4655),
    'mirror':(-.565,-1.022,1.15), 'rear handle':(.987,-.882,1.035),
    'tail inside':(2.141,-.335,.992), 'tail tip':(1.705,-.814,1.055),
    'outlet':(2.185,-.555,.316), 'roof fin':(1.475,0,1.59461),
}
VIEWS = {
    'front-quarter': (1, -138, {
        'front axle':(327,277), 'rear axle':(503,252), 'front badge':(165,205), 'mirror':(402,168),
        'cowl':(351,175), 'roof glass':(387,128), 'rear handle':(482,180), 'grille':(207,222)},
        {'light end':(300,206),'rear contact':(499,290),'front contact':(318,322)}),
    'rear-quarter': (2, 48, {
        '!rear axle':(340,278), '!front axle':(509,253), 'rear badge':(166,173),
        '!mirror':(469,172),'!tail inside':(209,186),'!outlet':(220,282),'outlet':(116,275),
        '!rear handle':(366,180)}, {'!rear contact':(327,323),'!front contact':(502,292),'!tail tip':(298,174)}),
    'front': (3,-165, {
        'front badge':(292,204),'grille':(353,227),'!grille':(234,225),
        'mirror':(454,168),'!mirror':(237,169),'cowl':(420,175),'!cowl':(247,179),
        'roof glass':(417,129),'!roof glass':(291,132)},
        {'light end':(428,202),'light inside':(361,224),'!front contact':(218,315)}),
    'rear': (4, 16, {
        'rear badge':(289,173),'!outlet':(370,284),'outlet':(212,282),'!tail inside':(348,186),
        'tail inside':(237,185),'!mirror':(453,174),'roof fin':(313,107),
        '!rear contact':(423,321)}, {'rear contact':(213,316),'!tail tip':(413,171)})
}

def point(name):
    xyz = np.array(POINTS[name.lstrip('!')])
    if name.startswith('!'):
        xyz[1] *= -1
    return xyz

def frame(p):
    az,el,d,f,cx,cy,roll=p
    back=np.array([np.cos(az)*np.cos(el),np.sin(az)*np.cos(el),np.sin(el)])
    right=np.array([-np.sin(az),np.cos(az),0])
    up=np.cross(back,right)
    return np.array((0,0,.78))+back*d,right*np.cos(roll)+up*np.sin(roll),up*np.cos(roll)-right*np.sin(roll),back

def project(p,xyz):
    eye,right,up,back=frame(p)
    v=xyz-eye
    depth=-v@back
    return np.stack((p[4]+p[3]*(v@right)/depth,p[5]-p[3]*(v@up)/depth),axis=-1)

vertices=np.load(sys.argv[1])
envelope=vertices[ConvexHull(vertices).vertices]
outlines=json.loads((ROOT.parent/'review/outlines.json').read_text())
angles=np.arange(0,2*np.pi,np.pi/16)
directions=np.stack((np.cos(angles),np.sin(angles)))
result={}
for name,(index,angle,fit,hold) in VIEWS.items():
    xyz=np.array([point(k) for k in fit])
    observed=np.array(list(fit.values()))
    a=np.deg2rad(angle)
    support=(np.array(outlines[name])*np.array([640/548,360/308])@directions).max(axis=0)
    def residual(p):
        return np.r_[(project(p,xyz)-observed).flatten(),(p[4]-320)*.055,(p[5]-180)*.055,p[6]*40,
                     np.log(p[2]/8)*3, ((project(p,envelope)@directions).max(axis=0)-support)*.78]
    solution=least_squares(residual,[a,.05,8,1050,320,200,0],
                           bounds=([a-.45,-.18,4,420,165,80,-.07],[a+.45,.36,19,2800,470,310,.07]),
                           loss='soft_l1',f_scale=3)
    p=solution.x
    eye,right,up,back=frame(p)
    def rows(group):
        return [{'point':k, 'world':point(k).tolist(), 'observed':obs,
                 'projected':np.round(project(p,point(k)),2).tolist(),
                 'error':round(float(np.linalg.norm(project(p,point(k))-obs)),2)} for k,obs in group.items()]
    result[name]={'photo':index,'size':[640,360],'eye':eye.tolist(),'right':right.tolist(),'up':up.tolist(),
                  'back':back.tolist(),'focal':p[3],'principal':p[4:6].tolist(),'fit':rows(fit),'checks':rows(hold)}
    print(name,'fit', [r['error'] for r in rows(fit)],'holdout',[r['error'] for r in rows(hold)])
side_fit=[
    ('front hub',(-1.355,-.889,.340),(213,420)),('rear hub',(1.315,-.890,.340),(595,429)),
    ('front handle',(-.002,-.900,.968),(410,334)),('rear handle',(.986,-.877,1.035),(549,327)),
    ('forward window corner',(-.784,-.775,1.052),(300,322)),('back window corner',(1.562,-.670,1.304),(627,289)),
]
side_checks=[
    ('front tyre contact',(-1.355,-.782,0),(213,465)),('rear tyre contact',(1.315,-.782,0),(595,474)),
    ('tail lamp tip',(1.705,-.814,1.055),(655,321)),('front of roof rail',(-.239,-.581,1.465),(378,261)),
]
side_directions=np.stack((np.cos(np.arange(28)*np.pi/14),np.sin(np.arange(28)*np.pi/14)))
side_support=(np.array(outlines['profile'])*[840/547,630/410]@side_directions).max(axis=0)
def side_residual(p):
    marks=np.array([v for _,v,_ in side_fit])
    pixels=np.array([px for _,_,px in side_fit])
    error=(project(p,marks)-pixels)*np.array([2.9,2.9,1,1,1,1])[:,None]
    return np.r_[error.ravel(),(p[4]-420)*.08,(p[5]-315)*.08,np.log(p[2]/6)*3,
                 ((project(p,envelope)@side_directions).max(axis=0)-side_support)*.43,p[6]*5]
p=least_squares(side_residual,[-np.pi/2,.12,6.7,875,420,315,-.02],
                bounds=([-1.82,-.1,3.4,390,340,237,-.13],[-1.30,.5,18,2600,500,400,.13]),
                loss='soft_l1',f_scale=2.5).x
eye,right,up,back=frame(p)
def side_rows(group):
    return [dict(point=k,world=v,observed=px,projected=project(p,v).round(3).tolist(),
                 error=round(float(np.linalg.norm(project(p,v)-px)),2)) for k,v,px in group]
result['profile']=dict(photo=3,size=[840,630],source='03-xDrive20i-2022-serye-drugie-diski/AutoRu-Solnechnogorsk/03.jpg',
                       eye=eye.tolist(),right=right.tolist(),up=up.tolist(),back=back.tolist(),
                       focal=p[3],principal=p[4:6].tolist(),fit=side_rows(side_fit),checks=side_rows(side_checks))
(ROOT/'cameras.json').write_text(json.dumps(result,indent=2)+'\n')
