"""Add narration, captions, and sound to the published eLearning modules.

The modules in elearning/<slug>/ are OpenStory web exports, and elearning/scorm/ holds
their SCORM 1.2 packages. Neither export carries audio. This script reads the audio plan
(scripts/narration/plan.json, taken from the storyboards in elearning/docs) and attaches,
to both the web version and the SCORM package of every module:

  * narration clips with captions (the "Narration (audio)" rows of the storyboards),
  * short feedback sounds on feedback layers, and
  * an ambient sound bed with a mute toggle button.

It is safe to run again: everything it added before is removed first, so run it after
every fresh export from OpenStory.

    python scripts/narrate_elearning.py                 # synthesize what is missing, patch everything
    python scripts/narrate_elearning.py --force         # re-synthesize every clip
    python scripts/narrate_elearning.py --only phishing-simulation
    python scripts/narrate_elearning.py --strip         # remove all added audio again

Voice. With "engine": "kokoro" in the plan, clips are spoken by the Kokoro neural voice
model (free, Apache 2.0, runs on this computer). Set it up once with
scripts/narration/setup_voice.ps1. Without it the script uses the built-in Windows voices.

To use a recorded voice instead, replace the matching file in
scripts/narration/audio/<slug>/<clip>.mp3 and run the script without --force.

Requires ffmpeg (winget install -e --id Gyan.FFmpeg).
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
import urllib.request
import wave
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ELEARNING = ROOT / "elearning"
SCORM_DIR = ELEARNING / "scorm"
NARRATION = ROOT / "scripts" / "narration"
PLAN_PATH = NARRATION / "plan.json"
AUDIO_DIR = NARRATION / "audio"
EFFECTS_DIR = AUDIO_DIR / "_sfx"
INDEX_PATH = AUDIO_DIR / "index.json"
TTS_HOME = Path(os.environ.get("NARRATION_TTS_HOME") or Path(os.environ.get("LOCALAPPDATA", "")) / "narration-tts")

NARRATION_PREFIX = "narr_"                  # narration audio objects
EFFECT_PREFIX = "sfx_"                      # effect audio objects and the mute buttons
OWNED_OBJECTS = (NARRATION_PREFIX, EFFECT_PREFIX)
OWNED_FILES = ("narr-", "sfx-")             # media file names this script owns
OWNED_VARIABLE = "Sfx"                      # course variables this script owns
LEAD_MS = 400               # narration starts shortly after the slide appears
GAP_MS = 350                # pause between two clips on the same slide
PAD_HEAD = 0.15             # seconds of silence added before the speech
PAD_TAIL = 0.30             # and after it
WINDOWS_RATE = {"narrator": -1, "character": 0}   # Windows synthesizer speed (-10 slow .. 10 fast)
LEVEL = "rms-20"            # part of the clip hash: change it to force a re-synthesis


# --------------------------------------------------------------------------- audio
def ffmpeg_path() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    hits = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\**\bin\ffmpeg.exe"), recursive=True)
    if hits:
        return hits[0]
    raise SystemExit("ffmpeg not found. Install it with: winget install -e --id Gyan.FFmpeg --scope user")


def kokoro_ready() -> bool:
    return (TTS_HOME / "venv" / "Scripts" / "python.exe").exists() and (TTS_HOME / "models" / "kokoro-v1.0.onnx").exists()


def pick_engine(plan: dict) -> str:
    engine = plan.get("engine", "windows")
    if engine == "kokoro" and not kokoro_ready():
        print("note: the Kokoro voice is not set up (run scripts/narration/setup_voice.ps1); using the Windows voices")
        return "windows"
    return engine


def voice_for(plan: dict, module: dict, clip: dict, engine: str) -> tuple[str, float]:
    """The voice name and its speed setting for one clip."""
    voice = module["voices"][clip["voice"]][engine]
    if engine == "kokoro":
        return voice, float(plan.get("speed", {}).get(clip["voice"], 1.0))
    return voice, float(WINDOWS_RATE.get(clip["voice"], 0))


def clip_hash(clip: dict, engine: str, voice: str, speed: float) -> str:
    key = json.dumps([engine, clip.get("say") or clip["text"], voice, speed, LEVEL], ensure_ascii=False)
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


def synthesize_windows(jobs: list[dict]) -> None:
    """jobs: [{text, voice, speed, wav}]. One PowerShell process for all of them."""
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
            "  $s.Rate = [int]$j.speed\n"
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


def synthesize_kokoro(jobs: list[dict]) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        spec = Path(tmp) / "jobs.json"
        spec.write_text(json.dumps(jobs, ensure_ascii=False), encoding="utf-8")
        result = subprocess.run(
            [str(TTS_HOME / "venv" / "Scripts" / "python.exe"), str(NARRATION / "kokoro_tts.py"), str(TTS_HOME / "models"), str(spec)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise SystemExit("Kokoro synthesis failed:\n" + (result.stderr or result.stdout).strip()[-1500:])


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def media_seconds(ff: str, path: Path) -> float:
    probe = subprocess.run([ff, "-i", str(path)], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", probe)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def build_audio(plan: dict, slugs: list[str], engine: str, force: bool) -> dict:
    """Make sure every clip has an mp3 master. Returns the index {slug/clip: {hash, seconds}}."""
    index = json.loads(INDEX_PATH.read_text(encoding="utf-8")) if INDEX_PATH.exists() else {}
    jobs, pending = [], []
    work = Path(tempfile.mkdtemp(prefix="narration-"))
    ff = ffmpeg_path()
    for slug in slugs:
        module = plan["modules"][slug]
        for clip in module["clips"]:
            voice, speed = voice_for(plan, module, clip, engine)
            key, digest = f"{slug}/{clip['id']}", clip_hash(clip, engine, voice, speed)
            master = AUDIO_DIR / slug / f"{clip['id']}.mp3"
            entry = index.get(key)
            if master.exists() and entry and not force and (entry["hash"] == digest or entry.get("recorded")):
                continue                      # up to date, or a recording the author supplied
            if master.exists() and not entry and not force:
                # An mp3 with no index entry was dropped in by hand: keep it and measure it.
                index[key] = {"hash": digest, "seconds": round(media_seconds(ff, master), 3), "recorded": True}
                continue
            wav = work / f"{slug}-{clip['id']}.wav"
            jobs.append({"text": clip.get("say") or clip["text"], "voice": voice, "speed": speed, "wav": str(wav)})
            pending.append((key, wav, master, digest))
    if jobs:
        print(f"synthesizing {len(jobs)} clip(s) with the {engine} voice ...")
        (synthesize_kokoro if engine == "kokoro" else synthesize_windows)(jobs)
    for key, wav, master, digest in pending:
        master.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [ff, "-y", "-loglevel", "error", "-i", str(wav),
             "-af", f"adelay={int(PAD_HEAD * 1000)},apad=pad_dur={PAD_TAIL}",
             "-ar", "24000", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "64k", str(master)],
            check=True,
        )
        index[key] = {"hash": digest, "seconds": round(wav_seconds(wav) + PAD_HEAD + PAD_TAIL, 3), "engine": engine}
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


def build_effects(plan: dict, force: bool) -> None:
    """Make sure every sound effect has an mp3 master in scripts/narration/audio/_sfx."""
    ff = ffmpeg_path()
    EFFECTS_DIR.mkdir(parents=True, exist_ok=True)
    for name, fx in plan.get("effects", {}).items():
        master = EFFECTS_DIR / fx["file"]
        if master.exists() and not (force and fx.get("synth")):
            continue
        if fx.get("synth"):
            # A short tone written as an ffmpeg audio expression: nothing to license or download.
            subprocess.run(
                [ff, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc=exprs='{fx['synth']}':s=44100:d={fx['seconds']}",
                 "-af", f"afade=t=in:d=0.005,afade=t=out:st={float(fx['seconds']) - 0.12:.2f}:d=0.12",
                 "-ar", "44100", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "96k", str(master)],
                check=True,
            )
            print(f"effect '{name}': generated {master.name}")
        elif fx.get("source_url"):
            # A recording: fetch the original and process it into a quiet, even bed.
            with tempfile.TemporaryDirectory() as tmp:
                source = Path(tmp) / Path(fx["source_url"].split("?")[0]).name
                request = urllib.request.Request(fx["source_url"], headers={"User-Agent": "narrate-elearning/1.0 (portfolio build script)"})
                with urllib.request.urlopen(request, timeout=120) as response:
                    source.write_bytes(response.read())
                subprocess.run(
                    [ff, "-y", "-loglevel", "error", "-i", str(source), "-af", fx["filter"],
                     "-ar", "32000", "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "56k", str(master)],
                    check=True,
                )
            print(f"effect '{name}': built {master.name} from {fx['source_url'].split('?')[0]}")
        else:
            raise SystemExit(f"effect '{name}': {master} is missing and the plan gives no way to build it")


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


def held_caption(text: str) -> str:
    """One caption for a clip started by a click: it stays while its layer is open."""
    return f"WEBVTT\n\n00:00:00.000 --> 99:59:59.000\n{text}\n"


# --------------------------------------------------------------------------- course data
def ordered(obj: dict) -> dict:
    """OpenStory writes id and type first, then the other keys alphabetically."""
    head = {k: obj[k] for k in ("id", "type") if k in obj}
    head.update({k: obj[k] for k in sorted(obj) if k not in head})
    return head


def owned(value: object) -> bool:
    return str(value or "").startswith(OWNED_OBJECTS)


def strip_added(course: dict) -> None:
    """Remove every object, trigger, and variable this script added earlier."""
    for slide in course["slides"]:
        for scope in [slide] + list(slide.get("layers") or []):
            if "objects" in scope:
                scope["objects"] = [o for o in scope["objects"] if not owned(o.get("id"))]
            if "triggers" in scope:
                scope["triggers"] = [t for t in scope["triggers"] if not owned(t.get("target")) and not owned(t.get("source"))]
    variables = course.get("variables")
    if isinstance(variables, dict):
        for name in [n for n in variables if n.startswith(OWNED_VARIABLE)]:
            del variables[name]


def find_layer(slide: dict, layer_id: str, slug: str) -> dict:
    layer = next((l for l in slide.get("layers") or [] if l["id"] == layer_id), None)
    if layer is None:
        raise SystemExit(f"{slug}: plan refers to layer '{layer_id}' on slide '{slide['id']}', which is not in the module")
    return layer


def apply_narration(course: dict, module: dict, slug: str, index: dict) -> int:
    slides = {s["id"]: s for s in course["slides"]}
    seconds = {c["id"]: index[f"{slug}/{c['id']}"]["seconds"] for c in module["clips"]}
    starts: dict[str, int] = {}
    for clip in module["clips"]:
        slide = slides.get(clip["slide"])
        if slide is None:
            raise SystemExit(f"{slug}: plan refers to slide '{clip['slide']}', which is not in the module")
        oid = NARRATION_PREFIX + clip["id"]
        transcript = (f"{clip['speaker']}: " if clip.get("speaker") else "") + clip["text"]
        obj = {
            "id": oid, "type": "audio",
            "alt": f"{clip['speaker']} speaking" if clip.get("speaker") else "Narration",
            "src": f"media/narr-{clip['id']}.mp3",
            "transcript": transcript,
            "x": 0, "y": 0, "w": 1, "h": 1,
        }
        if clip.get("layer"):
            # Started by the click that opens the layer, so it cannot follow the slide timeline.
            # The player syncs every audio object on a slide (layer objects included) to that
            # timeline, so the clip lives on the base slide and stays hidden until its layer
            # opens. The layer's triggers then silence the other clips and play this one;
            # a clip played by a trigger is left alone by the timeline sync.
            layer = find_layer(slide, clip["layer"], slug)
            obj["captions"] = held_caption(transcript)
            obj["hidden"] = True
            slide.setdefault("objects", []).append(ordered(obj))
            others = [NARRATION_PREFIX + c["id"] for c in module["clips"] if c["slide"] == clip["slide"] and c["id"] != clip["id"]]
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


def apply_cues(course: dict, module: dict, slug: str, effects: dict) -> int:
    """Feedback sounds: an effect plays when a feedback layer opens (optionally only when a condition holds)."""
    slides = {s["id"]: s for s in course["slides"]}
    cues = module.get("cues", [])
    for cue in cues:
        slide = slides.get(cue["slide"])
        if slide is None:
            raise SystemExit(f"{slug}: plan refers to slide '{cue['slide']}', which is not in the module")
        layer = find_layer(slide, cue["layer"], slug)
        fx = effects[cue["effect"]]
        oid = EFFECT_PREFIX + cue["effect"]
        if not any(o.get("id") == oid for o in slide.get("objects", [])):
            obj = {"id": oid, "type": "audio", "alt": fx["alt"], "src": f"media/{fx['file']}", "transcript": fx["caption"],
                   "captions": held_caption(fx["caption"]), "hidden": True, "volume": fx.get("volume", 1),
                   "x": 0, "y": 0, "w": 1, "h": 1}
            slide.setdefault("objects", []).append(ordered(obj))
        others = sorted({EFFECT_PREFIX + c["effect"] for c in cues if c["slide"] == cue["slide"] and c["effect"] != cue["effect"]})
        condition = {"conditions": cue["when"]} if cue.get("when") else {}
        layer.setdefault("triggers", [])

        def add(action: str, target: str) -> None:
            layer["triggers"].append({"action": action, **condition, "event": "layerStart", "target": target})

        for other in others:
            add("stopMedia", other)
            add("hide", other)
        add("stopMedia", oid)      # rewind, so the sound plays again each time a feedback layer opens
        add("play", oid)
        add("show", oid)

    # A shown effect keeps its caption on screen, so hide the effects again when the feedback
    # layer is closed by its button, and when any other layer on the slide opens.
    per_slide: dict[str, dict[str, set]] = {}
    for cue in cues:
        info = per_slide.setdefault(cue["slide"], {"layers": set(), "effects": set()})
        info["layers"].add(cue["layer"])
        info["effects"].add(EFFECT_PREFIX + cue["effect"])
    for sid, info in per_slide.items():
        slide, ids = slides[sid], sorted(info["effects"])
        for layer in slide.get("layers") or []:
            if layer["id"] not in info["layers"]:
                layer.setdefault("triggers", [])
                layer["triggers"] += [{"action": "hide", "event": "layerStart", "target": oid} for oid in ids]
        for scope in [slide] + list(slide.get("layers") or []):
            triggers = scope.get("triggers") or []
            sources: list = []
            for t in triggers:
                closes = t.get("action") == "hideLayer" and t.get("event") == "click" and t.get("target") in info["layers"]
                if closes and t.get("source") not in sources:
                    sources.append(t.get("source"))
            for source in sources:
                at = next(i for i, t in enumerate(triggers) if t.get("action") == "hideLayer" and t.get("source") == source)
                triggers[at:at] = [{"action": "hide", "event": "click", "source": source, "target": oid} for oid in ids]
    return len(cues)


def apply_ambient(course: dict, module: dict, slug: str, effects: dict) -> int:
    """An ambient sound bed on the listed slides, with a mute toggle the course remembers between slides."""
    slides = {s["id"]: s for s in course["slides"]}
    count = 0
    for bed in module.get("ambient", []):
        fx = effects[bed["effect"]]
        toggle = bed["toggle"]
        variable = toggle["variable"]
        if not variable.startswith(OWNED_VARIABLE):
            raise SystemExit(f"{slug}: toggle variable '{variable}' must start with '{OWNED_VARIABLE}'")
        course.setdefault("variables", {})[variable] = True
        oid, mute, unmute = EFFECT_PREFIX + "ambient", EFFECT_PREFIX + "mute", EFFECT_PREFIX + "unmute"
        for sid in bed["slides"]:
            slide = slides.get(sid)
            if slide is None:
                raise SystemExit(f"{slug}: plan refers to slide '{sid}', which is not in the module")
            audio = {"id": oid, "type": "audio", "alt": fx["alt"], "src": f"media/{fx['file']}", "transcript": fx["transcript"],
                     "start": 0, "volume": bed.get("volume", 0.4), "fadeIn": bed.get("fadeIn", 1500),
                     "x": 0, "y": 0, "w": 1, "h": 1}
            if fx.get("credit"):
                audio["credit"] = fx["credit"]
            # Before the narration object, so a narration caption wins if both are active.
            slide.setdefault("objects", []).insert(0, ordered(audio))
            box = {k: toggle[k] for k in ("x", "y", "w", "h")}
            style = toggle.get("style", {})
            slide["objects"].append(ordered({"id": mute, "type": "button", "text": toggle["mute_label"], "style": style, **box}))
            slide["objects"].append(ordered({"id": unmute, "type": "button", "text": toggle["unmute_label"], "style": style, "hidden": True, **box}))
            off = [{"op": "==", "value": "false", "var": variable}]
            slide.setdefault("triggers", [])
            slide["triggers"] += [
                # Arriving with the sound already muted on an earlier slide.
                {"action": "hide", "conditions": off, "event": "slideStart", "target": oid},
                {"action": "hide", "conditions": off, "event": "slideStart", "target": mute},
                {"action": "show", "conditions": off, "event": "slideStart", "target": unmute},
                {"action": "setVar", "event": "click", "source": mute, "target": variable, "value": "false"},
                {"action": "hide", "event": "click", "source": mute, "target": oid},
                {"action": "show", "event": "click", "source": mute, "target": unmute},
                {"action": "hide", "event": "click", "source": mute, "target": mute},
                {"action": "setVar", "event": "click", "source": unmute, "target": variable, "value": "true"},
                {"action": "show", "event": "click", "source": unmute, "target": oid},
                {"action": "show", "event": "click", "source": unmute, "target": mute},
                {"action": "hide", "event": "click", "source": unmute, "target": unmute},
            ]
            count += 1
    return count


def read_course_js(text: str) -> tuple[str, dict, str]:
    start, end = text.index("{"), text.rindex("}") + 1
    return text[:start], json.loads(text[start:end]), text[end:]


def write_course_js(prefix: str, data: dict, suffix: str) -> str:
    return prefix + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + suffix


def patch_course_text(text: str, plan: dict, slug: str, index: dict, strip_only: bool) -> tuple[str, dict]:
    prefix, data, suffix = read_course_js(text)
    module, effects = plan["modules"][slug], plan.get("effects", {})
    strip_added(data["course"])
    counts = {"clips": 0, "cues": 0, "ambient": 0}
    if not strip_only:
        counts["clips"] = apply_narration(data["course"], module, slug, index)
        counts["cues"] = apply_cues(data["course"], module, slug, effects)
        counts["ambient"] = apply_ambient(data["course"], module, slug, effects)
    return write_course_js(prefix, data, suffix), counts


# --------------------------------------------------------------------------- targets
def module_files(plan: dict, slug: str) -> dict[str, Path]:
    """Served path -> master file, for everything the module needs."""
    module, effects = plan["modules"][slug], plan.get("effects", {})
    files = {f"media/narr-{c['id']}.mp3": AUDIO_DIR / slug / f"{c['id']}.mp3" for c in module["clips"]}
    used = {c["effect"] for c in module.get("cues", [])} | {b["effect"] for b in module.get("ambient", [])}
    for name in sorted(used):
        files[f"media/{effects[name]['file']}"] = EFFECTS_DIR / effects[name]["file"]
    return files


def is_owned_file(name: str) -> bool:
    return name.startswith("media/") and Path(name).name.startswith(OWNED_FILES)


def patch_web(slug: str, plan: dict, index: dict, strip_only: bool) -> dict:
    folder = ELEARNING / slug
    course_js = folder / "course.js"
    if not course_js.exists():
        print(f"  web:   {folder} has no course.js, skipped")
        return {}
    text, counts = patch_course_text(course_js.read_text(encoding="utf-8"), plan, slug, index, strip_only)
    course_js.write_text(text, encoding="utf-8", newline="")
    media = folder / "media"
    for old in list(media.iterdir()) if media.exists() else []:
        if old.name.startswith(OWNED_FILES):
            old.unlink()
    if not strip_only:
        media.mkdir(exist_ok=True)
        for name, source in module_files(plan, slug).items():
            shutil.copy2(source, folder / name)
    return counts


def patch_manifest(xml: str, add: list[str]) -> str:
    files = set(re.findall(r'<file href="([^"]+)"\s*/>', xml))
    files = {f for f in files if not is_owned_file(f)} | set(add)
    block = "\n".join(f'      <file href="{f}"/>' for f in sorted(files))
    return re.sub(r'(?:[ \t]*<file href="[^"]+"\s*/>\s*\n)+', block + "\n", xml, count=1)


def patch_scorm(slug: str, plan: dict, index: dict, strip_only: bool) -> dict:
    package = SCORM_DIR / f"{slug}-scorm12.zip"
    if not package.exists():
        print(f"  scorm: {package.name} not found, skipped")
        return {}
    files = {} if strip_only else module_files(plan, slug)
    temp = package.with_suffix(".tmp")
    counts: dict = {}
    with zipfile.ZipFile(package) as source, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            if is_owned_file(item.filename):
                continue
            data = source.read(item.filename)
            if item.filename == "course.js":
                text, counts = patch_course_text(data.decode("utf-8"), plan, slug, index, strip_only)
                data = text.encode("utf-8")
            elif item.filename == "imsmanifest.xml":
                data = patch_manifest(data.decode("utf-8"), list(files)).encode("utf-8")
            target.writestr(item, data)
        for name, path in files.items():
            target.write(path, name, compress_type=zipfile.ZIP_STORED)   # mp3 is already compressed
    temp.replace(package)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Add narration and sound to the eLearning modules.")
    parser.add_argument("--only", help="one module slug")
    parser.add_argument("--force", action="store_true", help="re-synthesize every clip")
    parser.add_argument("--strip", action="store_true", help="remove all added audio from the modules")
    args = parser.parse_args()

    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    slugs = [args.only] if args.only else list(plan["modules"])
    for slug in slugs:
        if slug not in plan["modules"]:
            raise SystemExit(f"unknown module '{slug}'. Known: {', '.join(plan['modules'])}")
    index: dict = {}
    if not args.strip:
        engine = pick_engine(plan)
        index = build_audio(plan, slugs, engine, args.force)
        build_effects(plan, args.force)
    for slug in slugs:
        web = patch_web(slug, plan, index, args.strip)
        scorm = patch_scorm(slug, plan, index, args.strip)
        if args.strip:
            print(f"{slug}: added audio removed")
            continue
        if web != scorm:
            print(f"  warning: web {web} and SCORM {scorm} differ")
        total = sum(index[f"{slug}/{c['id']}"]["seconds"] for c in plan["modules"][slug]["clips"])
        size = sum(p.stat().st_size for p in module_files(plan, slug).values()) / 1024
        extras = "".join(f", {web[k]} {label}" for k, label in (("cues", "feedback cues"), ("ambient", "ambient slides")) if web.get(k))
        print(f"{slug}: {web.get('clips', 0)} narration clips ({total:.0f} s){extras}, {size:.0f} KB of audio, web and SCORM updated")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except AttributeError:
        pass
    main()
