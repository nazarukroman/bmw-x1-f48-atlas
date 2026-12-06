import json
import sys
import numpy as np
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw,ImageFont,ImageFilter,ImageChops

root=Path(__file__).resolve().parent
archive=Path(sys.argv[1])
output=root/'review'
fontpath=next(p for p in [Path('/System/Library/Fonts/Supplemental/Arial.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')] if p.exists())
def font(size):return ImageFont.truetype(str(fontpath),size)
def canvas(size):return Image.new('RGB',size,'#f1f3f4')
def title(im,xy,label,size=20):ImageDraw.Draw(im).text(xy,label,font=font(size),fill='#263641')
def panel(im,w,h):return ImageOps.contain(im,(w,h),Image.Resampling.LANCZOS)
def paste(target,im,x,y,w,h):
    im=panel(im,w,h)
    target.paste(im,(x+(w-im.width)//2,y+(h-im.height)//2))

views=json.loads((output/'cameras.json').read_text())
names={'front':'Спереди','profile':'Профиль','rear':'Сзади','front-quarter':'Передние ¾','rear-quarter':'Задние ¾'}
contact=canvas((1080,5*263+64))
title(contact,(18,12),'Фотография',20);title(contact,(375,12),'Модель',20);title(contact,(733,12),'Контур модели на фото',20)
for row,(name,label) in enumerate(names.items()):
    v=views[name];model=Image.open(root/'renders'/('matched-'+name+'.png')).convert('RGBA')
    photo=Image.open(archive/v['file']).convert('RGB').resize(model.size,Image.Resampling.LANCZOS)
    alpha=model.getchannel('A');mask=alpha.point(lambda q:255 if q>=90 else 0)
    edge=ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(5)),mask.filter(ImageFilter.MinFilter(5)))
    contour=Image.composite(Image.new('RGB',photo.size,'#00e7ed'),photo,edge)
    plain=Image.new('RGB',photo.size,'#acb1b5');plain.paste(model,mask=alpha)
    bbox=mask.getbbox()
    x0,y0,x1,y1=bbox
    crop=(max(0,x0-76),max(0,y0-62),min(model.width,x1+76),min(model.height,y1+72))
    boards=[im.crop(crop) for im in [photo,plain,contour]]
    standalone=canvas((1800,482));title(standalone,(18,13),label+'  /  '+v['file'].split('/')[-1],24)
    for j,(im,sub) in enumerate(zip(boards,['Фотография','Модель','Наложение контура'])):
        paste(standalone,im,j*600,57,600,376);title(standalone,(j*600+18,443),sub,18)
        paste(contact,im,j*360,row*263+67,359,211)
    title(contact,(16,row*263+44),label+(' · другой экземпляр' if name=='profile' else ''),16)
    standalone.save(output/(name+'.jpg'),quality=92)
contact.save(output/'five-views.jpg',quality=91)

def compare(file,heading,items):
    tile_w=620;tile_h=380
    out=canvas((tile_w*len(items),tile_h+105))
    title(out,(16,14),heading,24)
    for j,(path,label,crop) in enumerate(items):
        im=Image.open(path).convert('RGB')
        if 'зеркально' in label:im=ImageOps.mirror(im)
        if crop:im=im.crop(tuple(round(k*s) for k,s in zip(crop,[im.width,im.height,im.width,im.height])))
        paste(out,im,j*tile_w,55,tile_w,tile_h)
        title(out,(j*tile_w+14,tile_h+70),label,18)
    out.save(output/file,quality=92)

find=lambda pattern:next(archive.glob(pattern))
renders=root/'renders'
compare('corner-lights.jpg','Передний левый узел · проверка материалов',[(find('01-*/01-*'),'Фото 01 · студия',(.13,.48,.59,.94)),(renders/'corner.png','Узел · рассеянный свет',None),(renders/'corner-raking.png','Узел · скользящий свет',None),(find('02-*/01.*'),'Обнинск · улица',None)])
compare('optics-wheel.jpg','Контроль рисунка оптики и колеса',[(find('01-*/32-*'),'Фото 32 · зеркально для левой фары',None),(renders/'lamp.png','Модель · фара',None),(find('01-*/05-*'),'Фото 05 · диск и шина',None),(renders/'wheel.png','Модель · диск и шина',None)])
for key,title_ru,pattern in [('cockpit','Салон','01-*/07-*'),('cargo','Багажник','01-*/24-*'),('engine','Моторный отсек','01-*/06-*'),('exhaust','Задний выпуск','06-*/muffler*/*02*'),('tail','Задняя оптика','01-*/33-*')]:
    compare('compare-'+key+'.jpg',title_ru,[(find(pattern),'Референс · '+find(pattern).name,None),(renders/(key+'.png'),'Модель',None)])


outlines=json.loads((output/'outlines.json').read_text())
metrics={}
for key,points in outlines.items():
    width,height=views[key]['reference_size']
    trace=Image.new('L',(width,height))
    ImageDraw.Draw(trace).polygon([tuple(p) for p in points],fill=255)
    mask=np.asarray(trace)>0
    alpha=Image.open(renders/('matched-'+key+'.png')).getchannel('A')
    silhouette=np.asarray(alpha.resize((width,height),Image.Resampling.LANCZOS))>90
    metrics[key]={
        'reference_size':[width,height],
        'silhouette_iou':round(float((mask&silhouette).sum()/(mask|silhouette).sum()),4),
        'mean_fit_px':round(float(np.mean([p['error_px'] for p in views[key]['fit']])),2),
        'extra_landmarks_px':{p['point']:p['error_px'] for p in views[key]['checks']}
    }
(output/'shape-metrics.json').write_text(json.dumps(metrics,indent=2))
