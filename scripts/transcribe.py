#!/usr/bin/env python3
"""Transcribe con Whisper local (faster-whisper) con tiempos y confianza por palabra.

Uso: python3 transcribe.py <video_o_audio> <salida.json> [--start S --end E] [--prompt "texto"]
  Por defecto pide las muletillas (eh, este, o sea) para que fillers.py las pueda cortar; --no-fillers lo apaga.
  --start/--end: transcribir solo un pedazo (para re-transcribir partes dudosas);
                 los tiempos de salida quedan en el tiempo del video original.
Salida: {"words":[{text,start,end,prob}], "segments":[{start,end,text,avg_logprob,no_speech_prob}]}
"""
import argparse, json, os, subprocess, tempfile

# Con este contexto Whisper transcribe las muletillas ("eh", "este", "o sea") en vez de omitirlas.
PROMPT_FILLERS = "Eh, ehh, este... mmm, o sea, eh, bueno. Ehhh, nos sigue llegando, eh, mercadería."
PROMPT_BASE = ("Martin Fierro Mates. Yerba Baldo, Canarias, Pindaré, Kurupí, Verdecita, Sara, "
               "Rei Verde. Termos, mates, bombillas. Español rioplatense.")

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('out')
ap.add_argument('--start', type=float, default=0.0); ap.add_argument('--end', type=float)
ap.add_argument('--prompt', default='')
ap.add_argument('--no-fillers', action='store_true',
                help='no pedir muletillas (por defecto se piden para poder cortarlas)')
a = ap.parse_args()

from faster_whisper import WhisperModel
model = WhisperModel(os.environ.get('WHISPER_MODEL', os.path.expanduser('~/whisper_small')),
                     device='cpu', compute_type='int8')

wav = tempfile.mktemp(suffix='.wav')
cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', str(a.start)]
if a.end: cmd += ['-to', str(a.end)]
subprocess.run(cmd + ['-i', a.src, '-ac', '1', '-ar', '16000', wav], check=True)

import soundfile as sf
audio = sf.read(wav, dtype='float32')[0]  # array: evita el decodificador de PyAV
segs, _ = model.transcribe(audio, language='es', word_timestamps=True, vad_filter=False,
                           beam_size=5, initial_prompt=(('' if a.no_fillers else PROMPT_FILLERS + ' ') + a.prompt + ' ' + PROMPT_BASE).strip(),
                           condition_on_previous_text=False)
words, segments = [], []
for s in segs:
    segments.append(dict(start=round(s.start + a.start, 3), end=round(s.end + a.start, 3),
                         text=s.text.strip(), avg_logprob=round(s.avg_logprob, 3),
                         no_speech_prob=round(s.no_speech_prob, 3)))
    for w in s.words or []:
        words.append(dict(text=w.word.strip(), start=round(w.start + a.start, 3),
                          end=round(w.end + a.start, 3), prob=round(w.probability, 3)))
os.remove(wav)
json.dump(dict(words=words, segments=segments), open(a.out, 'w'), ensure_ascii=False, indent=1)
print(f'{len(words)} palabras, {len(segments)} segmentos -> {a.out}')
