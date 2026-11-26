#!/usr/bin/env python3
"""Arma el video en los DOS formatos: 9:16 (1080x1920) y 3:4 (1080x1440).

Uso: python3 build.py <edl.json> <transcript_all.json> <salida_prefijo> [subs_fix.json]
  -> <prefijo>_9x16.mp4 y <prefijo>_3x4.mp4 (+ .ass de cada uno)

edl.json: {"ranges":[{"src":"clip.mp4","start":1.23,"end":4.56,"punch_in":1.0,"dx":0}, ...]}
  punch_in: zoom del tramo (1.0 = nada; 1.07 para disimular un salto con el mismo encuadre)
  dx: corrimiento horizontal del recorte 9:16 en px (+ derecha), si las manos quedan cortadas.
Env: KIT, CRF (20), LUFS (-14)
Al final verifica que ningún subtítulo (sombra incluida) entre en la zona segura.
"""
import json, os, subprocess, sys, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import subs_pov

KIT = os.environ.get('KIT', os.path.dirname(HERE))
FONTS = os.path.join(KIT, 'fonts')
CRF = os.environ.get('CRF', '20'); LUFS = float(os.environ.get('LUFS', -14))
FADE = 0.03

edl = json.load(open(sys.argv[1])); tr = json.load(open(sys.argv[2])); pre = sys.argv[3]
fix = json.load(open(sys.argv[4])) if len(sys.argv) > 4 and os.path.exists(sys.argv[4]) else {}
work = tempfile.mkdtemp(prefix='pov_')


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr[-2000:])
    return r


# 1) tramos -> dos clips por tramo (9:16 y 3:4), con fades de audio de 30 ms
lists = {'9x16': [], '3x4': []}
for i, r in enumerate(edl['ranges']):
    src = r.get('src', edl.get('src')); d = r['end'] - r['start']
    z = float(r.get('punch_in', 1.0)); dx = int(r.get('dx', 0))
    zoom = f'crop=iw/{z}:ih/{z},' if z != 1.0 else ''
    # base 3:4 a 1440x1920 (Ray-Ban Meta nativo); si la fuente es otra, se escala y recorta igual
    base = f'{zoom}scale=1440:1920:force_original_aspect_ratio=increase,crop=1440:1920,fps=30,setsar=1'
    v916 = f"crop=1080:1920:max(0\\,min(180\\,180+{dx})):0"
    fc = (f'[0:v]{base},split[a][b];[a]{v916}[v1];[b]scale=1080:1440[v2];'
          f'[0:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d={FADE},'
          f'afade=t=out:st={max(0, d - FADE):.3f}:d={FADE},asplit[a1][a2]')
    o1, o2 = f'{work}/s{i:03d}_9x16.mp4', f'{work}/s{i:03d}_3x4.mp4'
    enc = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', '-c:a', 'pcm_s16le']
    o1, o2 = o1.replace('.mp4', '.mov'), o2.replace('.mp4', '.mov')
    run(['ffmpeg', '-v', 'error', '-y', '-ss', f"{r['start']:.3f}", '-t', f'{d:.3f}', '-i', src,
         '-filter_complex', fc, '-map', '[v1]', '-map', '[a1]', *enc, o1,
         '-map', '[v2]', '-map', '[a2]', *enc, o2])
    lists['9x16'].append(o1); lists['3x4'].append(o2)
    print(f'tramo {i}: {r["start"]:.2f}-{r["end"]:.2f} ({d:.2f} s)')

# 2) audio final: loudnorm de dos pasadas sobre la concatenación (igual para ambos formatos)
for fmt, L in lists.items():
    open(f'{work}/{fmt}.txt', 'w').write(''.join(f"file '{p}'\n" for p in L))
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', f'{work}/{fmt}.txt',
         '-c', 'copy', f'{work}/base_{fmt}.mov'])
af0 = 'afade=t=in:d=0.05'
m = run(['ffmpeg', '-hide_banner', '-i', f'{work}/base_3x4.mov', '-af',
         f'{af0},loudnorm=I={LUFS}:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'])
js = json.loads(m.stderr[m.stderr.rindex('{'):m.stderr.rindex('}') + 1])
af = (f"{af0},loudnorm=I={LUFS}:TP=-1.5:LRA=11:measured_I={js['input_i']}:measured_TP={js['input_tp']}:"
      f"measured_LRA={js['input_lra']}:measured_thresh={js['input_thresh']}:offset={js['target_offset']}:"
      f"linear=true,aresample=48000,alimiter=limit=0.85:level=false")

# 3) subtítulos y render final de cada formato
ok_all = True
for fmt in ('9x16', '3x4'):
    ass, n = subs_pov.make_ass(edl, tr, fmt, fix)
    assp = f'{pre}_{fmt}.ass'; open(assp, 'w').write(ass)
    outp = f'{pre}_{fmt}.mp4'
    run(['ffmpeg', '-v', 'error', '-y', '-i', f'{work}/base_{fmt}.mov',
         '-vf', f"subtitles={assp}:fontsdir={FONTS}", '-af', af,
         '-c:v', 'libx264', '-preset', 'veryfast', '-crf', CRF, '-pix_fmt', 'yuv420p',
         '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', outp])
    # verificación de zona segura: subtítulos sobre negro, unión de todos los frames
    F = subs_pov.FORMATS[fmt]; W, H = F['W'], F['H']
    dur = float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', outp]).stdout)
    # 8 fps alcanza: cada palabra dura >= 0,25 s. Se lee frame por frame (no carga todo en memoria).
    pr = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', f'color=black:s={W}x{H}:r=8:d={dur:.2f}',
                           '-vf', f'subtitles={assp}:fontsdir={FONTS},format=gray', '-f', 'rawvideo', '-'],
                          stdout=subprocess.PIPE)
    fr = np.zeros((H, W), bool)
    while True:
        buf = pr.stdout.read(W * H)
        if len(buf) < W * H:
            break
        fr |= np.frombuffer(buf, np.uint8).reshape(H, W) > 24
    pr.wait()
    ys, xs = np.nonzero(fr)
    if len(xs):
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        ok = x0 >= F['L'] and x1 <= W - F['R'] and y0 >= F['TOP'] and y1 <= H - F['BOTTOM']
        lim = f"x {F['L']}-{W - F['R']}, y {F['TOP']}-{H - F['BOTTOM']}"
        print(f"{fmt}: {n} subtítulos, texto ocupa x {x0}-{x1}, y {y0}-{y1}  (zona libre {lim})  "
              f"{'OK' if ok else 'FUERA DE ZONA SEGURA'}")
        ok_all &= ok
    a = run(['ffmpeg', '-hide_banner', '-i', outp, '-af', 'ebur128=peak=true', '-f', 'null', '-']).stderr
    I = a[a.rindex('I:'):].split('\n')[0].strip(); P = a[a.rindex('Peak:'):].split('\n')[0].strip()
    print(f'   {outp}: {dur:.1f} s  {I}  true {P}')
print('ZONA SEGURA OK en ambos formatos' if ok_all else 'REVISAR: hay subtítulos en zona segura')
