#!/usr/bin/env bash

set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  ./generate_subtitles_funasr.sh <input_video_or_audio> [output_dir] [asr_model]

Examples:
  ./generate_subtitles_funasr.sh "/path/video.mkv"
  ./generate_subtitles_funasr.sh "/path/video.mp4" "./subs" "paraformer-zh"

Arguments:
  input_video_or_audio  Required: source media path (mkv, mp4, wav, etc)
  output_dir            Optional: defaults to source file directory
  asr_model             Optional: FunASR model id. Default: paraformer-zh

Environment:
  EMBED_SUBS=1          If set and input is .mkv/.mp4, creates .subbed.mkv with SRT track.
  FUNASR_VAD_MODEL      Optional: default fsmn-vad
  FUNASR_PUNC_MODEL     Optional: default ct-punc
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" || $# -lt 1 ]]; then
  usage
  exit 0
fi

INPUT_MEDIA="$1"
OUTPUT_DIR="${2:-$(dirname "$INPUT_MEDIA")}"
ASR_MODEL="${3:-paraformer-zh}"
VAD_MODEL="${FUNASR_VAD_MODEL:-fsmn-vad}"
PUNC_MODEL="${FUNASR_PUNC_MODEL:-ct-punc}"

if [[ ! -f "$INPUT_MEDIA" ]]; then
  echo "Error: input file not found: $INPUT_MEDIA" >&2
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
from funasr import AutoModel  # noqa: F401
PY
then
  echo "Error: FunASR is not installed in current Python environment." >&2
  echo "Install with: python3 -m pip install -U funasr" >&2
  exit 1
fi

mkdir -p "$OUTPUT_DIR"

INPUT_FILENAME="$(basename "$INPUT_MEDIA")"
BASE_NAME="${INPUT_FILENAME%.*}"
TMP_WAV="$OUTPUT_DIR/${BASE_NAME}.funasr.tmp.wav"
BASE_OUTPUT="$OUTPUT_DIR/${BASE_NAME}"
SRT_OUT="${BASE_OUTPUT}.srt"
VTT_OUT="${BASE_OUTPUT}.vtt"
TXT_OUT="${BASE_OUTPUT}.txt"

echo "Extracting audio from media..."
ffmpeg -y -i "$INPUT_MEDIA" -vn -ac 1 -ar 16000 -c:a pcm_s16le "$TMP_WAV"

echo "Running FunASR transcription..."
python3 "./transcribe_funasr_subtitles.py" \
  --audio "$TMP_WAV" \
  --base-output "$BASE_OUTPUT" \
  --model "$ASR_MODEL" \
  --vad-model "$VAD_MODEL" \
  --punc-model "$PUNC_MODEL"

rm -f "$TMP_WAV"

if [[ ! -f "$SRT_OUT" || ! -f "$VTT_OUT" || ! -f "$TXT_OUT" ]]; then
  echo "Error: FunASR completed but expected subtitle files are missing." >&2
  exit 1
fi

echo "Subtitle files generated:"
echo "  SRT: $SRT_OUT"
echo "  VTT: $VTT_OUT"
echo "  TXT: $TXT_OUT"

if [[ "${EMBED_SUBS:-0}" == "1" ]]; then
  EMBEDDED_OUT="$OUTPUT_DIR/${BASE_NAME}.subbed.mkv"
  echo "Embedding SRT subtitle track into MKV..."
  ffmpeg -y -i "$INPUT_MEDIA" -i "$SRT_OUT" -c copy -c:s srt "$EMBEDDED_OUT"
  echo "Embedded MKV: $EMBEDDED_OUT"
fi

echo "Done."
