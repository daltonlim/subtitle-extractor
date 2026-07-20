# MKV -> Whisper subtitles (Apple Silicon)

This workflow extracts audio from an `.mkv` and transcribes it with OpenAI Whisper to generate subtitle files for the original video.

## 1) Install dependencies

```bash
brew install ffmpeg
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -U pip
python3 -m pip install -U openai-whisper torch
```

## 2) Make script executable

```bash
chmod +x ./generate_subtitles.sh
```

## 3) Generate subtitles

```bash
./generate_subtitles.sh "/absolute/path/to/video.mkv"
```

Optional arguments:

```bash
./generate_subtitles.sh "/absolute/path/to/video.mkv" "./output" "small" "en"
```

- `output` defaults to the MKV folder
- model default is `small` (good speed/quality for M1 Pro)
- language defaults to auto-detect

## 4) (Optional) create MKV with embedded subtitles

```bash
EMBED_SUBS=1 ./generate_subtitles.sh "/absolute/path/to/video.mkv" "./output" "small" "en"
```

This generates:
- `video.srt`
- `video.vtt`
- `video.txt`
- `video.subbed.mkv` (when `EMBED_SUBS=1`)

## Model tips for M1 Pro 32GB

- `small`: best default balance
- `medium`: better accuracy, slower
- `large-v3`: highest accuracy, much slower

If transcription is too slow, switch to `base` or `small`.

## FunASR-Nano style workflow (new script)

If you want a FunASR pipeline, use:

```bash
source .venv/bin/activate
python3 -m pip install -U funasr
chmod +x ./generate_subtitles_funasr.sh
./generate_subtitles_funasr.sh "/absolute/path/to/video.mp4"
```

Optional:

```bash
./generate_subtitles_funasr.sh "/absolute/path/to/video.mp4" "./output" "paraformer-zh"
```

Environment overrides:
- `FUNASR_VAD_MODEL` (default: `fsmn-vad`)
- `FUNASR_PUNC_MODEL` (default: `ct-punc`)
- `EMBED_SUBS=1` to mux subtitles into a `.subbed.mkv`
# subtitle-extractor
