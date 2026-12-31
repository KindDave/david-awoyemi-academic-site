"""Use your own images as the Edukenda course card covers.

Save the images in the folder  Website Images/Course Covers  and run:

    python scripts/use_course_covers.py            # prepare the covers and rebuild the pages
    python scripts/use_course_covers.py --publish  # also commit and push, which deploys the site
    python scripts/use_course_covers.py --reset    # go back to the drawn covers

The script has to know which card each image is for. Either start the file name with the
card's number, or include one of its words:

    1  GENAI 101      music, theater, theatre, genai, stage
    2  ID 553         instructional, design, addie, 553
    3  the platform   platform, edukenda, pipeline, lms

So "1.png", "2 - instructional design.png" and "platform cover.webp" all work. A file it
cannot place is listed and left alone.

Each image is cropped to 16:9 around its centre, resized to 1600 x 900, and saved as
assets/images/learn-cover-<card>.jpg. scripts/build_site.py uses that file when it exists
and the drawn SVG cover when it does not, so a card without an image keeps its drawing.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "Website Images" / "Course Covers"
IMAGES = ROOT / "assets" / "images"
SIZE = (1600, 900)
EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp")

# card key -> (number, label, words that identify it in a file name)
CARDS = {
    "genai-101": (1, "GENAI 101", {"genai", "genai101", "music", "theater", "theatre", "stage"}),
    "id-553": (2, "ID 553", {"id553", "553", "instructional", "design", "addie"}),
    "platform": (3, "the platform", {"platform", "edukenda", "pipeline", "lms"}),
}


def card_for(path: Path) -> str | None:
    stem = path.stem.lower()
    number = re.match(r"^0?([123])(?:\D|$)", stem)
    if number:
        return next(key for key, (n, _label, _words) in CARDS.items() if n == int(number.group(1)))
    tokens = set(re.split(r"[^a-z0-9]+", stem))
    matches = [key for key, (_n, _label, words) in CARDS.items() if tokens & words]
    return matches[0] if len(matches) == 1 else None


def prepare(source: Path) -> list[Path]:
    from PIL import Image  # only needed here, so the site build itself has no extra dependency

    if not source.is_dir():
        raise SystemExit(f"Folder not found: {source}")
    files = sorted(p for p in source.iterdir() if p.suffix.lower() in EXTENSIONS)
    if not files:
        raise SystemExit(f"No images in {source}. Save PNG, JPG or WebP files there first.")
    chosen: dict[str, Path] = {}
    unplaced: list[Path] = []
    for path in files:
        key = card_for(path)
        if key is None or key in chosen:
            unplaced.append(path)
        else:
            chosen[key] = path
    written: list[Path] = []
    target_ratio = SIZE[0] / SIZE[1]
    for key, path in chosen.items():
        image = Image.open(path).convert("RGB")
        width, height = image.size
        if width / height > target_ratio:            # too wide: trim the sides
            new_width = round(height * target_ratio)
            left = (width - new_width) // 2
            image = image.crop((left, 0, left + new_width, height))
        else:                                        # too tall: trim top and bottom
            new_height = round(width / target_ratio)
            top = (height - new_height) // 2
            image = image.crop((0, top, width, top + new_height))
        note = "" if min(image.size) >= 700 else "  (small image: it may look soft)"
        image = image.resize(SIZE, Image.LANCZOS)
        out = IMAGES / f"learn-cover-{key}.jpg"
        image.save(out, "JPEG", quality=88, optimize=True, progressive=True)
        written.append(out)
        print(f"  {CARDS[key][1]:<13} <- {path.name}  ({width} x {height}){note}")
    for path in unplaced:
        print(f"  not used: {path.name}  (start its name with 1, 2 or 3, or see the words in this script)")
    missing = [CARDS[key][1] for key in CARDS if key not in chosen]
    if missing:
        print("  keeping the drawn cover for: " + ", ".join(missing))
    return written


def run(*command: str) -> None:
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    if result.returncode != 0:
        raise SystemExit(f"{' '.join(command)} failed:\n{(result.stderr or result.stdout).strip()}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Use your own images as the course card covers.")
    parser.add_argument("--source", type=Path, default=SOURCE, help="folder holding the images")
    parser.add_argument("--publish", action="store_true", help="commit and push the result")
    parser.add_argument("--reset", action="store_true", help="remove the image covers and use the drawn ones")
    args = parser.parse_args()

    existing = [IMAGES / f"learn-cover-{key}.jpg" for key in CARDS]
    if args.reset:
        removed = [p for p in existing if p.exists()]
        for path in removed:
            path.unlink()
        for path in existing:                         # and the copies an earlier local build left behind
            (ROOT / "dist" / "assets" / "images" / path.name).unlink(missing_ok=True)
        print(f"removed {len(removed)} image cover(s); the drawn covers are back")
    else:
        print(f"Course covers from {args.source}")
        prepare(args.source)

    print("rebuilding the pages ...")
    run(sys.executable, str(ROOT / "scripts" / "build_site.py"))

    if args.publish:
        # Stage only the cover files and the generated pages, never other files in the folder.
        pages = sorted(p.name for p in ROOT.glob("*.html"))
        run("git", "add", "--", "site-data.json", *pages)
        for path in existing:
            relative = path.relative_to(ROOT).as_posix()
            tracked = subprocess.run(["git", "ls-files", "--error-unmatch", relative], cwd=ROOT, capture_output=True).returncode == 0
            if path.exists():
                run("git", "add", "--", relative)
            elif tracked:
                run("git", "rm", "-q", "--cached", "--", relative)
        status = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT)
        if status.returncode == 0:
            print("nothing changed, so there is nothing to publish")
            return
        run("git", "commit", "-q", "-m", "Update the Edukenda course card covers")
        run("git", "push", "origin", "HEAD")
        print("published. The site updates in about a minute.")
    else:
        print("done. Review the pages, then run again with --publish to put them online.")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except AttributeError:
        pass
    main()
