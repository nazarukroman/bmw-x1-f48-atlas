import json
import sys
import struct
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation
from pathlib import Path
from math import pi
import numpy as np
from scipy.optimize import least_squares
from PIL import Image

base=Path(__file__).resolve().parent
archive=Path(sys.argv[1])
landmarks={
    'front_hub_L':[-1.355,-.894,.340], 'rear_hub_L':[1.315,-.894,.340],
    'front_hub_R':[-1.355,.894,.340], 'rear_hub_R':[1.315,.894,.340],
    'bonnet_badge':[-2.075,0,.873], 'tail_badge':[2.16,0,.945],
    'mirror_L':[-.649,-.956,1.095], 'mirror_R':[-.649,.956,1.095],
    'outlet_L':[2.187,-.649,.284], 'outlet_R':[2.187,.649,.284],
    'kidney_L':[-2.153,-.441,.762], 'kidney_R':[-2.153,.441,.762],
    'cowl_L':[-.785,-.836,1.0], 'cowl_R':[-.785,.836,1.0],
    'tail_inner_L':[2.145,-.393,.861], 'tail_inner_R':[2.145,.393,.861],
    'tail_outer_L':[1.91,-.88,.895], 'tail_outer_R':[1.91,.88,.895],
    'roof_L':[.36,-.647,1.58], 'roof_R':[.36,.647,1.58],
    'front_contact_L':[-1.355,-.782,.001],'rear_contact_L':[1.315,-.781,.001],
    'front_contact_R':[-1.355,.782,.001],'rear_contact_R':[1.315,.781,.001],
    'B_lower_L':[.29,-.853,1.041],'screen_top_R':[-.243,.736,1.488],
    'screen_top_L':[-.243,-.736,1.488]
}
data={
 'front-quarter':('01-*/01-*',-136,{'front_hub_L':[278,235],'rear_hub_L':[431,215],'bonnet_badge':[143,174],'mirror_L':[335,140],'tail_outer_L':[444,155],'cowl_L':[307,153]}, {'front_contact_L':[278,278],'rear_contact_L':[429,248],'roof_L':[343,101]}),
 'rear-quarter':('01-*/02-*',47,{'rear_hub_R':[289,236],'front_hub_R':[436,214],'tail_badge':[142,149],'outlet_R':[188,241],'mirror_R':[401,147],'tail_inner_R':[180,157]}, {'rear_contact_R':[286,278],'front_contact_R':[435,249],'roof_R':[312,96]}),
 'front':('01-*/03-*',-162,{'bonnet_badge':[251,174],'kidney_L':[300,193],'kidney_R':[201,191],'mirror_L':[386,142],'mirror_R':[202,146],'cowl_L':[366,154]}, {'front_contact_L':[351,277],'screen_top_R':[253,108],'screen_top_L':[357,104]}),
 'rear':('01-*/04-*',16,{'tail_badge':[248,148],'outlet_L':[181,240],'outlet_R':[316,242],'mirror_R':[385,148],'tail_inner_R':[298,157],'tail_inner_L':[203,157]}, {'rear_contact_L':[185,274],'rear_contact_R':[349,277],'roof_R':[327,92]}),
 'profile':('03-*/AutoRu-Solnechnogorsk/03.jpg',-82,{'front_hub_L':[139,275],'rear_hub_L':[388,280],'mirror_L':[226,198],'tail_outer_L':[446,212],'cowl_L':[196,198],'B_lower_L':[278,200]}, {'front_contact_L':[139,301],'rear_contact_L':[389,307],'roof_L':[279,159]})
}

def basis(p):
    az,el,dist,focal,px,py,roll=p
    n=np.array([np.cos(az)*np.cos(el),np.sin(az)*np.cos(el),np.sin(el)])
    right=np.cross([0,0,1],n);right/=np.linalg.norm(right)
    up=np.cross(n,right)
    c,s=np.cos(roll),np.sin(roll)
    return np.array([0,0,.8])+dist*n,c*right+s*up,-s*right+c*up,n

def project(p, xyz):
    eye,r,u,n=basis(p)
    world=np.array(xyz)-eye
    return np.stack([p[4]+p[3]*(world@r)/(-world@n), p[5]-p[3]*(world@u)/(-world@n)],axis=-1)

def exterior_hull():
    raw=(base.parent/'public/models/study/exterior.glb').read_bytes()
    length=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+length])
    binary=raw[28+length:]
    vertices=[]
    for node in doc['nodes']:
        for prim in doc['meshes'][node['mesh']]['primitives']:
            acc=doc['accessors'][prim['attributes']['POSITION']]
            view=doc['bufferViews'][acc['bufferView']]
            offset=view.get('byteOffset',0)+acc.get('byteOffset',0)
            xyz=np.ndarray((acc['count'],3),dtype='<f4',buffer=binary,offset=offset,strides=(view.get('byteStride',12),4))
            xyz=Rotation.from_quat(node.get('rotation',[0,0,0,1])).apply(xyz*np.array(node.get('scale',[1,1,1])))+node.get('translation',[0,0,0])
            vertices.append(xyz[:,[0,2,1]]*[1,-1,1])
    all_points=np.concatenate(vertices)
    return all_points[ConvexHull(all_points).vertices]

envelope=exterior_hull()
directions=np.array([[np.cos(a),np.sin(a)] for a in np.arange(0,2*pi,pi/12)]).T
outlines=json.loads((base/'review/outlines.json').read_text())
result={}
for view,(pattern,az,fit,test) in data.items():
    ref=next(archive.glob(pattern))
    im=Image.open(ref);im.thumbnail((548,410));w,h=im.size
    points=np.array([landmarks[k] for k in fit]); pixels=np.array(list(fit.values()))
    angle=az*pi/180
    extent=(np.array(outlines[view])@directions).max(axis=0)
    init=[angle,.05,8.,w*1.28,w/2,h*.56,0.]
    lower=[angle-.55,-.20,3.6,w*.58,w*.24,h*.20,-.10]
    upper=[angle+.55,.42,21.,w*3.5,w*.76,h*.89,.10]
    if view=='profile':
        lower[0],upper[0],init[0]=np.deg2rad([-94,-85,-90])
    def residual(p):
        return np.r_[(project(p,points)-pixels).ravel(),((project(p,envelope)@directions).max(axis=0)-extent)*.72,(np.log(p[2]/7.5))*2,p[6]*25]
    p=least_squares(residual,init,bounds=(lower,upper)).x
    eye,r,u,n=basis(p)
    def evaluated(source):
        out=[]
        for k,v in source.items():
            modeled=project(p,[landmarks[k]])[0]
            out.append(dict(point=k,observed=v,projected=modeled.round(2).tolist(),error_px=round(float(np.linalg.norm(modeled-v)),2)))
        return out
    result[view]=dict(file=str(ref.relative_to(archive)),reference_size=[w,h],eye=eye.tolist(),right=r.tolist(),up=u.tolist(),back=n.tolist(),lens_mm=p[3]*36/w,shift=[(w/2-p[4])/w,(p[5]-h/2)/w],fit=evaluated(fit),checks=evaluated(test))
(base/'review'/'cameras.json').write_text(json.dumps(result,indent=2))
for k,v in result.items():print(k, [a['error_px'] for a in v['checks']])
