"""Draw the cover illustrations for the Edukenda Learning Studio cards.

    python scripts/make_course_covers.py

Writes three SVG files to assets/images/:

    learn-cover-genai-101.svg   music, theatre, and an AI spark on a stage
    learn-cover-id-553.svg      the ADDIE cycle beside storyboard cards
    learn-cover-platform.svg    source files, a course package, and the LMS window

The covers are pictures, not title slides: the card underneath already carries the
course code and title. They are drawn here, so nothing needs licensing, and the
palette below can be changed in one place. scripts/build_site.py names the files in
LEARN_COURSE_COVERS and LEARN_PLATFORM_COVER.
"""
from __future__ import annotations

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "images"
W, H = 1280, 720

INK = "#13224d"        # dark detail on light shapes
GOLD = "#f6c453"
GOLD_DEEP = "#d99a25"
TEAL = "#4fd1c5"
CORAL = "#ff8a70"
SKY = "#7aa7ff"
LIME = "#b9e769"
CREAM = "#fff4d6"
PAPER = "#ffffff"
MIST = "#c5cfe6"       # placeholder text bars
MIST_LIGHT = "#e3e8f4"


def svg(label: str, defs: str, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{label}">\n'
        f"<title>{label}</title>\n<defs>{defs}</defs>\n" + "\n".join(body) + "\n</svg>\n"
    )


def dots_pattern(pid: str = "dots", gap: int = 34, opacity: float = 0.07) -> str:
    return (
        f'<pattern id="{pid}" width="{gap}" height="{gap}" patternUnits="userSpaceOnUse">'
        f'<circle cx="3" cy="3" r="1.7" fill="#fff" opacity="{opacity}"/></pattern>'
    )


def sparkle(x: float, y: float, scale: float = 1.0, fill: str = PAPER, opacity: float = 1.0) -> str:
    """A four-point star."""
    return (
        f'<path transform="translate({x} {y}) scale({scale})" fill="{fill}" opacity="{opacity}" '
        'd="M0 -70 C8 -18 18 -8 70 0 C18 8 8 18 0 70 C-8 18 -18 8 -70 0 C-18 -8 -8 -18 0 -70 Z"/>'
    )


def bar(x: float, y: float, w: float, h: float = 10, fill: str = MIST, opacity: float = 1.0) -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2}" fill="{fill}" opacity="{opacity}"/>'


# --------------------------------------------------------------------------- GENAI 101
def genai_cover() -> str:
    defs = (
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0a1a44"/><stop offset="1" stop-color="#1c3f93"/></linearGradient>'
        '<radialGradient id="glow" cx="50%" cy="44%" r="46%"><stop offset="0" stop-color="#ffd98a" stop-opacity=".45"/><stop offset="1" stop-color="#ffd98a" stop-opacity="0"/></radialGradient>'
        '<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff1c9" stop-opacity=".36"/><stop offset="1" stop-color="#fff1c9" stop-opacity="0"/></linearGradient>'
        '<linearGradient id="curtain" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7c1626"/><stop offset=".55" stop-color="#b52b42"/><stop offset="1" stop-color="#851a2b"/></linearGradient>'
        + dots_pattern()
    )
    b: list[str] = [
        f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#dots)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#glow)"/>',
        # Two spotlights.
        '<polygon points="268,0 352,0 640,640 150,640" fill="url(#beam)"/>',
        '<polygon points="928,0 1012,0 1130,640 640,640" fill="url(#beam)"/>',
    ]

    # Music: equaliser bars and a pair of beamed notes.
    heights = [90, 150, 110, 200, 140, 180, 100]
    for i, h in enumerate(heights):
        b.append(f'<rect x="{250 + i * 44}" y="{590 - h}" width="26" height="{h}" rx="13" fill="{TEAL if i % 2 == 0 else GOLD}" opacity=".95"/>')
    b += [
        f'<g fill="{CREAM}">',
        '<ellipse cx="318" cy="372" rx="36" ry="27" transform="rotate(-22 318 372)"/>',
        '<ellipse cx="446" cy="338" rx="36" ry="27" transform="rotate(-22 446 338)"/>',
        '<rect x="341" y="196" width="13" height="180"/>',
        '<rect x="469" y="162" width="13" height="180"/>',
        '<polygon points="341,196 482,162 482,204 341,238"/>',
        "</g>",
    ]

    # Theatre: tragedy behind, comedy in front.
    mask = "M-100 -110 Q0 -150 100 -110 Q110 20 60 90 Q30 130 0 135 Q-30 130 -60 90 Q-110 20 -100 -110 Z"
    b += [
        '<g transform="translate(1012 392) rotate(13) scale(1.12)">',
        f'<path d="{mask}" fill="#dfe6ff"/>',
        f'<path d="M-64 -52 Q-40 -22 -16 -52 Q-40 -38 -64 -52 Z" fill="{INK}"/>',
        f'<path d="M16 -52 Q40 -22 64 -52 Q40 -38 16 -52 Z" fill="{INK}"/>',
        f'<path d="M-50 82 Q0 22 50 82 Q0 52 -50 82 Z" fill="{INK}"/>',
        "</g>",
        '<g transform="translate(872 318) rotate(-10) scale(1.3)">',
        f'<path d="{mask}" fill="{GOLD}"/>',
        f'<path d="M-64 -38 Q-40 -68 -16 -38 Q-40 -52 -64 -38 Z" fill="{INK}"/>',
        f'<path d="M16 -38 Q40 -68 64 -38 Q40 -52 16 -38 Z" fill="{INK}"/>',
        f'<path d="M-56 28 Q0 104 56 28 Q0 62 -56 28 Z" fill="{INK}"/>',
        "</g>",
    ]

    # The AI spark between them, with an orbit.
    b += [
        '<circle cx="640" cy="318" r="118" fill="#fff" opacity=".07"/>',
        '<ellipse cx="640" cy="318" rx="150" ry="58" transform="rotate(-18 640 318)" fill="none" stroke="#fff" stroke-opacity=".4" stroke-width="3" stroke-dasharray="3 12" stroke-linecap="round"/>',
        sparkle(640, 318, 1.25),
        f'<circle cx="497" cy="364" r="9" fill="{TEAL}"/>',
        f'<circle cx="783" cy="272" r="9" fill="{GOLD}"/>',
        sparkle(566, 196, 0.3, CREAM, 0.9),
        sparkle(730, 452, 0.36, CREAM, 0.85),
        sparkle(716, 176, 0.2, PAPER, 0.8),
    ]

    # A piano keyboard along the front of the stage.
    key_w, top = 40, 632
    b.append(f'<rect x="0" y="{top - 6}" width="{W}" height="6" fill="{GOLD}" opacity=".9"/>')
    b.append(f'<rect x="0" y="{top}" width="{W}" height="{H - top}" fill="#f8f5ec"/>')
    for i in range(1, W // key_w):
        b.append(f'<rect x="{i * key_w - 1}" y="{top}" width="2" height="{H - top}" fill="#b9bfd0"/>')
    for i in range(W // key_w - 1):
        if i % 7 in (0, 1, 3, 4, 5):
            b.append(f'<rect x="{(i + 1) * key_w - 12}" y="{top}" width="24" height="56" rx="4" fill="#101a33"/>')

    # Curtains and a scalloped valance frame the stage.
    curtain = (
        '<path d="M0 0 H190 C170 170 205 330 150 500 C128 570 140 606 120 626 H0 Z" fill="url(#curtain)"/>'
        '<path d="M55 0 C45 220 75 430 45 626" fill="none" stroke="#5c0f1b" stroke-opacity=".5" stroke-width="12"/>'
        '<path d="M120 0 C104 200 140 400 96 626" fill="none" stroke="#5c0f1b" stroke-opacity=".45" stroke-width="10"/>'
        '<path d="M88 0 C78 210 108 420 70 626" fill="none" stroke="#e26a80" stroke-opacity=".35" stroke-width="6"/>'
    )
    scallops = "".join(f" Q{i * 160 + 80} 132 {i * 160} 62" for i in range(7, -1, -1))
    b += [
        curtain,
        f'<g transform="translate({W} 0) scale(-1 1)">{curtain}</g>',
        f'<path d="M0 0 H{W} V62{scallops} Z" fill="#9c2237"/>',
        f'<path d="M{W} 62{scallops}" fill="none" stroke="{GOLD}" stroke-width="5" stroke-linecap="round"/>',
    ]
    return svg("Illustration: music notes and theatre masks on a stage, joined by a bright spark", defs, b)


# --------------------------------------------------------------------------- ID 553
def id553_cover() -> str:
    defs = (
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b2147"/><stop offset="1" stop-color="#125a70"/></linearGradient>'
        '<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40 0 H0 V40" fill="none" stroke="#fff" stroke-opacity=".06" stroke-width="1.5"/></pattern>'
        '<pattern id="gridbig" width="200" height="200" patternUnits="userSpaceOnUse"><path d="M200 0 H0 V200" fill="none" stroke="#fff" stroke-opacity=".08" stroke-width="2"/></pattern>'
        '<radialGradient id="glow" cx="31%" cy="52%" r="38%"><stop offset="0" stop-color="#9be7ff" stop-opacity=".28"/><stop offset="1" stop-color="#9be7ff" stop-opacity="0"/></radialGradient>'
    )
    b: list[str] = [
        f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#grid)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#gridbig)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#glow)"/>',
    ]

    # The ADDIE cycle: five phases on a ring, arrows running clockwise, the learner in the middle.
    cx, cy, ring, node = 400, 366, 190, 60
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{ring}" fill="none" stroke="#fff" stroke-opacity=".38" stroke-width="5"/>')
    colours = [GOLD, TEAL, SKY, CORAL, LIME]
    for i in range(5):
        mid = math.radians(-90 + i * 72 + 36)
        x, y = cx + ring * math.cos(mid), cy + ring * math.sin(mid)
        b.append(f'<polygon transform="translate({x:.1f} {y:.1f}) rotate({math.degrees(mid) + 90:.1f})" points="-13,-15 16,0 -13,15" fill="#fff" opacity=".9"/>')
    for i, letter in enumerate("ADDIE"):
        a = math.radians(-90 + i * 72)
        x, y = cx + ring * math.cos(a), cy + ring * math.sin(a)
        b += [
            f'<circle cx="{x:.1f}" cy="{y + 6:.1f}" r="{node}" fill="#051330" opacity=".3"/>',
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{node}" fill="{colours[i]}"/>',
            f'<text x="{x:.1f}" y="{y + 21:.1f}" text-anchor="middle" font-family="Georgia, \'Times New Roman\', serif" font-size="60" font-weight="700" fill="{INK}">{letter}</text>',
        ]
    b += [
        f'<circle cx="{cx}" cy="{cy}" r="84" fill="#fff" opacity=".1"/>',
        f'<circle cx="{cx}" cy="{cy - 22}" r="27" fill="#fff" opacity=".95"/>',
        f'<path d="M{cx - 50} {cy + 54} C{cx - 50} {cy + 20} {cx - 22} {cy + 12} {cx} {cy + 12} C{cx + 22} {cy + 12} {cx + 50} {cy + 20} {cx + 50} {cy + 54} Z" fill="#fff" opacity=".95"/>',
    ]

    # Storyboard cards and a pencil: the artefacts of design.
    b += [
        '<g transform="translate(772 138) rotate(5)">',
        '<rect x="10" y="14" width="340" height="222" rx="18" fill="#051330" opacity=".35"/>',
        f'<rect width="340" height="222" rx="18" fill="{PAPER}"/>',
        '<path d="M0 46 V18 Q0 0 18 0 H322 Q340 0 340 18 V46 Z" fill="#e8eefc"/>',
        f'<circle cx="26" cy="23" r="6.5" fill="{CORAL}"/><circle cx="48" cy="23" r="6.5" fill="{GOLD}"/><circle cx="70" cy="23" r="6.5" fill="{TEAL}"/>',
        '<rect x="24" y="66" width="134" height="104" rx="10" fill="#cfe3ff"/>',
        f'<polygon points="34,160 76,110 102,140 120,122 148,160" fill="{SKY}"/>',
        f'<circle cx="130" cy="90" r="11" fill="{GOLD}"/>',
        bar(176, 72, 140, 12), bar(176, 96, 112, 12), bar(176, 120, 130, 12), bar(176, 144, 86, 12),
        bar(24, 190, 292, 10, MIST_LIGHT),
        "</g>",
        '<g transform="translate(826 346) rotate(-6)">',
        '<rect x="10" y="14" width="350" height="238" rx="18" fill="#051330" opacity=".35"/>',
        f'<rect width="350" height="238" rx="18" fill="{PAPER}"/>',
        f'<rect x="26" y="26" width="96" height="18" rx="9" fill="{CORAL}"/>',
    ]
    for i in range(3):
        y = 70 + i * 52
        if i < 2:
            b.append(f'<rect x="26" y="{y}" width="32" height="32" rx="9" fill="{TEAL}"/>')
            b.append(f'<path d="M34 {y + 16} l7 8 l13 -15" fill="none" stroke="#fff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>')
        else:
            b.append(f'<rect x="28" y="{y + 2}" width="28" height="28" rx="8" fill="none" stroke="#b8c2da" stroke-width="4"/>')
        b.append(bar(76, y + 3, 214 - i * 34, 11))
        b.append(bar(76, y + 20, 138, 8, MIST_LIGHT))
    b += [
        "</g>",
        '<g transform="translate(1136 474) rotate(38)">',
        '<rect x="-10" y="-176" width="34" height="306" rx="6" fill="#051330" opacity=".3"/>',
        f'<rect x="-17" y="-190" width="34" height="34" rx="9" fill="{CORAL}"/>',
        '<rect x="-17" y="-160" width="34" height="14" fill="#c9cfdd"/>',
        f'<rect x="-17" y="-146" width="34" height="232" fill="{GOLD}"/>',
        f'<rect x="-5" y="-146" width="10" height="232" fill="{GOLD_DEEP}"/>',
        '<polygon points="-17,86 17,86 0,132" fill="#f1dcb5"/>',
        f'<polygon points="-6,116 6,116 0,132" fill="{INK}"/>',
        "</g>",
        sparkle(690, 110, 0.26, CREAM, 0.85),
        sparkle(742, 612, 0.2, PAPER, 0.7),
        sparkle(120, 96, 0.18, PAPER, 0.6),
    ]
    return svg("Illustration: the five ADDIE phases in a cycle around a learner, beside storyboard cards and a pencil", defs, b)


# --------------------------------------------------------------------------- platform
def gear(x: float, y: float, outer: float, inner: float, hole: float, teeth: int, fill: str) -> str:
    points = []
    steps = teeth * 4
    for i in range(steps):
        a = 2 * math.pi * i / steps
        r = outer if i % 4 in (0, 1) else inner
        points.append(f"{x + r * math.cos(a):.1f},{y + r * math.sin(a):.1f}")
    return (
        f'<polygon points="{" ".join(points)}" fill="{fill}"/>'
        f'<circle cx="{x}" cy="{y}" r="{hole}" fill="#16296b"/>'
    )


def arrow(x1: float, x2: float, y: float) -> str:
    return (
        f'<path d="M{x1} {y} H{x2 - 22}" fill="none" stroke="{GOLD}" stroke-width="7" stroke-linecap="round" stroke-dasharray="2 17"/>'
        f'<polygon points="{x2 - 22},{y - 17} {x2 + 6},{y} {x2 - 22},{y + 17}" fill="{GOLD}"/>'
    )


def platform_cover() -> str:
    defs = (
        '<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0a1a44"/><stop offset="1" stop-color="#2d2f8a"/></linearGradient>'
        '<radialGradient id="glow" cx="50%" cy="50%" r="42%"><stop offset="0" stop-color="#ffd98a" stop-opacity=".26"/><stop offset="1" stop-color="#ffd98a" stop-opacity="0"/></radialGradient>'
        + dots_pattern()
    )
    file_shape = "M0 16 Q0 0 16 0 H132 L172 40 V202 Q172 218 156 218 H16 Q0 218 0 202 Z"
    b: list[str] = [
        f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#dots)"/>',
        f'<rect width="{W}" height="{H}" fill="url(#glow)"/>',
        # Faint circuit traces.
        '<g fill="none" stroke="#fff" stroke-opacity=".08" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">',
        '<path d="M0 132 H210 L260 82 H520"/><path d="M1280 588 H1040 L990 638 H700"/><path d="M0 612 H150 L196 566 H330"/><path d="M1280 112 H1090 L1050 152 H930"/>',
        "</g>",
        '<g fill="#fff" opacity=".16"><circle cx="520" cy="82" r="7"/><circle cx="700" cy="638" r="7"/><circle cx="330" cy="566" r="7"/><circle cx="930" cy="152" r="7"/></g>',
    ]

    # 1. Course source files.
    b += [
        f'<g transform="translate(118 252) rotate(-9)"><path d="{file_shape}" fill="#9fb0dc"/></g>',
        f'<g transform="translate(146 246) rotate(-4)"><path d="{file_shape}" fill="#cdd7f0"/></g>',
        '<g transform="translate(176 242)">',
        '<path d="M8 28 Q8 12 24 12 H140 L180 52 V214 Q180 230 164 230 H24 Q8 230 8 214 Z" fill="#051330" opacity=".3"/>',
        f'<path d="{file_shape}" fill="{PAPER}"/>',
        '<path d="M132 0 V26 Q132 40 146 40 H172 Z" fill="#cfd8ee"/>',
        '<rect x="24" y="54" width="18" height="18" rx="5" fill="#0f2d6b"/>',
        bar(50, 56, 74, 14, "#0f2d6b"),
        bar(24, 88, 124, 9), bar(24, 106, 100, 9), bar(24, 124, 114, 9),
        f'<text x="24" y="186" font-family="Consolas, \'Courier New\', monospace" font-size="44" font-weight="700" fill="{GOLD_DEEP}">{{ }}</text>',
        "</g>",
    ]

    # 2. Build step.
    b += [arrow(392, 520, 352), gear(456, 268, 36, 27, 12, 8, TEAL)]

    # 3. The course package.
    b += [
        '<ellipse cx="640" cy="478" rx="120" ry="20" fill="#051330" opacity=".4"/>',
        f'<polygon points="640,248 744,300 640,352 536,300" fill="{GOLD}"/>',
        f'<polygon points="536,300 640,352 640,466 536,414" fill="{GOLD_DEEP}"/>',
        '<polygon points="744,300 640,352 640,466 744,414" fill="#b97f14"/>',
        f'<polygon points="583,276.5 603,266.5 707,318.5 687,328.5" fill="{CREAM}" opacity=".85"/>',
        f'<polygon points="687,328.5 707,318.5 707,372 687,382" fill="{CREAM}" opacity=".5"/>',
        f'<circle cx="748" cy="254" r="29" fill="{TEAL}" stroke="#16296b" stroke-width="6"/>',
        '<path d="M735 255 l9 10 l17 -20" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>',
    ]

    # 4. Deploy step.
    b.append(arrow(772, 884, 352))

    # 5. The LMS window.
    b += [
        '<g transform="translate(902 204)">',
        '<rect x="12" y="16" width="336" height="296" rx="18" fill="#051330" opacity=".38"/>',
        f'<rect width="336" height="296" rx="18" fill="{PAPER}"/>',
        '<path d="M0 44 V18 Q0 0 18 0 H318 Q336 0 336 18 V44 Z" fill="#e8eefc"/>',
        f'<circle cx="26" cy="22" r="6.5" fill="{CORAL}"/><circle cx="48" cy="22" r="6.5" fill="{GOLD}"/><circle cx="70" cy="22" r="6.5" fill="{TEAL}"/>',
        '<path d="M0 44 H84 V296 H18 Q0 296 0 278 Z" fill="#0f2d6b"/>',
        bar(16, 68, 52, 8, PAPER, 0.9), bar(16, 92, 40, 8, PAPER, 0.55), bar(16, 116, 46, 8, PAPER, 0.55), bar(16, 140, 34, 8, PAPER, 0.55),
        # Two course tiles.
        '<rect x="102" y="62" width="102" height="86" rx="10" fill="#f1f4fb"/>',
        f'<path d="M102 100 V72 Q102 62 112 62 H194 Q204 62 204 72 V100 Z" fill="{GOLD}"/>',
        bar(112, 112, 72, 7), bar(112, 126, 50, 7, MIST_LIGHT),
        '<rect x="216" y="62" width="102" height="86" rx="10" fill="#f1f4fb"/>',
        f'<path d="M216 100 V72 Q216 62 226 62 H308 Q318 62 318 72 V100 Z" fill="{TEAL}"/>',
        bar(226, 112, 72, 7), bar(226, 126, 50, 7, MIST_LIGHT),
        # A lesson video with captions.
        f'<rect x="102" y="162" width="216" height="84" rx="10" fill="{INK}"/>',
        '<circle cx="210" cy="204" r="23" fill="#fff" opacity=".96"/>',
        '<polygon points="203,192 203,216 223,204" fill="#0f2d6b"/>',
        '<rect x="274" y="218" width="36" height="20" rx="5" fill="#fff" opacity=".92"/>',
        f'<text x="292" y="233" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="13" font-weight="700" fill="{INK}">CC</text>',
        # Progress.
        bar(102, 260, 216, 10, MIST_LIGHT),
        bar(102, 260, 146, 10, TEAL),
        "</g>",
    ]

    # The stack it runs on, and a few sparks.
    for i in range(5):
        b.append(f'<rect x="{498 + i * 58}" y="548" width="44" height="44" rx="10" fill="#fff" fill-opacity="{0.1 + 0.04 * (i % 2)}" stroke="#fff" stroke-opacity=".34" stroke-width="2.5"/>')
    b += [
        sparkle(318, 150, 0.26, CREAM, 0.85),
        sparkle(840, 172, 0.2, PAPER, 0.75),
        sparkle(1010, 598, 0.24, CREAM, 0.8),
    ]
    return svg("Illustration: course source files become a package, which is delivered to a learning platform window", defs, b)


def main() -> None:
    covers = {
        "learn-cover-genai-101.svg": genai_cover(),
        "learn-cover-id-553.svg": id553_cover(),
        "learn-cover-platform.svg": platform_cover(),
    }
    for name, text in covers.items():
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {name} ({len(text) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
