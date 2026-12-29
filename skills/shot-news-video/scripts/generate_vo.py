#!/usr/bin/env python3
"""Generate Thai voiceover using the user's ElevenLabs voice from .env (per AGENTS.md).

Never prints, logs, or writes ELEVENLABS_API_KEY.
Strictly forbids edge-tts and eleven_multilingual_v2.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import requests


API_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
FORBIDDEN_MODELS = {"eleven_multilingual_v2"}


def load_dotenv(env_path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        values[key] = val
    return values


def get_env_config(workspace_root: Path) -> dict[str, str]:
    dotenv = load_dotenv(workspace_root / ".env")
    def read(name: str, default: str = "") -> str:
        return os.environ.get(name) or dotenv.get(name) or default

    api_key = read("ELEVENLABS_API_KEY")
    voice_id = read("ELEVENLABS_VOICE_ID")
    model_id = read("ELEVENLABS_MODEL_ID", "eleven_v4")
    language_code = read("ELEVENLABS_LANGUAGE_CODE", "th")

    if not api_key:
        raise RuntimeError("Missing ELEVENLABS_API_KEY in .env or environment.")
    if not voice_id:
        raise RuntimeError("Missing ELEVENLABS_VOICE_ID in .env or environment.")
    if model_id in FORBIDDEN_MODELS:
        raise RuntimeError(f"Forbidden model_id '{model_id}' per AGENTS.md.")

    return {
        "api_key": api_key,
        "voice_id": voice_id,
        "model_id": model_id,
        "language_code": language_code,
    }


def probe_duration(audio_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(proc.stdout.strip())


def call_elevenlabs(
    cfg: dict[str, str],
    text: str,
    model_id: str,
    use_timestamps: bool,
    output_format: str = "mp3_44100_128",
) -> tuple[bytes, dict[str, Any] | None]:
    suffix = "/with-timestamps" if use_timestamps else ""
    url = f"{API_BASE}/{cfg['voice_id']}{suffix}?output_format={output_format}"
    headers = {
        "xi-api-key": cfg["api_key"],
        "Content-Type": "application/json",
        "Accept": "application/json" if use_timestamps else "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": model_id,
        "language_code": cfg["language_code"],
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=180)
    if resp.status_code != 200:
        # Never leak api_key; include only HTTP status and short safe body snippet.
        detail = resp.text[:400].replace(cfg["api_key"], "[REDACTED]")
        raise requests.HTTPError(
            f"ElevenLabs HTTP {resp.status_code} (model={model_id}, timestamps={use_timestamps}): {detail}",
            response=resp,
        )

    if use_timestamps:
        data = resp.json()
        audio_b64 = data.get("audio_base64")
        if not audio_b64:
            raise RuntimeError("with-timestamps response missing audio_base64")
        audio_bytes = base64.b64decode(audio_b64)
        alignment = data.get("normalized_alignment") or data.get("alignment")
        return audio_bytes, alignment
    return resp.content, None


def synthesize(cfg: dict[str, str], text: str) -> tuple[bytes, dict[str, Any] | None, str, bool]:
    models_to_try = [cfg["model_id"]]
    if cfg["model_id"] != "eleven_v3":
        models_to_try.append("eleven_v3")

    last_err: Exception | None = None
    for idx, model_id in enumerate(models_to_try):
        if model_id in FORBIDDEN_MODELS:
            continue
        # Try with-timestamps first
        try:
            audio, alignment = call_elevenlabs(cfg, text, model_id, use_timestamps=True)
            return audio, alignment, model_id, True
        except requests.HTTPError as exc:
            last_err = exc
            code = exc.response.status_code if exc.response is not None else 0
            # Auth/quota errors should fail immediately without hammering fallback
            if code in (401, 403, 429):
                raise
            print(f"[warn] model={model_id} with-timestamps failed ({code}); trying standard endpoint...")
            try:
                audio, _ = call_elevenlabs(cfg, text, model_id, use_timestamps=False)
                return audio, None, model_id, False
            except requests.HTTPError as exc2:
                last_err = exc2
                code2 = exc2.response.status_code if exc2.response is not None else 0
                if code2 in (401, 403, 429):
                    raise
                if idx + 1 < len(models_to_try) and code2 in (400, 404, 422):
                    print(f"[warn] model={model_id} rejected ({code2}); falling back to {models_to_try[idx + 1]}...")
                    continue
                raise
    raise RuntimeError(f"All ElevenLabs attempts failed: {last_err}")


def scale_alignment(alignment: dict[str, Any] | None, factor: float) -> dict[str, Any] | None:
    if not alignment or factor == 1.0:
        return alignment
    out = dict(alignment)
    if "character_start_times_seconds" in out:
        out["character_start_times_seconds"] = [
            round(float(t) / factor, 4) for t in out["character_start_times_seconds"]
        ]
    if "character_end_times_seconds" in out:
        out["character_end_times_seconds"] = [
            round(float(t) / factor, 4) for t in out["character_end_times_seconds"]
        ]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Synthesize Thai VO with ElevenLabs API.")
    parser.add_argument("--text-file", type=Path, help="UTF-8 file containing clean VO script.")
    parser.add_argument("--text", type=str, help="Clean VO script text.")
    parser.add_argument("--out-dir", type=Path, required=True, help="Directory for vo.mp3 and vo_alignment.json.")
    parser.add_argument("--workspace-root", type=Path, default=Path.cwd(), help="Workspace root containing .env.")
    parser.add_argument("--target-max-sec", type=float, default=57.5, help="Max VO seconds before gentle atempo.")
    parser.add_argument("--target-fit-sec", type=float, default=57.0, help="Target VO seconds when applying atempo.")
    parser.add_argument("--max-tempo", type=float, default=1.12, help="Maximum allowed ffmpeg atempo factor.")
    args = parser.parse_args()

    if args.text_file:
        text = args.text_file.read_text(encoding="utf-8").strip()
    elif args.text:
        text = args.text.strip()
    else:
        print("Error: provide --text or --text-file", file=sys.stderr)
        return 2

    cfg = get_env_config(args.workspace_root)
    print(f"[vo] Using ElevenLabs voice_id={cfg['voice_id']} model_default={cfg['model_id']} lang={cfg['language_code']}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    raw_mp3 = args.out_dir / "vo_raw.mp3"
    final_mp3 = args.out_dir / "vo.mp3"
    align_json = args.out_dir / "vo_alignment.json"

    audio_bytes, alignment, used_model, used_timestamps = synthesize(cfg, text)
    raw_mp3.write_bytes(audio_bytes)
    raw_dur = probe_duration(raw_mp3)
    print(f"[vo] Synthesized vo_raw.mp3 duration={raw_dur:.3f}s model={used_model} timestamps={used_timestamps}")

    tempo_factor = 1.0
    if raw_dur > args.target_max_sec:
        tempo_factor = min(args.max_tempo, raw_dur / args.target_fit_sec)
        cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(raw_mp3),
            "-filter:a",
            f"atempo={tempo_factor:.5f}",
            "-b:a",
            "192k",
            str(final_mp3),
        ]
        subprocess.run(cmd, check=True)
    else:
        shutil.copy2(raw_mp3, final_mp3)

    final_dur = probe_duration(final_mp3)
    scaled_alignment = scale_alignment(alignment, tempo_factor)

    meta = {
        "voice_id": cfg["voice_id"],
        "model_used": used_model,
        "language_code": cfg["language_code"],
        "timestamps_endpoint": used_timestamps,
        "raw_duration_sec": round(raw_dur, 4),
        "final_duration_sec": round(final_dur, 4),
        "tempo_factor": round(tempo_factor, 5),
        "text": text,
        "alignment": scaled_alignment,
    }
    align_json.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[vo] Saved vo.mp3 duration={final_dur:.3f}s (atempo={tempo_factor:.4f}) and vo_alignment.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
