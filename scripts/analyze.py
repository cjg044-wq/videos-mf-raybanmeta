#!/usr/bin/env python3
"""Propone los cortes: silencios, tramos sin voz y palabras dudosas.

Uso: python3 analyze.py <clip1.mp4>:<trans1.json> [<clip2.mp4>:<trans2.json> ...] [--out edit]
Escribe en --out (default: edit):
  edl_draft.json     tramos con voz (silencios >= MIN_SIL cortados, con MARGIN de aire)
  transcript_all.json palabras de todos los clips con su "src"
  report.txt          tramos, silencios, tramos sin voz (acciones/ruido) y palabras dudosas
Env: MIN_SIL=0.35  MARGIN=0.12  THR_DB (umbral absoluto; por defecto mitad entre ruido p20 y voz mediana, entre -48 y -28)
"""
import json, os, sys, subprocess
import numpy as np, soundfile as sf

MIN_SIL = float(os.environ.get('MIN_SIL', 0.35))
MARGIN = float(os.environ.get('MARGIN', 0.12))
WIN = 0.05
PROB_DUDA, LOGP_DUDA, NOSPEECH_DUDA = 0.5, -1.0, 0.6

args = [a for a in sys.argv[1:]]
out = 'edit'
if '--out' in args:
    i = args.index('--out'); out = args[i + 1]; del args[i:i + 2]
os.makedirs(out, exist_ok=True)


def rms_db(path):
    wav = os.path.join(out, '_tmp.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-ac', '1', '-ar', '16000', wav], check=True)
    x, sr = sf.read(wav); os.remove(wav)
    n = int(WIN * sr); k = len(x) // n
    fr = x[:k * n].reshape(k, n)
    return 20 * np.log10(np.sqrt((fr ** 2).mean(1)) + 1e-9), len(x) / sr


ranges, allw, rep = [], [], []
for pair in args:
    clip, trp = pair.rsplit(':', 1)
    tr = json.load(open(trp))
    words = tr['words']
    for w in words:
        w['src'] = clip
    allw += words
    db, dur = rms_db(clip)
    t = np.arange(len(db)) * WIN
    voz = np.concatenate([db[(t >= w['start']) & (t <= w['end'])] for w in words]) if words else db
    # umbral: a mitad de camino entre el ruido de fondo (percentil 20) y la mediana de la voz
    thr = float(os.environ.get('THR_DB', np.clip((np.percentile(db, 20) + np.median(voz)) / 2, -48, -28)))
    quiet = db < thr
    # silencios >= MIN_SIL
    sil, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - i) * WIN >= MIN_SIL or i == 0 or j == len(quiet):
                sil.append((i * WIN, j * WIN))
            i = j
        else:
            i += 1
    # tramos = complemento de silencios, con margen
    edges, prev = [], 0.0
    for a, b in sil:
        if a > prev:
            edges.append((prev, a))
        prev = b
    if prev < dur:
        edges.append((prev, dur))
    rep.append(f'== {clip}  ({dur:.1f} s, umbral {thr:.1f} dB)')
    for a, b in edges:
        a2, b2 = max(0, a - MARGIN), min(dur, b + MARGIN)
        ws = [w for w in words if a2 - 0.05 <= (w['start'] + w['end']) / 2 <= b2 + 0.05]
        txt = ' '.join(w['text'] for w in ws)
        if ws:
            # nunca cortar la última palabra ni el arranque real: extender a los tiempos de Whisper
            a2 = min(a2, max(0, ws[0]['start'] - 0.05)); b2 = max(b2, min(dur, ws[-1]['end'] + 0.15))
            ranges.append(dict(src=clip, start=round(a2, 2), end=round(b2, 2), punch_in=1.0, text=txt))
            rep.append(f'  VOZ   {a2:7.2f}-{b2:7.2f}  {txt}')
        else:
            rep.append(f'  SIN VOZ {a2:6.2f}-{b2:7.2f}  ({b2 - a2:.1f} s: ¿acción que suma o ruido de manos?)')
    tot_sil = sum(b - a for a, b in sil)
    rep.append(f'  silencios >= {MIN_SIL}s: {len(sil)} ({tot_sil:.1f} s)')
    # dudosas: palabras con contenido (>3 letras) poco seguras, o cualquiera casi ilegible
    dud = [w for w in words if (w.get('prob', 1) < PROB_DUDA and len(w['text'].strip(' .,;:¿?¡!')) > 3)
           or w.get('prob', 1) < 0.1]
    for s in tr.get('segments', []):
        if s.get('avg_logprob', 0) < LOGP_DUDA or s.get('no_speech_prob', 0) > NOSPEECH_DUDA:
            rep.append(f'  SEGMENTO DUDOSO {s["start"]:.2f}-{s["end"]:.2f} logp={s["avg_logprob"]} '
                       f'nospeech={s["no_speech_prob"]}: {s["text"]}')
    for w in dud:
        rep.append(f'  palabra dudosa {w["start"]:7.2f}  "{w["text"]}"  p={w["prob"]}')

# unir tramos contiguos del mismo clip si el hueco entre ellos quedó < 0.05 s
merged = []
for r in ranges:
    if merged and merged[-1]['src'] == r['src'] and r['start'] - merged[-1]['end'] < 0.05:
        merged[-1]['end'] = r['end']; merged[-1]['text'] += ' ' + r['text']
    else:
        merged.append(r)
total = sum(r['end'] - r['start'] for r in merged)
rep.append(f'== {len(merged)} tramos con voz, {total:.1f} s')
json.dump(dict(ranges=merged), open(os.path.join(out, 'edl_draft.json'), 'w'), ensure_ascii=False, indent=1)
json.dump(dict(words=allw), open(os.path.join(out, 'transcript_all.json'), 'w'), ensure_ascii=False, indent=1)
open(os.path.join(out, 'report.txt'), 'w').write('\n'.join(rep) + '\n')
print('\n'.join(rep))
