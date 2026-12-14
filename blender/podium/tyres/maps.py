from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

from layout import channels, offset, pitch, tread_half_width

output = Path(sys.argv[1])
output.mkdir(exist_ok=True, parents=True)
rng = np.random.default_rng(579)


def clamp(value):
    return np.clip(value, 0, 1)


def smooth(value):
    bounded = clamp(value)
    return bounded**2 * (3 - 2 * bounded)


def rubber(name, level, relief, dx, dy):
    grain = rng.normal(0, 1, relief.shape)
    micro = relief + grain * 0.005
    slope_y = (np.roll(micro, -1, axis=0) - np.roll(micro, 1, axis=0)) / (2 * dy)
    slope_x = (np.roll(micro, -1, axis=1) - np.roll(micro, 1, axis=1)) / (2 * dx)
    normal = np.stack([-slope_x, slope_y, np.ones_like(slope_x)], axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    rgb = (level + grain * 0.9)[:, :, None] * np.array([0.971, 1.0, 1.035])
    for suffix, values in [('rubber', rgb), ('normal', (normal + 1) * 127.5)]:
        Image.fromarray(np.clip(values + 0.5, 0, 255).astype('uint8')).save(output / f'{name}-{suffix}.png')


def tread():
    width, height = 1024, 512
    dx, dy = 2 * tread_half_width / width, 2 * pitch / height
    x = (np.arange(width)[None, :] + 0.5) * dx - 108
    q = (height - np.arange(height)[:, None] - 0.5) * dy
    shift = np.interp(x, [-108, -98, -88, -75, -68, -60, -50, 0, 50, 60, 70, 85, 98, 108],
                     [-3, -3, -2.4, -0.6, 1.1, 4, 0, 0, 0, 4, 7, 9.4, 10, 9.2])
    s = q + shift
    cut = np.zeros((height, width))
    relief = np.zeros_like(cut)
    shade = np.zeros_like(cut)

    def distance(v):
        return np.abs((v + pitch / 2) % pitch - pitch / 2)

    def incise(dist, radius, depth, feather=0.24):
        fraction = smooth((radius + feather - dist) / (2 * feather))
        np.maximum(cut, fraction, out=cut)
        np.maximum(relief, depth * fraction, out=relief)
        np.maximum(shade, 1 - smooth((dist - radius) / 1.0), out=shade)

    def slash(left, right, path, width=0.7, depth=0.94, tip=0.35):
        u = clamp((x - left) / (right - left))
        dx_end = x - (left + (right - left) * u)
        dist = np.hypot(dx_end, distance(s - path(u)))
        radius = width(u) if callable(width) else width
        incise(dist, radius * 0.5 * (1 - (1 - tip) * u**7), depth)

    for slot, width in [(-68, 1.55), (-29.7, 1.06), (0, 0.87), (68, 1.55)]:
        incise(abs(x - slot), width / 2, 1.45)
    slash(-51, -31.4, lambda u: 1 + 11*u + 6*u*u, lambda u: 1.45 + 0.39*u, 1.9, 0.7)
    u = clamp((35.95 - (s + 18) % pitch) / 29.3)
    arc = -31.4 - 10.4*u**1.61
    incise(np.hypot(x - arc, distance(s - 17.95 + 29.3*u)), 0.54 + 0.38*u**4, 1.37)
    slash(-51, -43.4, lambda u: -12.1 + 3.8*u, 0.68)
    slash(-21.1, -33.4, lambda u: 0.8 - 5.8*u, 0.75)
    slash(-13.5, -1.7, lambda u: -10.1 + 7.3*u, 0.83, 1.02, 0.56)
    slash(13.5, 1.7, lambda u: 16.0 - 7.9*u, 0.85, 1.02, 0.56)
    slash(51.7, 21.2, lambda u: 10.8 - 11*u - 4*u*u, 0.72)
    slash(22.1, 48, lambda u: 8.9 + 13.5*u - 2.3*u*u, 0.65)
    slash(51.7, 22.1, lambda u: -1.9 - 9.4*u - 4.6*u*u, 0.72)
    bevel = np.clip((x - 27.3)/6, 0, 1)
    slash(26.5, 30, lambda u: -.53 + 1.9*u, .88, .6)
    for sign in (-1, 1):
        a = x * sign
        for i in (1, 2):
            start = 64.8 if (i == 1) == (sign == 1) else 68.0
            limit = 101.6 if i == 1 else 102.5
            incise(np.hypot(distance(q - i * pitch / 3), a - np.clip(a, start, limit)), 0.405, 1.0)
        incise(np.hypot(distance(q), a - np.clip(a, 59.0, 75)), 0.54, 1.3)
        for y in (0, pitch/3, 2*pitch/3):
            d = np.hypot(a - 97.25, distance(q - y - 3.3))
            incise(d, 0.54, 0.35, 0.25)
    crown = smooth((abs(x) - 68) / 9) * smooth((107 - abs(x)) / 3)
    main = (1 - smooth((distance(q) - 1.18) / 1.12)) * crown
    inner = (1 - smooth((distance(q) - .65 - .45*bevel)/1.03))*smooth((x - 26.4) / 3.8)*smooth((53 - x)/1.2)
    main = np.maximum(main, inner)
    for channel in channels:
        main = np.maximum(main, 1 - smooth((abs(x - channel) - 3.15) / 1.69))
    level = 53.0 - 3.0 * (abs(x)/108)**2 - 1.7*np.cos(0.16*x)
    level = level * (1 - 0.84*main) * (1 - 0.66*cut - 0.12*shade)
    level = level * (1 - .045*np.sin(x*5.13)**22)
    rubber('tread', level, -gaussian_filter(relief, 0.82, mode='wrap'), dx, dy)

def sidewall(outer):
    width, height = 4096, 256
    y, x = np.mgrid[:height, :width]
    label_band = smooth((y - 38)/2) * smooth((163 - y)/2)
    stripes = np.sin(2*np.pi*(x + 1.05*y)/4.65)
    carrier = (0.18 + 0.085*stripes) * label_band
    level = 46 + label_band * (6 + 4*stripes)
    relief = carrier.copy()
    for center, thickness, h in [(27, 2.8, .35), (33, 1.6, .25), (42, 1.45, .25),
                                   (159, 1.5, .24), (165, 1.2, .16), (222, 2, .26), (229, 2.6, .22)]:
        ridge = np.exp(-((y - center) / thickness)**2)
        relief += h*ridge
        level += 4*ridge
    for side in (1, -1):
        middle = 1024 if side == 1 else 3072
        t = np.abs((x - middle + width/2) % width - width/2)
        ramp = smooth((t - 358) / 320)
        d = y - (42 + 113 * ramp)
        sweep = smooth((t - 357) / 9) * smooth((836 - t) / 104)
        fluted = smooth((d + 2)/3) * smooth((32*np.sin(np.pi*smooth((t-345)/480)) - d + 1)/2)*sweep
        relief = (1 - fluted)*relief + fluted*.54 + .18*np.exp(-(d/2)**2)*sweep
        level -= 11*fluted
    text = Image.new('L', (width, height))
    shields = Image.new('L', text.size)
    draw = ImageDraw.Draw(shields)

    def mark(label, cx, cy, w, h, slant=0.0, face='Arial Black'):
        font = ImageFont.truetype(f'/System/Library/Fonts/Supplemental/{face}.ttf', 112)
        left, top, right, bottom = font.getbbox(label)
        glyph = Image.new('L', (right - left, bottom - top))
        ImageDraw.Draw(glyph).text((-left, -top), label, font=font, fill=255)
        glyph = glyph.crop(glyph.getbbox()).resize((w, h), Image.Resampling.LANCZOS)
        if slant:
            glyph = glyph.transform((int(w + h * slant), h), Image.Transform.AFFINE, (1, slant, -slant*h, 0, 1, 0),
                                    resample=Image.Resampling.BICUBIC)
        text.paste(glyph, (cx - glyph.width//2, cy - h//2), glyph)

    mark('OPERA', 945, 98, 435, 71, .16)
    draw.rounded_rectangle((1188, 60, 1354, 133), 14, 255)
    mark('GOLD', 1271, 97, 135, 40, .10)
    mark('235/45 ZR18 98W', 1300, 193, 515, 34, .15)
    mark('MADE IN KOREA', 1696, 195, 208, 18, .06, 'Arial Bold')
    mark('RADIAL TUBELESS', 841, 190, 287, 20, .04, 'Arial Bold')
    mark('M+S', 607, 190, 87, 25, .07)
    mark('KUMHO', 3072, 96, 540, 75, .14)
    mark('235/45 ZR18 98W', 3245, 193, 497, 34, .15)
    mark('MADE IN KOREA', 2848, 195, 208, 18, .06, 'Arial Bold')
    for center in (132, 2048):
        draw.rounded_rectangle((center - 124, 88,
                                center + 124, 141), 5, 255)
        mark('OUTSIDE' if outer else 'INSIDE', center, 115, 212, 35)
    if not outer:
        text.paste(0, (674, 47, 1396, 148))
        shields.paste(0, (674, 47, 1396, 148))
        mark('235/45 ZR18 98W', 1024, 100, 660, 56, .1)
        mark('M+S   RADIAL TUBELESS', 1024, 55, 417, 17, .02, 'Arial Bold')
    badge = np.array(shields) / 255.
    embossed = np.array(text) / 255.
    skirt = gaussian_filter(embossed, 1.7, mode='wrap')
    level = level - 12*badge - 17*skirt*(1 - embossed)
    level = level*(1 - embossed) + (42 + 11*badge)*embossed
    relief = relief * (1 - badge) + badge*.58 + embossed*(.88 + .12*badge)
    for row, count in ((217, 84), (174, 72), (52, 44)):
        dot = (x * count / width % 1 - .5) * width/count
        pit = np.hypot(dot, (y - row)*.87)
        dimples = smooth((2.2 - pit) / 1.4)
        level -= 11*dimples
        relief += .37*dimples
    return [np.roll(image, 1024, axis=1) for image in (level, gaussian_filter(relief, .65, mode='wrap'))]


tread()
rubber('sidewall', *[np.vstack(images) for images in zip(sidewall(True), sidewall(False))], .43, .34)
