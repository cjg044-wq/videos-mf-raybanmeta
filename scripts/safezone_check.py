#!/usr/bin/env python3
"""Hoja de control: frames del video final con las zonas seguras pintadas en rojo.

Uso: python3 safezone_check.py <video.mp4> <9x16|3x4> <salida.jpg> [t1 t2 ...]
Sin tiempos, toma 6 frames repartidos. Mirar que ningún subtítulo toque el rojo.
"""
import os, subprocess, sys, tempfile
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from subs_pov import FORMATS

vid, fmt, out = sys.argv[1:4]
F = FORMATS[fmt]
dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', vid],
                           capture_output=True, text=True).stdout)
ts = [float(t) for t in sys.argv[4:]] or [dur * (i + .5) / 6 for i in range(6)]
tiles = []
for t in ts:
    p = tempfile.mktemp(suffix='.png')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', vid, '-frames:v', '1', p], check=True)
    im = Image.open(p).convert('RGBA'); os.remove(p)
    ov = Image.new('RGBA', im.size); d = ImageDraw.Draw(ov); W, H = im.size; red = (255, 0, 0, 90)
    d.rectangle([0, H - F['BOTTOM'], W, H], fill=red); d.rectangle([0, 0, W, F['TOP']], fill=red)
    d.rectangle([0, 0, F['L'], H], fill=red); d.rectangle([W - F['R'], 0, W, H], fill=red)
    im = Image.alpha_composite(im, ov).convert('RGB')
    ImageDraw.Draw(im).text((10, 10), f'{t:.1f}s', fill=(255, 255, 0))
    tiles.append(im.resize((W // 3, H // 3)))
w, h = tiles[0].size
sheet = Image.new('RGB', (w * len(tiles), h))
for i, t in enumerate(tiles):
    sheet.paste(t, (i * w, 0))
sheet.save(out, quality=85)
print('->', out)
