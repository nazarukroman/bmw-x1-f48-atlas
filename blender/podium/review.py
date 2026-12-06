import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
from scipy.ndimage import binary_fill_holes

HERE=Path(__file__).resolve().parent
OUT=HERE/'review'
PUBLIC=HERE.parent.parent/'public/inspection'
PUBLIC.mkdir(exist_ok=True)
REFS=OUT/'references'
REFS.mkdir(exist_ok=True)
FONT=next(p for p in ['/System/Library/Fonts/Supplemental/Arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'] if Path(p).exists())
CAMERAS=json.loads((HERE/'cameras.json').read_text())
OUTLINES=json.loads((HERE.parent/'review/outlines.json').read_text())
NAMES={'front-quarter':'Передние ¾','front':'Спереди','rear-quarter':'Задние ¾','rear':'Сзади',
       'profile':'Профиль · другой xDrive20i'}
RESAMPLE=Image.Resampling.LANCZOS

def save(image,path):
    image.convert('RGB').save(path,quality=93,optimize=True)

def matte(image):
    base=Image.new('RGBA',image.size,'#30343a')
    return Image.alpha_composite(base,image.convert('RGBA')).convert('RGB')

def board(path,panels,cols,size):
    w,h=size
    sheet=Image.new('RGB',(cols*w,((len(panels)+cols-1)//cols)*(h+42)),'#26292d')
    draw=ImageDraw.Draw(sheet)
    for i,(label,picture) in enumerate(panels):
        x,y=i%cols*w,i//cols*(h+42)
        draw.text((x+12,y+9),label,font=ImageFont.truetype(FONT,19),fill='#f0f1f2')
        frame=ImageOps.contain(picture,(w-4,h-2),RESAMPLE)
        sheet.paste(frame,(x+(w-frame.width)//2,y+42+(h-frame.height)//2))
    save(sheet,path)

if sys.argv[1:] == ['--rear-reflections']:
    panels=[]
    views=[('задние ¾','quarter','rear-quarter'),('вдоль борта','profile','profile'),
           ('поворот света','light','light')]
    for engine in ('Blender','Three.js'):
        for label,cycles,webgpu in views:
            source_file=f'bumper-blender-{cycles}.png' if engine=='Blender' else f'bumper-{webgpu}.jpg'
            with Image.open(OUT/source_file) as image:
                frame=matte(image.crop((0,0,round(image.width*.80),image.height)))
            panels.append((f'{engine} · {label}',frame))
    board(OUT/'rear-reflections.jpg',panels,3,(580,320))
    sys.exit()

ARCHIVE=Path(sys.argv[1])
REF=next(ARCHIVE.glob('01-*'))

def source(index):
    return Image.open(next(REF.glob(f'{index:02d}-*'))).convert('RGB')

metrics={}
panels=[]
for key,label in NAMES.items():
    cam=CAMERAS[key]
    photo=(Image.open(ARCHIVE/cam['source']).convert('RGB').resize(tuple(cam['size']),RESAMPLE)
           if 'source' in cam else source(cam['photo']))
    plate={'rear':(248,186,333,205),'rear-quarter':(144,185,200,205)}.get(key)
    if plate:
        photo.paste(photo.crop(plate).filter(ImageFilter.GaussianBlur(8)),plate)
    save(photo,REFS/(key+'.jpg'))
    img=Image.open(OUT/('match-'+key+'.png')).convert('RGBA')
    photo=photo.resize(img.size,RESAMPLE)
    mask=img.getchannel('A')
    observed=Image.new('L',img.size)
    sw,sh=(547,410) if key=='profile' else (548,308)
    ImageDraw.Draw(observed).polygon([(x*img.width/sw,y*img.height/sh) for x,y in OUTLINES[key]],fill=255)
    a=binary_fill_holes(np.asarray(mask)>110)
    b=np.asarray(observed)>0
    metrics[key]={'silhouetteIoU':round(float((a&b).sum()/(a|b).sum()),4),
                  'controlRmsPx':round(float(np.sqrt(np.mean([p['error']**2 for p in cam['fit']]))),2),
                  'holdoutMaxPx':max(p['error'] for p in cam['checks'])}
    outline=Image.fromarray(a.astype(np.uint8)*255)
    edge=ImageChops.subtract(outline.filter(ImageFilter.MaxFilter(5)),outline.filter(ImageFilter.MinFilter(3)))
    overlay=Image.composite(img.convert('RGB'),photo,mask.point(lambda n:int(n*.38)))
    overlay=Image.composite(Image.new('RGB',img.size,'#45eadb'),overlay,edge)
    l,t,r,d=ImageChops.lighter(outline,observed).getbbox()
    crop=(max(0,l-46),max(0,t-40),min(img.width,r+46),min(img.height,d+39))
    save(overlay.crop(crop),PUBLIC/('overlay-'+key+'.jpg'))
    save(photo.crop(crop),PUBLIC/('photo-'+key+'.jpg'))
    img.crop(crop).save(PUBLIC/('model-'+key+'.webp'),quality=93,method=6)
    if key!='profile':
        panels.append((label+' · кадр '+str(cam['photo']).zfill(2),overlay.crop(crop)))
board(PUBLIC/'overlays.jpg',panels,2,(664,365))
im=Image.open(OUT/'match-corner.png').convert('RGBA')
alpha=im.getchannel('A')
l,t,r,b=alpha.point(lambda n:255 if n>24 else 0).getbbox()
factor=im.width/640
crop=[max(0,int(l/factor)-10),max(0,int(t/factor)-9),min(640,int(r/factor)+11),min(360,int(b/factor)+10)]
c=CAMERAS['front-quarter']
pose={k:c[k] for k in ('eye','right','up','back','focal','principal','size')}
pose['crop']=crop
(PUBLIC/'corner-camera.json').write_text(json.dumps(pose,indent=2)+'\n')
save(source(1).crop(crop).resize(((crop[2]-crop[0])*3,(crop[3]-crop[1])*3),RESAMPLE),PUBLIC/'corner-photo.jpg')
save(matte(im.crop(tuple(round(v*factor) for v in crop))),PUBLIC/'corner.jpg')
save(source(5).crop((142,12,503,335)),PUBLIC/'wheel-photo.jpg')
save(ImageOps.mirror(source(32)).crop((15,50,626,277)),PUBLIC/'headlamp-photo.jpg')
for name in ['exterior','cabin']:
    save(matte(Image.open(OUT/(name+'.png'))),PUBLIC/(name+'.jpg'))
save(ImageOps.contain(Image.open(HERE.parent/'renders/engine.png').convert('RGB'),(900,600),RESAMPLE),PUBLIC/'engine.jpg')
board(OUT/'blender-sweep.jpg',[(str(deg)+'°',matte(Image.open(OUT/f'sweep-{i}.png'))) for i,deg in enumerate((-151,-140,-129,-118,-107,-96))],3,(405,280))
board(OUT/'cabin-comparison.jpg',[('Салон xDrive20i · кадр 07',source(7)),('Салон · Blender',matte(Image.open(OUT/'cabin.png')))],2,(570,365))
board(PUBLIC/'rear-console.jpg',[('Задние дефлекторы · кадр 43',source(43)),
      ('Задняя часть консоли · Blender',matte(Image.open(OUT/'rear-console.png')))],2,(570,365))
(OUT/'fit.json').write_text(json.dumps(metrics,indent=2)+'\n')
print(metrics, 'crop',crop)

save(Image.open(OUT/'cabin-comparison.jpg'),PUBLIC/'cabin-comparison.jpg')

for name,render_name in [('bumper','bumper'),('window-switches','window-switches'),('cargo','boot-floor'),('exhaust','rear-silencer'),('underfloor','underfloor')]:
    save(matte(Image.open(OUT/(render_name+'.png'))),PUBLIC/(name+'.jpg'))
board(PUBLIC/'door-seat-comparison.jpg',[('Водительская дверь · кадр 34',source(34)),
      ('Дверная карта · Blender',matte(Image.open(OUT/'door-panel.png'))),('Кнопки стеклоподъёмников · кадр 40',source(40)),
      ('Блок управления · Blender',matte(Image.open(OUT/'window-switches.png'))),('Задний ряд · кадр 16',source(16)),
      ('Подлокотник и сиденье · Blender',matte(Image.open(OUT/'rear-seat.png')))],2,(490,276))
board(PUBLIC/'cargo-comparison.jpg',[('Багажник · кадр 24',source(24)),
      ('Пол, порог и полка · Blender',matte(Image.open(OUT/'boot-floor.png')))],2,(510,300))
part_photo=next(ARCHIVE.glob('06-*/muffler-18308627271/*_03.jpg'))
board(PUBLIC/'exhaust-comparison.jpg',[('Глушитель 18 30 8 627 271 · снятая деталь',Image.open(part_photo)),
      ('Выпуск · Blender',matte(Image.open(OUT/'rear-silencer.png')))],2,(510,300))
if len(sys.argv)>2:
    previous=Path(sys.argv[2])
    rows=[]
    for key,rect in [('rear',(176,225,429,298)),('rear-quarter',(97,218,296,296))]:
        label=NAMES[key]+' · '+str(CAMERAS[key]['photo']).zfill(2)
        for caption,file in [(label+' · фото',REFS/(key+'.jpg')),
                             ('До правки',previous/('match-'+key+'.png')),('После правки',OUT/('match-'+key+'.png'))]:
            image=Image.open(file)
            scale=image.width/CAMERAS[key]['size'][0]
            rows.append((caption,matte(image.crop(tuple(round(v*scale) for v in rect))) if file.suffix=='.png'
                         else image.crop(rect)))
    board(PUBLIC/'rear-revision.jpg',rows,3,(460,190))

from proportion_sheets import make_sheets
make_sheets(ARCHIVE,OUT,PUBLIC)
