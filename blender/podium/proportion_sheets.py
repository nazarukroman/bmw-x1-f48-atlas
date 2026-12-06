from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def make_sheets(archive, review, public):
    series = next(Path(archive).glob('01-*'))
    def photo(index):
        return Image.open(next(series.glob(f'{index:02d}-*'))).convert('RGB')
    def model(name):
        image = Image.open(review/(name+'.png')).convert('RGBA')
        base = Image.new('RGBA',image.size,'#323538')
        base.alpha_composite(image)
        return base.convert('RGB')
    def jpeg(image,name):
        image.save(public/(name+'.jpg'),quality=93,optimize=True)
    def crop(im,box,native):
        scale = im.width/native
        return im.crop(tuple(round(v*scale) for v in box))
    def board(name, panels, cols, size):
        w,h = size
        rows = (len(panels)+cols-1)//cols
        base = Image.new('RGB',(cols*w,rows*(h+38)),'#25282c')
        font_path = next(p for p in ('/System/Library/Fonts/Supplemental/Arial.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf') if Path(p).exists())
        draw = ImageDraw.Draw(base)
        for i,(label,im) in enumerate(panels):
            x,y = i%cols*w, i//cols*(h+38)
            draw.text((x+9,y+8),label,font=ImageFont.truetype(font_path,16),fill='#f2f2f2')
            im = ImageOps.contain(im,(w-2,h-2),Image.Resampling.LANCZOS)
            base.paste(im,(x+(w-im.width)//2,y+38+(h-im.height)//2))
        jpeg(base,name)
    def reference(name):
        return Image.open(review/'references'/(name+'.jpg'))
    rows = []
    for view,box in [('front-quarter',(116,212,285,307)),('front',(344,211,449,299))]:
        for title,image in [('Фото · '+('передние ¾' if view=='front-quarter' else 'спереди'),reference(view)),
                            ('До',model(view+'-before')),('После',model('match-'+view))]:
            rows.append((title,crop(image,box,640)))
    board('front-bumper-review',rows,3,(420,240))
    board('wheel-stance',[(label+' · '+wheel,crop(image,box,840))
          for wheel,box in [('передняя арка',(140,337,285,478)),('задняя арка',(525,351,667,485))]
          for label,image in [('Фото профиля',reference('profile')),('Blender · та же камера',model('stance'))]],2,(430,365))
    regions=[('Капот и фара','front-quarter',(116,164,352,244)),('Двери и задняя арка','profile',(245,272,675,457)),
             ('Фонари и крышка багажника','rear',(172,118,435,260))]
    board('body-lines',[(label+' · '+typ,crop(image,box,840 if view=='profile' else 640))
          for label,view,box in regions for typ,image in [('фото',reference(view)),('Blender',model('match-'+view))]],2,(535,235))
    board('cabin-comparison',[('Фото 07 · панель и консоль',photo(7)),('До',model('dashboard-before')),('После',model('dashboard'))],3,(480,270))
    board('seat-views',[('Переднее сиденье · фото 15',photo(15)),('Blender · дверь открыта',model('front-seat')),
          ('Задний ряд · фото 16',photo(16)),('Blender · дверь открыта',model('rear-seat-door')),
          ('Багажник · фото 24',photo(24)),('Blender · полка поднята',model('boot-floor'))],2,(540,320))
    for name,file in [('front-bumper','front-bumper'),('front-seat','front-seat'),('rear-seat','rear-seat-door')]:
        jpeg(model(file),name)
