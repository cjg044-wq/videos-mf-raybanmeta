#!/usr/bin/env python3
"""Subtítulos POV: una palabra por bloque, MAYÚSCULAS, blanco con sombra, fuera de la zona segura.

Uso (CLI):  python3 subs_pov.py <edl.json> <transcripcion.json> <9x16|3x4> <salida.ass> [subs_fix.json]
subs_fix.json: {"<start con 2 decimales>": "TEXTO"}  ("" borra la palabra)
Los tiempos de las palabras se pasan al tiempo del video cortado según los tramos de edl.json.
"""
import json, os, sys
from PIL import ImageFont

KIT = os.environ.get('KIT', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FONT = os.path.join(KIT, 'fonts', 'Outfit-ExtraBold.ttf')

# Zonas seguras (lo que tapan Instagram Reels y TikTok). Ver README.
FORMATS = {
    # 1080x1920: abajo 500, arriba 250, izq 60, der 140
    '9x16': dict(W=1080, H=1920, L=60, R=140, TOP=250, BOTTOM=500),
    # 1080x1440: unión conservadora de "letterbox" (barras de 240 px) y "zoom para llenar 9:16"
    # (escala x1,333 y recorta 180 px por lado): abajo 380, arriba 190, izq 180, der 240
    '3x4': dict(W=1080, H=1440, L=180, R=240, TOP=190, BOTTOM=380),
}
FS = int(os.environ.get('FS', 78))
SCALEX = 88
SHIFT = float(os.environ.get('SHIFT', 0.10))   # Whisper adelanta los inicios
MIN_DUR, HOLD, MAX_HOLD = 0.25, 0.20, 0.80
STRIP = ' .,;:¿?¡!"“”…'


def ts(t):
    t = max(t, 0.0)
    cs = int(round(t * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def fit_size(text, avail):
    """Tamaño de letra para que la palabra entre en el ancho disponible (con 5% de margen)."""
    fs = FS
    while fs > 40:
        w = ImageFont.truetype(FONT, fs).getlength(text) * SCALEX / 100 + 12  # + sombra/borde
        if w <= avail * 0.95:
            return fs
        fs -= 2
    return fs


def map_words(edl, words, fix):
    """Palabras -> [(inicio, fin, TEXTO)] en el tiempo del video cortado."""
    items, off = [], 0.0
    default_src = edl.get('src')
    for r in edl['ranges']:
        rs, re_ = r['start'], r['end']
        src = r.get('src', default_src)
        for w in words:
            if w.get('src', src) != src:
                continue
            mid = (w['start'] + w['end']) / 2
            if not (rs <= mid <= re_):
                continue
            key = f"{w['start']:.2f}"
            txt = fix.get(key, w.get('text') or w.get('word') or '')
            txt = txt.strip().strip(STRIP).upper()
            if not txt:
                continue
            s = off + max(w['start'], rs) - rs + SHIFT
            e = off + min(w['end'], re_) - rs + SHIFT
            items.append([s, min(e, off + re_ - rs), txt])
        off += re_ - rs
    return items, off


def make_ass(edl, transcript, fmt, fix=None):
    F = FORMATS[fmt]
    words = transcript.get('words') or [w for s in transcript.get('segments', []) for w in s.get('words', [])]
    words = [w for w in words if w.get('type', 'word') == 'word']
    items, total = map_words(edl, words, fix or {})
    avail = F['W'] - F['L'] - F['R']
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {F['W']}
PlayResY: {F['H']}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: POV,Outfit ExtraBold,{FS},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,{SCALEX},100,1,0,1,2,4,2,{F['L']},{F['R']},{F['BOTTOM']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    out = []
    for i, (s, e, t) in enumerate(items):
        nxt = items[i + 1][0] if i + 1 < len(items) else total
        end = nxt if nxt - e < HOLD else min(e + HOLD, s + MAX_HOLD, nxt)
        end = max(end, s + MIN_DUR)
        if i + 1 < len(items):
            end = min(end, nxt)          # nunca dos palabras a la vez
        end = min(end, total)
        if end - s < 0.08:
            continue
        fs = fit_size(t, avail)
        fs_tag = '' if fs == FS else f'\\fs{fs}'
        pop = f'\\fscx{int(SCALEX * .75)}\\fscy75\\t(0,90,\\fscx{SCALEX}\\fscy100)'
        out.append(f"Dialogue: 0,{ts(s)},{ts(end)},POV,,0,0,0,,{{{fs_tag}{pop}}}{t}")
    return head + '\n'.join(out) + '\n', len(out)


if __name__ == '__main__':
    edl = json.load(open(sys.argv[1])); tr = json.load(open(sys.argv[2]))
    fix = json.load(open(sys.argv[5])) if len(sys.argv) > 5 and os.path.exists(sys.argv[5]) else {}
    ass, n = make_ass(edl, tr, sys.argv[3], fix)
    open(sys.argv[4], 'w').write(ass)
    print(n, 'subtítulos ->', sys.argv[4])
