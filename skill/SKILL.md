---
name: videos-mf-raybanmeta
description: Editar videos POV de Martin Fierro Mates grabados con los anteojos Ray-Ban Meta: cortar silencios y partes que no se entienden, mantener el hilo (1:00–2:30, máx. 3:00) y subtitular fuera de la zona segura. Entrega siempre 9:16 y 3:4.
---

# Videos MF Ray-Ban Meta (POV, primera persona)

Para Reels/TikToks grabados con los Ray-Ban Meta: la cámara es la mirada de quien habla (manos, mesa, productos, el local). Referencia (IMG_3115, nov 2026): armar un pedido de yerba Baldo para un cliente de Japón contando lo que se hace mientras se hace. Todo en español rioplatense (voseo).

**Edición mínima.** Solo tres cosas, en este orden de importancia:
1. **Cortar tiempos muertos y silencios.**
2. **Borrar las partes que no se entienden.**
3. **Mantener un hilo conductor.**

Más **subtítulos abajo, siempre fuera de la zona segura** de Instagram/TikTok. Nada de carteles, stickers, logos, b-roll, transiciones ni efectos de sonido salvo pedido (si los piden, usar los criterios de `videos-mf-hablado`).

**Entrega: SIEMPRE los dos formatos, 9:16 (1080×1920) y 3:4 (1080×1440)**, mandados juntos con SendUserFile.

**Duración: ideal entre 1:00 y 2:30; máximo absoluto 3:00** (límite de Reels). Si después de sacar silencios y desvíos el hilo completo dura más, elegir lo mejor de cada parte (gancho, un modelo destacado por caja/tema, cierre) y recortar descripciones largas ("fíjense la forma, el grosor…") hasta entrar en la ventana. Decirlo en el plan con la duración estimada.

## 1. Kit (repo de GitHub: costo de tokens ~0)

Todo el código, la tipografía y esta skill están en **https://github.com/cjg044-wq/videos-mf-raybanmeta**. No reescribir los scripts: clonar y usar.

```bash
[ -d ~/videos-mf-raybanmeta ] || git clone --depth 1 https://github.com/cjg044-wq/videos-mf-raybanmeta ~/videos-mf-raybanmeta
source ~/videos-mf-raybanmeta/scripts/setup.sh   # Outfit, dependencias, Whisper small desde npm (sha256); exporta KIT y WHISPER_MODEL
```
- `export` no persiste entre llamadas a Bash: en cada comando, anteponer `export KIT=~/videos-mf-raybanmeta WHISPER_MODEL=~/whisper_small`.
- No leer los scripts enteros salvo que algo falle: el README del repo resume cómo se usan.
- Si se mejora un script, commitear y pushear al repo (pedir acceso de escritura con `add_repo` access `push` si hace falta) y actualizar `skill/SKILL.md` del repo.
- **Videos fuente: siempre adjuntos en el chat**, nunca desde Drive. Pueden ser varios clips: ordenarlos por `creation_time` (`ffprobe -show_entries format_tags=creation_time`) y confirmar el orden si el contenido sugiere otro.

## 2. Flujo

```bash
mkdir -p edit out
python3 $KIT/scripts/transcribe.py clip1.mp4 edit/t1.json               # uno por clip
python3 $KIT/scripts/analyze.py clip1.mp4:edit/t1.json [clip2.mp4:edit/t2.json] --out edit
#   -> edit/edl_draft.json (tramos con voz), edit/transcript_all.json, edit/report.txt
# elegir ventanas (script con [(clip, inicio, fin)] que recorta edl_draft.json) -> edit/edl_sel.json
python3 $KIT/scripts/fillers.py edit/edl_sel.json edit/transcript_all.json edit/edl.json   # corta muletillas
python3 $KIT/scripts/build.py edit/edl.json edit/transcript_all.json out/<nombre> edit/subs_fix.json
python3 $KIT/scripts/safezone_check.py out/<nombre>_9x16.mp4 9x16 out/sz_9x16.jpg
python3 $KIT/scripts/safezone_check.py out/<nombre>_3x4.mp4 3x4 out/sz_3x4.jpg
python3 $KIT/scripts/transcribe.py out/<nombre>_3x4.mp4 edit/check.json   # verificación: re-transcribir el resultado
```

1. `ffprobe` y hoja de contacto (1 frame cada 3–4 s). Ray-Ban Meta graba 3:4 (normalmente 1440×1920, 30 fps); `build.py` normaliza cualquier fuente a 1440×1920 antes de armar.
2. Transcribir y analizar. Leer `report.txt`: tramos con voz, tramos **SIN VOZ**, segmentos y palabras dudosas.
3. **Escribir el hilo en 3–6 líneas**: gancho (la primera frase que engancha), los pasos en orden y el cierre/CTA.
4. **Proponer el plan y esperar el OK**: el hilo, qué se saca y por qué (silencio / no se entiende / repetido / se va del tema / ruido de manos), duración original → final, correcciones de subtítulos y dudas. **Las partes que no se entienden se listan con tiempo y transcripción tentativa: confirmar antes de borrar algo con contenido.**
5. Editar `edl.json` y `subs_fix.json`, correr `build.py` (≈3 s de proceso por segundo de video; usar timeout largo). Tiene que imprimir **"ZONA SEGURA OK en ambos formatos"**, ~−14/−15 LUFS y true peak ≤ −1 dBFS (si queda apenas arriba, bajar 0,3 dB solo el audio con `-c:v copy -af volume=-0.3dB`).
6. Mirar las hojas `sz_*.jpg` (ningún subtítulo toca el rojo) y frames de los cortes.
7. **Verificar escuchando con Whisper** (no se puede escuchar): re-transcribir el video terminado y leerlo de corrido. Tiene que sonar natural, sin frases repetidas, sin muletillas y sin palabras comidas en los bordes de los cortes (ej. un tramo que terminaba en "tuvimos que… [esperar]" y dejaba un ruido que sonaba "de"). Si falta una palabra, medir el RMS alrededor (ventanas de 50 ms) para ubicarla y agregarla como tramo.
8. Entregar los dos `.mp4` juntos con una línea: duración original → final y cantidad de cortes. En la primera entrega de una sesión, mostrar también una hoja de zona segura.

## 3. Criterios de corte

**Tiempos muertos y silencios** (`analyze.py` ya lo propone)
- Silencios **≥ 0,35 s** fuera, con **0,12 s de margen**. Umbral automático: mitad de camino entre el ruido de fondo (percentil 20) y la mediana de la voz, entre −48 y −28 dB (los Ray-Ban graban bajo: voz ~−30 dB, local ~−40 dB). Si corta palabras suaves o deja ruido, forzar `THR_DB`.
- **Al elegir ventanas a mano, nunca terminar un tramo en el inicio de la última palabra**: usar el fin del tramo de `edl_draft.json` (que ya incluye la palabra entera) y revisar el texto final de corrido (`grep Dialogue out/*_9x16.ass | sed 's/.*}//'`) para detectar palabras perdidas.
- Inicio: sacar todo lo previo a la primera palabra útil ("¿graba?", acomodarse). Final: ~0,4 s de aire después de la última palabra. **Nunca cortar la última palabra**: `analyze.py` estira cada tramo hasta el fin de la última palabra de Whisper +0,15 s.
- **Tramos SIN VOZ**: si muestran una acción que suma al hilo (abrir la caja, mostrar el producto, cerrar el paquete), dejar **hasta ~1,2 s** agregándolos a `edl.json`; si es ruido de manos (cinta, cartón, bolsa) o no suma, afuera.
- Ritmo de la referencia: un plano cada ~4–5 s.

**Partes que no se entienden**
- Candidatas: las que marca `report.txt` (palabras con contenido < 0,5 de confianza, segmentos con `avg_logprob` < −1 o `no_speech_prob` > 0,6), voz tapada por ruido u otra persona, palabras arrastradas o cortadas, balbuceos ("eh", "este…") que no sirven de pausa.
- Re-transcribir el pedazo: `transcribe.py clip.mp4 edit/x.json --start S --end E --prompt "contexto"`. Si sigue sin entenderse y no aporta al hilo, sale; si aporta, preguntar al usuario.
- Arranques en falso y tomas repetidas: quedarse con la versión más limpia y completa.
- **Frases repetidas**: si la misma idea se dice dos veces seguidas (ej. "una locura, estos días ha sido con los torpedos nuevos" y enseguida "ha sido una locura estos días con los nuevos torpedos que trajimos de orfebrería"), dejar **una sola**, la más completa. Leer el texto final buscando repeticiones.

**Muletillas: eliminarlas todas**
- `transcribe.py` pide las muletillas por defecto (con un prompt de disfluencias Whisper escribe "eh", "este", "o sea" en vez de omitirlas). `fillers.py` las corta de los tramos y ajusta cada corte al punto de menor energía.
- Se cortan: eh/ehh/em/mmm/ah; "este" de relleno (con coma, pausa después o justo después de una coma: "los detalles, este cincelado"); "o sea"; "sí" interjección entre comas; "bueno" de relleno ("así que bueno,", "y bueno,"). No se corta el "Bueno, gente" que abre una parte.
- Revisar la lista que imprime: si corta algo con contenido, conservarlo con `--keep "clip@inicio|palabra"`. Si "que bueno" o "es que" quedan pegados (Whisper les da el mismo inicio), cortar la frase desde la palabra siguiente en vez de cortar la muletilla sola.
- Whisper a veces da duración cero a una palabra o mete un "muy" de más: comparar con la transcripción sin prompt de muletillas (`--no-fillers`) cuando un pedazo suene raro.

**Hilo conductor**
- El video tiene que entenderse solo con lo que queda: gancho → pasos en orden → cierre. No reordenar salvo pedido (en un POV el orden real es parte del relato).
- Sacar desvíos ("esperá que busco la tijera"); proponer en vez de cortar los que son graciosos o humanos y no frenan el ritmo.
- Si un corte deja una frase sin sentido, ajustarlo o dejar el pedazo.
- Cortes **secos**, sin transiciones. Si dos tramos seguidos tienen casi el mismo encuadre y el salto molesta: `"punch_in": 1.07` en uno.
- En 9:16, si las manos o el producto quedan cortados en un tramo, usar `"dx"` (±180 px) en ese tramo.

## 4. Subtítulos y zonas seguras

| Formato | Abajo | Arriba | Izq. | Der. | Texto permitido |
|---|---|---|---|---|---|
| 9:16 1080×1920 | 500 | 250 | 60 | 140 | x 60–940, y 250–1420 |
| 3:4 1080×1440 | 380 | 190 | 180 | 240 | x 180–840, y 190–1060 |

El 3:4 cubre los dos modos en que las apps pueden mostrarlo (con barras o agrandado para llenar 9:16).

- **Centrado exacto en el medio del cuadro (x = 540)**: el ancho disponible es simétrico con el margen lateral más grande (9:16 x 140–940, 3:4 x 240–840), así no queda corrido a la izquierda.
- Estilo (de la referencia): **una palabra por bloque**, MAYÚSCULAS, blanco, Outfit ExtraBold 78 px angostada (ScaleX 88), **reborde negro grueso (Outline 5)** y sombra 3 para que resalte sobre cualquier fondo; palabras largas se achican solas.
- **Frases que van juntas en un solo bloque, en una línea** (no palabra por palabra), las arma `subs_pov.py` solo: **25% DE DESCUENTO** (con el símbolo % pegado al número; cualquier porcentaje), **MARTINFIERROMATES.COM.AR** (la web completa, con los puntos) y **6 CUOTAS SIN INTERÉS** (cualquier cantidad de cuotas). Para que se agrupen, las palabras tienen que estar bien escritas en `subs_fix.json` (ej. Whisper dice "en internet" → `"SIN"` y `"INTERÉS"`). Revisar en el `.ass` que salieron en un bloque.
- **Entrada con salto** (medida cuadro a cuadro en la referencia): la palabra arranca al 80 %, en ~45 ms se pasa al **135 %** y en ~130 ms se acomoda al 100 %, subiendo 18 px. La posición de reposo queda 18 px arriba del límite para que el salto arranque justo en el borde de la zona segura y nunca la pise; el pico se limita en palabras largas para no salirse a los costados. Variables `OUTLINE`, `SHADOW` y `POP_*` en `subs_pov.py`. La referencia ponía los subtítulos dentro de la zona tapada: **no copiar esa altura**.
- Cada palabra va desde su inicio (+0,1 s, Whisper adelanta) hasta la siguiente; mínimo 0,25 s; tras una pausa, hasta 0,2 s más (máx. 0,8 s).
- Correcciones en `subs_fix.json`, con clave `"<clip>@<inicio con 2 decimales>|<palabra>"` (ej. `"c5_4309.mov@9.62|paca": "ALPACA"`; `""` borra). Con varios clips usar siempre el prefijo del clip, y el `|palabra` cuando dos palabras comparten inicio. Generar las claves con un script que busque cada palabra en `transcript_all.json` por clip, tiempo aproximado y texto (no tipear tiempos redondeados a mano). Si Whisper pierde una palabra, agregarla en el bloque vecino (ej. `"caja": "OTRA CAJA"`). Whisper suele errar: Baldo ("valdas"), burbuja ("buruja"), embalar ("envalar"), stickers, marcas (Canarias, Pindaré, Kurupí, Verdecita, Sara, Rei Verde), "Martin Fierro Mates", trajimos ("trabajimos", "tratamos"), yerbas (¡"drogas"!), stock ("esto"), cincelado, alpaca. Modelos de bombillas/bombillones: Timbó, Ceibo, Araucaria, Aguaribay, Curupí, semi-curvo; "el artesano" ("hortel de zona"). Confirmar las dudas con el usuario.
- Sin colores de resaltado salvo pedido (si lo piden: naranja #F6A866).

## 5. Audio y salida

- Sin música ni efectos salvo pedido. `build.py`: fades de 30 ms por tramo, fade de 50 ms al inicio, loudnorm de dos pasadas a −14 LUFS, limitador; H.264 CRF 20, AAC 192 k, 30 fps. No se puede escuchar: medir y decirlo.
- Sin estabilización ni corrección de color salvo pedido.
- Links de Instagram no se pueden abrir desde acá: pedir una grabación de pantalla con sonido.
