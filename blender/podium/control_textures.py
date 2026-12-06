from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree


DEST = Path(__file__).resolve().parent.parent / 'textures'
FONT = next(p for p in (Path('/System/Library/Fonts/Supplemental/Arial.ttf'),
                        Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')) if p.exists())


def leather():
    rng = np.random.default_rng(4820)
    size = 512
    yy, xx = np.indices((size, size))
    warp = [gaussian_filter(rng.normal(size=(size, size)), 5, mode='wrap') * 29 for _ in range(2)]
    points = np.stack(((xx + warp[0]) % size, (yy + warp[1]) % size), axis=-1)
    sites = rng.uniform(0, size, (2200, 2))
    distances, _ = cKDTree(sites, boxsize=size).query(points.reshape(-1, 2), k=2)
    crease = np.exp(-((distances[:, 1] - distances[:, 0]) / 1.55) ** 2).reshape(xx.shape)
    height = gaussian_filter(-crease * .72 + rng.normal(0, .135, xx.shape), .64, mode='wrap')
    gradients = [(np.roll(height, -1, axis) - np.roll(height, 1, axis)) * .49 for axis in (1, 0)]
    normals = np.stack((-gradients[0], gradients[1], np.ones_like(height)), axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    Image.fromarray(np.uint8((normals * .5 + .5) * 255 + .5)).save(DEST / 'control-leather-normal.png')


def switch_legends():
    tile = 256
    sheet = Image.new('RGB', (4 * tile, 3 * tile), '#292b2e')
    ink = '#dadbdc'
    for i, label in enumerate(('SET', 'RES\nCNCL', 'LIM', 'speed', 'MODE', '+', '−', 'phone', 'voice', 'distance', '', '')):
        card = Image.new('RGB', (tile, tile), '#292b2e')
        draw = ImageDraw.Draw(card)
        if label == 'phone':
            draw.line([(91, 85), (81, 94), (87, 117), (109, 141), (139, 164), (161, 169), (173, 155),
                       (152, 138), (138, 147), (109, 125), (102, 112), (112, 100), (91, 85)], fill=ink, width=7)
        elif label == 'voice':
            draw.ellipse((75, 89, 105, 119), outline=ink, width=6)
            draw.arc((62, 119, 118, 175), 175, 315, fill=ink, width=6)
            for radius in (20, 36, 52):
                draw.arc((103-radius, 126-radius, 103+radius, 126+radius), -41, 41, fill=ink, width=5)
        elif label == 'speed':
            draw.arc((77, 84, 179, 180), 165, 375, fill=ink, width=7)
            draw.line((125, 139, 151, 108), fill=ink, width=7)
            draw.ellipse((119, 134, 131, 146), fill=ink)
        elif label == 'distance':
            draw.line([(89, 128), (102, 105), (153, 105), (166, 128), (166, 140), (89, 140), (89, 128)], fill=ink, width=6)
            for y in (151, 164):
                draw.line((93, y, 164, y), fill=ink, width=4)
        else:
            font = ImageFont.truetype(str(FONT), 44 if len(label)>1 else 65)
            draw.multiline_text((128, 128), label, anchor='mm', align='center', font=font, fill=ink, spacing=0)
        sheet.paste(card, (i % 4 * tile, i // 4 * tile))
    sheet.save(DEST / 'steering-switches.png')


def shift_gate():
    im = Image.new('RGB', (512, 1024), '#191b1e')
    d = ImageDraw.Draw(im)
    ink = '#dedfdd'
    def glyph(x, y, s, sz):
        d.text((x,y), s, fill=ink, font=ImageFont.truetype(str(FONT),sz), anchor='mm')
    for label,y in [('R',347),('N',492),('D',639)]:
        glyph(348,y,label,70)
    for a,b in [(392,438),(538,582)]:
        d.line((348,a,348,b),fill=ink,width=6)
    glyph(128,649,'M/S',56)
    glyph(246,553,'−',48)
    glyph(246,759,'+',54)
    d.line((246,591,246,711),fill=ink,width=7)
    d.line((248,649,303,649),fill=ink,width=7)
    d.ellipse((406,602,422,619), fill='#a0c27d')
    im.save(DEST / 'selector-gate.png')


if __name__ == '__main__':
    leather()
    switch_legends()
    shift_gate()
