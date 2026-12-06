from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
from math import cos,sin,radians
import random
base=Path(__file__).resolve().parent
fontpath=next(p for p in [Path('/System/Library/Fonts/Supplemental/Arial.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')] if p.exists())
def font(n):return ImageFont.truetype(str(fontpath),n)
rng=random.Random(48)
screen=Image.new('RGB',(640,250),'#292d31')
d=ImageDraw.Draw(screen)
for i in range(45):
    x=rng.randrange(145,640);y=rng.randrange(0,250)
    d.polygon([(x,y),(x+18,y-6),(x+30,y+4),(x+8,y+13)],fill=rng.choice(['#6a6867','#555958','#71736c']))
d.polygon([(311,0),(361,0),(347,52),(338,86),(360,134),(345,188),(335,250),(273,250),(298,180),(310,147),(294,93)],fill='#316879')
for x in range(126,680,46):
    d.line([(x,0),(x-41,63),(x+26,133),(x-51,250)],fill='#a7a295',width=3)
for y in [38,89,144,201]:
    d.line([(118,y),(201,y+13),(293,y-8),(377,y+4),(469,y-22),(640,y+11)],fill='#9e978a',width=4)
d.line([(345,250),(372,163),(370,122),(344,70),(374,0)],fill='#c99b46',width=7)
d.rectangle((0,0,113,250),fill='#24282e')
for i,label in enumerate(['MEDIA','NAV','TEL']):
    d.text((16,31+68*i),label,font=font(21),fill='#e3e4e2')
d.polygon([(399,124),(391,144),(410,140)],fill='#e6e9eb')
screen.save(base/'textures/display-map.png')
cluster=Image.new('RGB',(640,258),'#141519')
d=ImageDraw.Draw(cluster)
for idx,(cx,maxval) in enumerate([(166,260),(477,7)]):
    cy=128
    d.ellipse((cx-115,cy-115,cx+115,cy+115),outline='#85878a',width=4)
    count=13 if idx==0 else 7
    for tick in range(count*4+1):
        a=radians(142+255*tick/(count*4));major=tick%4==0
        def pt(r):return (cx+r*cos(a),cy+r*sin(a))
        d.line((pt(95 if major else 101),pt(108)),fill='#dedfe1',width=3 if major else 1)
        if major:d.text(pt(79),str(round(maxval*tick/(count*4))),font=font(15),fill='#f1f1ef',anchor='mm')
    needle=radians(143 if idx==0 else 169)
    d.line([(cx,cy),(cx+95*cos(needle),cy+95*sin(needle))],fill='#e0e1df',width=3)
    d.text((cx,cy+41),'km/h' if idx==0 else '1/min × 1000',font=font(12),fill='#b9babc',anchor='mm')
cluster.save(base/'textures/cluster-face.png')
