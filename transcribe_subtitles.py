#!/usr/bin/env python3

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable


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


def write_outputs(base: Path, segments: Iterable[dict]) -> None:
    segments = list(segments)
    srt_path = Path(f"{base}.srt")
    vtt_path = Path(f"{base}.vtt")
    txt_path = Path(f"{base}.txt")

    with srt_path.open("w", encoding="utf-8") as srt_f:
        for i, seg in enumerate(segments, start=1):
            text = str(seg.get("text", "")).strip()
            if not text:
                continue
            start = float(seg.get("start", 0.0))
            end = float(seg.get("end", start))
            srt_f.write(f"{i}\n")
            srt_f.write(
                f"{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}\n"
            )
            srt_f.write(f"{text}\n\n")

    with vtt_path.open("w", encoding="utf-8") as vtt_f:
        vtt_f.write("WEBVTT\n\n")
        for seg in segments:
            text = str(seg.get("text", "")).strip()
            if not text:
                continue
            start = float(seg.get("start", 0.0))
            end = float(seg.get("end", start))
            vtt_f.write(
                f"{format_vtt_timestamp(start)} --> {format_vtt_timestamp(end)}\n"
            )
            vtt_f.write(f"{text}\n\n")

    with txt_path.open("w", encoding="utf-8") as txt_f:
        for seg in segments:
            text = str(seg.get("text", "")).strip()
            if text:
                txt_f.write(f"{text}\n")


def transcribe_with_mlx(
    audio_path: str, model: str, language: str | None, task: str
) -> list[dict]:
    import mlx_whisper

    if "/" in model:
        model_repo = model
    else:
        # MLX repos use suffixes like whisper-small-mlx, whisper-medium-mlx, etc.
        model_repo = f"mlx-community/whisper-{model}-mlx"

    kwargs = {}
    if language:
        kwargs["language"] = language
    kwargs["task"] = task

    result = mlx_whisper.transcribe(
        audio_path,
        path_or_hf_repo=model_repo,
        verbose=False,
        **kwargs,
    )
    return list(result.get("segments", []))


def transcribe_with_faster(
    audio_path: str, model: str, language: str | None, task: str
) -> list[dict]:
    from faster_whisper import WhisperModel

    fw_model = WhisperModel(model, device="cpu", compute_type="int8")
    segments, _ = fw_model.transcribe(audio_path, language=language, task=task)

    out = []
    for seg in segments:
        out.append(
            {
                "start": float(seg.start),
                "end": float(seg.end),
                "text": seg.text,
            }
        )
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate subtitle files from audio")
    parser.add_argument("--audio", required=True)
    parser.add_argument("--base-output", required=True)
    parser.add_argument("--model", default="small")
    parser.add_argument("--language", default="")
    parser.add_argument("--backend", default="auto", choices=["auto", "mlx", "faster"])
    parser.add_argument("--task", default="transcribe", choices=["transcribe", "translate"])
    args = parser.parse_args()

    language = args.language.strip() or None
    base = Path(args.base_output)

    segments = None
    backend_used = None

    if args.backend in ("auto", "mlx"):
        try:
            segments = transcribe_with_mlx(args.audio, args.model, language, args.task)
            backend_used = "mlx-whisper"
        except Exception as exc:  # noqa: BLE001
            if args.backend == "mlx":
                raise
            print(f"mlx-whisper failed: {exc}")

    if segments is None:
        segments = transcribe_with_faster(args.audio, args.model, language, args.task)
        backend_used = "faster-whisper"

    if not segments:
        raise RuntimeError("No transcription segments were produced.")

    write_outputs(base, segments)
    print(f"Transcription backend: {backend_used}")
    print(f"SRT: {base}.srt")
    print(f"VTT: {base}.vtt")
    print(f"TXT: {base}.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
