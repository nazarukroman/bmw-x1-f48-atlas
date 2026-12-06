from pathlib import Path
import json
import sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT=Path(__file__).resolve().parent
REVIEW=ROOT/'review'
OUT=REVIEW/'body-v2'
ARCHIVE=Path(sys.argv[1])
FONT_PATH=next(p for p in [Path('/System/Library/Fonts/Supplemental/Arial.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')] if p.exists())
RESAMPLE=Image.Resampling.LANCZOS

def title(image,at,text,size=24):
    ImageDraw.Draw(image).text(at,text,font=ImageFont.truetype(str(FONT_PATH),size),fill='#ecedee')

def board(name,tiles,cols,width=840,height=510):
    rows=(len(tiles)+cols-1)//cols
    out=Image.new('RGB',(cols*width,rows*(height+62)),'#24272b')
    for i,(im,label) in enumerate(tiles):
        x,y=(i%cols)*width,(i//cols)*(height+62)
        title(out,(x+20,y+16),label)
        pic=ImageOps.contain(im.convert('RGB'),(width-4,height),RESAMPLE)
        out.paste(pic,(x+(width-pic.width)//2,y+58+(height-pic.height)//2))
    out.save(name,quality=94,optimize=True)

def render(name): return Image.open(OUT/(name+'.png'))
def ref(pattern):return Image.open(next(ARCHIVE.glob(pattern)))
def normalized_crop(im,rect):return im.crop(tuple(round(v*s) for v,s in zip(rect,im.size*2)))
def install(name): (REVIEW/name).write_bytes((OUT/name).read_bytes())

views={'front-quarter':'Спереди ¾','front':'Спереди','profile':'Профиль · другой экземпляр','rear':'Сзади','rear-quarter':'Сзади ¾'}
cameras=json.loads((REVIEW/'cameras.json').read_text())
outlines=json.loads((REVIEW/'outlines.json').read_text())
tiles=[]
scores={}
for view,label in views.items():
    config=cameras[view]
    im=render('after-photo-'+view).convert('RGBA')
    photo=Image.open(ARCHIVE/config['file']).convert('RGB').resize(im.size,RESAMPLE)
    matte=im.getchannel('A')
    silhouette=matte.point(lambda x:255 if x>=128 else 0)
    w,h=config['reference_size']
    reference_mask=Image.new('L',im.size)
    ImageDraw.Draw(reference_mask).polygon([(x*im.width/w,y*im.height/h) for x,y in outlines[view]],fill=255)
    a,b=np.asarray(reference_mask)>0,np.asarray(silhouette)>0
    scores[view]=round(float((a&b).sum()/(a|b).sum()),4)
    edge=ImageChops.subtract(silhouette.filter(ImageFilter.MaxFilter(5)),silhouette.filter(ImageFilter.MinFilter(5)))
    overlay=Image.composite(Image.new('RGB',im.size,'#14e5e0'),photo,edge)
    panel=Image.new('RGB',im.size,'#63676b')
    panel.paste(im,mask=matte)
    x,y,r,b=ImageChops.lighter(silhouette,reference_mask).getbbox()
    crop=(max(0,x-24),max(0,y-28),min(im.width,r+24),min(im.height,b+24))
    tiles.extend([(photo.crop(crop),label+' · фото'),(panel.crop(crop),'Blender v2'),(overlay.crop(crop),'Контур v2 на фотографии')])
    if view=='front-quarter':
        board(OUT/'photo-and-model.jpg',tiles[:2],2)
board(OUT/'five-views.jpg',tiles,3,545,290)
(OUT/'silhouettes.json').write_text(json.dumps(scores,indent=2))
install('five-views.jpg')
board(OUT/'before-after.jpg',[(render('before-three-quarter'),'Первая версия'),(render('after-three-quarter'),'Вторая версия')],2)
board(OUT/'profile-before-after.jpg',[(render('before-profile'),'Первая версия · профиль'),(render('after-profile'),'Вторая версия · профиль')],2)
board(OUT/'corner-before-after.jpg',[(render('before-corner'),'Первая версия · передний узел'),(render('after-corner'),'Вторая версия · передний узел')],2)
board(OUT/'corner-lights.jpg',[(normalized_crop(ref('01-*/01-*'),(.155,.50,.605,.946)),'Ближайший экземпляр · фото 01'),
      (render('after-module-soft'),'Передний узел · рассеянный свет'),
      (ref('02-*/01.*'),'Другой экземпляр · уличный свет'),(render('after-module-raking'),'Передний узел · скользящий свет')],2,700,440)
board(OUT/'optics-wheel.jpg',[(ImageOps.mirror(ref('01-*/32-*')),'Фото 32 · зеркально для левой фары'),(render('after-lamp'),'Левая фара · Blender v2'),
      (ref('01-*/05-*'),'Фото 05 · диск и шина'),(render('after-wheel'),'Переднее колесо · Blender v2')],2,700,440)
for name in ['corner-lights.jpg','optics-wheel.jpg']:install(name)
if len(sys.argv)>2:
    web=Image.open(sys.argv[2])
    site=normalized_crop(web,(.17,.275,.84,.874))
    board(OUT/'site-and-reconstruction.jpg',[(site,'Текущий атлас · скриншот пользователя'),(render('after-three-quarter'),'Реконструкция с нуля · Blender v2')],2)
print(scores)
