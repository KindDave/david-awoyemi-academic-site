"""Synthesize narration clips with the Kokoro neural voice model.

Run by scripts/narrate_elearning.py using the Python environment that
scripts/narration/setup_voice.ps1 creates (it has kokoro-onnx installed):

    <venv>/Scripts/python.exe kokoro_tts.py <models folder> <jobs.json>

jobs.json is a list of {text, voice, speed, wav}. Each clip is written as 16-bit mono
WAV and levelled to the same loudness, because the voices differ in volume.
"""
from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro

TARGET_RMS_DB = -20.0     # every clip is levelled to this loudness
PEAK_LIMIT = 0.97


def main() -> None:
    models, jobs_path = Path(sys.argv[1]), Path(sys.argv[2])
    jobs = json.loads(jobs_path.read_text(encoding="utf-8"))
    kokoro = Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
    known = set(kokoro.get_voices())
    for job in jobs:
        if job["voice"] not in known:
            raise SystemExit(f"unknown Kokoro voice '{job['voice']}'")
        samples, rate = kokoro.create(job["text"], voice=job["voice"], speed=float(job.get("speed", 1.0)), lang="en-us")
        samples = np.asarray(samples, dtype=np.float32).flatten()
        rms = float(np.sqrt(np.mean(samples ** 2))) or 1e-9
        peak = float(np.abs(samples).max()) or 1e-9
        gain = min(10 ** (TARGET_RMS_DB / 20) / rms, PEAK_LIMIT / peak)
        pcm = (np.clip(samples * gain, -1.0, 1.0) * 32767).astype("<i2")
        with wave.open(job["wav"], "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            out.writeframes(pcm.tobytes())
    print(f"kokoro: {len(jobs)} clip(s)")


if __name__ == "__main__":
    main()
