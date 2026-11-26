#!/usr/bin/env bash
# Prepara el entorno: tipografía, dependencias y modelo Whisper small (int8, CTranslate2).
# Uso: source scripts/setup.sh   (deja exportados KIT y WHISPER_MODEL)
set -e
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; export KIT

mkdir -p ~/.fonts && cp "$KIT"/fonts/*.ttf ~/.fonts/ && fc-cache -f >/dev/null

python3 -c "import faster_whisper, librosa, soundfile, PIL, numpy" 2>/dev/null || \
  pip install --break-system-packages -q faster-whisper librosa soundfile pillow numpy

# HuggingFace suele estar bloqueado: el modelo se baja de npm (sin ejecutar scripts).
WM="${WHISPER_MODEL:-$HOME/whisper_small}"
if [ ! -f "$WM/model.bin" ]; then
  T=$(mktemp -d); ( cd "$T"
    for i in 0 1 2 3; do npm pack "@skillninja/shortmovie-telop-model-p$i" --silent --ignore-scripts >/dev/null; done
    for f in *.tgz; do mkdir -p "x_${f%.tgz}"; tar xzf "$f" -C "x_${f%.tgz}"; done )
  mkdir -p "$WM"
  cat $(ls "$T"/x_*/package/model.bin.part* | sort) > "$WM/model.bin"
  P0=$(ls -d "$T"/x_*p0*/package)
  for f in config.json tokenizer.json vocabulary.json preprocessor_config.json; do
    [ -f "$P0/$f" ] && cp "$P0/$f" "$WM/"; done
  if [ -f "$P0/model.sha256" ]; then
    EXP=$(awk '{print $1}' "$P0/model.sha256"); GOT=$(sha256sum "$WM/model.bin" | awk '{print $1}')
    [ "$EXP" = "$GOT" ] || { echo "ERROR: sha256 del modelo no coincide"; rm -f "$WM/model.bin"; return 1 2>/dev/null || exit 1; }
    echo "Modelo verificado (sha256 OK)"
  fi
  rm -rf "$T"
fi
export WHISPER_MODEL="$WM"
command -v ffmpeg >/dev/null || echo "FALTA ffmpeg"
echo "KIT=$KIT  WHISPER_MODEL=$WHISPER_MODEL"
