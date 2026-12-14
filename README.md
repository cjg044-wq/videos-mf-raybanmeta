# videos-mf-raybanmeta

Kit para editar videos POV de **Martin Fierro Mates** grabados con los anteojos **Ray-Ban Meta**.
Lo usa la skill `videos-mf-raybanmeta` de Claude. Edición mínima: cortar silencios, borrar lo que no se
entiende, mantener el hilo (videos de 1:00 a 2:30, máximo 3:00), y subtítulos fuera de la zona segura. **Siempre se entregan dos versiones: 9:16 y 3:4.**

## Uso rápido

```bash
git clone --depth 1 https://github.com/cjg044-wq/videos-mf-raybanmeta ~/videos-mf-raybanmeta
source ~/videos-mf-raybanmeta/scripts/setup.sh          # tipografía, dependencias, Whisper (exporta KIT y WHISPER_MODEL)

mkdir -p edit out
python3 $KIT/scripts/transcribe.py clip1.mp4 edit/t1.json             # uno por clip
python3 $KIT/scripts/analyze.py clip1.mp4:edit/t1.json --out edit      # -> edl_draft.json, transcript_all.json, report.txt
cp edit/edl_draft.json edit/edl_sel.json   # editar: sacar tramos que se van del tema o no se entienden
python3 $KIT/scripts/fillers.py edit/edl_sel.json edit/transcript_all.json edit/edl.json
python3 $KIT/scripts/build.py edit/edl.json edit/transcript_all.json out/video edit/subs_fix.json
python3 $KIT/scripts/safezone_check.py out/video_9x16.mp4 9x16 out/sz_9x16.jpg
python3 $KIT/scripts/safezone_check.py out/video_3x4.mp4 3x4 out/sz_3x4.jpg
```

## Scripts

| Script | Qué hace |
|---|---|
| `setup.sh` | Instala Outfit ExtraBold, dependencias y Whisper *small* int8 desde npm (verifica sha256). |
| `transcribe.py` | Whisper local con tiempo y confianza por palabra; pide las muletillas (`--no-fillers` lo apaga). `--start/--end` para re-transcribir un pedazo; `--prompt` para dar contexto. |
| `analyze.py` | Silencios ≥ 0,35 s (margen 0,12 s), tramos sin voz y palabras/segmentos dudosos. Escribe `edl_draft.json` y `report.txt`. |
| `fillers.py` | Corta muletillas (eh, este, o sea, sí, bueno de relleno) de los tramos, ajustando cada corte al punto de menor energía. |
| `subs_pov.py` | ASS de una palabra por bloque (salvo **25% DE DESCUENTO**, **MARTINFIERROMATES.COM.AR** y **6 CUOTAS SIN INTERÉS**, que van juntas en una línea), MAYÚSCULAS, blanco con reborde negro grueso, entrada con salto (80→135→100 %, sube 18 px); achica palabras largas para que entren. |
| `build.py` | Corta (fades de 30 ms), arma **9:16 y 3:4**, subtítulos, loudnorm −14 LUFS, y **verifica** que ningún subtítulo toque la zona segura. |
| `safezone_check.py` | Hoja de frames con las zonas tapadas pintadas de rojo. |

`edl.json`: `{"ranges":[{"src":"clip1.mp4","start":1.23,"end":4.56,"punch_in":1.0,"dx":0}]}`
(`dx` corre el recorte 9:16 a izquierda/derecha, ±180 px). `subs_fix.json`: `{"c5_4309.mov@9.62|paca": "ALPACA"}` (clip@inicio con 2 decimales|palabra; también valen `"9.62"` o `"9.62|paca"` con un solo clip; `""` la borra).

## Zonas seguras

| Formato | Tamaño | Abajo | Arriba | Izq. | Der. | Texto permitido |
|---|---|---|---|---|---|---|
| 9:16 | 1080×1920 | 500 | 250 | 60 | 140 | x 60–940, y 250–1420 |
| 3:4 | 1080×1440 | 380 | 190 | 180 | 240 | x 180–840, y 190–1060 |

El 3:4 usa la unión de los dos modos en que Instagram/TikTok pueden mostrarlo (con barras arriba/abajo, o
agrandado para llenar 9:16 recortando 180 px por lado), así los subtítulos quedan visibles en ambos casos.

Tipografía: Outfit (SIL Open Font License, ver `fonts/OFL-Outfit.txt`).
