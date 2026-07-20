#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  ./generate_subtitles.sh <input.mkv> [output_dir] [model] [language]

Examples:
  ./generate_subtitles.sh "/path/video.mkv"
  ./generate_subtitles.sh "/path/video.mkv" "./subs" "small" "en"

Arguments:
  input.mkv   Required: path to MKV file
  output_dir  Optional: defaults to directory of input file
  model       Optional: Whisper model (tiny, base, small, medium, large-v3). Default: small
  language    Optional: language code (e.g. en, es, fr). Default: auto-detect

Environment:
  EMBED_SUBS=1    If set, creates a new MKV with embedded SRT subtitle track.
  WHISPER_BACKEND Optional: auto (default), mlx, faster
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" || $# -lt 1 ]]; then
  usage
  exit 0
fi

INPUT_MKV="$1"
OUTPUT_DIR="${2:-$(dirname "$INPUT_MKV")}"
MODEL="${3:-small}"
LANGUAGE="${4:-}"

if [[ ! -f "$INPUT_MKV" ]]; then
  echo "Error: input file not found: $INPUT_MKV" >&2
  exit 1
fi

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "Error: ffmpeg not found. Install with: brew install ffmpeg" >&2
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 not found." >&2
  exit 1
fi

if ! python3 - <<'PY' >/dev/null 2>&1
import mlx_whisper  # noqa: F401
from faster_whisper import WhisperModel  # noqa: F401
PY
then
  echo "Error: transcription backends are not installed in current Python environment." >&2
  echo "Install with: python3 -m pip install -U mlx-whisper faster-whisper" >&2
  exit 1
fi

mkdir -p "$OUTPUT_DIR"

BASE_NAME="$(basename "$INPUT_MKV" .mkv)"
TMP_WAV="$OUTPUT_DIR/${BASE_NAME}.whisper.tmp.wav"
SRT_OUT="$OUTPUT_DIR/${BASE_NAME}.srt"
VTT_OUT="$OUTPUT_DIR/${BASE_NAME}.vtt"
TXT_OUT="$OUTPUT_DIR/${BASE_NAME}.txt"

echo "Extracting audio from MKV..."
ffmpeg -y -i "$INPUT_MKV" -vn -ac 1 -ar 16000 -c:a pcm_s16le "$TMP_WAV"

BACKEND="${WHISPER_BACKEND:-auto}"

echo "Running transcription (backend: $BACKEND)..."
python3 "./transcribe_subtitles.py" \
  --audio "$TMP_WAV" \
  --base-output "$OUTPUT_DIR/$BASE_NAME" \
  --model "$MODEL" \
  --language "$LANGUAGE" \
  --backend "$BACKEND"

rm -f "$TMP_WAV"

if [[ ! -f "$SRT_OUT" || ! -f "$VTT_OUT" || ! -f "$TXT_OUT" ]]; then
  echo "Error: Whisper completed but expected subtitle files are missing." >&2
  exit 1
fi

echo "Subtitle files generated:"
echo "  SRT: $SRT_OUT"
echo "  VTT: $VTT_OUT"
echo "  TXT: $TXT_OUT"

if [[ "${EMBED_SUBS:-0}" == "1" ]]; then
  EMBEDDED_OUT="$OUTPUT_DIR/${BASE_NAME}.subbed.mkv"
  echo "Embedding SRT subtitle track into MKV..."
  ffmpeg -y -i "$INPUT_MKV" -i "$SRT_OUT" -c copy -c:s srt -metadata:s:s:0 language="${LANGUAGE:-und}" "$EMBEDDED_OUT"
  echo "Embedded MKV: $EMBEDDED_OUT"
fi

echo "Done."
