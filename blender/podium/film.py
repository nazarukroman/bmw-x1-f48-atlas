import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

root = Path(__file__).resolve().parents[2]
assets = root / 'public/inspection'
frames = Path(sys.argv[1])
config = json.loads((assets / 'corner-camera.json').read_text())
left, top, right, bottom = config['crop']
panel_width = 460
panel_height = round(panel_width * (bottom-top) / (right-left))
background = (48, 52, 58)
font_path = next(path for path in [
    '/System/Library/Fonts/Supplemental/Arial.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
] if Path(path).is_file())
label_font = ImageFont.truetype(font_path, 21)
angle_font = ImageFont.truetype(font_path, 17)
photo = Image.open(assets/'corner-photo.jpg').convert('RGB').resize((panel_width, panel_height), Image.Resampling.LANCZOS)


def panel(path):
    with Image.open(path) as source:
        surface = Image.new('RGBA', source.size, (*background, 255))
        surface.alpha_composite(source.convert('RGBA'))
        return ImageOps.fit(surface.convert('RGB'), photo.size, Image.Resampling.LANCZOS)


width = 3*panel_width+4
height = (panel_height+95)//2*2
command = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{width}x{height}',
           '-framerate', '24', '-i', '-', '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17',
           '-movflags', '+faststart', str(assets/'corner-orbit.mp4')]
sequence = [0]*15 + list(range(61)) + [60]*14 + list(range(59, -1, -1)) + [0]*10
with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
    for i in sequence:
        slide = Image.new('RGB', (width, height), (37, 41, 46))
        draw = ImageDraw.Draw(slide)
        images = (photo, panel(frames/f'blender-{i:02}.png'), panel(frames/f'three-{i:02}.png'))
        for col, (title, picture) in enumerate(zip(('Фотография · исходный ракурс', 'Blender · Cycles', 'Three.js · WebGPU'), images)):
            x = col*(panel_width+2)
            draw.text((x+16, 13), title, font=label_font, fill='#f0f2f4')
            slide.paste(picture, (x, 46))
        label = f'Переднее левое крыло, фара и колесо   ·   Поворот камеры {round(math.degrees(i*.02))}°'
        draw.text((16, panel_height+57), label, font=angle_font, fill='#dde1e5')
        encoder.stdin.write(slide.tobytes())
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError('Video encoding failed')
