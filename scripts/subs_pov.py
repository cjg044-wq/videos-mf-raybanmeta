#!/usr/bin/env python3
"""Subtítulos POV: una palabra por bloque (salvo frases agrupadas: 25% DE DESCUENTO, MARTINFIERROMATES.COM.AR, 6 CUOTAS SIN INTERÉS), MAYÚSCULAS, blanco con sombra, fuera de la zona segura.

Uso (CLI):  python3 subs_pov.py <edl.json> <transcripcion.json> <9x16|3x4> <salida.ass> [subs_fix.json]
subs_fix.json: {"<start con 2 decimales>": "TEXTO"} o {"<start>|<palabra>": ...}; con varios clips, prefijo "<clip>@" (ej. "c5.mov@9.62|paca")  ("" borra)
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
OUTLINE = int(os.environ.get('OUTLINE', 5))   # reborde negro grueso para que resalte sobre cualquier fondo
SHADOW = int(os.environ.get('SHADOW', 3))
# Entrada con salto (copiada cuadro a cuadro del video de referencia, 30 fps):
# arranca al 80 %, en ~45 ms se pasa al 135 % y en ~130 ms se acomoda al 100 %; sube 18 px mientras tanto.
POP_FROM, POP_PEAK, T_PEAK, T_END, JUMP = 80, 135, 45, 130, 18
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
    """Palabras -> [(inicio, fin, TEXTO)] en el tiempo del video cortado.
    Cada palabra va al tramo con el que más se superpone (Whisper suele estirar el fin de una
    palabra sobre un silencio que se cortó); se descarta solo si casi no queda dentro de ningún tramo."""
    default_src = edl.get('src')
    segs, off = [], 0.0
    for r in edl['ranges']:
        segs.append((r.get('src', default_src), r['start'], r['end'], off))
        off += r['end'] - r['start']
    items = []
    for w in words:
        best = None
        for src, rs, re_, o in segs:
            if w.get('src', src) != src:
                continue
            ov = min(w['end'], re_) - max(w['start'], rs)
            if ov > 0 and (best is None or ov > best[0]):
                best = (ov, rs, re_, o)
        dur = max(w['end'] - w['start'], 0.01)
        if best is None or best[0] < min(0.08, 0.4 * dur):
            continue
        ov, rs, re_, o = best
        raw = (w.get('text') or w.get('word') or '').strip()
        # clave "inicio|palabra" (desempata palabras con el mismo inicio) o solo "inicio"
        k2, k1 = f"{w['start']:.2f}|{raw.strip(STRIP)}", f"{w['start']:.2f}"
        sb = os.path.basename(str(w.get('src', default_src) or ''))
        # orden: "clip@inicio|palabra", "clip@inicio", "inicio|palabra", "inicio"
        txt = next((fix[k] for k in (f'{sb}@{k2}', f'{sb}@{k1}', k2, k1) if k in fix), raw)
        txt = txt.strip().strip(STRIP).upper()
        if not txt:
            continue
        s = o + max(w['start'], rs) - rs + SHIFT
        e = o + min(w['end'], re_) - rs + SHIFT
        items.append([s, min(e, o + re_ - rs), txt])
    items.sort(key=lambda x: x[0])
    # palabras que arrancan casi juntas (< 0,12 s) van en el mismo bloque, así no se pisan
    merged = []
    for it in items:
        if merged and it[0] - merged[-1][0] < 0.12:
            merged[-1][1] = max(merged[-1][1], it[1]); merged[-1][2] += ' ' + it[2]
        else:
            merged.append(it)
    return group_phrases(merged), off


# --- Frases que van juntas en un solo bloque (una sola línea), en vez de palabra por palabra ---
# "25% DE DESCUENTO" (con el símbolo pegado), "MARTINFIERROMATES.COM.AR" y "6 CUOTAS SIN INTERÉS".
NUMS = {'UNO': '1', 'UNA': '1', 'DOS': '2', 'TRES': '3', 'CUATRO': '4', 'CINCO': '5', 'SEIS': '6',
        'SIETE': '7', 'OCHO': '8', 'NUEVE': '9', 'DIEZ': '10', 'DOCE': '12', 'DIECIOCHO': '18',
        'QUINCE': '15', 'VEINTE': '20', 'TREINTA': '30', 'CUARENTA': '40', 'CINCUENTA': '50'}
MAX_GAP = 0.8   # si entre dos palabras hay más de esto, no se agrupan


def _norm(t):
    import unicodedata
    t = unicodedata.normalize('NFD', t.upper())
    return ''.join(c for c in t if unicodedata.category(c) != 'Mn').strip(STRIP)


def _num(t):
    n = _norm(t).replace('%', '')
    return n if n.isdigit() else NUMS.get(n)


def _match(toks, i):
    """Devuelve (cantidad de bloques, texto) si en toks[i:] arranca una frase a agrupar."""
    T = [_norm(x) for x in toks[i:i + 8]]
    if not T:
        return None
    # web: MARTINFIERROMATES [.COM | COM | PUNTO COM] [.AR | AR | PUNTO AR]
    if 'MARTINFIERROMATES' in T[0].replace(' ', '').replace('.', ''):
        k = 1
        while k < len(T) and T[k].replace('.', '') in ('COM', 'AR', 'PUNTO', 'COMAR', 'COM AR'):
            k += 1
        return k, 'MARTINFIERROMATES.COM.AR'
    n = _num(toks[i])
    if n is None:
        return None
    # porcentaje: 25 % | 25% | 25 POR CIENTO  [DE DESCUENTO]
    k = None
    if T[0].endswith('%'):
        k = 1
    elif len(T) > 1 and T[1] == '%':
        k = 2
    elif len(T) > 2 and T[1] == 'POR' and T[2] == 'CIENTO':
        k = 3
    if k:
        txt = f'{n}%'
        if T[k:k + 2] == ['DE', 'DESCUENTO']:
            k += 2; txt += ' DE DESCUENTO'
        return k, txt
    # cuotas: 6 CUOTAS [SIN INTERÉS | FIJAS]
    if len(T) > 1 and T[1] == 'CUOTAS':
        k, txt = 2, f'{n} CUOTAS'
        if T[2:4] == ['SIN', 'INTERES']:
            k += 2; txt += ' SIN INTERÉS'
        elif T[2:3] == ['FIJAS']:
            k += 1; txt += ' FIJAS'
        return k, txt
    return None


def group_phrases(items):
    out, i = [], 0
    toks = [it[2] for it in items]
    while i < len(items):
        m = _match(toks, i)
        if m:
            k, txt = m
            # no juntar a través de un hueco largo (otro tramo / otra frase)
            j = i + 1
            while j < i + k and items[j][0] - items[j - 1][1] <= MAX_GAP:
                j += 1
            if j == i + k:
                out.append([items[i][0], items[i + k - 1][1], txt]); i += k; continue
        out.append(items[i]); i += 1
    return out


def make_ass(edl, transcript, fmt, fix=None):
    F = FORMATS[fmt]
    words = transcript.get('words') or [w for s in transcript.get('segments', []) for w in s.get('words', [])]
    words = [w for w in words if w.get('type', 'word') == 'word']
    items, total = map_words(edl, words, fix or {})
    # centrado exacto en el medio del cuadro: ancho simétrico respetando el margen más grande
    avail = F['W'] - 2 * max(F['L'], F['R'])
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {F['W']}
PlayResY: {F['H']}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: POV,Outfit ExtraBold,{FS},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,{SCALEX},100,1,0,1,{OUTLINE},{SHADOW},2,{F['L']},{F['R']},{F['BOTTOM']},1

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
        # el pico del salto no puede salirse de la zona libre: se limita para palabras largas
        w_px = ImageFont.truetype(FONT, fs).getlength(t) * SCALEX / 100 + 2 * OUTLINE
        peak = max(100, min(POP_PEAK, int(100 * avail * 0.98 / w_px)))
        sx = lambda pct: int(SCALEX * pct / 100)
        x, y = F['W'] // 2, F['H'] - F['BOTTOM'] - JUMP   # reposo 18 px arriba: el salto arranca en el límite
        pop = (f'\\move({x},{y + JUMP},{x},{y},0,{T_END})'
               f'\\fscx{sx(POP_FROM)}\\fscy{POP_FROM}'
               f'\\t(0,{T_PEAK},\\fscx{sx(peak)}\\fscy{peak})'
               f'\\t({T_PEAK},{T_END},\\fscx{SCALEX}\\fscy100)')
        out.append(f"Dialogue: 0,{ts(s)},{ts(end)},POV,,0,0,0,,{{{fs_tag}{pop}}}{t}")
    return head + '\n'.join(out) + '\n', len(out)


if __name__ == '__main__':
    edl = json.load(open(sys.argv[1])); tr = json.load(open(sys.argv[2]))
    fix = json.load(open(sys.argv[5])) if len(sys.argv) > 5 and os.path.exists(sys.argv[5]) else {}
    ass, n = make_ass(edl, tr, sys.argv[3], fix)
    open(sys.argv[4], 'w').write(ass)
    print(n, 'subtítulos ->', sys.argv[4])
