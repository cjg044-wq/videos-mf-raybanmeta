#!/usr/bin/env python3
"""Corta las muletillas de los tramos de edl.json.

Uso: python3 fillers.py <edl.json> <transcript_all.json> <salida_edl.json> [--keep "c1.mov@12.34|sí" ...]
Detecta (con la transcripción hecha por transcribe.py, que pide muletillas):
  - siempre: eh, ehh, ehhh, em, emm, mm, mmm, ah
  - "este" usado como muletilla: con coma/puntos suspensivos, pausa > 0,35 s después, o justo después de una coma
    ("los detalles, este cincelado"); revisar la lista: "Bueno, este modelo" también cae y se salva con --keep
  - "o sea"
  - "sí" interjección: entre comas (", sí,") o al inicio de frase seguido de coma
  - "bueno" de relleno: "así que bueno," / "y bueno," / "es que bueno," (no el "Bueno, gente" que abre)
Cada muletilla se saca del tramo partiéndolo; el corte se ajusta al punto de menor energía cercano.
Imprime la lista para revisarla; --keep conserva una (clave clip@inicio|palabra).
"""
import json, os, re, subprocess, sys
import numpy as np, soundfile as sf

S = ' .,;:¿?¡!"“”…'
ALWAYS = re.compile(r'^(e+h+|e+m+|m{2,}|a+h+|eh+m+)$')   # eh, ehh, eeh, em, emm, mmm, ah, ehm (no "me")
args = sys.argv[1:]
keep = set()
while '--keep' in args:
    i = args.index('--keep'); keep.add(args[i + 1]); del args[i:i + 2]
edl = json.load(open(args[0])); W = json.load(open(args[1]))['words']; outp = args[2]

_rms = {}
def rms(src):
    if src not in _rms:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-ac', '1', '-ar', '16000', '/tmp/_f.wav'], check=True)
        x = sf.read('/tmp/_f.wav')[0]; n = 160; k = len(x) // n
        _rms[src] = 20 * np.log10(np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(1)) + 1e-9)  # ventanas de 10 ms
    return _rms[src]

def valley(src, t, lo, hi):
    """Punto de menor energía entre lo y hi (cerca de t)."""
    db = rms(src); a, b = int(max(lo, 0) * 100), int(hi * 100)
    if b <= a + 1:
        return t
    return (a + int(np.argmin(db[a:b]))) / 100

def norm(w):
    return w['text'].strip().strip(S).lower()

fill = []
by_src = {}
for w in W:
    by_src.setdefault(w['src'], []).append(w)
for src, ws in by_src.items():
    ws.sort(key=lambda w: w['start'])
    for i, w in enumerate(ws):
        t, raw = norm(w), w['text'].strip()
        prev = ws[i - 1] if i else None; nxt = ws[i + 1] if i + 1 < len(ws) else None
        gap_next = (nxt['start'] - w['end']) if nxt else 9
        prev_punct = (prev is None) or prev['text'].strip()[-1:] in ',.…?!' or (w['start'] - prev['end'] > 0.35)
        why = None
        if ALWAYS.match(t):
            why = 'muletilla'
        elif t == 'este' and (raw.endswith((',', '…', '...')) or gap_next > 0.35
                              or (prev is not None and prev['text'].strip()[-1:] == ',')):
            why = '"este" de relleno'
        elif t == 'sea' and prev and norm(prev) == 'o':
            fill.append((src, prev, 'o sea')); why = 'o sea'
        elif t in ('sí', 'si') and raw.endswith(',') and prev_punct:
            why = '"sí" de relleno'
        elif t == 'bueno' and raw.endswith(',') and prev and norm(prev) in ('que', 'y', 'entonces'):
            why = '"bueno" de relleno'
        if why:
            fill.append((src, w, why))

ranges = edl['ranges']; cuts = []
for src, w, why in fill:
    key = f"{os.path.basename(src)}@{w['start']:.2f}|{norm(w)}"
    # Whisper suele ubicar la palabra un poco antes: alcanza con que se superponga con un tramo
    inside = [r for r in ranges if r.get('src') == src and min(r['end'], w['end'] + 0.15) - max(r['start'], w['start']) > 0.05]
    if not inside:
        continue
    if key in keep:
        print(f'  se conserva  {key}'); continue
    ws = by_src[src]; i = ws.index(w)
    pe = ws[i - 1]['end'] if i else w['start'] - 0.3
    ns = ws[i + 1]['start'] if i + 1 < len(ws) else w['end'] + 0.3
    a = valley(src, w['start'], max(pe - 0.02, w['start'] - 0.12), w['start'] + 0.06)
    b = valley(src, w['end'], w['end'] - 0.06, min(ns + 0.05, w['end'] + 0.2))
    if b - a < 0.08:
        continue
    cuts.append((src, a, b)); print(f'  corta {key:40s} {a:7.2f}-{b:7.2f}  ({why})')

new = []
for r in ranges:
    segs = [(r['start'], r['end'])]
    for src, a, b in cuts:
        if src != r.get('src'):
            continue
        nxt = []
        for s, e in segs:
            if b <= s or a >= e:
                nxt.append((s, e)); continue
            if a - s > 0.12: nxt.append((s, a))
            if e - b > 0.12: nxt.append((b, e))
        segs = nxt
    for s, e in segs:
        q = dict(r); q['start'] = round(s, 3); q['end'] = round(e, 3); new.append(q)
json.dump(dict(ranges=new), open(outp, 'w'), indent=1)
d0 = sum(r['end'] - r['start'] for r in ranges); d1 = sum(r['end'] - r['start'] for r in new)
print(f'{len(cuts)} muletillas cortadas: {d0:.1f} s -> {d1:.1f} s, {len(new)} tramos -> {outp}')
