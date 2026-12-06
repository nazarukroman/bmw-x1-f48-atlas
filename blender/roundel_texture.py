from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root=Path(__file__).resolve().parent
size=768
im=Image.new('RGB',(size,size),'#16191d')
draw=ImageDraw.Draw(im)
for inset,fill in [(2,'#bec2c5'),(10,'#61666a'),(16,'#15171a'),(128,'#b3b8ba'),(135,'#e4e6e8')]:
    draw.ellipse((inset,inset,size-inset,size-inset),fill=fill)
for start in [180,0]:
    draw.pieslice((137,137,size-137,size-137),start,start+90,fill='#248bc3')
font_path=next(p for p in [Path('/System/Library/Fonts/Supplemental/Arial Bold.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')] if p.exists())
font=ImageFont.truetype(str(font_path),94)
for letter,x,y,angle in [('B',186,154,40),('M',384,68,0),('W',582,154,-40)]:
    tile=Image.new('RGBA',(160,150))
    ImageDraw.Draw(tile).text((80,76),letter,font=font,anchor='mm',fill='#e6e8ea')
    tile=tile.rotate(angle,Image.Resampling.BICUBIC)
    im.paste(tile,(x-80,y-75),tile)
im.resize((512,512),Image.Resampling.LANCZOS).save(root/'textures/roundel-v2.png')
