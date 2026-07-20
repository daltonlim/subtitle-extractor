#!/usr/bin/env python3

from __future__ import annotations

import argparse
import wave
from pathlib import Path

from funasr import AutoModel


def format_srt_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours = total_ms // 3_600_000
    total_ms %= 3_600_000
    minutes = total_ms // 60_000
    total_ms %= 60_000
    secs = total_ms // 1000
    millis = total_ms % 1000
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def format_vtt_timestamp(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    hours = total_ms // 3_600_000
    total_ms %= 3_600_000
    minutes = total_ms // 60_000
    total_ms %= 60_000
    secs = total_ms // 1000
    millis = total_ms % 1000
    return f"{hours:02}:{minutes:02}:{secs:02}.{millis:03}"


def wav_duration_seconds(path: str) -> float:
    with wave.open(path, "rb") as wav_f:
        frame_count = wav_f.getnframes()
        frame_rate = wav_f.getframerate()
    return float(frame_count) / float(frame_rate)


def split_text_to_chunks(text: str, max_chars: int = 28) -> list[str]:
    text = text.strip()
    if not text:
        return []

    separators = "。！？!?；;，,"
    chunks: list[str] = []
    current = ""
    for ch in text:
        current += ch
        if ch in separators and len(current) >= max_chars // 2:
            chunks.append(current.strip())
            current = ""
        elif len(current) >= max_chars:
            chunks.append(current.strip())
            current = ""
    if current.strip():
        chunks.append(current.strip())
    return chunks


def build_segments(result: dict, audio_duration: float) -> list[dict]:
    sentence_info = result.get("sentence_info") or []
    segments: list[dict] = []

    for item in sentence_info:
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        start_s = float(item.get("start", 0)) / 1000.0
        end_s = float(item.get("end", 0)) / 1000.0
        if end_s <= start_s:
            end_s = min(audio_duration, start_s + 2.0)
        segments.append({"start": start_s, "end": end_s, "text": text})

    if segments:
        return segments

    full_text = str(result.get("text", "")).strip()
    if not full_text:
        raise RuntimeError("FunASR returned no text.")

    # Fallback: build pseudo subtitle segments across the whole audio duration
    # so we never output a single giant block.
    text_chunks = split_text_to_chunks(full_text)
    if not text_chunks:
        text_chunks = [full_text]
    seg_count = len(text_chunks)
    seg_duration = audio_duration / float(seg_count)
    out: list[dict] = []
    for i, chunk in enumerate(text_chunks):
        start_s = i * seg_duration
        end_s = audio_duration if i == seg_count - 1 else (i + 1) * seg_duration
        out.append({"start": start_s, "end": end_s, "text": chunk})
    return out


def write_outputs(base: Path, segments: list[dict]) -> None:
    srt_path = Path(f"{base}.srt")
    vtt_path = Path(f"{base}.vtt")
    txt_path = Path(f"{base}.txt")

    with srt_path.open("w", encoding="utf-8") as srt_f:
        for i, seg in enumerate(segments, start=1):
            srt_f.write(f"{i}\n")
            srt_f.write(
                f"{format_srt_timestamp(seg['start'])} --> {format_srt_timestamp(seg['end'])}\n"
            )
            srt_f.write(f"{seg['text']}\n\n")

    with vtt_path.open("w", encoding="utf-8") as vtt_f:
        vtt_f.write("WEBVTT\n\n")
        for seg in segments:
            vtt_f.write(
                f"{format_vtt_timestamp(seg['start'])} --> {format_vtt_timestamp(seg['end'])}\n"
            )
            vtt_f.write(f"{seg['text']}\n\n")

    with txt_path.open("w", encoding="utf-8") as txt_f:
        for seg in segments:
            txt_f.write(f"{seg['text']}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate subtitles with FunASR")
    parser.add_argument("--audio", required=True, help="Audio file path")
    parser.add_argument("--base-output", required=True, help="Output path prefix")
    parser.add_argument(
        "--model",
        default="paraformer-zh",
        help="FunASR model id (default: paraformer-zh)",
    )
    parser.add_argument(
        "--vad-model",
        default="fsmn-vad",
        help="FunASR VAD model id (default: fsmn-vad)",
    )
    parser.add_argument(
        "--punc-model",
        default="ct-punc",
        help="FunASR punctuation model id (default: ct-punc)",
    )
    args = parser.parse_args()

    model = AutoModel(
        model=args.model,
        vad_model=args.vad_model,
        punc_model=args.punc_model,
    )
    output = model.generate(input=args.audio)

    if not output:
        raise RuntimeError("FunASR returned an empty result.")

    result = output[0] if isinstance(output, list) else output
    audio_duration = wav_duration_seconds(args.audio)
    segments = build_segments(result, audio_duration)
    write_outputs(Path(args.base_output), segments)

    print("Transcription backend: FunASR")
    print(f"SRT: {args.base_output}.srt")
    print(f"VTT: {args.base_output}.vtt")
    print(f"TXT: {args.base_output}.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
