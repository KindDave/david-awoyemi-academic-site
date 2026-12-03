"""Add narration audio (with captions) to the published eLearning modules.

The modules in elearning/<slug>/ are OpenStory web exports, and elearning/scorm/ holds
their SCORM 1.2 packages. Neither export carries narration. This script reads the
narration plan (scripts/narration/plan.json, taken from the "Narration (audio)" rows of
the storyboards), synthesizes each clip with the Windows speech synthesizer, and attaches
the clips to both the web version and the SCORM package of every module.

It is safe to run again: existing narration is removed before the current plan is
applied, so run it after every fresh export from OpenStory.

    python scripts/narrate_elearning.py                 # synthesize what is missing, patch everything
    python scripts/narrate_elearning.py --force         # re-synthesize every clip
    python scripts/narrate_elearning.py --only phishing-simulation
    python scripts/narrate_elearning.py --strip         # remove narration again

To use a recorded voice instead of the synthesizer, replace the matching file in
scripts/narration/audio/<slug>/<clip>.mp3 and run the script without --force.

Requires ffmpeg (winget install -e --id Gyan.FFmpeg) and Windows (System.Speech).
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ELEARNING = ROOT / "elearning"
SCORM_DIR = ELEARNING / "scorm"
NARRATION = ROOT / "scripts" / "narration"
PLAN_PATH = NARRATION / "plan.json"
AUDIO_DIR = NARRATION / "audio"
INDEX_PATH = AUDIO_DIR / "index.json"

OBJECT_PREFIX = "narr_"     # ids of the audio objects this script owns
FILE_PREFIX = "narr-"       # media file names this script owns
LEAD_MS = 400               # narration starts shortly after the slide appears
GAP_MS = 350                # pause between two clips on the same slide
PAD_HEAD = 0.15             # seconds of silence added before the speech
PAD_TAIL = 0.30             # and after it
RATE = {"narrator": -1, "character": 0}   # synthesizer speed (-10 slow .. 10 fast)


# --------------------------------------------------------------------------- audio
def ffmpeg_path() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    hits = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\**\bin\ffmpeg.exe"), recursive=True)
    if hits:
        return hits[0]
    raise SystemExit("ffmpeg not found. Install it with: winget install -e --id Gyan.FFmpeg --scope user")


def clip_hash(clip: dict, voice: str) -> str:
    spoken = clip.get("say") or clip["text"]
    key = json.dumps([spoken, voice, RATE.get(clip["voice"], 0)], ensure_ascii=False)
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def synthesize(jobs: list[dict]) -> None:
    """jobs: [{text, voice, rate, wav}]. One PowerShell process for all of them."""
    with tempfile.TemporaryDirectory() as tmp:
        spec = Path(tmp) / "spec.json"
        spec.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        script = Path(tmp) / "tts.ps1"
        script.write_text(
            "Add-Type -AssemblyName System.Speech\n"
            "$jobs = Get-Content -LiteralPath $args[0] -Raw -Encoding UTF8 | ConvertFrom-Json\n"
            "$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, "
            "[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)\n"
            "foreach ($j in $jobs) {\n"
            "  $s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
            "  $s.SelectVoice($j.voice)\n"
            "  $s.Rate = [int]$j.rate\n"
            "  $s.SetOutputToWaveFile($j.wav, $fmt)\n"
            "  $s.Speak($j.text)\n"
            "  $s.Dispose()\n"
            "}\n",
            encoding="utf-8",
        )
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(spec)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise SystemExit("Speech synthesis failed:\n" + (result.stderr or result.stdout).strip())


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def build_audio(plan: dict, slugs: list[str], force: bool) -> dict:
    """Make sure every clip has an mp3 master. Returns the index {slug/clip: {hash, seconds}}."""
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8")) if INDEX_PATH.exists() else {}
    jobs, pending = [], []
    work = Path(tempfile.mkdtemp(prefix="narration-"))
    for slug in slugs:
        module = plan["modules"][slug]
        for clip in module["clips"]:
            voice = module["voices"][clip["voice"]]
            key, digest = f"{slug}/{clip['id']}", clip_hash(clip, voice)
            master = AUDIO_DIR / slug / f"{clip['id']}.mp3"
            entry = index.get(key)
            if master.exists() and entry and not force and (entry["hash"] == digest or entry.get("recorded")):
                continue                      # up to date, or a recording the author supplied
            if master.exists() and not entry and not force:
                # An mp3 with no index entry was dropped in by hand: keep it, measure it later.
                pending.append((key, None, master, digest, True))
                continue
            wav = work / f"{slug}-{clip['id']}.wav"
            jobs.append({"text": clip.get("say") or clip["text"], "voice": voice, "rate": RATE.get(clip["voice"], 0), "wav": str(wav)})
            pending.append((key, wav, master, digest, False))
    if jobs:
        print(f"synthesizing {len(jobs)} clip(s) ...")
        synthesize(jobs)
    ff = ffmpeg_path()
    for key, wav, master, digest, recorded in pending:
        if recorded:
            probe = subprocess.run([ff, "-i", str(master)], capture_output=True, text=True).stderr
            m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", probe)
            seconds = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
            index[key] = {"hash": digest, "seconds": round(seconds, 3), "recorded": True}
            continue
        master.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [ff, "-y", "-loglevel", "error", "-i", str(wav),
             "-af", f"adelay={int(PAD_HEAD * 1000)},apad=pad_dur={PAD_TAIL}",
             "-ar", "22050", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "64k", str(master)],
            check=True,
        )
        index[key] = {"hash": digest, "seconds": round(wav_seconds(wav) + PAD_HEAD + PAD_TAIL, 3)}
    shutil.rmtree(work, ignore_errors=True)
    # Forget clips that are no longer in the plan.
    wanted = {f"{slug}/{c['id']}" for slug in plan["modules"] for c in plan["modules"][slug]["clips"]}
    for key in [k for k in index if k not in wanted]:
        del index[key]
        stale = AUDIO_DIR / (key + ".mp3")
        if stale.exists():
            stale.unlink()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return index


# --------------------------------------------------------------------------- captions
def stamp(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def caption_chunks(text: str, limit: int = 110) -> list[str]:
    """Whole sentences, grouped so a caption stays readable."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
    chunks: list[str] = []
    for sentence in sentences:
        if chunks and len(chunks[-1]) + 1 + len(sentence) <= limit:
            chunks[-1] += " " + sentence
        else:
            chunks.append(sentence)
    return chunks


def timed_captions(clip: dict, seconds: float) -> str:
    """WebVTT relative to the start of the clip, timed by share of characters."""
    chunks = caption_chunks(clip["text"])
    speech = max(0.2, seconds - PAD_HEAD - PAD_TAIL)
    total = sum(len(c) for c in chunks) or 1
    cues, at = [], PAD_HEAD
    for i, chunk in enumerate(chunks):
        length = speech * len(chunk) / total
        label = f"{clip['speaker']}: " if clip.get("speaker") and i == 0 else ""
        # The last caption ends with the speech, before the trailing silence, so it clears when the clip does.
        end = PAD_HEAD + speech if i == len(chunks) - 1 else at + length
        cues.append(f"{stamp(at)} --> {stamp(end)}\n{label}{chunk}")
        at += length
    return "WEBVTT\n\n" + "\n\n".join(cues) + "\n"


def held_caption(clip: dict) -> str:
    """One caption for a clip started by a click: it stays while its layer is open."""
    label = f"{clip['speaker']}: " if clip.get("speaker") else ""
    return f"WEBVTT\n\n00:00:00.000 --> 99:59:59.000\n{label}{clip['text']}\n"


# --------------------------------------------------------------------------- course data
def ordered(obj: dict) -> dict:
    """OpenStory writes id and type first, then the other keys alphabetically."""
    head = {k: obj[k] for k in ("id", "type") if k in obj}
    head.update({k: obj[k] for k in sorted(obj) if k not in head})
    return head


def strip_narration(course: dict) -> int:
    removed = 0
    for slide in course["slides"]:
        for scope in [slide] + list(slide.get("layers") or []):
            objects = scope.get("objects") or []
            keep = [o for o in objects if not str(o.get("id", "")).startswith(OBJECT_PREFIX)]
            removed += len(objects) - len(keep)
            if "objects" in scope:
                scope["objects"] = keep
            if "triggers" in scope:
                scope["triggers"] = [t for t in scope["triggers"] if not str(t.get("target", "")).startswith(OBJECT_PREFIX)]
    return removed


def apply_narration(course: dict, module: dict, slug: str, index: dict) -> int:
    slides = {s["id"]: s for s in course["slides"]}
    seconds = {c["id"]: index[f"{slug}/{c['id']}"]["seconds"] for c in module["clips"]}
    starts: dict[str, int] = {}
    for clip in module["clips"]:
        slide = slides.get(clip["slide"])
        if slide is None:
            raise SystemExit(f"{slug}: plan refers to slide '{clip['slide']}', which is not in the module")
        oid = OBJECT_PREFIX + clip["id"]
        transcript = (f"{clip['speaker']}: " if clip.get("speaker") else "") + clip["text"]
        obj = {
            "id": oid, "type": "audio",
            "alt": f"{clip['speaker']} speaking" if clip.get("speaker") else "Narration",
            "src": f"media/{FILE_PREFIX}{clip['id']}.mp3",
            "transcript": transcript,
            "x": 0, "y": 0, "w": 1, "h": 1,
        }
        if clip.get("layer"):
            # Started by the click that opens the layer, so it cannot follow the slide timeline.
            # The player syncs every audio object on a slide (layer objects included) to that
            # timeline, so the clip lives on the base slide and stays hidden until its layer
            # opens. The layer's triggers then silence the other clips and play this one;
            # a clip played by a trigger is left alone by the timeline sync.
            layer = next((l for l in slide.get("layers") or [] if l["id"] == clip["layer"]), None)
            if layer is None:
                raise SystemExit(f"{slug}: plan refers to layer '{clip['layer']}' on slide '{clip['slide']}'")
            obj["captions"] = held_caption(clip)
            obj["hidden"] = True
            slide.setdefault("objects", []).append(ordered(obj))
            others = [OBJECT_PREFIX + c["id"] for c in module["clips"] if c["slide"] == clip["slide"] and c["id"] != clip["id"]]
            layer.setdefault("triggers", [])
            for other in others:
                layer["triggers"].append({"action": "stopMedia", "event": "layerStart", "target": other})
                layer["triggers"].append({"action": "hide", "event": "layerStart", "target": other})
            # Play before show: once a trigger has played the clip the timeline sync ignores it.
            # Shown first, the sync would seek it to the slide's current time and clip its opening words.
            layer["triggers"].append({"action": "play", "event": "layerStart", "target": oid})
            layer["triggers"].append({"action": "show", "event": "layerStart", "target": oid})
            continue
        start = LEAD_MS
        if clip.get("after"):
            start = starts[clip["after"]] + int(seconds[clip["after"]] * 1000) + GAP_MS
        starts[clip["id"]] = start
        obj["start"] = start
        obj["captions"] = timed_captions(clip, seconds[clip["id"]])
        if clip.get("when"):
            # Same pattern the module uses for conditional speech bubbles: hidden until a slideStart trigger shows it.
            obj["hidden"] = True
            slide.setdefault("triggers", []).insert(0, {"action": "show", "conditions": clip["when"], "event": "slideStart", "target": oid})
        slide.setdefault("objects", []).append(ordered(obj))
    return len(module["clips"])


def read_course_js(text: str) -> tuple[str, dict, str]:
    start, end = text.index("{"), text.rindex("}") + 1
    return text[:start], json.loads(text[start:end]), text[end:]


def write_course_js(prefix: str, data: dict, suffix: str) -> str:
    return prefix + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + suffix


def patch_course_text(text: str, module: dict, slug: str, index: dict, strip_only: bool) -> tuple[str, int]:
    prefix, data, suffix = read_course_js(text)
    strip_narration(data["course"])
    count = 0 if strip_only else apply_narration(data["course"], module, slug, index)
    return write_course_js(prefix, data, suffix), count


# --------------------------------------------------------------------------- targets
def clip_files(module: dict, slug: str) -> dict[str, Path]:
    return {f"media/{FILE_PREFIX}{c['id']}.mp3": AUDIO_DIR / slug / f"{c['id']}.mp3" for c in module["clips"]}


def patch_web(slug: str, module: dict, index: dict, strip_only: bool) -> int:
    folder = ELEARNING / slug
    course_js = folder / "course.js"
    if not course_js.exists():
        print(f"  web:   {folder} has no course.js, skipped")
        return 0
    text, count = patch_course_text(course_js.read_text(encoding="utf-8"), module, slug, index, strip_only)
    course_js.write_text(text, encoding="utf-8", newline="")
    media = folder / "media"
    for old in media.glob(f"{FILE_PREFIX}*.mp3") if media.exists() else []:
        old.unlink()
    if not strip_only:
        media.mkdir(exist_ok=True)
        for name, source in clip_files(module, slug).items():
            shutil.copy2(source, folder / name)
    return count


def patch_manifest(xml: str, add: list[str]) -> str:
    files = set(re.findall(r'<file href="([^"]+)"\s*/>', xml))
    files = {f for f in files if not f.startswith(f"media/{FILE_PREFIX}")} | set(add)
    block = "\n".join(f'      <file href="{f}"/>' for f in sorted(files))
    return re.sub(r'(?:[ \t]*<file href="[^"]+"\s*/>\s*\n)+', block + "\n", xml, count=1)


def patch_scorm(slug: str, module: dict, index: dict, strip_only: bool) -> int:
    package = SCORM_DIR / f"{slug}-scorm12.zip"
    if not package.exists():
        print(f"  scorm: {package.name} not found, skipped")
        return 0
    files = {} if strip_only else clip_files(module, slug)
    temp = package.with_suffix(".tmp")
    count = 0
    with zipfile.ZipFile(package) as source, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            if item.filename.startswith(f"media/{FILE_PREFIX}"):
                continue
            data = source.read(item.filename)
            if item.filename == "course.js":
                text, count = patch_course_text(data.decode("utf-8"), module, slug, index, strip_only)
                data = text.encode("utf-8")
            elif item.filename == "imsmanifest.xml":
                data = patch_manifest(data.decode("utf-8"), list(files)).encode("utf-8")
            target.writestr(item, data)
        for name, path in files.items():
            target.write(path, name, compress_type=zipfile.ZIP_STORED)   # mp3 is already compressed
    temp.replace(package)
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Add narration audio to the eLearning modules.")
    parser.add_argument("--only", help="one module slug")
    parser.add_argument("--force", action="store_true", help="re-synthesize every clip")
    parser.add_argument("--strip", action="store_true", help="remove narration from the modules")
    args = parser.parse_args()

    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    slugs = [args.only] if args.only else list(plan["modules"])
    for slug in slugs:
        if slug not in plan["modules"]:
            raise SystemExit(f"unknown module '{slug}'. Known: {', '.join(plan['modules'])}")
    index = {} if args.strip else build_audio(plan, slugs, args.force)
    for slug in slugs:
        module = plan["modules"][slug]
        web = patch_web(slug, module, index, args.strip)
        scorm = patch_scorm(slug, module, index, args.strip)
        if args.strip:
            print(f"{slug}: narration removed")
            continue
        total = sum(index[f"{slug}/{c['id']}"]["seconds"] for c in module["clips"])
        size = sum(p.stat().st_size for p in clip_files(module, slug).values()) / 1024
        print(f"{slug}: {web} clips in the web version, {scorm} in the SCORM package, {total:.0f} s of audio, {size:.0f} KB")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except AttributeError:
        pass
    main()
