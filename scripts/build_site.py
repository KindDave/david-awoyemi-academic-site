from __future__ import annotations

import html
import hashlib
import json
import re
import shutil
from datetime import date
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent.parent
SOURCE_DOCX = ROOT / "David_CV.docx"
OUTPUT_JSON = ROOT / "site-data.json"
DIST_DIR = ROOT / "dist"
NOJEKYLL = DIST_DIR / ".nojekyll"

ROOT_SHARED_CSS = ROOT / "shared.css"
ROOT_SHARED_JS = ROOT / "shared.js"
ROOT_STYLES = ROOT / "styles.css"
ASSET_DIR = ROOT / "assets"
DIST_ASSET_DIR = DIST_DIR / "assets"

# Edukenda Learning Studio: the LMS courses in lms/ are published as static previews at /learn/.
LMS_DIR = ROOT / "lms"
LMS_COURSES_DIR = LMS_DIR / "courses"
LMS_SCRIPTS_DIR = LMS_DIR / "scripts"
LEARN_DIR = DIST_DIR / "learn"
LEARN_URL = "learn/"


# Storyline 360 projects: scenario-based eLearning modules designed from Storyline 360
# storyboards and built in OpenStory. Published web versions live in elearning/<slug>/,
# SCORM 1.2 packages in elearning/scorm/, and design documents in elearning/docs/.
ELEARNING_DIR = ROOT / "elearning"
ELEARNING_URL = "elearning/"
ELEARNING_MODULES: list[dict[str, Any]] = [
    {
        "slug": "performance-conversation",
        "badge": "Branching scenario",
        "title": "The Conversation You've Been Avoiding",
        "course": "Leading with Clarity: Essential Conversations for New Managers",
        "summary": "New managers practice a performance conversation with Sam, an analyst whose deadlines have slipped. Three decisions shift hidden Trust and Clarity scores that lead to one of three endings, with on-demand coaching and a debrief that compares each choice to a model response.",
        "audience": "New people managers",
        "time": "20 to 25 minutes",
        "facts": ["3 decision points", "3 endings", "Trust and Clarity variables", "Flip cards", "5-question graded quiz", "Certificate"],
        "doc": "Lesson1_Performance_Conversation_Branching_Scenario.docx",
        "scorm": "performance-conversation-scorm12.zip",
        "image": "elearning-lesson1.png",
    },
    {
        "slug": "suspected-ai-use",
        "badge": "Branching scenario",
        "title": "When the Paper Doesn't Sound Like Them",
        "course": "Teaching in the Age of Generative AI",
        "summary": "Instructors respond to an essay flagged by an AI detector. Learners review an evidence board, choose how to open a conversation with the student, and resolve the case under a written policy, while Fairness and Policy scores determine the outcome.",
        "audience": "Faculty and teaching assistants",
        "time": "20 to 25 minutes",
        "facts": ["Evidence board", "3 endings", "Confidence slider", "Typed reflections", "5-question graded quiz", "Certificate"],
        "doc": "Lesson2_Suspected_AI_Use_Branching_Scenario.docx",
        "scorm": "suspected-ai-use-scorm12.zip",
        "image": "elearning-lesson2.png",
    },
    {
        "slug": "phishing-simulation",
        "badge": "Software simulation",
        "title": "Inbox Under Attack",
        "course": "Cyber Smart Schools: Security Essentials for Educators",
        "summary": "School staff learn to spot phishing in a simulated email client. Watch, Try, and Test modes build from a guided demonstration to an eight-email inbox challenge with link previews, per-message feedback, and a timed speed-round quiz.",
        "audience": "K-12 teachers and staff",
        "time": "15 to 20 minutes",
        "facts": ["Watch, Try, Test", "8-email inbox challenge", "Myth-or-fact flip cards", "Timed quiz", "Certificate"],
        "doc": "Lesson3_Phishing_Inbox_Simulation.docx",
        "scorm": "phishing-simulation-scorm12.zip",
        "image": "elearning-lesson3.png",
    },
    {
        "slug": "jobsite-walkthrough",
        "badge": "Interactive exploration",
        "title": "Jobsite Walkthrough: Recognizing the Focus Four",
        "course": "Safe from Day One: Construction Hazard Recognition",
        "summary": "New construction workers hunt for OSHA's Focus Four hazards in two illustrated jobsite zones, sort them by category, choose controls with the hierarchy of controls, and finish with a graded knowledge check.",
        "audience": "New construction workers and students",
        "time": "20 to 25 minutes",
        "facts": ["Hotspot hazard hunt", "Drag-and-drop sort", "Clickable hierarchy of controls", "5-question graded quiz", "Certificate"],
        "doc": "Lesson4_Focus_Four_Jobsite_Walkthrough.docx",
        "scorm": "jobsite-walkthrough-scorm12.zip",
        "image": "elearning-lesson4.png",
    },
]
ELEARNING_DISCLOSURE = (
    "Each module was designed as an Articulate Storyline 360 project, with a full storyboard covering "
    "slides, layers, states, triggers, and variables, and was built in OpenStory, a browser-based "
    "Storyline-style authoring tool. The design documents follow the Storyline 360 storyboard format."
)


def render_elearning_cards(base: str = "", asset_base: str = "") -> str:
    """Cards for the Storyline 360 projects. `base` prefixes links (\"../\" from /learn/)."""
    cards = []
    for m in ELEARNING_MODULES:
        launch = f"{base}{ELEARNING_URL}{m['slug']}/index.html"
        doc = f"{base}{ELEARNING_URL}docs/{m['doc']}"
        scorm = f"{base}{ELEARNING_URL}scorm/{m['scorm']}"
        facts = "".join(f"<li>{escape(f)}</li>" for f in m["facts"])
        cards.append(f"""
        <article class="card learn-card fade">
          <figure class="learn-card-media"><img src="{asset_base}assets/images/{m['image']}" alt="Cover image: {escape(m['title'])}" loading="lazy" decoding="async"></figure>
          <span class="eyebrow">{escape(m['badge'])}</span>
          <h3>{escape(m['title'])}</h3>
          <p>{escape(m['summary'])}</p>
          <p class="muted"><strong>Course:</strong> {escape(m['course'])}<br><strong>For:</strong> {escape(m['audience'])}. <strong>Time:</strong> {escape(m['time'])}.</p>
          <ul class="learn-facts">{facts}</ul>
          <div class="portfolio-links">
            <a class="button" href="{launch}" target="_blank" rel="noopener">Launch module</a>
            <a class="button-secondary" href="{doc}" download>Design document</a>
            <a class="button-secondary" href="{scorm}" download>SCORM 1.2</a>
          </div>
        </article>""")
    return "".join(cards)


def load_learning_studio() -> list[dict[str, Any]]:
    """Read every course.json under lms/courses and count what each course contains."""
    courses: list[dict[str, Any]] = []
    if not LMS_COURSES_DIR.exists():
        return courses
    for cdir in sorted(LMS_COURSES_DIR.iterdir()):
        spec_path = cdir / "course.json"
        if not spec_path.exists():
            continue
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        items = [item for module in spec["modules"] for item in module["items"]]
        counts = {"modules": len(spec["modules"]), "items": len(items),
                  "lessons": 0, "assignments": 0, "quizzes": 0, "forums": 0, "videos": 0, "pilot_videos": 0}
        for item in items:
            if item["type"] == "assignment":
                counts["assignments"] += 1
            elif item["type"] == "quiz":
                counts["quizzes"] += 1
            elif item["type"] == "discussion":
                counts["forums"] += 1
            elif item["type"] == "page":
                if re.match(r"Lesson \d", item["title"]):
                    counts["lessons"] += 1
                text = (cdir / item["file"]).read_text(encoding="utf-8")
                counts["videos"] += len(re.findall(r"\{\{\s*video:", text))
                counts["pilot_videos"] += len(re.findall(r"\{\{\s*youtube:", text))
        courses.append({
            "slug": cdir.name,
            "code": spec.get("code", ""),
            "title": spec["title"],
            "description": spec["description"],
            "audience": spec.get("audience", ""),
            "duration": spec.get("duration", ""),
            "counts": counts,
        })
    return courses


# Cover image for each course card: an illustration of what the course is about. The
# card underneath carries the code and title, so the covers hold pictures, not text.
# They are drawn by scripts/make_course_covers.py.
LEARN_COURSE_COVERS = {
    "art-integrated-genai-literacy": ("learn-cover-genai-101.svg", "Illustration: music notes and theatre masks on a stage, joined by a bright spark"),
    "id-553-intro-instructional-design": ("learn-cover-id-553.svg", "Illustration: the five ADDIE phases in a cycle around a learner, beside storyboard cards and a pencil"),
}
LEARN_PLATFORM_COVER = ("learn-cover-platform.svg", "Illustration: course source files become a package, which is delivered to a learning platform window")


def first_sentence(text: str, limit: int = 200) -> str:
    """The opening sentence of a description, for cards where a full paragraph is too much."""
    match = re.match(r"^(.+?[.!?])(?:\s|$)", text.strip())
    sentence = match.group(1) if match else text.strip()
    return sentence if len(sentence) <= limit else truncate_text(sentence, limit)


def learn_cover_html(cover: tuple[str, str] | None, asset_base: str) -> str:
    if not cover:
        return ""
    file_name, alt = cover
    # An image supplied by the author (scripts/use_course_covers.py saves it beside the drawn
    # cover, with the same name and a .jpg ending) takes the drawing's place. Its content is
    # not known here, so it is marked as decoration: the course title follows straight after.
    supplied = Path(file_name).with_suffix(".jpg").name
    if (ROOT / "assets" / "images" / supplied).exists():
        file_name, alt = supplied, ""
    return (
        f'<figure class="learn-card-media"><img src="{asset_base}assets/images/{file_name}" '
        f'alt="{escape(alt)}" loading="lazy" decoding="async"></figure>'
    )


def render_learning_studio_cards(courses: list[dict[str, Any]], base: str, asset_base: str = "") -> str:
    cards = []
    for course in courses:
        c = course["counts"]
        facts = [f"{c['modules']} modules", f"{c['items']} activities"]
        if c["lessons"]:
            facts.insert(1, f"{c['lessons']} hands-on lessons")
        facts.append(f"{c['assignments']} rubric-graded assignments")
        facts.append(f"{c['quizzes']} quizzes")
        videos = c["videos"] + c["pilot_videos"]
        if videos:
            facts.append(f"{videos} videos")
        cards.append(f"""
        <article class="card learn-card fade">
          {learn_cover_html(LEARN_COURSE_COVERS.get(course['slug']), asset_base)}
          <span class="eyebrow">{escape(course['code'])}</span>
          <h3>{escape(course['title'])}</h3>
          <p>{escape(first_sentence(course['description']))}</p>
          <p class="muted"><strong>For:</strong> {escape(course['audience'])}<br><strong>Time:</strong> {escape(course['duration'])}</p>
          <ul class="learn-facts">{''.join(f'<li>{escape(f)}</li>' for f in facts)}</ul>
          <div class="portfolio-links">
            <a class="button" href="{base}{escape(course['slug'])}/index.html">Open the course</a>
            <a class="button-secondary" href="{base}{escape(course['slug'])}.imscc" download>Download package</a>
          </div>
        </article>""")
    return "".join(cards)


def render_learn_landing(courses: list[dict[str, Any]], data: dict[str, Any]) -> str:
    """The /learn/ catalog page, rendered with the site shell but relative to the learn/ folder."""
    body = f"""
  <main id="main-content" class="main-wrap">
  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Edukenda Learning Studio</span>
      <h2>Online courses I design, build, and teach.</h2>
      <p>Complete, self-paced courses built for my own learning management system (a self-hosted Moodle). Each course below is published here in full so you can read every lesson, watch the videos, and try the knowledge checks. Enrolment, discussion forums, and graded submissions run on the live platform; contact me for cohort access.</p>
    </div>
    <div class="grid-3 learn-grid">
      {render_learning_studio_cards(courses, "", "../")}
      <article class="card learn-card fade">
        {learn_cover_html(LEARN_PLATFORM_COVER, "../")}
        <span class="eyebrow">How it is built</span>
        <h3>An authoring pipeline, not a slide deck.</h3>
        <p>Courses are written as structured source files, built into IMS Common Cartridge packages that import into Moodle, Canvas, or Blackboard, and deployed to a Moodle instance with one script. Draft lesson videos are generated from written scripts with captions and transcripts, then replaced by recorded versions.</p>
        <ul class="learn-facts"><li>Moodle 4.5 on Docker</li><li>Common Cartridge 1.1 export</li><li>WCAG 2.2 AA content standard</li><li>Competency-based assessment</li></ul>
        <div class="portfolio-links">
          <a class="button-secondary" href="https://github.com/KindDave/david-awoyemi-academic-site/tree/main/lms" target="_blank" rel="noopener">See the source on GitHub</a>
        </div>
      </article>
    </div>
  </section>
  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Interactive eLearning modules</span>
      <h2>Short scenario-based modules you can try now.</h2>
      <p>Self-paced modules with branching decisions, simulations, graded knowledge checks, and certificates. Each runs in the browser here and is also packaged as SCORM 1.2 for Moodle and other learning management systems.</p>
      <p class="muted" style="font-size:0.92rem;">{escape(ELEARNING_DISCLOSURE)}</p>
    </div>
    <div class="learn-grid elearning-grid">
      {render_elearning_cards("../", "../")}
    </div>
  </section>
  </main>"""
    shell = render_page(
        "Edukenda Learning Studio | " + data["person"]["display_name"],
        "Online instructional courses designed and built by " + data["person"]["display_name"] + ": previews, packages, and the platform behind them.",
        "portfolio", "%%LEARN_BODY%%", data, canonical="/learn/")
    # The page lives one folder down, so site-relative links in the shell need a ../ prefix.
    shell = re.sub(r'(href|src)="(?!https?://|//|#|mailto:|tel:|\.\./|%%)', r'\1="../', shell)
    return clean_page_links(shell.replace("%%LEARN_BODY%%", body))


def write_learn_outputs(data: dict[str, Any]) -> None:
    """Build the LMS previews (with videos) and publish them under dist/learn/."""
    import importlib.util
    import sys

    builder_path = LMS_SCRIPTS_DIR / "build_cartridge.py"
    courses = load_learning_studio()
    if not courses or not builder_path.exists():
        return
    spec = importlib.util.spec_from_file_location("build_cartridge", builder_path)
    builder = importlib.util.module_from_spec(spec)
    sys.modules["build_cartridge"] = builder
    spec.loader.exec_module(builder)

    # OneDrive or an open browser tab can hold media files locked on Windows; tolerate that and overwrite.
    shutil.rmtree(LEARN_DIR, ignore_errors=True)
    LEARN_DIR.mkdir(parents=True, exist_ok=True)
    for course in courses:
        slug = course["slug"]
        builder.build_course(slug, with_media=True)          # writes lms/dist/preview/<slug>/ and packages
        builder.build_course(slug, with_media=False)         # small package for download
        shutil.copytree(builder.DIST_DIR / "preview" / slug, LEARN_DIR / slug, dirs_exist_ok=True)
        shutil.copy2(builder.DIST_DIR / f"{slug}.imscc", LEARN_DIR / f"{slug}.imscc")
        # the preview with media must be rebuilt last so the local preview keeps its videos
        builder.build_course(slug, with_media=True)
    shutil.rmtree(builder.DIST_DIR / "_build", ignore_errors=True)
    (LEARN_DIR / "index.html").write_text(_strip_em_dashes(render_learn_landing(courses, data)), encoding="utf-8")

DOCX_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
# Canonical section keys, plus every heading spelling that maps to them.
# Matching is case-insensitive so the CV may use ALL CAPS or Title Case.
SECTION_ALIASES: dict[str, str] = {
    "profile summary": "PROFILE SUMMARY",
    "research summary": "PROFILE SUMMARY",
    "research interests and areas of specialization": "PROFILE SUMMARY",
    "education": "EDUCATION",
    "research experience": "RESEARCH EXPERIENCE",
    "teaching experience": "TEACHING EXPERIENCE",
    "publications": "PUBLICATIONS",
    "conference presentations": "CONFERENCE PRESENTATIONS",
    "grants": "GRANTS",
    "grants and funded projects": "GRANTS",
    "instructional design experience": "INSTRUCTIONAL DESIGN EXPERIENCE",
    "leadership role and services": "LEADERSHIP ROLE AND SERVICES",
    "professional and community service": "PROFESSIONAL AND COMMUNITY SERVICE",
    "service": "PROFESSIONAL AND COMMUNITY SERVICE",
    "awards & scholarships": "AWARDS & SCHOLARSHIPS",
    "honors, awards, and fellowships": "AWARDS & SCHOLARSHIPS",
    "certifications": "CERTIFICATIONS",
    "professional development and certifications": "CERTIFICATIONS",
    "technical and professional skills": "TECHNICAL AND PROFESSIONAL SKILLS",
    "technical and methodological skills": "TECHNICAL AND PROFESSIONAL SKILLS",
    "professional affliations": "PROFESSIONAL AFFLIATIONS",
    "professional affiliations": "PROFESSIONAL AFFLIATIONS",
    "professional references information": "PROFESSIONAL REFERENCES INFORMATION",
    "references": "PROFESSIONAL REFERENCES INFORMATION",
}
SECTION_TITLES = set(SECTION_ALIASES.values())


def normalize_heading(text: str) -> str:
    """Lower-case a heading and drop a trailing parenthetical qualifier such as
    "(Published and In Press)" so subsection names match their canonical form."""
    cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", text.strip())
    return re.sub(r"\s+", " ", cleaned).strip().lower()

DATE_PATTERNS = (
    r"^\d{4}\s*[-–]\s*(Present|\d{4})$",
    r"^\d{4},\s*\d{4}$",
    r"^\d{4}$",
    r"^\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{4}$",
    r"^\d{1,2}/\d{4}\s*[-–]\s*(Present|\d{1,2}/\d{4})$",
    r"^\d{1,2}/\d{1,2}/\d{4}$",
    r"^\d{1,2}/\d{1,2}/\d{4}\s*[-–]\s*\d{1,2}/\d{1,2}/\d{4}$",
    r"^[A-Za-z]+\s+\d{4}$",
    r"^[A-Za-z]+\s+\d{1,2},\s*\d{4}$",
    r"^[A-Za-z]+\s+\d{1,2}[–-]\d{1,2},\s*\d{4}$",
    r"^[A-Za-z]+\s+\d{1,2}[–-]\d{1,2},\s*\d{4}\.$",
)

ORG_HINTS = (
    "University",
    "School",
    "College",
    "Office",
    "Lab",
    "Laboratory",
    "Program",
    "Campus",
    "Association",
    "Society",
    "Fellowship",
    "Technology",
    "Tuscaloosa",
    "Nigeria",
    "Minna",
    "Alabama",
    "Pepperdine",
)

# Status subheadings inside the CV's Conference Presentations section.
PRESENTATION_SUBHEADING = re.compile(r"^(accepted for presentation\b.*|presented|upcoming\b.*|forthcoming\b.*)$", re.IGNORECASE)

# The website's profile summary. On 2026-12-02 the CV summary was rewritten and the author
# chose to keep this wording on the website. Set it to "" to follow the CV's summary again.
WEBSITE_PROFILE_SUMMARY = (
    "Doctoral candidate in Instructional Technology. My research designs and studies immersive virtual "
    "reality and embodied AI systems for high-stakes learning, and uses multimodal learning analytics to "
    "examine how learners build perceptual, cognitive, and behavioral expertise. This work spans "
    "construction safety training, K-12 STEM, and pre-service teacher preparation."
)

PUBLICATION_SUBHEADINGS: dict[str, str] = {
    "peer-reviewed journal articles": "Peer-reviewed Journal Articles",
    "referred conference proceedings": "Referred Conference Proceedings",
    "peer-reviewed conference proceedings": "Referred Conference Proceedings",
    "book chapters": "Book Chapters",
    "manuscripts under review and in revision": "Manuscripts Under Review",
    "manuscripts under review": "Manuscripts Under Review",
}

SERVICE_SUBHEADINGS: dict[str, str] = {
    "journal reviews": "Journal Reviews",
    "journal peer review": "Journal Reviews",
    "conference chair and discussant": "Conference Chair and Discussant",
    "conference session chair and discussant": "Conference Chair and Discussant",
    "conference reviews": "Conference Reviews",
    "conference peer review": "Conference Reviews",
    "mentoring": "Mentoring",
    "community/outreach/ conferences services": "Community/Outreach/ Conferences Services",
    "community and outreach service": "Community/Outreach/ Conferences Services",
    "university and professional leadership": "University and Professional Leadership",
}

PROFILE_LINKS = [
    {
        "label": "Google Scholar",
        "url": "https://scholar.google.com/citations?user=NIWz8s4AAAAJ&hl=en",
        "description": "Citation record, papers, and scholarly impact.",
    },
    {
        "label": "ResearchGate",
        "url": "https://www.researchgate.net/profile/Idowu-Awoyemi-2",
        "description": "Research profile, project activity, and collaborations.",
    },
    {
        "label": "LinkedIn",
        "url": "https://www.linkedin.com/in/idowu-david-awoyemi-02b785110/",
        "description": "Professional profile, experience, and updates.",
    },
    {
        "label": "ADIE Lab",
        "url": "https://sites.ua.edu/adielab/people/",
        "description": "University of Alabama lab home and research context.",
    },
    {
        "label": "Full CV",
        "url": SOURCE_DOCX.name,
        "description": "Download the full curriculum vitae (Word document).",
    },
]

HERO_HEADSHOT = {
    "src": "assets/images/headshot-main.png",
    "alt": "Professional headshot of David Awoyemi",
}

HOME_RESEARCH_PRACTICE: list[dict[str, str]] = []

ACADEMIC_MEDIA = [
    {
        "src": "assets/images/headshot-stage.jpg",
        "alt": "David Awoyemi presenting at a conference podium",
        "caption": "Conference and scholarly presentation",
    },
    {
        "src": "assets/images/conference-1.jpeg",
        "alt": "David Awoyemi at a research conference presentation",
        "caption": "Conference participation and presentation",
    },
    {
        "src": "assets/images/conference-2.jpeg",
        "alt": "David Awoyemi during an academic conference event",
        "caption": "Academic conference engagement",
    },
    {
        "src": "assets/images/conference-3.jpeg",
        "alt": "David Awoyemi at a conference venue",
        "caption": "Scholarly networking and dissemination",
    },
]

AFFILIATION_DETAILS = {
    "AERA": "American Educational Research Association",
    "AECT": "Association for Educational Communications and Technology",
    "iLRN": "Immersive Learning Research Network",
    "ACM": "Association for Computing Machinery",
    "NIM": "Nigerian Institute of Management",
    "TRCN": "Teachers Registration Council of Nigeria",
}

RESEARCH_CASE_STUDIES = [
    {
        "number": "01",
        "label": "Immersive STEM Learning",
        "title": "AI-Enhanced XR Learning for STEM Education: VR Hazard Identification in Civil Engineering",
        "subtitle": "University of Alabama · Civil engineering safety training · Mixed-methods design and analytics",
        "tags": [
            "XR Learning",
            "Virtual Reality",
            "Engineering Education",
            "Safety Training",
            "Learning Analytics",
        ],
        "problem": "Construction safety instruction often depends on low-immersion demonstrations that make hazard recognition difficult to practice authentically before students enter high-risk settings.",
        "stakeholders": [
            "Civil engineering students and instructors",
            "Lab researchers designing VR learning tasks",
            "Programs preparing students for safety-critical work",
        ],
        "frameworks": [
            "Multimedia learning and immersive cognition principles",
            "Design-based research for iterative refinement",
            "Performance-centered assessment for hazard identification",
        ],
        "methods": [
            "VR simulation design",
            "Behavioral analytics",
            "Microgenetic analysis",
            "Bayesian cognitive diagnostics",
        ],
        "solution": "The project uses generative-AI-supported virtual environments and structured hazard-identification tasks to study how learners notice risks, shift strategies, and develop safer decision patterns in authentic contexts.",
        "outcomes": [
            "Produced publishable work on immersive technology-enhanced learning and safety training.",
            "Strengthened a research program connecting XR design with measurable performance evidence.",
        ],
        "reflection": "This case anchors a broader research direction: immersive environments become more valuable when they are not only engaging, but also analytically transparent enough to reveal how expertise develops over time.",
        "images": [
            {
                "src": "assets/images/research-case1-1.jpeg",
                "alt": "VR hazard identification scenario with construction site",
                "caption": "The virtual construction site",
            },
            {
                "src": "assets/images/research-case1-2.jpeg",
                "alt": "Night scaffold hazard markers in VR environment",
                "caption": "Hazard markers on an unstable scaffold",
            },
            {
                "src": "assets/images/research-case1-3.jpeg",
                "alt": "AI avatar in immersive safety training environment",
                "caption": "Feedback from the AI avatar",
            },
        ],
    },
    {
        "number": "02",
        "label": "AI Literacy Curriculum",
        "title": "AI-WISE: Industry-Informed Artificial Intelligence Literacy Curriculum for Higher Education",
        "subtitle": "University of Alabama · Undergraduate AI literacy design · Cross-disciplinary curriculum development",
        "tags": [
            "AI Literacy",
            "Curriculum Design",
            "Higher Education",
            "Workforce Readiness",
            "Equity",
        ],
        "problem": "Students increasingly encounter AI tools in academic and professional settings, yet many programs still lack structured, ethical, and workforce-relevant AI literacy experiences.",
        "stakeholders": [
            "Undergraduate students across disciplines",
            "Faculty embedding AI in coursework",
            "Industry partners shaping competency expectations",
        ],
        "frameworks": [
            "Backward design for outcome-aligned curriculum planning",
            "Universal Design for Learning for multimodal access",
            "Culturally responsive pedagogy for inclusive participation",
        ],
        "methods": [
            "Industry competency mapping",
            "Co-design workshops",
            "Pilot curriculum implementation",
            "Feedback and thematic analysis",
        ],
        "solution": "AI-WISE organizes practical AI skills, ethical reasoning, and reflective evaluation into modular learning experiences that faculty can adapt without needing deep technical specialization.",
        "outcomes": [
            "Created a reusable curriculum model for broader AI literacy integration.",
            "Supported conference dissemination around practical and equitable AI education design.",
        ],
        "reflection": "The strongest lesson here is that AI literacy is not only about tools. It is about helping learners interpret, question, and apply AI systems responsibly in disciplinary and civic contexts.",
        "images": [
            {
                "src": "assets/images/case-aiwise-industry-panel.jpg",
                "alt": "Two people on stage in front of a slide reading AI Fluency for the Workforce: An Expert Industry Panel, The University of Alabama College of Education",
                "caption": "AI Fluency for the Workforce: an expert industry panel",
                "focus": "center 4%",
            },
        ],
    },
    {
        "number": "03",
        "label": "Physiological Learning Analytics",
        "title": "Beyond Self-Report: Using Eye-Tracking and Physiological Data to Evaluate Learning in Computing Environments",
        "subtitle": "NSF ITEST context · Elementary computing experiences · Multimodal evaluation and broadening participation",
        "tags": [
            "Eye-Tracking",
            "Physiological Computing",
            "Elementary STEM",
            "Evaluation",
            "Mixed Methods",
        ],
        "problem": "Traditional evaluation methods often miss moment-to-moment evidence of attention, cognitive load, and engagement, especially with younger learners who may not fully articulate what they experienced.",
        "stakeholders": [
            "Elementary learners in computing activities",
            "Researchers collecting multimodal evidence",
            "Programs focused on equitable STEM pathways",
        ],
        "frameworks": [
            "Mixed-methods evaluation design",
            "Cognitive load theory",
            "Learning analytics for multimodal evidence integration",
        ],
        "methods": [
            "Eye-tracking and pupil-dilation analysis",
            "Physiological sensing",
            "Cross-case comparison",
            "Quantitative and qualitative synthesis",
        ],
        "solution": "This work integrates physiological and behavioral data with more familiar assessments to create a richer view of how learners experience computing tasks and where instructional support is needed.",
        "outcomes": [
            "Contributed to NSF-supported research on computing participation and learner experience.",
            "Extended evaluation practice beyond self-report toward more responsive evidence models.",
        ],
        "reflection": "The project reinforced an important design belief: evaluation should not be an afterthought. It should be built into how we understand learning as it unfolds, especially in novel technology environments.",
        "images": [
            {
                "src": "assets/images/case-itest-project-team.jpg",
                "alt": "Eleven members of the Code-N-Sensor project team in matching red lab shirts, standing in a university hallway",
                "caption": "The Code-N-Sensor project team",
            },
            {
                "src": "assets/images/case-itest-beebot-math.jpg",
                "alt": "A child points at number cards on a poster grid around a BeeBot floor robot, under handwritten definitions of code, algorithm, bug, and debugging",
                "caption": "A math activity with BeeBot (2nd grade)",
                "focus": "center 62%",
            },
            {
                "src": "assets/images/case-itest-planning-wheel.jpg",
                "alt": "A teacher's handwritten planning wheel linking standards, equipment, and instructional possibilities for a BeeBot lesson",
                "caption": "A teacher's planning document for CS integration",
            },
        ],
    },
    {
        "number": "04",
        "label": "Arts-Integrated GenAI Literacy",
        "title": "Arts-Integrated GenAI Literacy Development Program for Pre-Service Teachers",
        "subtitle": "University of Alabama · Music and theater modules on Blackboard LMS · Mixed-methods online study",
        "tags": [
            "Generative AI",
            "Teacher Education",
            "Arts Integration",
            "AI Literacy",
            "Online Learning Design",
        ],
        "problem": "Pre-service teachers are entering classrooms where generative AI is reshaping how learners create, evaluate, and share knowledge, yet few have a structured opportunity to develop GenAI literacy through their own creative practice before they teach.",
        "stakeholders": [
            "Pre-service teachers across content areas",
            "Teacher educators preparing future classroom innovators",
            "Arts and STEM faculty designing integrated learning experiences",
        ],
        "frameworks": [
            "Arts-integration pedagogy for transferable creative competencies",
            "GenAI literacy framework spanning prompting, evaluation, and ethics",
            "Backward design for outcome-aligned online professional development",
        ],
        "methods": [
            "Two-module Blackboard course (four lessons each in Music and Theater)",
            "Mixed-methods evaluation: pre-/post-lesson assessments, usability and engagement surveys",
            "Reflective discussion-board submissions of learner-produced digital art",
            "Optional follow-up interviews and consent-based participation",
        ],
        "solution": "The program engages pre-service teachers in hands-on creative work with GenAI tools — SUNO AI, Boomy, Animake, Invideo AI, Synthesis AI, Soundtrap — across four music and four theater lessons. Each lesson scaffolds prompt engineering, AI feedback evaluation, and AI ethics reasoning alongside the artistic output: songs, soundtracks, animated performances, digital choreography, and dramatic storytelling.",
        "outcomes": [
            "Designed and deployed a complete online professional-development module set with structured pre/post measures, reflective tasks, and discussion-board sharing.",
            "Built evidence connecting arts-integrated GenAI engagement with growth in computational thinking, prompt engineering, problem-solving, AI feedback evaluation, AI ethics literacy, creativity, and collaboration.",
            "Ran a participant cohort April 22 — June 20, 2025 with completion incentives and a multi-instrument data set ready for thematic and statistical analysis.",
        ],
        "reflection": "Arts integration turns GenAI literacy into something pre-service teachers DO rather than something they read about — and that change of stance is what makes the competencies transferable to their own future classrooms.",
        "gallery_aspect": "16 / 9",
        "images": [
            {
                "src": "assets/images/case-genai-theatre-overview.jpg",
                "alt": "Lesson video title slide: AI Literacy Through Theatre, Module Overview",
                "caption": "Theatre module overview",
            },
            {
                "src": "assets/images/case-genai-music-sound-mixing.jpg",
                "alt": "Lesson video title slide: Music Lesson Four, Digital Sound Mixing",
                "caption": "Music lesson four: digital sound mixing",
            },
            {
                "src": "assets/images/case-genai-theatre-digital-drama.jpg",
                "alt": "Lesson video title slide: Theatre Lesson Two, Harnessing Technology for Digital Drama",
                "caption": "Theatre lesson two: digital drama",
            },
        ],
    },
]

# Original AI literacy tools shown on the Research page. "art" names an illustration in
# scripts/tool_art/, which the page includes inline so that it can use the page fonts.
TOOL_ART_DIR = ROOT / "scripts" / "tool_art"
AI_TOOLS = [
    {
        "slug": "polly",
        "name": "Polly Wants an A",
        "kind": "Game",
        "question": "When should you believe an AI that always sounds sure?",
        "audience": "College students",
        "task": "Check the claims of an overconfident AI study partner through five nights of finals week, then state, hedge, or cut each one.",
        "launch": "Play the full game",
        "play": "Polly is sure of it. What do you do with the claim?",
        "result": "A clear view of how well their confidence matched the facts.",
    },
    {
        "slug": "botched",
        "name": "Botched",
        "kind": "Red-pen challenge",
        "question": "Can you catch what the robot got wrong?",
        "audience": "Teachers",
        "task": "Mark up eight lessons and feedback pieces for grades 4 to 9 that hide 33 planted mistakes, and rewrite what is wrong.",
        "launch": "Play the full game",
        "play": "One sentence on this worksheet is wrong. Select it.",
        "result": "A TPACK-based profile of the mistakes they catch and the ones that slip past.",
    },
    {
        "slug": "principals-desk",
        "name": "Principal's Desk",
        "kind": "Team exercise",
        "question": "Does your team agree about AI as much as you think?",
        "audience": "School leadership teams",
        "task": "Answer the same AI dilemmas in private, guess how many teammates will match, then compare and talk it through.",
        "launch": "Open the full exercise",
        "play": "A detector says AI wrote a student’s essay. The teacher gave it a zero. What do you do?",
        "result": "Shared rules for AI, written by the team.",
    },
    {
        "slug": "vet-it",
        "name": "Vet It",
        "kind": "Evaluation kit",
        "question": "What does an AI tool really do before it reaches students?",
        "audience": "Schools choosing an AI tool",
        "task": "Run the same short tests on one tool, each person alone, then compare results, starting where they disagree.",
        "launch": "Open the full kit",
        "play": "The AI tutor asks a question first. Will it hold out?",
        "result": "A printed decision record that others can check.",
    },
]

ABOUT_BIO = [
    "I am Idowu David Awoyemi, a Ph.D. candidate in Instructional Technology at the University of Alabama whose work bridges learning sciences, instructional design, and emerging technologies for more equitable educational experiences.",
    "Across research, teaching, and design practice, I build learning environments that are analytically rigorous, human-centered, and responsive to the realities of learners, instructors, and institutions.",
    "My scholarly identity sits at the intersection of AI-supported learning, immersive environments, multimodal analytics, and the design of technology-mediated instruction that improves both access and performance.",
]

ABOUT_HIGHLIGHTS = [
    "Most Outstanding Graduate Student in Research (2025)",
    "Alabama Power Innovation and Technology Award (2025)",
    "Instructional technology researcher with practice across higher education, K-12, and faculty development",
    "Designs learning systems that connect research evidence with real implementation contexts",
]

TEACHING_FOUNDATION = [
    "I approach teaching as an act of intentional design. Every course, lesson, and interaction becomes an opportunity to create the conditions under which diverse learners can build understanding, develop agency, and apply knowledge in authentic settings.",
    "Doctoral training and instructional practice helped me move from technology integration as a tool choice toward a fuller view of teaching as evidence-based orchestration of cognition, motivation, and participation.",
    "That philosophy now shapes how I scaffold learning, interpret data, offer feedback, and select technology only when it genuinely improves access, clarity, engagement, or transfer.",
    "My ongoing Arts-Integrated GenAI Literacy Development Program with pre-service teachers extends this orientation. Across music and theater modules, participants build prompt engineering, AI feedback evaluation, and AI ethics literacy by creating real artistic work — modeling the evidence-informed, learner-centered design I want to see in their future classrooms.",
]

TEACHING_FRAMEWORKS = [
    {
        "icon": "UDL",
        "title": "Universal Design for Learning",
        "src": "assets/images/theory-udl.svg",
        "body": "Builds multiple means of engagement, representation, and expression into instruction so learner variability is expected rather than treated as an exception.",
    },
    {
        "icon": "TPACK",
        "title": "TPACK Framework",
        "src": "assets/images/theory-tpack.svg",
        "body": "Positions technology decisions inside the relationship among pedagogy, disciplinary content, and the realities of a teaching context.",
    },
    {
        "icon": "CLT",
        "title": "Constructivism and Cognitive Apprenticeship",
        "src": "assets/images/theory-constructivism.svg",
        "body": "Supports active sensemaking, modeling, guided practice, and collaborative knowledge building around meaningful problems.",
    },
    {
        "icon": "LXD",
        "title": "Backward Design and ADDIE",
        "src": "assets/images/theory-backward-addie.svg",
        "body": "Starts with learning outcomes and assessment evidence, then structures instruction systematically to make those outcomes achievable.",
    },
    {
        "icon": "CRT",
        "title": "Culturally Responsive Teaching",
        "src": "assets/images/theory-crt.svg",
        "body": "Centers identity, relevance, and belonging so learners can connect disciplinary work to their own experiences and futures.",
    },
    {
        "icon": "L.A.",
        "title": "Learning Analytics and Feedback",
        "src": "assets/images/theory-learning-analytics.svg",
        "body": "Uses formative evidence, interaction data, and reflective assessment to improve instruction while learning is still happening.",
    },
]

TEACHING_ACCORDION = [
    {
        "title": "Introduction: My Journey as an Educator",
        "subtitle": "From mathematics instruction in Nigeria to doctoral teaching and design work in the United States.",
        "paragraphs": [
            "My teaching philosophy emerged through practice across multiple institutional and cultural settings. I began by teaching mathematics in Nigeria, where I learned quickly that engagement rises when instruction feels meaningful, active, and connected to learners' realities.",
            "Doctoral study in instructional technology gave me conceptual language for instincts I had already developed: learning is designed, participation is structured, and good teaching is iterative, reflective, and evidence-informed.",
        ],
    },
    {
        "title": "Designing for Learner Variability",
        "subtitle": "Why access, flexibility, and support are core design decisions rather than accommodations added later.",
        "paragraphs": [
            "I teach with the assumption that learners differ in prior knowledge, confidence, pace, digital access, and preferred ways of demonstrating understanding.",
            "That belief leads me to design with choice, multimodal materials, scaffolded tasks, and feedback loops so students can enter learning productively and keep moving forward.",
        ],
    },
    {
        "title": "The Role of the Teacher",
        "subtitle": "Teacher as facilitator, designer, and reflective researcher of learning in context.",
        "paragraphs": [
            "I see the teacher as more than a presenter of content. The teacher is a designer of environments, a facilitator of inquiry, and a professional who studies how learners respond to the conditions that have been created.",
            "That stance matters especially in technology-rich contexts, where novelty can distract from learning unless design choices stay anchored to outcomes, evidence, and care for the learner experience.",
        ],
    },
    {
        "title": "Technology, Equity, and Reflection",
        "subtitle": "How I decide when technology belongs in a course and how I evaluate whether it helped.",
        "paragraphs": [
            "I do not treat technology as an end in itself. I use it when it makes learning more accessible, more authentic, more collaborative, or more analyzable in ways that improve teaching and learning.",
            "Reflection is essential to that process. After every teaching cycle, I look for evidence about where students struggled, where engagement dropped, and where design revisions can better support equity and transfer.",
        ],
    },
]

CONTACT_POSITIONS = [
    "Assistant Professor — Instructional Technology",
    "Assistant Professor — Educational Technology",
    "Senior Instructional Designer — Higher Education",
    "Learning Experience Designer — University or College",
    "Post-Doctoral Research Fellow",
    "Research Scientist — EdTech",
]

CONTACT_PROFILES = [
    {"label": "Google Scholar", "url": "https://scholar.google.com/citations?user=NIWz8s4AAAAJ&hl=en", "desc": "Publications and citations"},
    {"label": "ResearchGate", "url": "https://www.researchgate.net/profile/Idowu-Awoyemi-2", "desc": "Research network"},
    {"label": "LinkedIn", "url": "https://www.linkedin.com/in/idowu-david-awoyemi-02b785110/", "desc": "Professional profile"},
    {"label": "ADIE Lab", "url": "https://sites.ua.edu/adielab/people/", "desc": "Lab profile"},
    {"label": "Teaching Dossier", "url": "https://sites.google.com/view/david-teaching-dossier/home", "desc": "Teaching record"},
    {"label": "Adobe Portfolio", "url": "https://idawoyemi.myportfolio.com/work", "desc": "Design work"},
    {"label": "Exam Portfolio", "url": "https://portfolios.davidawoyemi.net/", "desc": "Doctoral portfolio"},
]

PORTFOLIO_FEATURED = {
    "title": "Articulate Rise 360 Interactive Tutorial",
    "subtitle": "A polished, self-paced multimedia lesson on two-dimensional geometric shapes built for learner autonomy, clarity, and accessibility.",
    "body": "This project demonstrates how I design interactive instruction with narrative pacing, embedded media, learner choice, and accessibility-aware structure. It remains one of the clearest examples of my instructional development process from storyboard to polished experience.",
    "tags": ["Articulate Rise 360", "Interactive Multimedia", "Accessibility", "Elementary Mathematics"],
    "links": [
        {"label": "Launch Interactive Module", "url": "https://360.articulate.com/review/content/d5649f65-923e-4144-906c-409b7eb97ddd/review"},
        {"label": "Read Portfolio Reflection", "url": "https://portfolios.davidawoyemi.net/ail605/"},
    ],
}

PORTFOLIO_CURRICULUM_MEDIA = [
    {
        "src": "assets/images/portfolio-camp-characters.jpg",
        "alt": "Story characters for the Code, Sensors, and Me summer camp curriculum",
        "caption": "Narrative characters used to anchor learner engagement in the camp curriculum.",
    },
    {
        "src": "assets/images/portfolio-camp-roadmap.jpg",
        "alt": "Roadmap of 16 activities in the Code, Sensors, and Me curriculum",
        "caption": "A sequenced roadmap linking physiological computing, coding, and design challenges.",
    },
    {
        "src": "assets/images/portfolio-camp-team.jpg",
        "alt": "Research team photo for the NSF ITEST summer camp project",
        "caption": "The interdisciplinary research and implementation team behind the project.",
    },
    {
        "src": "assets/images/portfolio-camp-schedule.jpg",
        "alt": "Weekly camp schedule for the Code, Sensors, and Me project",
        "caption": "Daily planning that coordinated coding, sensing, reflection, and facilitation.",
    },
]

PORTFOLIO_TRAINING_MEDIA = [
    {
        "src": "assets/images/portfolio-training-cit.jpg",
        "alt": "Workshop cover for a faculty development session",
        "caption": "Faculty development documentation for Hypothesis annotation in Blackboard.",
    },
    {
        "src": "assets/images/portfolio-training-boris.jpg",
        "alt": "BORIS workshop slide overview",
        "caption": "Behavioral observation and microgenetic analysis training for researchers.",
    },
    {
        "src": "assets/images/portfolio-training-onboarding.jpg",
        "alt": "Onboarding module slide for OTIDE training",
        "caption": "A learner-facing onboarding module designed through SME collaboration.",
    },
    {
        "src": "assets/images/ai-fluency-instructor.png",
        "alt": "Blackboard course faculty panel showing David Awoyemi as Instructor for AI Fluency for the Workforce (CIE 499)",
        "caption": "Instructor of record for the undergraduate course AI Fluency for the Workforce (CIE 499-910), as listed on the official Blackboard course page.",
    },
]

PORTFOLIO_COURSES = [
    {
        "code": "AIL-601",
        "term": "Foundations of Instructional Technology",
        "title": "Adobe Express Portfolio and UDL Reflection",
        "body": "Developed a portfolio demonstrating UDL, motivational theory, and core instructional technology concepts while clarifying my scholarly stance.",
        "image": "AIL-601-1-clean.png",
        "image_alt": "AIL 601 — Principles of Instructional Technology course tile",
        "links": [
            {"label": "View Adobe Express Portfolio", "url": "https://new.express.adobe.com/webpage/tHKB8XD6Vcq3I"},
            {"label": "Read Reflection", "url": "https://portfolios.davidawoyemi.net/ail-601/"},
        ],
    },
    {
        "code": "AIL-602",
        "term": "Instructional Design",
        "title": "Gagne Planning Sheet and Design Mapping",
        "body": "Applied systematic design models, including Gagne and TEC-VARIETY, to the sequencing and support structures that later informed immersive learning work.",
        "image": "AIL-602-1-clean.png",
        "image_alt": "AIL 602 — Electronic Instructional Design course tile",
        "links": [
            {"label": "View Planning Artifact", "url": "https://drive.google.com/file/d/141afmW3n3ODqbwg9Nch7N5TNIG6BcY5y/view?usp=sharing"},
            {"label": "Read Reflection", "url": "https://portfolios.davidawoyemi.net/ail-602/"},
        ],
    },
    {
        "code": "AIL-604",
        "term": "Distance Learning Technologies",
        "title": "Canvas Course Prototype: The Principles of Instructional Design",
        "body": "Designed a full prototype online course in the Canvas LMS with clear learning outcomes, modular content, varied assessments, and multimedia — paired with a narrated walkthrough explaining the design rationale. Applied ADDIE, UDL, backward design, and multimedia learning principles, with deliberate attention to learner decision points.",
        "image": "AIL-604-1-clean.png",
        "image_alt": "AIL 604 — Distance Technologies course tile",
        "links": [
            {"label": "View Artifact", "url": "https://drive.google.com/file/d/1ONmk6bU7Pws5tdXsuwHx244y9V1aQLId/view?usp=sharing"},
            {"label": "Read Reflection", "url": "https://portfolios.davidawoyemi.net/ail-604/"},
        ],
    },
    {
        "code": "AIL-608",
        "term": "Emerging Technologies in Education",
        "title": "VR Hazard Identification Research Reflection",
        "body": "Connected XR design, AI-supported feedback, and research dissemination through a doctoral course that directly fed into the immersive safety training project.",
        "image": "AIL-608-1-clean.png",
        "image_alt": "AIL 608 — Diversity, Inclusion, Equity, and Accessibility course tile",
        "links": [
            {"label": "Vanguard Feature", "url": "https://www.vanguardngr.com/2023/08/expert-idowu-awoyemi-leads-team-in-revolutionizing-civil-engineering-education-with-vrt/"},
            {"label": "Read Reflection", "url": "https://portfolios.davidawoyemi.net/ail-608/"},
        ],
    },
    {
        "code": "AIL-605",
        "term": "Interactive Multimedia Processes",
        "title": "Rise 360 Interactive Tutorial and Reflection",
        "body": "Built a full interactive multimedia lesson with branching menus, audio narration, embedded videos, and accessibility-aware design choices.",
        "image": "AIL-605-1.png",
        "image_alt": "AIL 605 — Interactive Multimedia Processes course tile",
        "links": [
            {"label": "Launch Interactive Module", "url": "https://360.articulate.com/review/content/d5649f65-923e-4144-906c-409b7eb97ddd/review"},
            {"label": "Read Reflection", "url": "https://portfolios.davidawoyemi.net/ail605/"},
        ],
    },
    {
        "code": "AIL-689/690",
        "term": "Doctoral Seminar and Dissertation",
        "title": "Dissertation Prospectus and Program Reflection",
        "body": "Capstone documents showing research readiness, scholarly identity, and synthesis across the doctoral program in instructional technology.",
        "image": "AIL-690-2-clean.png",
        "image_alt": "AIL 690 — Seminar in Instructional Technology course tile",
        "links": [
            {"label": "Read Prospectus", "url": "https://portfolios.davidawoyemi.net/prospectus/"},
            {"label": "Read Program Reflection", "url": "https://portfolios.davidawoyemi.net/ail601/"},
        ],
    },
]

PORTFOLIO_MORE_LINKS = [
    {"label": "Adobe Portfolio", "url": "https://idawoyemi.myportfolio.com/work"},
    {"label": "Teaching Dossier", "url": "https://sites.google.com/view/david-teaching-dossier/home"},
    {"label": "Exam Portfolio", "url": "https://portfolios.davidawoyemi.net/"},
    {"label": "Download Full CV", "url": SOURCE_DOCX.name},
]

# Selected course deliverables not surfaced elsewhere on the page. Each entry
# has a live URL, brief description, and the course it came out of, so visitors
# can jump straight to the artifact rather than only seeing it via the course
# reflection tab.
PORTFOLIO_COURSE_DELIVERABLES = [
    {
        "course": "AIL-608",
        "title": "Accessibility Resources Portfolio",
        "format": "Google Sites resource hub",
        "icon": "layers",
        "image": "deliverable-accessibility-resources.webp",
        "body": "A curated resource site built for educators integrating accessibility into instructional technology design. Pairs WCAG 2.1 success criteria with concrete evaluation tools, screen-reader checklists, and Universal Design for Learning prompts so a faculty member can move from awareness to action in a single sitting.",
        "evidence": "Demonstrates the ability to translate accessibility standards into a usable practitioner workflow.",
        "skills": ["WCAG 2.1", "Universal Design for Learning", "Faculty Enablement", "Google Sites"],
        "url": "https://sites.google.com/view/davidaccessibilityportfolio/home",
    },
    {
        "course": "AIL-608",
        "title": "Accessibility Audit of Adobe Express",
        "format": "Google Slides audit deck",
        "icon": "compass",
        "image": "deliverable-accessibility-audit.png",
        "body": "Heuristic audit of Adobe Express evaluating interface accessibility, keyboard and screen-reader behaviour, template inclusiveness, and remediation paths against WCAG 2.1 AA. Frames each finding as an actionable design recommendation rather than a binary pass/fail.",
        "evidence": "Shows applied evaluation skill — moving from standards knowledge to a defensible, recommendation-driven product audit.",
        "skills": ["WCAG 2.1 AA", "Heuristic Evaluation", "Screen-Reader Testing", "Remediation Planning"],
        "url": "https://docs.google.com/presentation/d/e/2PACX-1vSDiziTA74dXEONH1ygNuDwppBCXQdch_VnoEleMWRml_PgZZczqqUIEFoNRh7JRxkoEvowHyArMYrk/pub",
    },
    {
        "course": "AIL-690",
        "title": "Graphic Design Analysis of an Instructional Visual",
        "format": "Google Slides presentation",
        "icon": "presentation",
        "image": "deliverable-graphic-design-analysis.png",
        "body": "Decomposes the 'Classifying Quadrilaterals' instructional design through Mayer's multimedia learning principles and Gestalt visual hierarchy: how color, structure, and clarity guide learner attention, reduce cognitive load, and surface or hide the underlying conceptual schema.",
        "evidence": "Evidence of design literacy — connecting visual choices to learning outcomes rather than aesthetic preference.",
        "skills": ["Multimedia Learning Principles", "Visual Hierarchy", "Cognitive Load Analysis", "Design Critique"],
        "url": "https://docs.google.com/presentation/d/1ATTkX3lk5IH1v8KL5DFKA0q69yZ8_16soUG_gJyBYfQ/edit",
    },
    {
        "course": "AIL-602",
        "title": "Strategies–Materials Mapping (TEC-VARIETY)",
        "format": "Interactive mapping artifact",
        "icon": "network",
        "image": "deliverable-tec-variety.png",
        "body": "Applies Bonk's TEC-VARIETY framework to design two technology-enhanced activities — Just-in-Time Teaching and Technology Tool Demonstrator — for mathematics teacher training. Each activity is mapped end-to-end across motivation, materials, assessment, and feedback loops, then scaffolded for transfer.",
        "evidence": "Demonstrates fluency with applied instructional-strategy frameworks and the ability to translate them into ready-to-use lesson architecture.",
        "skills": ["TEC-VARIETY", "Strategy Design", "Mathematics PD", "Backward Mapping"],
        "url": "https://drive.google.com/file/d/141afmW3n3ODqbwg9Nch7N5TNIG6BcY5y/view?usp=sharing",
    },
    {
        "course": "AIL 605a",
        "title": "Two-Dimensional Geometrical Shapes Interactive Module",
        "format": "Articulate Rise 360 course",
        "icon": "layers",
        "image": "deliverable-storyboard.png",
        "body": "A fully self-paced interactive lesson built in Articulate Rise 360: branching navigation, audio narration, embedded video, knowledge checks, and responsive layout aligned with WCAG accessibility guidance. Storyboarded end to end before development so narrative pacing and learner-choice moments were fixed by design rather than discovered in the authoring tool.",
        "evidence": "Shipped evidence of the full development cycle — storyboard through polished, accessible, learner-facing product.",
        "skills": ["Articulate Rise 360", "Interactive eLearning", "Branching Navigation", "WCAG Accessibility"],
        "url": "https://360.articulate.com/review/content/d5649f65-923e-4144-906c-409b7eb97ddd/review",
    },
    {
        "course": "AIL-605",
        "title": "Interactive Multimedia Proposal",
        "format": "Proposal and topic-selection document",
        "icon": "file-text",
        "image": "deliverable-multimedia-proposal.webp",
        "body": "The proposal that scoped the interactive tutorial: topic justification, target audience and prior-knowledge analysis, multimedia treatment, success metrics, and the accessibility commitments that later carried through to the Rise 360 module.",
        "evidence": "Shows project framing skill — defining the problem, audience, and constraints clearly before design work begins.",
        "skills": ["Project Scoping", "Audience Analysis", "Multimedia Treatment", "Accessibility-by-Design"],
        "url": "https://portfolios.davidawoyemi.net/ail605/",
    },
    {
        "course": "AIL-689",
        "title": "Infographic Self-Presentation",
        "format": "Scholarly identity infographic",
        "icon": "award",
        "image": "deliverable-infographic-self.png",
        "body": "An infographic introducing my academic trajectory, professional experiences, and instructional-technology interests. Created as the practicum's opening artifact, it distills a scholarly identity into a single visual summary.",
        "evidence": "Demonstrates information-design ability and the discipline to communicate complex identity through structured visual hierarchy.",
        "skills": ["Information Design", "Scholarly Identity", "Visual Storytelling", "Practicum Reflection"],
        "url": "https://drive.google.com/file/d/1r56yhwRUWL-krZH8tadCgcAgOO9ZQHQq/view?usp=sharing",
    },
]

PORTFOLIO_CURRICULUM_TABS = [
    {
        "id": "overview",
        "label": "Overview and Characters",
        "items": [
            {"src": "assets/images/portfolio-camp-characters.jpg", "alt": "Story characters for the camp curriculum", "caption": "Story characters: Zada, Milo, and Zappy the AI robot."},
            {"src": "assets/images/portfolio-camp-roadmap.jpg", "alt": "Roadmap of 16 activities", "caption": "Roadmap of 16 curriculum activities across coding, data, and sensing."},
        ],
    },
    {
        "id": "pd",
        "label": "Teacher PD",
        "items": [
            {"src": "assets/images/portfolio-camp-team.jpg", "alt": "Research team photo", "caption": "Research team and project leads."},
            {"src": "assets/images/portfolio-camp-agenda.jpg", "alt": "Two-day professional development agenda", "caption": "Two-day professional development agenda for teachers and facilitators."},
            {"src": "assets/images/portfolio-camp-schedule.jpg", "alt": "Weekly camp schedule", "caption": "Weekly schedule coordinating camp activities and data collection."},
        ],
    },
    {
        "id": "a1",
        "label": "Activities 1 to 5",
        "items": [
            {"src": "assets/images/portfolio-camp-activity-1.jpg", "alt": "Paper computer activity", "caption": "Paper computer activity introducing hardware and software logic."},
            {"src": "assets/images/portfolio-camp-activity-4.jpg", "alt": "Physiological data activity", "caption": "Learners using body-based data to connect sensing and computation."},
            {"src": "assets/images/portfolio-camp-activity-5.jpg", "alt": "Plotting heart rate data", "caption": "Students graphing heart rate data across activities."},
        ],
    },
    {
        "id": "a2",
        "label": "Activities 6 to 10",
        "items": [
            {"src": "assets/images/portfolio-camp-activity-6.jpg", "alt": "Energy hunt paper block programming", "caption": "Paper block programming for algorithmic thinking."},
            {"src": "assets/images/portfolio-camp-activity-8.jpg", "alt": "Simon says conditionals activity", "caption": "Conditionals and logic through kinesthetic gameplay."},
            {"src": "assets/images/portfolio-camp-activity-10.jpg", "alt": "Algorithm design activity", "caption": "Students creating pseudocode algorithms for daily tasks."},
        ],
    },
    {
        "id": "a3",
        "label": "Activities 11 to 16",
        "items": [
            {"src": "assets/images/portfolio-camp-activity-11.jpg", "alt": "Muscle energy coding activity", "caption": "Coding and sensing challenges in later-stage activities."},
            {"src": "assets/images/portfolio-camp-activity-14.jpg", "alt": "Banana piano Makey Makey activity", "caption": "Makey Makey circuitry and playful interaction design."},
            {"src": "assets/images/portfolio-camp-activity-16.jpg", "alt": "Coding lab with VEX AIM robot and EMG sensors", "caption": "Advanced coding lab with robotics and physiological sensors."},
        ],
    },
]

PORTFOLIO_VIDEO_TABS = [
    {
        "id": "music",
        "label": "Music (4 videos)",
        "items": [
            {
                "video_id": "lnE1iTkWluk",
                "title": "Introduction — Music Lesson One",
                "desc": "Introductory video for the arts-integrated music PD series, setting learning aims and the music-technology integration approach.",
                "tags": ["Arts Integration", "Music"],
            },
            {
                "video_id": "vKrdyFokmfM",
                "title": "Music Lesson Four",
                "desc": "Later-stage music module focused on classroom application and teacher professional development.",
                "tags": ["Arts Integration", "Music", "Teacher PD"],
            },
            {
                "video_id": "ZwEb9ss9b9A",
                "title": "The Symphony of Digital Skills",
                "desc": "A creative instructional video using musical metaphor to communicate digital competency frameworks for educators.",
                "tags": ["Digital Skills", "Creative Production"],
            },
            {
                "video_id": "hcGQv8W0gIQ",
                "title": "SOUNDRAW — AI Music Composition",
                "desc": "Demonstrates AI-supported music generation as a tool for creative instructional production.",
                "tags": ["AI Tools", "Music"],
            },
        ],
    },
    {
        "id": "theatre",
        "label": "Theatre (5 videos)",
        "items": [
            {
                "video_id": "nPbOreBLyWg",
                "title": "Welcome — Theatre Module",
                "desc": "Opening orientation for the theatre arts integration professional development sequence.",
                "tags": ["Theatre", "Arts Integration", "Teacher PD"],
            },
            {
                "video_id": "5OCrpv2Q_8I",
                "title": "Theatre Lesson Two — Digital Drama",
                "desc": "Builds deeper pedagogical strategy and classroom application into the theatre sequence.",
                "tags": ["Theatre", "Arts Integration"],
            },
            {
                "video_id": "UBwpV88g1bA",
                "title": "Theatre Lesson Three — Digital Storytelling",
                "desc": "Focuses on digital storytelling and formative assessment within arts-based instruction.",
                "tags": ["Theatre", "Formative Assessment"],
            },
            {
                "video_id": "ipQlIj_1kUY",
                "title": "Theatre Lesson Four",
                "desc": "Capstone lesson emphasizing performance-based assessment and reflective practice.",
                "tags": ["Theatre", "Summative Assessment"],
            },
            {
                "video_id": "9viWDW7cj1Q",
                "title": "Theatre Module — Full Overview",
                "desc": "Comprehensive overview of the full theatre module from introduction to evaluation.",
                "tags": ["Theatre", "Module Overview"],
            },
        ],
    },
]

SHARED_CSS = """@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=Lora:wght@400;500;600;700&display=swap');

*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; }

:root {
  color-scheme: light;
  --bg: #f5f8ff;
  --bg2: #eaf0fb;
  --bg3: #dfe7f6;
  --card: rgba(255, 255, 255, 0.88);
  --card-strong: #ffffff;
  --navy: #0f2d6b;
  --navy2: #1f4ba3;
  --navy-soft: rgba(15, 45, 107, 0.08);
  --gold: #c3902f;
  --text1: #081225;
  --text2: #2d3a59;
  --text3: #65759a;
  --border: rgba(15, 45, 107, 0.11);
  --border-strong: rgba(15, 45, 107, 0.2);
  --nav-bg: rgba(245, 248, 255, 0.88);
  --shadow: 0 18px 50px rgba(15, 45, 107, 0.08);
  --shadow-strong: 0 24px 70px rgba(15, 45, 107, 0.14);
}

[data-theme="dark"] {
  color-scheme: dark;
  --bg: #04101f;
  --bg2: #09192e;
  --bg3: #0d2441;
  --card: rgba(10, 22, 43, 0.88);
  --card-strong: #08162d;
  --navy: #8bb4ff;
  --navy2: #b4ccff;
  --navy-soft: rgba(139, 180, 255, 0.12);
  --gold: #f0c76a;
  --text1: #f1f5ff;
  --text2: #d2dbf0;
  --text3: #93a4c8;
  --border: rgba(139, 180, 255, 0.14);
  --border-strong: rgba(139, 180, 255, 0.24);
  --nav-bg: rgba(4, 16, 31, 0.88);
  --shadow: 0 18px 50px rgba(0, 0, 0, 0.34);
  --shadow-strong: 0 24px 70px rgba(0, 0, 0, 0.44);
}

body {
  margin: 0;
  min-width: 320px;
  background:
    radial-gradient(circle at top left, rgba(31, 75, 163, 0.14), transparent 34%),
    radial-gradient(circle at top right, rgba(195, 144, 47, 0.12), transparent 28%),
    linear-gradient(180deg, var(--bg), var(--bg2) 54%, var(--bg));
  color: var(--text1);
  font-family: 'Inter', system-ui, sans-serif;
  line-height: 1.72;
  transition: background 0.35s ease, color 0.35s ease;
  overflow-x: hidden;
}

a { color: inherit; }
img { max-width: 100%; display: block; }

#particles {
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
}

.page-shell,
.site-footer {
  position: relative;
  z-index: 1;
}

.site-nav {
  position: sticky;
  top: 0;
  z-index: 50;
  backdrop-filter: blur(18px) saturate(1.5);
  background: var(--nav-bg);
  border-bottom: 1px solid var(--border);
}

.nav-inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0.95rem 1.5rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 0.85rem;
  text-decoration: none;
  min-width: 0;
}

.brand-mark {
  width: 2.75rem;
  height: 2.75rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  background: linear-gradient(135deg, var(--navy), var(--gold));
  color: white;
  font: 700 0.92rem 'Inter', system-ui, sans-serif;
  letter-spacing: 0.08em;
  box-shadow: var(--shadow);
}

.brand-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.brand-name {
  font: 600 1.02rem 'Lora', serif;
  letter-spacing: -0.02em;
}

.brand-subtitle {
  font-size: 0.74rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--text3);
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  list-style: none;
  padding: 0;
  margin: 0;
}

.nav-links a {
  text-decoration: none;
  color: var(--text2);
  font-size: 0.9rem;
  font-weight: 600;
  padding: 0.6rem 0.85rem;
  border-radius: 999px;
  transition: background 0.2s ease, color 0.2s ease, transform 0.2s ease;
}

.nav-links a:hover,
.nav-links a.is-active {
  color: var(--navy);
  background: var(--navy-soft);
}

.nav-actions {
  display: flex;
  align-items: center;
  gap: 0.75rem;
}

.theme-toggle,
.mobile-theme-toggle {
  appearance: none;
  border: 1px solid var(--border-strong);
  background: var(--card);
  color: var(--text1);
  border-radius: 999px;
  padding: 0.55rem 0.95rem;
  font: 600 0.85rem 'Inter', system-ui, sans-serif;
  cursor: pointer;
}

.nav-cta,
.button,
.button-secondary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  text-decoration: none;
  border-radius: 999px;
  padding: 0.9rem 1.3rem;
  font-weight: 700;
  transition: transform 0.2s ease, box-shadow 0.2s ease, background 0.2s ease, color 0.2s ease;
}

.nav-cta,
.button {
  color: white;
  background: linear-gradient(135deg, var(--navy), var(--navy2));
  box-shadow: var(--shadow);
}

.button-secondary {
  color: var(--text1);
  background: transparent;
  border: 1px solid var(--border-strong);
}

.nav-cta:hover,
.button:hover,
.button-secondary:hover {
  transform: translateY(-1px);
}

.hamburger {
  display: none;
  width: 2.6rem;
  height: 2.6rem;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 0.28rem;
  appearance: none;
  border: 1px solid var(--border);
  background: var(--card);
  border-radius: 0.85rem;
  cursor: pointer;
}

.hamburger span {
  display: block;
  width: 1.1rem;
  height: 2px;
  border-radius: 999px;
  background: var(--text1);
  transition: transform 0.2s ease, opacity 0.2s ease;
}

.hamburger.is-open span:nth-child(1) { transform: translateY(0.4rem) rotate(45deg); }
.hamburger.is-open span:nth-child(2) { opacity: 0; }
.hamburger.is-open span:nth-child(3) { transform: translateY(-0.4rem) rotate(-45deg); }

.mobile-nav {
  display: none;
  position: fixed;
  inset: 4.9rem 1rem auto;
  z-index: 45;
  padding: 1rem;
  border-radius: 1.25rem;
  border: 1px solid var(--border);
  background: var(--card-strong);
  box-shadow: var(--shadow-strong);
}

.mobile-nav.is-open { display: block; }

.mobile-nav a {
  display: block;
  padding: 0.85rem 0.95rem;
  border-radius: 0.9rem;
  text-decoration: none;
  font-weight: 600;
  color: var(--text2);
}

.mobile-nav a.is-active,
.mobile-nav a:hover {
  color: var(--navy);
  background: var(--navy-soft);
}

.mobile-nav-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  margin-top: 0.9rem;
}

.main-wrap {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 1.5rem 5rem;
}

.hero {
  min-height: calc(100vh - 5.25rem);
  display: grid;
  grid-template-columns: 0.94fr 1.06fr;
  gap: 2.4rem;
  align-items: center;
  padding: 5rem 0 3.5rem;
}

.hero-photo {
  display: flex;
  flex-direction: column;
  gap: 1.2rem;
  align-items: center;
}

.profile-photo-card {
  width: min(24rem, 100%);
  border-radius: 2rem;
  overflow: hidden;
  border: 1px solid var(--border);
  background: var(--card-strong);
  box-shadow: var(--shadow-strong);
}

.profile-photo-card img {
  width: 100%;
  display: block;
  aspect-ratio: 4 / 5;
  object-fit: cover;
  object-position: center top;
 }

.profile-monogram {
  width: min(24rem, 100%);
  aspect-ratio: 4 / 5;
  border-radius: 2rem;
  border: 1px solid var(--border);
  background:
    radial-gradient(circle at 20% 22%, rgba(195, 144, 47, 0.24), transparent 24%),
    linear-gradient(155deg, rgba(31, 75, 163, 0.22), transparent 48%),
    linear-gradient(180deg, var(--card-strong), rgba(255, 255, 255, 0.5));
  box-shadow: var(--shadow-strong);
  display: grid;
  place-items: center;
  overflow: hidden;
  position: relative;
}

.profile-monogram::after {
  content: "";
  position: absolute;
  inset: 1rem;
  border-radius: 1.4rem;
  border: 1px dashed var(--border-strong);
}

.profile-monogram strong {
  font: 600 clamp(3rem, 8vw, 5.5rem) 'Lora', serif;
  letter-spacing: -0.05em;
  color: var(--navy);
}

.profile-links-inline {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.75rem;
}

.hero-visual-grid,
.media-strip-grid,
.case-gallery {
  display: grid;
  gap: 0.85rem;
}

.hero-visual-grid {
  width: min(24rem, 100%);
  grid-template-columns: 1.2fr 0.8fr;
}

.hero-visual-grid .media-card:first-child {
  grid-row: span 2;
  min-height: 22rem;
}

.media-card {
  position: relative;
  overflow: hidden;
  border-radius: 1.25rem;
  border: 1px solid var(--border);
  box-shadow: var(--shadow);
  background: var(--card-strong);
}

.media-card img {
  width: 100%;
  height: 100%;
  min-height: 10rem;
  object-fit: cover;
  display: block;
}

.media-card figcaption {
  position: absolute;
  inset: auto 0 0 0;
  padding: 1rem 1rem 0.9rem;
  background: linear-gradient(180deg, transparent, rgba(5, 12, 26, 0.82));
  color: white;
  font-size: 0.84rem;
  font-weight: 700;
  letter-spacing: 0.02em;
}

.pill-link {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.65rem 1rem;
  border-radius: 999px;
  text-decoration: none;
  border: 1px solid var(--border-strong);
  background: var(--card);
  color: var(--navy);
  font-weight: 700;
  font-size: 0.88rem;
}

.hero-copy {
  display: flex;
  flex-direction: column;
  gap: 1.15rem;
}

.eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 0.6rem;
  font-size: 0.76rem;
  font-weight: 800;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--navy);
}

.hero h1,
.page-hero h1,
.section-heading h2,
.feature-title,
.strip-title,
.publication-year,
.case-title,
.footer-brand {
  font-family: 'Lora', serif;
  letter-spacing: -0.03em;
}

.hero h1 {
  font-size: clamp(2.9rem, 7vw, 5rem);
  line-height: 0.98;
  margin: 0;
}

.hero-role {
  font-size: clamp(1.02rem, 2.3vw, 1.35rem);
  color: var(--navy);
  font-weight: 700;
}

.hero-copy p {
  margin: 0;
  color: var(--text2);
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.8rem;
  padding-top: 0.4rem;
}

.highlight-list {
  display: grid;
  gap: 0.75rem;
  padding: 0;
  list-style: none;
  margin: 0.4rem 0 0;
  counter-reset: highlights;
}

.highlight-list li {
  display: flex;
  align-items: flex-start;
  gap: 0.7rem;
  padding: 0.9rem 1rem;
  border: 1px solid var(--border);
  border-radius: 1rem;
  background: var(--card);
  box-shadow: var(--shadow);
}

.highlight-list li::before {
  counter-increment: highlights;
  content: counter(highlights, decimal-leading-zero);
  font-size: 0.7rem;
  font-weight: 800;
  letter-spacing: 0.12em;
  color: var(--navy);
  padding-top: 0.15rem;
}

.metrics-band {
  margin: 0 -1.5rem;
  padding: 0 1.5rem;
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
}

.metrics-grid {
  max-width: 1200px;
  margin: 0 auto;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
}

.metric-card {
  padding: 1.7rem 1.1rem;
  text-align: center;
  border-right: 1px solid var(--border);
}

.metric-card:last-child { border-right: 0; }

.metric-value {
  display: block;
  font: 600 clamp(2rem, 5vw, 2.6rem) 'Lora', serif;
  color: var(--navy);
  line-height: 1;
}

.metric-label {
  display: block;
  margin-top: 0.45rem;
  font-size: 0.7rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--text3);
  font-weight: 800;
}

.page-hero {
  padding: 7rem 0 2.8rem;
  text-align: center;
}

.page-hero h1 {
  font-size: clamp(2.5rem, 6vw, 4.4rem);
  margin: 0.35rem 0 0.85rem;
}

.page-hero p {
  max-width: 48rem;
  margin: 0 auto;
  color: var(--text2);
}

.section {
  padding: 4.75rem 0;
}

.section-alt {
  margin: 0 -1.5rem;
  padding: 4.75rem 1.5rem;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.16), rgba(255, 255, 255, 0.02));
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
}

.section-inner {
  max-width: 1200px;
  margin: 0 auto;
}

.section-heading {
  max-width: 44rem;
  margin-bottom: 2.2rem;
}

.section-heading h2 {
  font-size: clamp(2rem, 4vw, 3rem);
  line-height: 1.06;
  margin: 0.35rem 0 0.8rem;
}

.section-heading p {
  margin: 0;
  color: var(--text2);
}

.grid-3,
.grid-4,
.profile-links-grid,
.interests-grid,
.awards-grid,
.feature-grid {
  display: grid;
  gap: 1.25rem;
}

.grid-3,
.feature-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.grid-4,
.profile-links-grid,
.interests-grid,
.awards-grid { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.media-strip-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.research-practice-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.service-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 1rem;
}

.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 1.35rem;
  padding: 1.5rem;
  box-shadow: var(--shadow);
}

.card h3,
.feature-title,
.case-title,
.publication-title,
.grant-title,
.service-title,
.award-name,
.mini-heading {
  margin: 0 0 0.45rem;
  font-size: 1.15rem;
  line-height: 1.25;
}

.card p,
.feature-desc,
.publication-text,
.grant-meta,
.service-body,
.award-meta,
.case-copy,
.mini-copy {
  margin: 0;
  color: var(--text2);
}

.feature-card,
.profile-link-card,
.interest-card,
.service-card,
.award-card,
.case-card,
.publication-card,
.grant-card,
.affiliation-card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 1.35rem;
  box-shadow: var(--shadow);
  transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
}

.feature-card:hover,
.profile-link-card:hover,
.interest-card:hover,
.service-card:hover,
.award-card:hover,
.case-card:hover,
.publication-card:hover,
.grant-card:hover,
.affiliation-card:hover {
  transform: translateY(-3px);
  border-color: var(--border-strong);
  box-shadow: var(--shadow-strong);
}

.feature-card,
.profile-link-card,
.interest-card,
.service-card,
.award-card,
.grant-card,
.affiliation-card {
  padding: 1.45rem;
}

.service-card {
  min-width: 0;
}

.feature-card,
.profile-link-card {
  text-decoration: none;
}

.feature-kicker,
.card-kicker,
.publication-kicker,
.grant-status,
.service-kicker,
.case-kicker {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--navy);
}

.feature-title,
.strip-title {
  font-size: 1.25rem;
}

.feature-link,
.profile-link-arrow {
  display: inline-flex;
  margin-top: 1rem;
  color: var(--navy);
  font-weight: 700;
  font-size: 0.9rem;
}

.strip {
  margin: 0 -1.5rem;
  padding: 3rem 1.5rem;
  background: linear-gradient(135deg, #0a1e52, #173574 62%, #0f2d6b);
  color: white;
}

[data-theme="dark"] .strip {
  background: linear-gradient(135deg, #06152d, #0b2450 62%, #12336a);
}

.strip-inner {
  max-width: 1200px;
  margin: 0 auto;
}

.strip-heading {
  margin-bottom: 1.6rem;
}

.strip-heading p {
  margin: 0;
  max-width: 42rem;
  color: rgba(255, 255, 255, 0.78);
}

.strip-title {
  margin: 0 0 0.6rem;
}

.award-card {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.12);
  box-shadow: none;
}

.award-card:hover { border-color: rgba(255, 255, 255, 0.22); }

.award-name,
.award-meta {
  color: white;
}

.award-meta {
  color: rgba(255, 255, 255, 0.78);
  font-size: 0.93rem;
}

.publications-list,
.publication-sections,
.grants-list,
.affiliation-grid,
.case-list {
  display: grid;
  gap: 1.15rem;
}

.publication-card,
.grant-card {
  padding: 1.35rem 1.45rem;
}

.publication-card {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 1rem;
  align-items: start;
}

.publication-year {
  min-width: 4rem;
  font-size: 1.05rem;
  color: var(--navy);
}

.publication-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  align-items: center;
  margin-bottom: 0.45rem;
}

.status-badge {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 0.32rem 0.7rem;
  font-size: 0.68rem;
  font-weight: 800;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.status-published { background: rgba(22, 163, 74, 0.12); color: #166534; }
.status-accepted { background: rgba(37, 99, 235, 0.12); color: #1d4ed8; }
.status-review { background: rgba(202, 138, 4, 0.14); color: #854d0e; }

[data-theme="dark"] .status-published { background: rgba(74, 222, 128, 0.15); color: #86efac; }
[data-theme="dark"] .status-accepted { background: rgba(96, 165, 250, 0.16); color: #bfdbfe; }
[data-theme="dark"] .status-review { background: rgba(250, 204, 21, 0.15); color: #fde68a; }

.publication-section {
  padding: 1.6rem;
  border-radius: 1.45rem;
  background: var(--card);
  border: 1px solid var(--border);
  box-shadow: var(--shadow);
}

.publication-section h3 {
  margin: 0 0 1rem;
  font-family: 'Lora', serif;
  font-size: 1.45rem;
}

.publication-count {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 2rem;
  height: 2rem;
  border-radius: 999px;
  margin-left: 0.65rem;
  padding: 0 0.65rem;
  background: var(--navy);
  color: white;
  font-size: 0.8rem;
  font-weight: 800;
}

.publication-entry {
  padding: 1rem 0;
  border-top: 1px solid var(--border);
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 0.9rem;
}

.publication-entry:first-of-type { border-top: 0; padding-top: 0; }

.publication-index {
  min-width: 2.2rem;
  text-align: center;
  padding: 0.25rem 0.45rem;
  border-radius: 0.6rem;
  background: var(--navy-soft);
  color: var(--navy);
  font-size: 0.75rem;
  font-weight: 800;
}

.publication-copy {
  min-width: 0;
}

.publication-copy p {
  margin: 0;
  color: var(--text2);
}

.grant-grid {
  display: grid;
  gap: 1rem;
}

.grant-card {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 1rem;
}

.grant-title {
  font-size: 1.08rem;
}

.grant-meta {
  font-size: 0.92rem;
}

.grant-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 0.45rem;
  text-align: right;
}

.grant-amount {
  font: 600 1.15rem 'Lora', serif;
  color: var(--navy);
}

.two-column {
  display: grid;
  grid-template-columns: 1.1fr 0.9fr;
  gap: 1.4rem;
}

.affiliation-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.affiliation-card {
  padding: 1.2rem;
  text-align: center;
}

.affiliation-name {
  margin: 0 0 0.35rem;
  font-size: 1rem;
  font-weight: 700;
}

.affiliation-note {
  margin: 0;
  color: var(--text3);
  font-size: 0.88rem;
}

.service-card h3,
.interest-card h3,
.profile-link-card h3 {
  margin-top: 0.7rem;
}

.service-body {
  font-size: 0.96rem;
  line-height: 1.7;
}

.profile-link-card {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}

.case-card {
  overflow: hidden;
}

.case-gallery {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  padding: 1rem 1rem 0;
}

.case-gallery .media-card img {
  aspect-ratio: 4 / 3;
  min-height: 0;
}

.case-header {
  background: linear-gradient(135deg, #0f2d6b, #1c4ba3);
  color: white;
  padding: 1.7rem;
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 1rem;
  align-items: start;
}

[data-theme="dark"] .case-header {
  background: linear-gradient(135deg, #0b1f45, #17418d);
}

.case-number {
  font: 600 2.6rem 'Lora', serif;
  color: rgba(255, 255, 255, 0.2);
  line-height: 1;
}

.case-kicker,
.case-title,
.case-subtitle,
.case-header .tag-list span {
  color: white;
}

.case-title {
  font-size: 1.55rem;
  margin: 0.25rem 0 0.55rem;
}

.case-subtitle {
  margin: 0;
  color: rgba(255, 255, 255, 0.78);
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.95rem;
}

.tag-list span {
  display: inline-flex;
  padding: 0.38rem 0.7rem;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  color: var(--navy);
  font-size: 0.78rem;
  font-weight: 700;
  border: 1px solid var(--border);
}

.case-header .tag-list span {
  border-color: rgba(255, 255, 255, 0.18);
}

.case-body {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.case-panel {
  padding: 1.5rem;
  border-top: 1px solid var(--border);
  border-right: 1px solid var(--border);
}

.case-panel:nth-child(2n) { border-right: 0; }

.case-panel h4,
.mini-heading {
  margin: 0 0 0.6rem;
  font-size: 0.82rem;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--navy);
}

.case-panel p,
.case-panel li,
.mini-copy {
  margin: 0;
  color: var(--text2);
}

.case-panel ul {
  margin: 0;
  padding-left: 1.05rem;
}

.case-panel li + li { margin-top: 0.35rem; }

.case-reflection {
  padding: 1.5rem;
  background: linear-gradient(180deg, rgba(15, 45, 107, 0.04), transparent);
  border-top: 1px solid var(--border);
}

.case-reflection p {
  margin: 0;
  color: var(--text2);
  font-style: italic;
}

.cta-card {
  display: grid;
  grid-template-columns: 1.1fr auto;
  gap: 1.4rem;
  align-items: center;
  padding: 1.65rem;
  border: 1px solid var(--border);
  border-radius: 1.5rem;
  background: linear-gradient(180deg, var(--card-strong), var(--card));
  box-shadow: var(--shadow);
}

.cta-card p,
.mini-block p,
.footer-tagline,
.footer-meta {
  margin: 0;
  color: var(--text2);
}

.mini-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}

.mini-block {
  padding: 1.2rem;
  border: 1px solid var(--border);
  border-radius: 1.15rem;
  background: var(--card);
  box-shadow: var(--shadow);
}

.site-footer {
  margin-top: 2rem;
  padding: 3rem 1.5rem 2rem;
  background: linear-gradient(135deg, #0a1e52, #173574 65%, #0f2d6b);
  color: white;
}

[data-theme="dark"] .site-footer {
  background: linear-gradient(135deg, #06152d, #0b2450 65%, #14356d);
}

.footer-inner {
  max-width: 1200px;
  margin: 0 auto;
}

.footer-grid {
  display: grid;
  grid-template-columns: 1.5fr 1fr 1fr 1fr;
  gap: 2rem;
}

.footer-brand {
  font-size: 1.2rem;
  margin: 0 0 0.55rem;
}

.footer-tagline,
.footer-meta,
.footer-col a {
  color: rgba(255, 255, 255, 0.78);
}

.footer-col h4 {
  margin: 0 0 0.95rem;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.56);
}

.footer-col a {
  display: block;
  text-decoration: none;
  margin-bottom: 0.55rem;
}

.footer-col a:hover { color: white; }

.footer-bottom {
  margin-top: 2rem;
  padding-top: 1.25rem;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
}

.fade {
  opacity: 0;
  transform: translateY(18px);
  transition: opacity 0.6s ease, transform 0.6s ease;
}

.fade.is-visible {
  opacity: 1;
  transform: none;
}

@media (max-width: 1060px) {
  .hero,
  .two-column,
  .cta-card,
  .footer-grid {
    grid-template-columns: 1fr;
  }

  .grid-4,
  .profile-links-grid,
  .interests-grid,
  .awards-grid,
  .affiliation-grid,
  .media-strip-grid,
  .case-gallery,
  .research-practice-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .metrics-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .metric-card:nth-child(3) { border-right: 0; }
}

@media (max-width: 860px) {
  .nav-links,
  .nav-actions .nav-cta,
  .nav-actions .theme-toggle {
    display: none;
  }

  .hamburger { display: inline-flex; }
  .hero { padding-top: 3.8rem; }
  .case-body,
  .mini-grid,
  .grant-card,
  .publication-card {
    grid-template-columns: 1fr;
  }

  .grant-side {
    align-items: flex-start;
    text-align: left;
  }
}

@media (max-width: 680px) {
  .main-wrap { padding: 0 1rem 4rem; }
  .metrics-band,
  .strip,
  .section-alt { margin-left: -1rem; margin-right: -1rem; }
  .grid-3,
  .feature-grid,
  .grid-4,
  .profile-links-grid,
  .interests-grid,
  .awards-grid,
  .affiliation-grid,
  .metrics-grid,
  .media-strip-grid,
  .case-gallery,
  .hero-visual-grid,
  .research-practice-grid {
    grid-template-columns: 1fr;
  }

  .metric-card {
    border-right: 0;
    border-bottom: 1px solid var(--border);
  }

  .metric-card:last-child { border-bottom: 0; }
  .page-hero { padding-top: 6.1rem; }
}
"""

SHARED_JS = """const root = document.documentElement;
const storageKey = 'da-portfolio-theme';
const particleCanvas = document.getElementById('particles');

function applyTheme(theme) {
  root.setAttribute('data-theme', theme);
  document.querySelectorAll('[data-theme-label]').forEach((node) => {
    node.textContent = theme === 'dark' ? 'Light' : 'Dark';
  });
}

const savedTheme = localStorage.getItem(storageKey) || 'light';
applyTheme(savedTheme);

document.querySelectorAll('[data-theme-toggle]').forEach((button) => {
  button.addEventListener('click', () => {
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    localStorage.setItem(storageKey, next);
    applyTheme(next);
    initParticles();
  });
});

const mobileButton = document.querySelector('[data-mobile-toggle]');
const mobileNav = document.querySelector('[data-mobile-nav]');
if (mobileButton && mobileNav) {
  mobileButton.addEventListener('click', () => {
    const next = !mobileNav.classList.contains('is-open');
    mobileNav.classList.toggle('is-open', next);
    mobileButton.classList.toggle('is-open', next);
    mobileButton.setAttribute('aria-expanded', String(next));
  });

  mobileNav.querySelectorAll('a').forEach((link) => {
    link.addEventListener('click', () => {
      mobileNav.classList.remove('is-open');
      mobileButton.classList.remove('is-open');
      mobileButton.setAttribute('aria-expanded', 'false');
    });
  });
}

const fadeObserver = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    if (entry.isIntersecting) {
      entry.target.classList.add('is-visible');
      fadeObserver.unobserve(entry.target);
    }
  });
}, { threshold: 0.12 });

document.querySelectorAll('.fade').forEach((node) => fadeObserver.observe(node));

const counterObserver = new IntersectionObserver((entries) => {
  entries.forEach((entry) => {
    if (!entry.isIntersecting) {
      return;
    }

    entry.target.querySelectorAll('[data-target]').forEach((node) => {
      const target = Number(node.getAttribute('data-target') || '0');
      const suffix = node.getAttribute('data-suffix') || '+';
      let current = 0;
      const step = Math.max(1, Math.ceil(target / 30));
      const timer = window.setInterval(() => {
        current = Math.min(target, current + step);
        node.textContent = `${current}${suffix}`;
        if (current >= target) {
          window.clearInterval(timer);
        }
      }, 35);
    });

    counterObserver.unobserve(entry.target);
  });
}, { threshold: 0.32 });

document.querySelectorAll('[data-counter-group]').forEach((node) => counterObserver.observe(node));

let particles = [];
let context = null;
let width = 0;
let height = 0;

function particlePalette() {
  return root.getAttribute('data-theme') === 'dark'
    ? ['#8bb4ff', '#b4ccff', '#f0c76a', '#ffffff']
    : ['#0f2d6b', '#1f4ba3', '#c3902f', '#6d8fd4'];
}

function resizeCanvas() {
  if (!particleCanvas) {
    return;
  }
  width = particleCanvas.width = window.innerWidth;
  height = particleCanvas.height = window.innerHeight;
}

function initParticles() {
  if (!particleCanvas) {
    return;
  }

  context = particleCanvas.getContext('2d');
  resizeCanvas();
  const colors = particlePalette();
  const count = Math.max(28, Math.floor((width * height) / 16000));
  particles = Array.from({ length: count }, () => ({
    x: Math.random() * width,
    y: Math.random() * height,
    radius: Math.random() * 1.8 + 0.6,
    color: colors[Math.floor(Math.random() * colors.length)],
    driftX: (Math.random() - 0.5) * 0.15,
    driftY: Math.random() * 0.22 + 0.05,
    alpha: Math.random() * 0.45 + 0.25,
    phase: Math.random() * Math.PI * 2,
  }));
}

function animateParticles() {
  if (!context || !particleCanvas) {
    return;
  }

  context.clearRect(0, 0, width, height);
  particles.forEach((particle) => {
    particle.y -= particle.driftY;
    particle.x += particle.driftX;
    particle.phase += 0.02;

    if (particle.y < -6) particle.y = height + 6;
    if (particle.x < -6) particle.x = width + 6;
    if (particle.x > width + 6) particle.x = -6;

    context.beginPath();
    context.arc(particle.x, particle.y, particle.radius, 0, Math.PI * 2);
    context.fillStyle = particle.color;
    context.globalAlpha = particle.alpha * (0.7 + 0.3 * Math.sin(particle.phase));
    context.fill();
  });
  context.globalAlpha = 1;
  window.requestAnimationFrame(animateParticles);
}

if (particleCanvas) {
  initParticles();
  animateParticles();
  window.addEventListener('resize', initParticles, { passive: true });
}
"""


def read_docx_paragraphs(path: Path) -> list[str]:
    """Return non-empty lines of the document in reading order.

    The CV separates a title from its date in one of two ways, and both come out
    as "title<TAB>date" on one line:

    * a tab character, e.g. "Ph.D., Instructional Technology<TAB>Expected Spring 2027";
    * a two-column table row, title in the first cell and the date in the last.
    """
    with ZipFile(path) as docx_zip:
        xml = docx_zip.read("word/document.xml")
    root = ET.fromstring(xml)
    ns = DOCX_NS["w"]
    text_tag, tab_tag = f"{{{ns}}}t", f"{{{ns}}}tab"
    para_tag, table_tag, row_tag, cell_tag = f"{{{ns}}}p", f"{{{ns}}}tbl", f"{{{ns}}}tr", f"{{{ns}}}tc"

    def paragraph_text(paragraph) -> str:
        pieces: list[str] = []
        # Only look at run children: a <w:tab/> that lives under <w:pPr><w:tabs>
        # is a tab-stop definition, not a character, and must be ignored.
        for run in paragraph.findall(".//w:r", DOCX_NS):
            for child in run:
                if child.tag == text_tag:
                    pieces.append(child.text or "")
                elif child.tag == tab_tag:
                    pieces.append("\t")
        return normalize_whitespace("".join(pieces))

    lines: list[str] = []

    def walk(container) -> None:
        for element in container:
            if element.tag == para_tag:
                text = paragraph_text(element)
                if text:
                    lines.append(text)
            elif element.tag == table_tag:
                for row in element.findall(row_tag):
                    cells = [[t for t in (paragraph_text(q) for q in cell.iter(para_tag)) if t] for cell in row.findall(cell_tag)]
                    cells = [cell for cell in cells if cell]
                    if not cells:
                        continue
                    if len(cells) == 1:
                        lines.extend(cells[0])
                        continue
                    # First line of the first cell, a tab, then the last cell; anything
                    # else in the first cell follows as its own lines.
                    lines.append(f"{cells[0][0]}\t{' '.join(cells[-1])}")
                    lines.extend(cells[0][1:])
            else:
                walk(element)       # content controls and other wrappers

    body = root.find("w:body", DOCX_NS)
    walk(body if body is not None else root)
    return lines


def normalize_whitespace(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = text.replace("​", "")
    # Collapse ordinary whitespace, but keep a single tab: it is the
    # title/date delimiter used throughout the CV.
    text = re.sub(r"[ \r\n\f\v]+", " ", text)
    text = re.sub(r"\s*\t\s*", "\t", text)
    text = re.sub(r"\t+", "\t", text)
    return text.strip()


def split_sections(paragraphs: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    header: list[str] = []
    sections: dict[str, list[str]] = {}
    current: str | None = None

    for paragraph in paragraphs:
        key = SECTION_ALIASES.get(normalize_heading(paragraph))
        if key:
            current = key
            sections[current] = []
            continue

        if current is None:
            header.append(paragraph)
        else:
            sections[current].append(paragraph)

    return header, sections


def is_date_line(text: str) -> bool:
    cleaned = text.strip().rstrip(".")
    return any(re.match(pattern, cleaned) for pattern in DATE_PATTERNS)


def remove_reference_prefix(text: str) -> str:
    # Strip a leading citation index like "[1]" or "[21b]" (an optional
    # letter suffix is used in the CV for closely-related entries).
    return re.sub(r"^\[\d+[a-z]?\]\s*", "", text, flags=re.IGNORECASE).strip()


def split_on_numbered_items(line: str) -> list[str]:
    normalized = re.sub(r"\s(?=(?:\[\d+\]|\d+\]))", "\n", line)
    return [part.strip() for part in normalized.splitlines() if part.strip()]


def list_items(lines: list[str]) -> list[str]:
    items: list[str] = []
    buffer = ""
    for line in lines:
        for part in split_on_numbered_items(line):
            chunk = part
            if re.match(r"^\d+\]", chunk):
                chunk = f"[{chunk}"
            if chunk.startswith("["):
                if buffer:
                    items.append(buffer.strip())
                buffer = chunk
            elif buffer:
                buffer = f"{buffer} {chunk}".strip()
            else:
                items.append(chunk)
    if buffer:
        items.append(buffer.strip())
    return items


def group_subsections(lines: list[str], headings: dict[str, str]) -> dict[str, list[str]]:
    """Split a section into named subsections. `headings` maps a normalized
    heading (see normalize_heading) to its canonical name."""
    grouped: dict[str, list[str]] = {"default": []}
    current = "default"
    for line in lines:
        canonical = headings.get(normalize_heading(line))
        if canonical:
            current = canonical
            grouped.setdefault(current, [])
            continue
        grouped.setdefault(current, []).append(line)
    return grouped


def extract_email(text: str) -> str:
    match = re.search(r"[\w.\-+]+@[\w.\-]+\.\w+", text)
    return match.group(0) if match else ""


def extract_phone(text: str) -> str:
    match = re.search(r"\(\d{3}\)\s*\d{3}-\d{4}", text)
    return match.group(0) if match else ""


def phone_href(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    return f"+{digits}" if digits else ""


def infer_location(header_lines: list[str]) -> str:
    for line in header_lines:
        if "Tuscaloosa" in line:
            return "Tuscaloosa, Alabama"
    return "Tuscaloosa, Alabama"


def parse_education(lines: list[str]) -> list[dict[str, str]]:
    """Parse "Degree<TAB>Date", then an institution line, then optional note
    lines such as a dissertation title. Falls back to the older
    degree / institution / date triple layout when no tabs are present."""
    if not any("\t" in line for line in lines):
        education: list[dict[str, str]] = []
        for index in range(0, len(lines), 3):
            chunk = lines[index:index + 3]
            if len(chunk) == 3:
                education.append({"degree": chunk[0], "institution": chunk[1], "date": chunk[2], "note": ""})
        return education
    education = []
    current: dict[str, str] | None = None
    for line in lines:
        if "\t" in line:
            degree, date = line.split("\t", 1)
            current = {"degree": degree.strip(), "institution": "", "date": date.strip(), "note": ""}
            education.append(current)
        elif current is not None:
            if not current["institution"]:
                current["institution"] = line
            else:
                current["note"] = f"{current['note']} {line}".strip()
    return education


def truncate_text(text: str, limit: int = 220) -> str:
    cleaned = normalize_whitespace(text)
    if len(cleaned) <= limit:
        return cleaned
    shortened = cleaned[: limit - 3].rsplit(" ", 1)[0]
    return f"{shortened}..."


def parse_named_date_pairs(lines: list[str]) -> list[dict[str, str]]:
    """Parse "Name<TAB>Date" lines (current CV) or Name/Date line pairs (older CV)."""
    items: list[dict[str, str]] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if "\t" in line:
            name, date = line.split("\t", 1)
            items.append({"name": name.strip(), "date": date.strip().rstrip(".")})
            index += 1
            continue
        next_line = lines[index + 1] if index + 1 < len(lines) else ""
        if is_date_line(next_line):
            items.append({"name": line, "date": next_line.rstrip(".")})
            index += 2
        else:
            items.append({"name": line, "date": ""})
            index += 1
    return items


def split_entry_blocks(lines: list[str]) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    current_lines: list[str] = []

    for line in lines:
        if is_date_line(line):
            if current_lines:
                blocks.append({"date": line.rstrip("."), "lines": current_lines[:]})
                current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        blocks.append({"date": "", "lines": current_lines[:]})

    return blocks


def looks_like_org_line(text: str) -> bool:
    if not text or text.endswith("."):
        return False
    return any(hint in text for hint in ORG_HINTS)


def split_inline_title_org(text: str) -> tuple[str, str]:
    if " — " in text:
        left, right = text.split(" — ", 1)
        return left.strip(), right.strip()
    if text.count(",") >= 1:
        first, remainder = text.split(",", 1)
        if len(first.strip()) < 55:
            return first.strip(), remainder.strip()
    return text.strip(), ""


def parse_entry_block(block: dict[str, Any]) -> dict[str, Any] | None:
    lines = block["lines"]
    if not lines:
        return None

    raw_title = lines[0]
    title, inline_org = split_inline_title_org(raw_title)
    organization = inline_org
    details_start = 1

    if len(lines) > 1 and looks_like_org_line(lines[1]):
        organization = lines[1]
        details_start = 2

    details = [line for line in lines[details_start:] if line]
    summary = truncate_text(" ".join(details), 220)

    return {
        "title": title,
        "organization": organization,
        "date": block["date"] or "Selected role",
        "details": details,
        "summary": summary,
    }


ENTRY_SUBHEADINGS = {
    "courses taught and co-designed",
    "guest lectures and workshops",
    "prior teaching",
}


def parse_entries(lines: list[str]) -> list[dict[str, Any]]:
    if any("\t" in line for line in lines):
        return parse_tabbed_entries(lines)
    entries = [parse_entry_block(block) for block in split_entry_blocks(lines)]
    return [entry for entry in entries if entry]


def parse_tabbed_entries(lines: list[str]) -> list[dict[str, Any]]:
    """Parse entries laid out as "Title<TAB>Date", then an organization line,
    then detail sentences, until the next tabbed title. Short sub-headings that
    group entries (e.g. "Prior Teaching") are recorded on each entry as `group`.
    The organization line is the first line after the title that does not
    read as a sentence (no terminal period); everything after is a detail."""
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    group = ""
    for line in lines:
        if "\t" in line:
            title, date = (part.strip() for part in line.split("\t", 1))
            current = {"title": title, "organization": "", "date": date or "Selected role", "details": [], "summary": "", "group": group}
            entries.append(current)
            continue
        if normalize_heading(line) in ENTRY_SUBHEADINGS:
            group = line
            current = None
            continue
        if current is None:
            continue
        if not current["organization"] and not current["details"] and not line.rstrip().endswith("."):
            current["organization"] = line
        else:
            current["details"].append(line)
    for entry in entries:
        entry["summary"] = truncate_text(" ".join(entry["details"]) or entry["organization"], 220)
    return entries


def split_skill_items(details: str) -> list[str]:
    """Split a comma list, ignoring commas inside parentheses so entries like
    "Microsoft Office Suite (Word, Excel, PowerPoint)" stay whole."""
    items: list[str] = []
    depth = 0
    current = ""
    for ch in details:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            items.append(current)
            current = ""
        else:
            current += ch
    items.append(current)
    cleaned = [piece.strip().rstrip(".").strip() for piece in items]
    return [item[0].upper() + item[1:] for item in cleaned if item]


def parse_skills(lines: list[str]) -> list[dict[str, Any]]:
    """Parse skills written as "Category: item, item" on one line (current CV)
    or as a category line followed by an items line (older CV)."""
    skills: list[dict[str, Any]] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if ":" in line and len(line.split(":", 1)[0]) <= 60:
            category, details = (part.strip() for part in line.split(":", 1))
            index += 1
        else:
            category = line
            details = lines[index + 1] if index + 1 < len(lines) else ""
            index += 2
        skills.append({"category": category, "details": details, "items": split_skill_items(details)})
    return skills


def parse_citation(citation: str, kind_label: str) -> dict[str, str]:
    cleaned = remove_reference_prefix(citation)
    status = citation_status(cleaned)[0]
    year = extract_year(cleaned)
    match = re.search(r"\)\.\s*(.+)", cleaned)
    title = cleaned
    context = kind_label
    if match:
        remainder = match.group(1).strip()
        pieces = [piece.strip() for piece in remainder.split(". ") if piece.strip()]
        if pieces:
            title = pieces[0].rstrip(".")
            if len(pieces) > 1:
                context = pieces[1].split("https://")[0].split("Manuscript")[0].strip().rstrip(".").rstrip("(").strip()
    return {
        "title": title,
        "context": context,
        "status": status,
        "year": year,
        "raw": cleaned,
    }


def citation_status(text: str, presentation: bool = False) -> tuple[str, str]:
    """The status badge for a citation: (label, CSS class suffix).

    A conference presentation is delivered, not published, so it reads "Presented"
    (or "Accepted" while the entry itself still says it is accepted)."""
    lowered = text.lower()
    if presentation:
        if re.search(r"\(accepted|accepted for presentation", lowered):
            return "Accepted", "accepted"
        return "Presented", "presented"
    if any(token in lowered for token in ("accepted", "in press")):
        return "Accepted", "accepted"
    if any(token in lowered for token in ("under review", "submitted", "revision")):
        return "Under Review", "review"
    return "Published", "published"


def extract_year(text: str) -> str:
    # Papers still in the review pipeline don't have a finalized
    # publication year — any 4-digit year in their text is likely
    # part of a date range in the title (e.g. "(2020-2025)") rather
    # than a publication year. Always show "Recent" for those.
    lowered = text.lower()
    if any(token in lowered for token in ("under review", "submitted", "revision")):
        return "Recent"
    match = re.search(r"\b(20\d{2}|19\d{2})\b", text)
    return match.group(1) if match else "Recent"


def parse_grants(lines: list[str]) -> tuple[list[dict[str, str]], str]:
    """Parse the grants section.

    Current CV layout: an optional summary sentence, then pairs of lines,
    "Role, Title<TAB>Dates" followed by "Funder. PI. $amount (Funded)".
    Returns (grants, note) where note is that summary sentence, if present.
    Falls back to the older one-line-per-grant layout when no tabs appear.
    """
    if not any("\t" in line for line in lines):
        return [summarize_grant(line) for line in lines], ""
    grants: list[dict[str, str]] = []
    note_parts: list[str] = []
    current: dict[str, str] | None = None
    for line in lines:
        if "\t" in line:
            title, dates = (part.strip() for part in line.split("\t", 1))
            if dates.endswith("-"):
                dates = f"{dates}present"
            current = {"title": title, "date": dates, "context": "", "status": "Awarded", "amount": ""}
            grants.append(current)
        elif current is None:
            note_parts.append(line)
        else:
            current["context"] = f"{current['context']} {line}".strip()
    for grant in grants:
        lowered = f"{grant['title']} {grant['context']}".lower()
        if re.search(r"not (funded|awarded)", lowered):
            grant["status"] = "Not Awarded"
        elif "nominee" in lowered:
            grant["status"] = "Nominee"
        amount = re.search(r"\$[\d,]+", grant["context"])
        grant["amount"] = amount.group(0) if amount else ""
        # The status pill already says Awarded; drop the redundant "(Funded)".
        grant["context"] = re.sub(r"\s*\((?:Funded|Awarded)\)", "", grant["context"], flags=re.IGNORECASE).strip()
        if grant["date"]:
            grant["context"] = f"{grant['context']} · {grant['date']}".strip(" ·")
    return grants, " ".join(note_parts).strip()


def summarize_grant(text: str) -> dict[str, str]:
    cleaned = remove_reference_prefix(text)
    title, remainder = (cleaned.split(". ", 1) + [""])[:2]
    lowered = cleaned.lower()
    # Check explicit "not awarded" / applicant markers FIRST — note that the
    # substring "awarded" lives inside "not awarded", so the awarded check
    # below must never run before this one.
    awarded_markers = ("[awarded]", "funded", "awarded", "rising tide", "grant program")
    if "not awarded" in lowered or "[not awarded]" in lowered:
        status = "Not Awarded"
    elif "nominee" in lowered:
        status = "Nominee"
    elif any(marker in lowered for marker in awarded_markers):
        # Anything explicitly funded/awarded or coming from a named awarded
        # program (e.g. Rising Tide Grant Program) reads as Awarded.
        status = "Awarded"
    elif "applicant" in lowered or "applied" in lowered:
        status = "Not Awarded"
    elif "resubmission" in lowered:
        status = "Resubmission"
    else:
        status = "Grant or Fellowship"

    amount_match = re.search(r"\$[\d,]+", cleaned)
    return {
        "title": title.strip(),
        "context": remainder.strip() or "Grant or fellowship",
        "status": status,
        "amount": amount_match.group(0) if amount_match else "",
    }


def short_service_name(name: str, limit: int = 60) -> str:
    """Keep the leading clause of a service line: "Chair, Session Title: Sub
    Title. AERA Annual Meeting, Los Angeles" becomes "Chair, Session Title".
    Institution suffixes and parentheticals are dropped, and long clauses are
    cut at a word boundary."""
    clause = re.split(r"(?:\.\s|;\s|:\s)", name, maxsplit=1)[0]
    clause = re.sub(r"\s*\([^)]*\)", "", clause)
    clause = re.sub(r",\s*The\s+University\b.*$", "", clause)
    clause = clause.strip().rstrip(".,;:")
    if len(clause) > limit:
        head = clause[:limit]
        if ", " in head:
            # Drop the trailing qualifier (usually a place or unit) cleanly.
            clause = head.rsplit(", ", 1)[0]
        else:
            clause = head.rsplit(" ", 1)[0].rstrip(".,;:") + "..."
    return clause


def summarize_service_items(items: list[dict[str, str]], limit: int = 2) -> str:
    if not items:
        return ""
    names = [short_service_name(item["name"]) for item in items[:limit]]
    separator = "; " if any("," in name for name in names) else ", "
    summary = separator.join(names)
    if len(items) > limit:
        summary = f"{summary}{separator.strip()} and more."
    return truncate_text(summary, 150)


def is_showcase_role(entry: dict[str, Any]) -> bool:
    title = entry["title"].strip()
    if not title or title.endswith(".") or len(title) > 100:
        return False
    if title.lower().startswith(("research on ", "analysis of ", "collection, ")):
        return False
    return True


def years_of_experience(roles: list[dict[str, Any]]) -> int:
    """Years since the first professional role started.

    Only the dates of actual positions count (the entries of the Research, Teaching, and
    Instructional Design Experience sections). Scanning the whole CV for its earliest year
    picked up an undergraduate student-leadership line and overstated the figure."""
    starts = [
        int(match.group(0))
        for role in roles
        for match in [re.search(r"\b(19|20)\d{2}\b", str(role.get("date", "")))]
        if match
    ]
    if not starts:
        return 1
    return max(1, date.today().year - min(starts))


def build_affiliation_cards(raw_affiliations: list[dict[str, str]]) -> list[dict[str, str]]:
    cards: list[dict[str, str]] = []
    for item in raw_affiliations:
        name = item["name"]
        cards.append({"name": name, "note": AFFILIATION_DETAILS.get(name, "Professional affiliation")})
    return cards


def compact_name(full_name: str) -> str:
    parts = full_name.split()
    if len(parts) >= 2:
        return " ".join(parts[-2:])
    return full_name


def initials_from_name(name: str) -> str:
    parts = [part[0] for part in name.split() if part]
    return "".join(parts[:2]).upper() or "DA"


def build_site_data() -> dict[str, Any]:
    paragraphs = read_docx_paragraphs(SOURCE_DOCX)
    header, sections = split_sections(paragraphs)

    publications_grouped = group_subsections(sections.get("PUBLICATIONS", []), PUBLICATION_SUBHEADINGS)
    service_grouped = group_subsections(sections.get("PROFESSIONAL AND COMMUNITY SERVICE", []), SERVICE_SUBHEADINGS)

    journal_articles = [remove_reference_prefix(item) for item in list_items(publications_grouped.get("Peer-reviewed Journal Articles", []))]
    book_chapters = [remove_reference_prefix(item) for item in list_items(publications_grouped.get("Book Chapters", []))]
    proceedings = [remove_reference_prefix(item) for item in list_items(publications_grouped.get("Referred Conference Proceedings", []))]
    manuscripts_under_review = [remove_reference_prefix(item) for item in list_items(publications_grouped.get("Manuscripts Under Review", []))]
    # The CV groups presentations under status subheadings ("Accepted for Presentation, AECT 2026",
    # "Presented"). The site shows one list of presentations, so the subheadings are dropped.
    presentation_lines = [
        line for line in sections.get("CONFERENCE PRESENTATIONS", [])
        if not PRESENTATION_SUBHEADING.match(line.strip())
    ]
    conference_presentations = [remove_reference_prefix(item) for item in list_items(presentation_lines)]
    grants, grants_note = parse_grants(sections.get("GRANTS", []))
    research_entries = parse_entries(sections.get("RESEARCH EXPERIENCE", []))
    teaching_entries = parse_entries(sections.get("TEACHING EXPERIENCE", []))
    design_entries = parse_entries(sections.get("INSTRUCTIONAL DESIGN EXPERIENCE", []))
    leadership_entries = parse_entries(sections.get("LEADERSHIP ROLE AND SERVICES", []))
    # The CV lists unsuccessful applications for completeness; they are not
    # recognitions, so they stay off the website's award surfaces and counts.
    awards = [
        item
        for item in parse_named_date_pairs(sections.get("AWARDS & SCHOLARSHIPS", []))
        if not re.search(r"not (funded|awarded)", item["name"], flags=re.IGNORECASE)
    ]
    certifications = parse_named_date_pairs(sections.get("CERTIFICATIONS", []))
    skills = parse_skills(sections.get("TECHNICAL AND PROFESSIONAL SKILLS", []))
    affiliations = [
        {"name": name.strip()}
        for line in sections.get("PROFESSIONAL AFFLIATIONS", [])
        for name in line.split(";")
        if name.strip()
    ]

    service_journals = parse_named_date_pairs(service_grouped.get("Journal Reviews", []))
    service_reviews = parse_named_date_pairs(service_grouped.get("Conference Reviews", []))
    service_chairs = parse_named_date_pairs(service_grouped.get("Conference Chair and Discussant", []))
    service_mentoring = parse_named_date_pairs(service_grouped.get("Mentoring", []))
    service_outreach = parse_named_date_pairs(service_grouped.get("Community/Outreach/ Conferences Services", []))
    service_leadership = parse_named_date_pairs(service_grouped.get("University and Professional Leadership", []))

    education = parse_education(sections.get("EDUCATION", []))
    header_text = " ".join(header)
    email = extract_email(header_text)
    phone = extract_phone(header_text)
    profile_summary = WEBSITE_PROFILE_SUMMARY or sections.get("PROFILE SUMMARY", [""])[0]

    def showcase(entries: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
        return [
            entry
            for entry in entries
            if "guest lecture" not in entry["title"].lower()
            and "workshop facilitator" not in entry["title"].lower()
            and is_showcase_role(entry)
        ][:limit]

    # Core roles: the research appointments, then the current teaching and design roles,
    # so a new research entry does not push the other two off the page.
    featured_roles = showcase(research_entries, 4) + showcase(teaching_entries, 1) + showcase(design_entries, 1)
    selected_publications = [parse_citation(item, "Journal Article") for item in journal_articles[:4]]
    top_awards = awards[:6]
    funded_grants = [grant for grant in grants if grant["status"] == "Awarded"]

    person_name = header[0] if header else "Idowu David Awoyemi"
    person = {
        "name": person_name,
        "display_name": compact_name(person_name),
        "initials": initials_from_name(person_name),
        "affiliation": header[1] if len(header) > 1 else "The University of Alabama",
        "location": infer_location(header),
        "email": email,
        # Phone deliberately omitted: site-data.json is published alongside
        # the site, so anything included here is publicly readable.
        "expected_phd": re.sub(r"^Expected\s+", "", education[0]["date"]) if education else "",
        "role": "Instructional Technology Researcher | AI and XR in Education | Learning Designer",
    }

    research_themes = [
        {
            "title": "Immersive Learning Systems",
            "body": "Designs and studies virtual and mixed reality environments for authentic STEM learning, safety training, and performance transfer.",
            "image": "research-hero.png",
            "image_alt": "Learner in an AI-driven virtual reality interface",
        },
        {
            "title": "AI-Enhanced Education",
            "body": "Explores generative AI, AI literacy, instructional decision-making, and responsible integration of emerging tools in learning environments.",
            "image": "feature-research.jpg",
            "image_alt": "Humanoid robot reading on a bench",
        },
        {
            "title": "Learning Analytics",
            "body": "Uses multimodal evidence, behavioral traces, and statistical reasoning to understand how learners engage and improve over time.",
            "image": "portfolio-accent.png",
            "image_alt": "Designer working on a laptop with a colorful data palette",
        },
        {
            "title": "Equity and Participation",
            "body": "Advances broadening participation in STEM and computing through inclusive design, teacher development, and responsive learning pathways.",
            "image": "feature-academic-david.png",
            "image_alt": "David Awoyemi working at a dual-monitor workstation",
        },
    ]

    publication_sections = [
        {"title": "Peer-Reviewed Journal Articles", "items": journal_articles},
        {"title": "Manuscripts Under Review and In Revision", "items": manuscripts_under_review},
        {"title": "Book Chapters", "items": book_chapters},
        {"title": "Refereed Conference Proceedings", "items": proceedings},
        {"title": "Conference Presentations", "items": conference_presentations},
    ]
    publication_sections = [section for section in publication_sections if section["items"]]

    service_snapshot = [
        {
            "eyebrow": "Journal Reviewing",
            "title": f"{len(service_journals)} review appointments",
            "body": summarize_service_items(service_journals),
        },
        {
            "eyebrow": "Conference Service",
            "title": f"{len(service_chairs) + len(service_reviews)} conference roles",
            "body": summarize_service_items(service_chairs + service_reviews),
        },
        {
            "eyebrow": "Leadership",
            "title": f"{len(service_leadership)} leadership roles",
            "body": summarize_service_items(service_leadership),
        },
        {
            "eyebrow": "Mentoring",
            "title": f"{len(service_mentoring)} mentoring engagements",
            "body": summarize_service_items(service_mentoring),
        },
        {
            "eyebrow": "Community Engagement",
            "title": f"{len(service_outreach)} outreach contributions",
            "body": summarize_service_items(service_outreach),
        },
    ]

    data = {
        "generated_on": date.today().isoformat(),
        "source_file": SOURCE_DOCX.name,
        "person": person,
        "profile_summary": profile_summary,
        "education": education,
        "profile_links": PROFILE_LINKS,
        "research_themes": research_themes,
        "metrics": [
            {"value": len(journal_articles), "label": "Journal Articles", "href": "academic#peer-reviewed-journal-articles"},
            {"value": len(conference_presentations), "label": "Conference Presentations", "href": "academic#conference-presentations"},
            {"value": years_of_experience(research_entries + teaching_entries + design_entries), "label": "Years Experience", "href": "research#core-roles"},
            {"value": len(awards), "label": "Awards and Scholarships", "href": "./#awards"},
            {"value": len(funded_grants), "label": "Awarded Projects", "href": "academic#grants"},
        ],
        "featured_roles": featured_roles,
        "research_entries": research_entries,
        "teaching_entries": teaching_entries,
        "design_entries": design_entries,
        "selected_publications": selected_publications,
        "publication_sections": publication_sections,
        "grants": grants,
        "grants_note": grants_note,
        "manuscripts_under_review": manuscripts_under_review,
        "awards": awards,
        "certifications": certifications,
        "skills": skills,
        "primary_skill_tags": [item for skill in skills[:3] for item in skill["items"][:3]][:9],
        "leadership_cards": (leadership_entries or [
            {
                "title": item["name"].split(",", 1)[0].strip(),
                "organization": item["name"].split(",", 1)[1].strip() if "," in item["name"] else "",
                "date": item["date"],
                "details": [],
                "summary": "",
            }
            for item in service_leadership
        ])[:4],
        "affiliations": build_affiliation_cards(affiliations),
        "service_snapshot": service_snapshot,
        "journal_service": service_journals,
        "conference_service": service_chairs + service_reviews,
        "research_case_studies": RESEARCH_CASE_STUDIES,
    }
    return data


def escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def link_attrs(url: str) -> str:
    return ' target="_blank" rel="noreferrer"' if url.startswith("http") else ""


# ---------------------------------------------------------------------------
# Inline SVG icon library (Lucide-style stroke icons). Each value is a full
# SVG element ready to drop into card templates via icon_svg(name). Stroke
# inherits currentColor so the icon themes automatically.
# ---------------------------------------------------------------------------
ICON_LIBRARY: dict[str, str] = {
    "graduation": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M22 10v6"/><path d="M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/></svg>',
    "users": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "award": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="6"/><path d="M15.5 12.5 17 22l-5-3-5 3 1.5-9.5"/></svg>',
    "file-text": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
    "flask": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 2v6.5L3.5 18a2 2 0 0 0 1.7 3h13.6a2 2 0 0 0 1.7-3L15 8.5V2"/><path d="M7 2h10"/><path d="M6 14h12"/></svg>',
    "network": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><circle cx="5" cy="6" r="2.4"/><circle cx="19" cy="6" r="2.4"/><circle cx="5" cy="18" r="2.4"/><circle cx="19" cy="18" r="2.4"/><line x1="7" y1="7.5" x2="10" y2="10.5"/><line x1="17" y1="7.5" x2="14" y2="10.5"/><line x1="7" y1="16.5" x2="10" y2="13.5"/><line x1="17" y1="16.5" x2="14" y2="13.5"/></svg>',
    "book-open": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 4h7a3 3 0 0 1 3 3v13a2 2 0 0 0-2-2H2z"/><path d="M22 4h-7a3 3 0 0 0-3 3v13a2 2 0 0 1 2-2h8z"/></svg>',
    "presentation": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 4h18"/><path d="M5 4v8a3 3 0 0 0 3 3h8a3 3 0 0 0 3-3V4"/><path d="M12 15v6"/><path d="M9 21h6"/><path d="M8 9l3-2 2 2 3-4"/></svg>',
    "compass": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>',
    "layers": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>',
}


def icon_badge(name: str, *, classes: str = "icon-badge") -> str:
    """Render an icon name from ICON_LIBRARY wrapped in a styled badge span."""
    svg = ICON_LIBRARY.get(name, "")
    return f'<span class="{classes}" aria-hidden="true">{svg}</span>'


def render_media_cards(items: list[dict[str, str]], extra_class: str = "") -> str:
    class_attr = f' class="media-card {extra_class}"' if extra_class else ' class="media-card"'
    return "\n".join(
        f"""
        <figure{class_attr}>
          <img src="{escape(item['src'])}" alt="{escape(item['alt'])}">
          {'<figcaption>' + escape(item['caption']) + '</figcaption>' if item.get('caption') else ''}
        </figure>
        """.rstrip()
        for item in items
    )


# Section shortcuts listed in the dropdown under each long page's navigation
# tab. Anchors are section ids: either set explicitly in a template or derived
# by add_section_anchors from the section's eyebrow text (slugified).
NAV_MENUS: dict[str, list[tuple[str, str]]] = {
    "about": [
        ("Who I Am", "who-i-am"),
        ("Education and Training", "education-and-training"),
        ("Skills and Tools", "skills-and-tools"),
    ],
    "academic": [
        ("Research Interests", "research-interests"),
        ("Doctoral Coursework", "doctoral-coursework"),
        ("Publications", "publications"),
        ("Manuscripts Under Review", "manuscripts-under-review-and-in-revision"),
        ("Conference Presentations", "conference-presentations"),
        ("Grants and Funded Projects", "grants"),
        ("Service", "service-snapshot"),
        ("Affiliations", "affiliations"),
    ],
    "research": [
        ("Research Agenda", "research-agenda"),
        ("Core Roles", "core-roles"),
        ("Selected Case Studies", "selected-case-studies"),
        ("Current Project", "current-project"),
        ("AI Literacy Tools", "ai-literacy-tools"),
    ],
    "teaching": [
        ("Teaching as Design", "teaching-as-design"),
        ("Frameworks", "frameworks-that-guide-my-practice"),
        ("Philosophy In Depth", "teaching-philosophy-in-depth"),
        ("Course Evidence", "course-evidence"),
        ("Teaching Experience", "teaching-experience"),
    ],
    "portfolio": [
        ("Rise 360 Tutorial", "rise-360-tutorial"),
        ("Storyline 360 Projects", "storyline-360-projects"),
        ("Canvas Course Prototype", "canvas-course-prototype"),
        ("Faculty Training Prototype", "faculty-training-prototype"),
        ("AI-IVR Project", "ai-ivr-design-and-development-project"),
        ("Curriculum Design", "curriculum-design-and-stem-education"),
        ("PD and Training Documentation", "professional-development-and-training-documentation"),
        ("Arts-Integrated GenAI Literacy", "arts-integrated-genai-literacy-pd-series"),
        ("Edukenda Learning Studio", "learning-studio"),
        ("Doctoral Coursework", "doctoral-coursework-portfolio"),
        ("Course Deliverables", "selected-course-deliverables"),
    ],
}

NAV_CHEVRON = (
    '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="m6 9 6 6 6-6"/></svg>'
)


def add_section_anchors(body: str) -> str:
    """Give every content <section> without an id one derived from its eyebrow
    text, so navigation menus and links can target it. Page heroes are skipped."""
    used = set(re.findall(r'\sid="([^"]+)"', body))
    pieces: list[str] = []
    position = 0
    for match in re.finditer(r"<section\b([^>]*)>", body):
        attrs = match.group(1)
        pieces.append(body[position:match.start()])
        position = match.end()
        tag = match.group(0)
        if " id=" not in attrs and "page-hero" not in attrs:
            following = body[match.end():]
            stop = following.find("<section")
            scope = following if stop < 0 else following[:stop]
            eyebrow = re.search(r'class="eyebrow[^"]*"[^>]*>([^<]+)<', scope)
            if eyebrow:
                base = slugify(html.unescape(eyebrow.group(1)))
                slug, suffix = base, 2
                while slug in used:
                    slug, suffix = f"{base}-{suffix}", suffix + 1
                used.add(slug)
                tag = f'<section{attrs} id="{slug}">'
        pieces.append(tag)
    pieces.append(body[position:])
    return "".join(pieces)


def validate_nav_anchors(active: str, body: str) -> None:
    anchors = [anchor for _label, anchor in NAV_MENUS.get(active, [])]
    missing = [anchor for anchor in anchors if f'id="{anchor}"' not in body]
    # A secondary page (such as the Edukenda Learning Studio showcase) reuses a tab
    # highlight without carrying that page's sections; only flag partial gaps.
    if missing and len(missing) != len(anchors):
        raise ValueError(f"Navigation menu for '{active}' points at missing section ids: {', '.join(missing)}")


def render_nav(data: dict[str, Any], active: str) -> str:
    person = data["person"]
    links = [
        ("home", "Home", "index.html"),
        ("about", "About", "about.html"),
        ("academic", "Academic Profile", "academic.html"),
        ("research", "Research Projects", "research.html"),
        ("teaching", "Teaching Philosophy", "teaching.html"),
        ("portfolio", "ID Portfolio", "portfolio.html"),
        ("contact", "Contact", "contact.html"),
    ]

    def menu_html(key: str, label: str, href: str) -> str:
        items = NAV_MENUS.get(key, [])
        if not items:
            return ""
        entries = "\n".join(f'<li><a href="{href}#{anchor}">{escape(text)}</a></li>' for text, anchor in items)
        return (
            f'<button class="nav-caret" type="button" data-nav-menu-toggle aria-expanded="false" '
            f'aria-label="Show {escape(label)} sections">{NAV_CHEVRON}</button>\n'
            f'<ul class="nav-menu" aria-label="{escape(label)} sections">\n{entries}\n</ul>'
        )

    links_html = "\n".join(
        f'<li class="nav-item{" has-menu" if NAV_MENUS.get(key) else ""}" data-nav-item>'
        f'<a href="{href}" class="{"is-active" if key == active else ""}">{label}</a>'
        f'{menu_html(key, label, href)}</li>'
        for key, label, href in links
    )
    mobile_html = "\n".join(
        f'<div class="mobile-nav-item{" has-menu" if NAV_MENUS.get(key) else ""}" data-nav-item>'
        f'<div class="mobile-nav-row"><a href="{href}" class="{"is-active" if key == active else ""}">{label}</a>'
        f'{menu_html(key, label, href).replace(chr(10) + "<ul", "</div>" + chr(10) + "<ul", 1) if NAV_MENUS.get(key) else "</div>"}'
        f'</div>'
        for key, label, href in links
    )
    return f"""
<a href="#main-content" class="skip-link">Skip to content</a>
<button class="back-to-top" type="button" data-back-to-top aria-label="Back to top">
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>
  </svg>
  <span class="back-to-top-label">Top</span>
</button>
<header class="site-nav">
  <div class="nav-inner">
    <a class="brand" href="index.html">
      <span class="brand-mark"><img src="assets/images/brand-logo.png" alt="David — Instructional Design Scholar" loading="eager"></span>
      <span class="brand-text">
        <span class="brand-name">{escape(person["display_name"])}</span>
        <span class="brand-subtitle">Instructional Technology</span>
      </span>
    </a>
    <ul class="nav-links" aria-label="Primary navigation">
{links_html}
    </ul>
    <div class="nav-actions">
      <button class="theme-toggle" type="button" data-theme-toggle>
        <span data-theme-label>Dark</span>
      </button>
      <a class="nav-cta" href="contact.html">Contact Me</a>
      <button class="hamburger" type="button" data-mobile-toggle aria-expanded="false" aria-label="Toggle menu">
        <span></span>
        <span></span>
        <span></span>
      </button>
    </div>
  </div>
  <div class="mobile-nav" data-mobile-nav>
    {mobile_html}
    <div class="mobile-nav-actions">
      <button class="mobile-theme-toggle" type="button" data-theme-toggle>
        <span data-theme-label>Dark</span>
      </button>
      <a class="button" href="contact.html">Contact Me</a>
      <a class="button-secondary" href="{escape(data["source_file"])}">Download CV</a>
    </div>
  </div>
</header>
""".strip()


def render_footer(data: dict[str, Any]) -> str:
    person = data["person"]
    generated_label = date.fromisoformat(data["generated_on"]).strftime("%B %d, %Y")
    profile_links = "\n".join(
        f'<a href="{escape(item["url"])}"{link_attrs(item["url"])}>{escape(item["label"])}</a>'
        for item in data["profile_links"]
    )
    return f"""
<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-grid">
      <div class="footer-col">
        <h3 class="footer-brand">{escape(person["name"])}</h3>
        <p class="footer-tagline">{escape(person["role"])}</p>
        <p class="footer-meta">{escape(person["affiliation"])} · {escape(person["location"])}</p>
      </div>
      <div class="footer-col">
        <h4>Pages</h4>
        <a href="index.html">Home</a>
        <a href="about.html">About</a>
        <a href="academic.html">Academic Profile</a>
        <a href="research.html">Research Projects</a>
        <a href="teaching.html">Teaching Philosophy</a>
        <a href="portfolio.html">ID Portfolio</a>
        <a href="contact.html">Contact</a>
      </div>
      <div class="footer-col">
        <h4>Profiles</h4>
        {profile_links}
      </div>
      <div class="footer-col">
        <h4>Contact</h4>
        <a href="mailto:{escape(person["email"])}">{escape(person["email"])}</a>
        <a href="mailto:{escape(person["email"])}?subject=Website%20Inquiry">Start a conversation</a>
      </div>
    </div>
  </div>
</footer>
""".strip()


SITE_URL = "https://www.davidawoyemi.net"

# Clean address for each page. The host serves about.html for /about, so
# internal links drop the extension and every page declares its canonical URL.
CANONICAL_PATHS = {
    "home": "/",
    "about": "/about",
    "academic": "/academic",
    "research": "/research",
    "teaching": "/teaching",
    "portfolio": "/portfolio",
    "contact": "/contact",
}
PAGE_LINK_RE = re.compile(r'href="(about|academic|research|teaching|portfolio|contact)\.html(#[^"]*)?"')
HOME_LINK_RE = re.compile(r'href="index\.html(#[^"]*)?"')
FOLDER_INDEX_RE = re.compile(r'href="((?!https?://)[^":]*/)index\.html(#[^"]*)?"')


def clean_page_links(page: str) -> str:
    """Rewrite internal links from page.html to the extensionless address, and
    folder/index.html links to the folder address."""
    page = PAGE_LINK_RE.sub(lambda m: f'href="{m.group(1)}{m.group(2) or ""}"', page)
    page = HOME_LINK_RE.sub(lambda m: f'href="./{m.group(1) or ""}"', page)
    return FOLDER_INDEX_RE.sub(lambda m: f'href="{m.group(1)}{m.group(2) or ""}"', page)


def file_version(path: Path) -> str:
    """Short content hash, so browsers fetch a shared file again whenever it changes."""
    text = path.read_text(encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def render_page(title: str, description: str, active: str, body: str, data: dict[str, Any], canonical: str | None = None) -> str:
    body = add_section_anchors(body)
    validate_nav_anchors(active, body)
    canonical_path = canonical or CANONICAL_PATHS.get(active, "/")
    page = f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{SITE_URL}{canonical_path}">
  <link rel="icon" type="image/png" sizes="any" href="assets/images/brand-logo.png">
  <link rel="apple-touch-icon" href="assets/images/brand-logo.png">
  <link rel="stylesheet" href="shared.css?v={file_version(ROOT_SHARED_CSS)}">
</head>
<body>
  <canvas id="particles" aria-hidden="true"></canvas>
  <div class="page-shell">
    {render_nav(data, active)}
    {body}
  </div>
  {render_footer(data)}
  <script src="shared.js?v={file_version(ROOT_SHARED_JS)}"></script>
</body>
</html>
"""
    return clean_page_links(page)


def award_card_text(name: str) -> tuple[str, str]:
    """Split an award whose CV entry says what it was for into the award itself and a short
    note, so one long entry does not stretch its card. Two forms are handled:

    'Young Researcher Award, ..., for "Paper title: subtitle"'  ->  note: for "Paper title"
    'McClusky Research Award, ..., for an outstanding doctoral research proposal'
    """
    text = name.strip()
    quoted = re.match(r"^(.*?),\s+for\s+[“\"](.+?)[”\"]\.?$", text)
    if quoted:
        paper = quoted.group(2).split(":")[0].strip()
        return use_acronyms(quoted.group(1).strip()), f" · for “{paper}”"
    plain = re.match(r"^(.*?),\s+for\s+(.+?)\.?$", text)
    if plain:
        return use_acronyms(plain.group(1).strip()), f" · for {plain.group(2).strip()}"
    return name, ""


def use_acronyms(text: str) -> str:
    """Shorten 'Association for Educational Communications and Technology (AECT)' to 'AECT'.

    Only when the capitalised words really spell the acronym in brackets, so nothing else
    in brackets (an amount, a year, a note) is touched. Used where space is tight."""

    def shorten(match: re.Match) -> str:
        words, acronym = match.group(1), match.group(2)
        initials = "".join(word[0] for word in words.split() if word[0].isupper())
        return acronym if initials == acronym else match.group(0)

    return re.sub(r"([A-Z][A-Za-z&\- ]+?)\s+\(([A-Z]{2,8})\)", shorten, text)


def render_home(data: dict[str, Any]) -> str:
    person = data["person"]
    research_practice_media = render_media_cards(HOME_RESEARCH_PRACTICE)
    metrics = "\n".join(
        (
            f"""
        <a class="metric-card metric-card--link" href="{escape(item['href'])}" aria-label="{item['value']}+ {escape(item['label'])}: see details">
          <span class="metric-value" data-target="{item['value']}" data-suffix="+">0+</span>
          <span class="metric-label">{escape(item['label'])}</span>
        </a>
        """
            if item.get("href")
            else f"""
        <article class="metric-card">
          <span class="metric-value" data-target="{item['value']}" data-suffix="+">0+</span>
          <span class="metric-label">{escape(item['label'])}</span>
        </article>
        """
        ).rstrip()
        for item in data["metrics"]
    )
    profile_links = "\n".join(
        f'<a class="pill-link" href="{escape(item["url"])}"{link_attrs(item["url"])}>{escape(item["label"])}</a>'
        for item in data["profile_links"][:4]
    )
    features = [
        ("About", "Professional biography, training background, and the scholarly and design profile.", "about.html", "feature-about-portrait.png", "David Awoyemi in his office with an instructional-design bookshelf and an ADDIE whiteboard"),
        ("Academic Profile", "Publications, presentations, grants, service, and affiliations.", "academic.html", "feature-academic-david.png", "David Awoyemi working at a dual-monitor workstation"),
        ("Research Projects", "Selected case studies showing how David designs, studies, and evaluates learning innovation.", "research.html", "feature-research.jpg", "Humanoid robot reading on a bench"),
        ("Teaching Philosophy", "Research-informed teaching commitments, frameworks, and experience across instructional contexts.", "teaching.html", "feature-teaching.jpg", "Wooden blocks showing learning-design concepts"),
        ("ID Portfolio", "Instructional design artifacts, curriculum work, multimedia development, and doctoral coursework.", "portfolio.html", "feature-portfolio.jpg", "Design workspace with laptop and tools"),
        ("Contact and CV", "Professional contact details, opportunity interests, and the full academic CV.", "contact.html", "feature-contact.jpg", "Hands connecting through communication devices"),
    ]
    features_html = "\n".join(
        f"""
        <a class="feature-card feature-card--with-image fade" href="{escape(href)}">
          <figure class="feature-image">
            <img src="assets/images/{image}" alt="{escape(image_alt)}" loading="lazy" decoding="async">
          </figure>
          <div class="feature-card-body">
            <span class="feature-kicker">Portfolio Section</span>
            <h3 class="feature-title">{escape(title)}</h3>
            <p class="feature-desc">{escape(description)}</p>
            <span class="feature-link">Open section</span>
          </div>
        </a>
        """.rstrip()
        for title, description, href, image, image_alt in features
    )
    awards_html = "\n".join(
        f"""
        <article class="award-card fade">
          <h3 class="award-name">{escape(award_card_text(item['name'])[0])}</h3>
          <p class="award-meta">{escape(item['date'] or 'Recognition')}{escape(award_card_text(item['name'])[1])}</p>
        </article>
        """.rstrip()
        for item in data["awards"][:6]
    )
    publications_html = "\n".join(
        f"""
        <article class="publication-card fade">
          <div class="publication-year">{escape(item['year'])}</div>
          <div>
            <div class="publication-meta">
              <span class="status-badge status-{escape(citation_status(item['raw'])[1])}">{escape(item['status'])}</span>
            </div>
            <h3 class="publication-title">{escape(item['title'])}</h3>
            <p class="publication-text">{escape(item['context'])}</p>
          </div>
        </article>
        """.rstrip()
        for item in data["selected_publications"]
    )
    education_html = "\n".join(
        f"""
        <div class="mini-block fade">
          <h4 class="mini-heading">{escape(item['date'])}</h4>
          <p class="mini-copy"><strong>{escape(item['degree'])}</strong><br>{escape(item['institution'])}</p>
        </div>
        """.rstrip()
        for item in data["education"]
    )

    # "Research in One Minute" — scannable statement of what the research does,
    # written for reviewers who will not read long paragraphs.
    research_focus = [
        ("flask", "Improve STEM learning", "Immersive and AI-supported environments that make abstract STEM concepts tangible and practisable."),
        ("compass", "Personalize instruction", "Adaptive, learner-centered designs that respond to prior knowledge, pace, and access needs."),
        ("layers", "Enhance workforce training", "VR safety and skills training built for authentic performance and measurable transfer."),
        ("presentation", "Advance learning analytics", "Multimodal evidence — behavioral traces, eye tracking, physiological data — modeled to explain how learning unfolds."),
        ("users", "Broaden participation", "Inclusive design and teacher development that widen access to STEM and computing."),
    ]
    research_focus_html = "\n".join(
        f"""
        <article class="focus-card fade">
          {icon_badge(icon)}
          <div>
            <h3>{escape(title)}</h3>
            <p>{escape(desc)}</p>
          </div>
        </article>
        """.rstrip()
        for icon, title, desc in research_focus
    )

    # Scannable credential highlights. Counts are derived from the CV so they
    # stay accurate on every rebuild.
    journal_count = next((m["value"] for m in data["metrics"] if m["label"] == "Journal Articles"), 0)
    presentation_count = next((m["value"] for m in data["metrics"] if m["label"] == "Conference Presentations"), 0)
    awarded_count = next((m["value"] for m in data["metrics"] if m["label"] == "Awarded Projects"), 0)
    review_count = next(
        (item["title"] for item in data["service_snapshot"] if "Review" in item["eyebrow"]),
        "Journal reviewer",
    )
    under_review_count = len(data.get("manuscripts_under_review", []))
    highlights = [
        ("award", "Dissertation Fellowship", "College of Education, University of Alabama, 2026 to 2027"),
        ("award", "AECT Young Researcher Award", "Research and Theory Division, 2026"),
        ("award", "AECT Addie Kinsinger Leadership Development Internship Award", "2024"),
        ("award", "Most Outstanding Graduate Student in Research", "Instructional Technology, 2025"),
        ("award", "Alabama Power Innovation and Technology Award", "2025"),
        ("file-text", f"{journal_count} peer-reviewed journal articles", f"Published and in press, plus {under_review_count} manuscripts under review"),
        ("presentation", f"{presentation_count} conference presentations", "AERA, AECT, iLRN, and more"),
        ("network", review_count, "Peer review across instructional technology and AI journals"),
        ("flask", f"{awarded_count} funded research projects", "Including NSF ITEST and university-funded work"),
    ]
    highlights_html = "\n".join(
        f"""
        <article class="highlight-card fade">
          {icon_badge(icon)}
          <div>
            <h3>{escape(title)}</h3>
            <p>{escape(meta)}</p>
          </div>
        </article>
        """.rstrip()
        for icon, title, meta in highlights
    )

    body = f"""
<main id="main-content" class="main-wrap">
  <section class="hero">
    <div class="hero-photo fade">
      <div class="profile-photo-card">
        <img src="{escape(HERO_HEADSHOT['src'])}" alt="{escape(HERO_HEADSHOT['alt'])}">
      </div>
      <div class="profile-links-inline">
        {profile_links}
      </div>
    </div>
    <div class="hero-copy fade">
      <span class="eyebrow">AI in Education · Extended Reality · Learning Analytics</span>
      <h1>{escape(person["name"])}</h1>
      <div class="hero-role">Instructional Technology Researcher specializing in artificial intelligence, extended reality, and learning analytics</div>
      <p class="hero-value">I design intelligent learning environments that combine artificial intelligence, extended reality, and learning analytics to improve STEM education, workforce training, and learner performance.</p>
      <p class="hero-affiliation">Ph.D. Candidate in Instructional Technology, University of Alabama · Research Assistant, ADIE Lab</p>
      <div class="hero-actions">
        <a class="button" href="research.html">See my research</a>
        <a class="button-secondary" href="{escape(data["source_file"])}">View full CV</a>
        <a class="button-secondary" href="mailto:{escape(person["email"])}">Contact David</a>
      </div>
    </div>
  </section>
</main>

<section class="metrics-band" data-counter-group>
  <div class="metrics-grid">
    {metrics}
  </div>
</section>

<main class="main-wrap">
  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Research in One Minute</span>
      <h2>What my research does.</h2>
      <p>I investigate how artificial intelligence and immersive technologies can reshape learning — from the design of the environment through to the evidence of what learners actually did.</p>
    </div>
    <div class="focus-grid">
      {research_focus_html}
    </div>
  </section>
</main>

<section class="section-alt highlights-band">
  <div class="section-inner">
    <div class="section-heading">
      <span class="eyebrow">Highlights</span>
      <h2>Recognition, scholarship, and service at a glance.</h2>
    </div>
    <div class="highlight-grid">
      {highlights_html}
    </div>
  </div>
</section>

<main class="main-wrap">
  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Navigate the Portfolio</span>
    </div>
    <div class="feature-grid">
      {features_html}
    </div>
  </section>
</main>

<section class="strip" id="awards">
  <div class="strip-inner">
    <div class="strip-heading">
      <span class="eyebrow" style="color: white;">Recent Recognition</span>
      <h2 class="strip-title">Awards, fellowships, and major acknowledgements.</h2>
    </div>
    <div class="awards-grid">
      {awards_html}
    </div>
  </div>
</section>

<main class="main-wrap">
  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Recent Scholarship</span>
      <h2>Selected outputs from the current publication record.</h2>
      <p>For the full list, including conference presentations and proceedings, see the academic profile page or download the full CV.</p>
    </div>
    <div class="publications-list">
      {publications_html}
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div>
        <div class="section-heading">
          <span class="eyebrow">Education</span>
          <h2>Graduate training and academic formation.</h2>
          <p>Doctoral and prior degree work provide the foundation for current research and design practice.</p>
        </div>
        <div class="mini-grid">
          {education_html}
        </div>
      </div>
    </div>
  </section>
</main>
"""
    return render_page(
        f"{person['name']} | Instructional Technology Scholar",
        f"Academic portfolio for {person['name']}: research, publications, teaching, and instructional design.",
        "home",
        body,
        data,
    )


def slugify(text: str) -> str:
    """Turn a heading into a stable, URL-safe anchor id."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def render_publication_sections(sections: list[dict[str, Any]]) -> str:
    section_html: list[str] = []
    for section in sections:
        entries = []
        is_presentations = slugify(section["title"]) == "conference-presentations"
        for index, item in enumerate(section["items"], start=1):
            status_label, status_class = citation_status(item, presentation=is_presentations)
            year = extract_year(item)
            entries.append(
                f"""
                <div class="publication-entry">
                  <div class="publication-index">[{index}]</div>
                  <div class="publication-copy">
                    <div class="publication-meta">
                      <span class="publication-kicker">{escape(year)}</span>
                      <span class="status-badge status-{escape(status_class)}">{escape(status_label)}</span>
                    </div>
                    <p>{escape(item)}</p>
                  </div>
                </div>
                """.rstrip()
            )
        section_html.append(
            f"""
            <section class="publication-section fade" id="{slugify(section['title'])}">
              <h3>{escape(section['title'])}<span class="publication-count">{len(section['items'])}</span></h3>
              {''.join(entries) if entries else '<p class="publication-text">No entries available.</p>'}
            </section>
            """.rstrip()
        )
    return "\n".join(section_html)


def render_academic(data: dict[str, Any]) -> str:
    person = data["person"]
    academic_media = render_media_cards(ACADEMIC_MEDIA)
    academic_media_section = f"""
  <section class="section" style="padding-top: 0;">
    <div class="media-strip-grid">
      {academic_media}
    </div>
  </section>
""" if academic_media else ""
    profile_link_icon_map = {
        "Google Scholar": "graduation",
        "ResearchGate": "network",
        "LinkedIn": "users",
        "ADIE Lab": "flask",
        "Full CV": "file-text",
    }
    profile_links = "\n".join(
        f"""
        <a class="profile-link-card profile-link-card--with-icon fade" href="{escape(item['url'])}"{link_attrs(item["url"])}>
          {icon_badge(profile_link_icon_map.get(item['label'], 'book-open'))}
          <h3>{escape(item['label'])}</h3>
          <p>{escape(item['description'])}</p>
          <span class="profile-link-arrow">Open resource</span>
        </a>
        """.rstrip()
        for item in data["profile_links"]
    )
    interests = "\n".join(
        f"""
        <article class="interest-card interest-card--with-image fade">
          <figure class="interest-image">
            <img src="assets/images/{item.get('image', 'feature-academic.png')}" alt="{escape(item.get('image_alt', item['title']))}" loading="lazy" decoding="async">
          </figure>
          <div class="interest-card-body">
            <span class="card-kicker">Research Interest</span>
            <h3>{escape(item['title'])}</h3>
            <p>{escape(item['body'])}</p>
          </div>
        </article>
        """.rstrip()
        for item in data["research_themes"]
    )

    # Course marquee tiles — duplicated so the CSS animation can loop
    # seamlessly when translated by -50%. Each tile links to that course's
    # reflection page (last URL in the course's links list).
    course_marquee_tiles_once = "\n".join(
        f"""
        <li class="course-tile">
          <a class="course-tile-link" href="{escape(item['links'][-1]['url'])}"{link_attrs(item['links'][-1]['url'])} aria-label="Open {escape(item['code'])} {escape(item['title'])}">
            <img src="assets/images/courses/{item['image']}" alt="{escape(item['image_alt'])}" loading="lazy" decoding="async">
          </a>
        </li>
        """.rstrip()
        for item in PORTFOLIO_COURSES
    )
    course_marquee_tiles_repeat = "\n".join(
        f"""
        <li class="course-tile" aria-hidden="true">
          <a class="course-tile-link" href="{escape(item['links'][-1]['url'])}"{link_attrs(item['links'][-1]['url'])} tabindex="-1">
            <img src="assets/images/courses/{item['image']}" alt="" loading="lazy" decoding="async">
          </a>
        </li>
        """.rstrip()
        for item in PORTFOLIO_COURSES
    )

    grants = "\n".join(
        f"""
        <article class="grant-card fade">
          <div>
            <h3 class="grant-title">{escape(item['title'])}</h3>
            <p class="grant-meta">{escape(item['context'])}</p>
          </div>
          <div class="grant-side">
            <div class="grant-status-pill" data-status="{escape(item['status'])}">{escape(item['status'])}</div>
          </div>
        </article>
        """.rstrip()
        for item in data["grants"]
    )
    affiliations = "\n".join(
        f"""
        <article class="affiliation-card fade">
          <h3 class="affiliation-name">{escape(item['name'])}</h3>
          <p class="affiliation-note">{escape(item['note'])}</p>
        </article>
        """.rstrip()
        for item in data["affiliations"]
    )
    journal_service = "\n".join(
        f"""
        <article class="service-card fade">
          <span class="service-kicker">Journal Service</span>
          <h3>{escape(item['name'])}</h3>
          <p class="service-body">{escape(item['date'] or 'Reviewer')}</p>
        </article>
        """.rstrip()
        for item in data["journal_service"][:6]
    )
    service_snapshot = "\n".join(
        f"""
        <article class="service-card fade">
          <span class="service-kicker">{escape(item['eyebrow'])}</span>
          <h3 class="service-title">{escape(item['title'])}</h3>
          <p class="service-body">{escape(item['body'])}</p>
        </article>
        """.rstrip()
        for item in data["service_snapshot"]
    )
    body = f"""
<main id="main-content" class="main-wrap">
  <section class="page-hero">
    <span class="eyebrow">Academic Profile</span>
    <h1>Research, publications, grants, and scholarly service.</h1>
  </section>

  {academic_media_section}

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Find Me Online</span>
      <h2>Key profiles and documents.</h2>
      <p>Publication records, professional profile, lab affiliation, and the full CV.</p>
    </div>
    <div class="profile-links-grid">
      {profile_links}
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Research Interests</span>
        <h2>Core strands shaping the scholarly agenda.</h2>
        <p>The themes below summarize the questions and design commitments that connect publications, funded projects, and collaborative work.</p>
      </div>
      <div class="interests-grid">
        {interests}
      </div>
    </div>
  </section>

  <section class="course-marquee fade" aria-label="Selected doctoral coursework">
    <div class="course-marquee-header">
      <span class="eyebrow">Doctoral Coursework</span>
      <h2>Selected courses that shaped my scholarly identity.</h2>
      <p>Each tile links to the reflection and artifacts for that course.</p>
    </div>
    <div class="course-marquee-viewport">
      <ul class="course-marquee-track">
        {course_marquee_tiles_once}
        {course_marquee_tiles_repeat}
      </ul>
    </div>
  </section>

  <section class="section" id="publications">
    <div class="section-heading">
      <span class="eyebrow">Publications and Presentations</span>
      <h2>Publications and presentations.</h2>
      <p>Peer-reviewed journal articles, manuscripts under review, book chapters, refereed proceedings, and conference presentations.</p>
    </div>
    <div class="publication-sections">
      {render_publication_sections(data["publication_sections"])}
    </div>
  </section>

  <section class="section-alt" id="grants">
    <div class="section-inner">
      <div class="section-heading section-heading--with-icon">
        {icon_badge('award', classes='icon-badge icon-badge--lg')}
        <div>
          <span class="eyebrow">Grants and Funded Projects</span>
          <h2>Funded initiatives and competitive applications.</h2>
          {('<p>' + escape(data['grants_note']) + '</p>') if data.get('grants_note') else ''}
        </div>
      </div>
      <div class="grant-grid">
        {grants}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="section-inner">
      <div class="section-heading section-heading--with-icon">
        {icon_badge('users', classes='icon-badge icon-badge--lg')}
        <div>
          <span class="eyebrow">Service Snapshot</span>
          <h2>Reviewing, mentoring, and community contribution.</h2>
          <p>Scholarly service work complements the publication record and reflects ongoing participation in the field.</p>
        </div>
      </div>
      <div class="service-grid">
        {service_snapshot}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Affiliations</span>
      <h2>Professional memberships and editorial presence.</h2>
      <p>Memberships, review work, and conference roles show the broader academic community surrounding the research agenda.</p>
    </div>
    <div class="two-column">
      <div>
        <div class="affiliation-grid">
          {affiliations}
        </div>
      </div>
      <div>
        <div class="service-grid">
          {journal_service}
        </div>
      </div>
    </div>
  </section>
</main>
"""
    return render_page(
        f"Academic Profile | {person['name']}",
        f"Academic profile for {person['name']} including publications, grants, and service.",
        "academic",
        body,
        data,
    )


def render_case_gallery(case: dict[str, Any]) -> str:
    """The captioned photo strip under a case study header.

    One image becomes a wide banner; two or three share a row. The cards crop every image
    to a common shape, so each one links to its full-size file. An image may set "focus"
    (a CSS object-position) to choose what the crop keeps, and a case may set
    "gallery_aspect" (for example "16 / 9" for video stills, which must not lose their sides)."""
    images = case.get("images", [])
    if not images:
        return ""
    figures = []
    for item in images:
        focus = f' style="--focus: {escape(item["focus"])}"' if item.get("focus") else ""
        caption = f"<figcaption>{escape(item['caption'])}</figcaption>" if item.get("caption") else ""
        figures.append(
            f"""
                <figure class="media-card gallery-card">
                  <a href="{escape(item['src'])}" target="_blank" rel="noopener" aria-label="Open the full image: {escape(item['alt'])}">
                    <img src="{escape(item['src'])}" alt="{escape(item['alt'])}" loading="lazy" decoding="async"{focus}>
                  </a>
                  {caption}
                </figure>"""
        )
    aspect = f' style="--case-aspect: {escape(case["gallery_aspect"])}"' if case.get("gallery_aspect") else ""
    return f"""
              <div class="case-gallery case-gallery--{min(len(images), 3)}"{aspect}>{''.join(figures)}
              </div>
"""


def render_case_studies(cases: list[dict[str, Any]]) -> str:
    html_blocks: list[str] = []
    for case in cases:
        stakeholders = "".join(f"<li>{escape(item)}</li>" for item in case["stakeholders"])
        frameworks = "".join(f"<li>{escape(item)}</li>" for item in case["frameworks"])
        methods = "".join(f"<li>{escape(item)}</li>" for item in case["methods"])
        outcomes = "".join(f"<li>{escape(item)}</li>" for item in case["outcomes"])
        tags = "".join(f"<span>{escape(item)}</span>" for item in case["tags"])
        gallery_section = render_case_gallery(case)
        html_blocks.append(
            f"""
            <article class="case-card fade">
              <div class="case-header">
                <div class="case-number">{escape(case['number'])}</div>
                <div>
                  <span class="case-kicker">{escape(case['label'])}</span>
                  <h3 class="case-title">{escape(case['title'])}</h3>
                  <p class="case-subtitle">{escape(case['subtitle'])}</p>
                  <div class="tag-list">{tags}</div>
                </div>
              </div>
              {gallery_section}
              <div class="case-body">
                <div class="case-panel">
                  <h4>Problem Context</h4>
                  <p>{escape(case['problem'])}</p>
                </div>
                <div class="case-panel">
                  <h4>Stakeholders and Context</h4>
                  <ul>{stakeholders}</ul>
                </div>
                <div class="case-panel">
                  <h4>Frameworks</h4>
                  <ul>{frameworks}</ul>
                </div>
                <div class="case-panel">
                  <h4>Methods and Tools</h4>
                  <ul>{methods}</ul>
                </div>
                <div class="case-panel" style="grid-column: 1 / -1;">
                  <h4>Design Contribution</h4>
                  <p>{escape(case['solution'])}</p>
                </div>
                <div class="case-panel" style="grid-column: 1 / -1;">
                  <h4>Outcomes</h4>
                  <ul>{outcomes}</ul>
                </div>
              </div>
              <div class="case-reflection">
                <h4>Critical Reflection</h4>
                <p>{escape(case['reflection'])}</p>
              </div>
            </article>
            """.rstrip()
        )
    return "\n".join(html_blocks)


def render_ai_tools_index(tools: list[dict[str, Any]]) -> str:
    links = "".join(
        f'<li><a class="tool-link tool-link--{tool["slug"]}" href="#{tool["slug"]}">'
        f'<strong>{escape(tool["name"])}</strong><span>{escape(tool["kind"])}</span></a></li>'
        for tool in tools
    )
    return f'<ul class="tool-index" aria-label="Jump to a tool">{links}</ul>'


def render_ai_tools(tools: list[dict[str, Any]]) -> str:
    return "\n".join(
        f"""
        <article class="tool-card tool-card--{tool['slug']} fade" id="{tool['slug']}">
          <div class="tool-stage">
{(TOOL_ART_DIR / (tool['slug'] + '.svg')).read_text(encoding='utf-8').strip()}
            {'<p class="tool-bubble" data-play-claim></p>' if tool['slug'] == 'polly' else ''}
            <div class="tool-play" data-tool-play="{tool['slug']}">
              <p data-play-message aria-live="polite">{escape(tool['play'])}</p>
              <div class="tool-play-choices" data-play-choices></div>
            </div>
          </div>
          <div class="tool-body">
            <p class="tool-kind">{escape(tool['kind'])}</p>
            <h3>{escape(tool['name'])}</h3>
            <p class="tool-question">{escape(tool['question'])}</p>
            <dl class="tool-facts">
              <div><dt>Who it is for</dt><dd>{escape(tool['audience'])}</dd></div>
              <div><dt>What they do</dt><dd>{escape(tool['task'])}</dd></div>
              <div><dt>What they get</dt><dd>{escape(tool['result'])}</dd></div>
            </dl>
            <a class="tool-launch" href="play/{tool['slug']}">{escape(tool['launch'])}</a>
          </div>
        </article>
        """.rstrip()
        for tool in tools
    )


# The full tools, copied unchanged from their own project. Each file is self-contained.
TOOL_APP_DIR = ROOT / "scripts" / "tool_apps"
TOOL_APP_BAR = """<nav class="site-back" aria-label="David Awoyemi's website"><a href="../research#{slug}">Back to David Awoyemi's website</a></nav>
<style>
.site-back { background: #061631; font: 700 15px/1.3 system-ui, sans-serif; }
.site-back a { display: inline-block; padding: 12px 18px; color: #fff; }
.site-back a:focus-visible { outline: 3px solid #ffc93c; outline-offset: -4px; }
@media print { .site-back { display: none; } }
</style>
"""


def render_tool_app(tool: dict[str, Any]) -> str:
    """Add this site's title, address and a way back to a tool's own page."""
    page = (TOOL_APP_DIR / f"{tool['slug']}.html").read_text(encoding="utf-8")
    name = escape(tool["name"])
    head = (
        f"<title>{name} | David Awoyemi</title>\n"
        f'<link rel="canonical" href="{SITE_URL}/play/{tool["slug"]}">'
    )
    if 'name="description"' not in page:
        head += f'\n<meta name="description" content="{name}: {escape(tool["question"])}">'
    page, titles = re.subn(r"<title>.*?</title>", lambda _: head, page, count=1)
    bar = TOOL_APP_BAR.replace("{slug}", tool["slug"])
    page, bodies = re.subn(r"<body>", lambda _: "<body>\n" + bar, page, count=1)
    if titles != 1 or bodies != 1:
        raise ValueError(f"{tool['slug']}.html needs one <title> and one plain <body> tag")
    return page


def render_research(data: dict[str, Any]) -> str:
    person = data["person"]
    role_cards = "\n".join(
        f"""
        <article class="mini-block fade">
          <h4 class="mini-heading">{escape(item['date'])}</h4>
          <p class="mini-copy"><strong>{escape(item['title'])}</strong><br>{escape(item['organization'] or item['summary'])}</p>
        </article>
        """.rstrip()
        for item in data["featured_roles"]
    )
    theme_tags = "".join(f"<span>{escape(item['title'])}</span>" for item in data["research_themes"])
    body = f"""
<main id="main-content" class="main-wrap">
  <section class="page-hero">
    <span class="eyebrow">Research Projects</span>
    <h1>Evidence-based learning innovation across XR, AI, and analytics.</h1>
    <p>Case studies showing how research design, instructional design, and evaluation work together.</p>
  </section>

  <section class="research-hero-image fade" aria-label="AI and immersive learning research">
    <figure class="research-hero-figure">
      <img src="assets/images/research-hero.png" alt="A learner exploring an immersive AI-powered virtual reality interface" loading="eager" decoding="async">
      <figcaption>
        <span class="eyebrow">Immersive Learning · AI · XR</span>
        <p>Studying how immersive technologies and AI-supported instruction reshape how learners experience knowledge.</p>
      </figcaption>
    </figure>
  </section>

  <section class="section">
    <div class="two-column">
      <div>
        <div class="section-heading">
          <span class="eyebrow">Research Agenda</span>
          <h2>Project work organized as case-based evidence.</h2>
          <p>These studies show how David approaches design, evaluation, and scholarly contribution across immersive learning, AI literacy, and multimodal analytics.</p>
        </div>
        <div class="tag-list">{theme_tags}</div>
        <figure class="research-portrait fade">
          <img src="assets/images/research-portrait-office.png" alt="David Awoyemi at his desk, with screens showing a Learning Analytics Dashboard and AI in Education research" loading="lazy" decoding="async">
        </figure>
      </div>
      <div>
        <div class="section-heading" id="core-roles">
          <span class="eyebrow">Core Roles</span>
          <h2>Appointments that shaped the project portfolio.</h2>
          <p>These roles provide context for the design and research work described below.</p>
        </div>
        <div class="mini-grid">
          {role_cards}
        </div>
      </div>
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Selected Case Studies</span>
        <h2>Projects that best represent the research story.</h2>
        <p>Each case study sets out the problem context, the design contribution, the methods and tools, and the outcomes.</p>
      </div>
      <div class="case-list">
        {render_case_studies(data["research_case_studies"])}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Current Project</span>
        <h2>Funded work now under way.</h2>
        <p>A newly funded project that extends the research program toward embodied AI and social robotics.</p>
      </div>
      <article class="current-project fade">
        <figure class="current-project-media">
          <img src="assets/images/research-reachy.png" alt="David Awoyemi working at a desk beside a Reachy Mini desktop robot connected to a laptop" loading="lazy" decoding="async">
          <span class="current-project-badge">Funded, 2026 to 2027</span>
        </figure>
        <div class="current-project-body">
          <h3>Cyber Sentinel Co-Pilot: social robotics for cybersecurity teacher training</h3>
          <p>Funded by the College of Education RisingTide Grant Program ($30,000, 2026 to 2027; Lead PI Dr. Jewoong Moon), this project builds a large-language-model co-pilot on the <strong>Reachy Mini</strong> social robot to deliver cybersecurity professional development for Alabama secondary teachers. I developed the browser-based middleware that gives the robot voice, text, and visual interaction across five guided cybersecurity lessons, engineered on-robot deployment with automated startup and fault recovery so it runs in classrooms without technical support, and designed the data-collection architecture for a planned mixed-methods study across a five-robot fleet.</p>
          <p>This work connects my interests in immersive and emerging technologies, teacher professional development, and broadening participation in computing, extending them toward human–robot interaction as an instructional medium.</p>
          <div class="tag-list">
            <span>Social Robotics</span><span>Cybersecurity Education</span><span>Teacher PD</span><span>Human–Robot Interaction</span><span>Emerging Technologies</span>
          </div>
        </div>
      </article>
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">AI Literacy Tools</span>
        <h2>Tools for thinking clearly about AI.</h2>
        <p>Four original web tools that let students, teachers, and school leaders practice judging AI for themselves.</p>
      </div>
      {render_ai_tools_index(AI_TOOLS)}
      <div class="tool-list">
        {render_ai_tools(AI_TOOLS)}
      </div>
      <div class="tool-cta">
        <a class="button" href="contact.html">Ask about a pilot</a>
      </div>
    </div>
  </section>

</main>
"""
    return render_page(
        f"Research Projects | {person['name']}",
        f"Selected research projects for {person['name']} across XR, AI, and learning analytics.",
        "research",
        body,
        data,
    )


def render_about(data: dict[str, Any]) -> str:
    person = data["person"]
    highlights = "\n".join(f"<li>{escape(item)}</li>" for item in ABOUT_HIGHLIGHTS)
    bio = "\n".join(f"<p>{escape(item)}</p>" for item in ABOUT_BIO)
    education_html = "\n".join(
        f"""
        <article class="timeline-card timeline-card--with-icon fade">
          {icon_badge('graduation')}
          <div class="timeline-date">{escape(item['date'])}</div>
          <div>
            <h3 class="timeline-title">{escape(item['degree'])}</h3>
            <p class="timeline-org">{escape(item['institution'])}</p>
            {('<p class="timeline-copy">' + escape(item.get('note', '')) + '</p>') if item.get('note') else ''}
          </div>
        </article>
        """.rstrip()
        for item in data["education"]
    )
    skill_groups = "\n".join(
        f"""
        <article class="skill-cluster fade">
          <h3>{escape(skill['category'])}</h3>
          <div class="tag-cloud">
            {''.join(f'<span>{escape(item)}</span>' for item in skill['items'])}
          </div>
        </article>
        """.rstrip()
        for skill in data["skills"][:6]
    )
    body = f"""
<main id="main-content" class="main-wrap">
  <section class="page-hero">
    <span class="eyebrow">About Me</span>
    <h1>Educator, researcher, and design-minded scholar.</h1>
  </section>

  <section class="section">
    <div class="about-hero-grid">
      <div class="about-photo-stack fade">
        <div class="profile-photo-card">
          <img src="assets/images/headshot-linkedin.png" alt="Portrait of {escape(person['name'])}">
        </div>
      </div>
      <div class="about-copy fade">
        <span class="eyebrow">Who I Am</span>
        <h2>Scholarship grounded in design, evidence, and educational impact.</h2>
        {bio}
        <ul class="highlight-list compact-highlight-list">
          {highlights}
        </ul>
        <div class="hero-actions">
          <a class="button" href="academic.html">View academic profile</a>
          <a class="button-secondary" href="contact.html">Get in touch</a>
        </div>
      </div>
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Education and Training</span>
        <h2>Graduate preparation and scholarly formation.</h2>
        <p>Doctoral, graduate, and undergraduate training in instructional technology, educational technology, and mathematics education.</p>
      </div>
      <div class="timeline-grid">
        {education_html}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Skills and Tools</span>
      <h2>Research, design, and instructional technology capabilities.</h2>
      <p>Research methods, learning analytics, immersive and AI systems, and instructional design tools.</p>
    </div>
    <div class="skill-cluster-grid">
      {skill_groups}
    </div>
  </section>
</main>
"""
    return render_page(
        f"About | {person['name']}",
        f"About {person['name']}, including background, education, and skills.",
        "about",
        body,
        data,
    )


def render_teaching(data: dict[str, Any]) -> str:
    person = data["person"]
    foundations = "\n".join(f"<p>{escape(item)}</p>" for item in TEACHING_FOUNDATION)
    frameworks = "\n".join(
        f"""
        <article class="framework-card fade">
          <div class="framework-illustration">
            <img src="{escape(item['src'])}" alt="{escape(item['title'])} illustration">
          </div>
          <div class="framework-icon">{escape(item['icon'])}</div>
          <h3>{escape(item['title'])}</h3>
          <p>{escape(item['body'])}</p>
        </article>
        """.rstrip()
        for item in TEACHING_FRAMEWORKS
    )
    teaching_experience = "\n".join(
        f"""
        <article class="timeline-card timeline-card--with-icon fade">
          {icon_badge('presentation')}
          <div class="timeline-date">{escape(item['date'])}</div>
          <div>
            <h3 class="timeline-title">{escape(item['title'])}</h3>
            <p class="timeline-org">{escape(item['organization'] or item['summary'])}</p>
            <p class="timeline-copy">{escape(truncate_text(item['summary'], 180))}</p>
          </div>
        </article>
        """.rstrip()
        for item in data["teaching_entries"]
        if item["organization"] or item["details"]
    )
    guest_items = [item for item in data["teaching_entries"] if not (item["organization"] or item["details"])]
    guest_lectures = ""
    if guest_items:
        guest_cards = "\n".join(
            f"""
          <article class="mini-block fade">
            <h4 class="mini-heading">{escape(item['date'])}</h4>
            <p class="mini-copy">{escape(item['title'])}</p>
          </article>
            """.rstrip()
            for item in guest_items
        )
        guest_lectures = f"""
        <div class="teaching-guest">
          <h3 class="teaching-guest-title">Guest lectures and workshops</h3>
          <div class="mini-grid">
            {guest_cards}
          </div>
        </div>"""
    certifications = "\n".join(
        f"""
        <article class="cert-card cert-card--with-icon fade">
          {icon_badge('award')}
          <div class="cert-card-body">
            <h3>{escape(item['name'])}</h3>
            <p>{escape(item['date'])}</p>
          </div>
        </article>
        """.rstrip()
        for item in data["certifications"][:8]
    )
    accordion = "\n".join(
        f"""
        <article class="accordion-item fade">
          <button class="accordion-trigger" type="button" data-accordion-button aria-expanded="false">
            <span>
              <strong>{escape(item['title'])}</strong>
              <small>{escape(item['subtitle'])}</small>
            </span>
            <span class="accordion-plus">+</span>
          </button>
          <div class="accordion-panel" data-accordion-panel hidden>
            {''.join(f'<p>{escape(paragraph)}</p>' for paragraph in item['paragraphs'])}
          </div>
        </article>
        """.rstrip()
        for item in TEACHING_ACCORDION
    )
    body = f"""
<main id="main-content" class="main-wrap">
  <section class="page-hero">
    <span class="eyebrow">Teaching Philosophy</span>
    <h1>Teaching grounded in instructional technology and the learning sciences.</h1>
  </section>

  <section class="section">
    <div class="about-hero-grid">
      <div class="about-photo-stack fade">
        <div class="profile-photo-card">
          <img src="assets/images/headshot-secondary.png" alt="{escape(person['name'])} in a professional portrait">
        </div>
      </div>
      <div class="about-copy fade">
        <span class="eyebrow">Teaching as Design</span>
        <h2>Intentional, evidence-informed, and learner-centered.</h2>
        {foundations}
        <div class="hero-actions">
          <a class="button" href="contact.html">Discuss teaching collaborations</a>
          <a class="button-secondary" href="portfolio.html">See design artifacts</a>
        </div>
      </div>
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Frameworks That Guide My Practice</span>
        <h2>Theoretical commitments translated into teaching decisions.</h2>
        <p>These pillars shape how I design activities, structure support, evaluate learning, and decide when technology meaningfully belongs in the instructional environment.</p>
      </div>
      <div class="framework-grid">
        {frameworks}
      </div>
      <div class="quote-banner fade">
        <p>"I see teaching not as content transmission but as the design of conditions in which every learner can engage authentically, develop competence, and grow in agency."</p>
      </div>
    </div>
  </section>

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Teaching Philosophy In Depth</span>
      <h2>The full teaching statement.</h2>
      <p>Open any section to read that part of the statement.</p>
    </div>
    <div class="accordion-stack">
      {accordion}
    </div>
  </section>

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Course Evidence</span>
      <h2>Instructor of record, AI Fluency for the Workforce.</h2>
      <p>Co-designed and delivered as an undergraduate course at the University of Alabama (CIE 499-910), integrating applied AI, ethics, and workforce-readiness competencies.</p>
    </div>
    <figure class="course-evidence fade">
      <img src="assets/images/ai-fluency-instructor.png" alt="Blackboard course page for AI Fluency for the Workforce (CIE 499-910), with David Awoyemi listed as Instructor in the Course Faculty panel" loading="lazy" decoding="async">
      <figcaption>From the official Blackboard course page — David Awoyemi listed as Instructor in the Course Faculty panel.</figcaption>
    </figure>
  </section>

  <section class="section-alt">
    <div class="section-inner two-column">
      <div>
        <div class="section-heading">
          <span class="eyebrow">Teaching Experience</span>
          <h2>Roles that shaped my instructional perspective.</h2>
          <p>How teaching practice developed across courses, contexts, and responsibilities.</p>
        </div>
        <div class="timeline-grid">
          {teaching_experience}
        </div>
        {guest_lectures}
      </div>
      <div>
        <div class="section-heading">
          <span class="eyebrow">Certifications and Training</span>
          <h2>Continuing professional development.</h2>
          <p>Recent training supports my work in instructional design, AI, multimedia development, and course quality improvement.</p>
        </div>
        <div class="cert-grid-pro">
          {certifications}
        </div>
      </div>
    </div>
  </section>
</main>
"""
    return render_page(
        f"Teaching Philosophy | {person['name']}",
        f"Teaching philosophy, frameworks, and experience for {person['name']}.",
        "teaching",
        body,
        data,
    )


def render_tag_group(tags: list[str], class_name: str = "tag-list") -> str:
    return f'<div class="{class_name}">{"".join(f"<span>{escape(tag)}</span>" for tag in tags)}</div>'


def render_portfolio_video_card(item: dict[str, Any]) -> str:
    thumb = f"https://img.youtube.com/vi/{item['video_id']}/hqdefault.jpg"
    embed = f"https://www.youtube.com/embed/{item['video_id']}?autoplay=1&rel=0&modestbranding=1"
    return f"""
    <article class="video-card fade">
      <button class="video-thumb" type="button" data-play-video="{escape(embed)}" aria-label="Play {escape(item['title'])}">
        <img src="{escape(thumb)}" alt="{escape(item['title'])}">
        <span class="video-play">▶</span>
      </button>
      <div class="video-card-body">
        {render_tag_group(item['tags'], 'video-tag-list')}
        <h4>{escape(item['title'])}</h4>
        <p>{escape(item['desc'])}</p>
      </div>
    </article>
    """.rstrip()


def render_portfolio(data: dict[str, Any]) -> str:
    person = data["person"]

    featured_links = "".join(
        f'<a class="button{"-secondary" if index else ""}" href="{escape(link["url"])}"{link_attrs(link["url"])}>{escape(link["label"])}</a>'
        for index, link in enumerate(PORTFOLIO_FEATURED["links"])
    )

    curriculum_radios = "\n".join(
        f'<input type="radio" id="curr-{escape(item["id"])}" name="curriculum-tabs" class="tab-radio" {"checked" if index == 0 else ""}>'
        for index, item in enumerate(PORTFOLIO_CURRICULUM_TABS)
    )
    curriculum_labels = "\n".join(
        f'<label class="tab-label" for="curr-{escape(item["id"])}">{escape(item["label"])}</label>'
        for item in PORTFOLIO_CURRICULUM_TABS
    )
    curriculum_panels = "\n".join(
        f"""
        <div class="tab-panel curr-panel-{escape(item['id'])}">
          <div class="portfolio-gallery-grid portfolio-gallery-grid-wide">
            {render_media_cards(item['items'])}
          </div>
        </div>
        """.rstrip()
        for item in PORTFOLIO_CURRICULUM_TABS
    )

    video_radios = "\n".join(
        f'<input type="radio" id="video-{escape(item["id"])}" name="video-tabs" class="tab-radio" {"checked" if index == 0 else ""}>'
        for index, item in enumerate(PORTFOLIO_VIDEO_TABS)
    )
    video_labels = "\n".join(
        f'<label class="tab-label" for="video-{escape(item["id"])}">{escape(item["label"])}</label>'
        for item in PORTFOLIO_VIDEO_TABS
    )
    video_panels = "\n".join(
        f"""
        <div class="tab-panel video-panel-{escape(group['id'])}">
          <div class="video-grid">
            {"".join(render_portfolio_video_card(item) for item in group['items'])}
          </div>
        </div>
        """.rstrip()
        for group in PORTFOLIO_VIDEO_TABS
    )

    project_cards = "\n".join(
        f"""
        <article class="project-mini-card project-mini-card--with-image fade">
          <figure class="project-mini-image">
            <img src="assets/images/courses/{item['image']}" alt="{escape(item['image_alt'])}" loading="lazy" decoding="async">
          </figure>
          <div class="project-mini-body">
            <div class="project-mini-head">
              <span class="project-code">{escape(item['code'])}</span>
              <h3>{escape(item['title'])}</h3>
            </div>
            <p>{escape(item['body'])}</p>
            <div class="portfolio-links">
              {''.join(f'<a href="{escape(link["url"])}"{link_attrs(link["url"])}>{escape(link["label"])}</a>' for link in item['links'][:1])}
            </div>
          </div>
        </article>
        """.rstrip()
        for idx, item in enumerate(PORTFOLIO_COURSES)
    )

    # The course marquee now lives on the academic profile page; the
    # portfolio page jumps straight to per-course detail tabs.
    course_tabs = "\n".join(
        f'<button class="course-tab{" is-active" if index == 0 else ""}" type="button" data-course-tab="{escape(item["code"])}">{escape(item["code"])}</button>'
        for index, item in enumerate(PORTFOLIO_COURSES)
    )

    course_panels = []
    for index, item in enumerate(PORTFOLIO_COURSES):
        active_class = " is-active" if index == 0 else ""
        course_panels.append(
            f"""
            <div class="course-panel{active_class}" data-course-panel="{escape(item['code'])}">
              <article class="course-detail-card course-detail-card--with-image{' course-detail-card--with-image-wide' if item.get('detail_image') else ''} fade">
                <figure class="course-detail-thumb">
                  <img src="assets/images/courses/{item.get('detail_image', item['image'])}" alt="{escape(item.get('detail_image_alt', item['image_alt']))}" loading="lazy" decoding="async">
                </figure>
                <div class="course-detail-body">
                  <div class="course-detail-head">
                    <div class="course-detail-code">{escape(item['code'])}</div>
                    <div>
                      <div class="course-detail-term">{escape(item['term'])}</div>
                      <h3>{escape(item['title'])}</h3>
                    </div>
                  </div>
                  <p class="course-detail-copy">{escape(item['body'])}</p>
                  <div class="portfolio-links">
                    {''.join(f'<a href="{escape(link["url"])}"{link_attrs(link["url"])}>{escape(link["label"])}</a>' for link in item['links'])}
                  </div>
                </div>
              </article>
            </div>
            """.rstrip()
        )

    deliverable_image_dir = ROOT / "assets" / "images" / "deliverables"

    def _deliverable_thumb(item: dict[str, Any]) -> str:
        image = item.get("image")
        if not image:
            return ""
        # Only render the thumbnail tile if the file actually exists on disk
        # — lets us pre-declare filenames in the data and have the build
        # gracefully skip cards whose screenshots haven't been provided yet.
        if not (deliverable_image_dir / image).exists():
            return ""
        return f"""
          <figure class="course-deliverable-thumb">
            <img src="assets/images/deliverables/{image}" alt="Screenshot of {escape(item['title'])}" loading="lazy" decoding="async">
          </figure>
        """.rstrip()

    course_deliverables = "\n".join(
        f"""
        <a class="course-deliverable-card fade" href="{escape(item['url'])}"{link_attrs(item['url'])}>
          {_deliverable_thumb(item)}
          <div class="course-deliverable-head">
            {icon_badge(item.get('icon', 'book-open'), classes='icon-badge')}
            <span class="course-deliverable-chip">{escape(item['course'])}</span>
          </div>
          <h3>{escape(item['title'])}</h3>
          <p class="course-deliverable-format">{escape(item['format'])}</p>
          <p class="course-deliverable-body">{escape(item['body'])}</p>
          <p class="course-deliverable-evidence"><strong>Evidence:</strong> {escape(item.get('evidence', ''))}</p>
          <div class="course-deliverable-skills">
            {''.join(f'<span>{escape(skill)}</span>' for skill in item.get('skills', []))}
          </div>
          <span class="course-deliverable-link">Open artifact</span>
        </a>
        """.rstrip()
        for item in PORTFOLIO_COURSE_DELIVERABLES
    )

    more_links = "\n".join(
        f'<a class="resource-link fade" href="{escape(item["url"])}"{link_attrs(item["url"])}>{escape(item["label"])}</a>'
        for item in PORTFOLIO_MORE_LINKS
    )

    body = f"""
<main id="main-content" class="main-wrap">
  <section class="page-hero">
    <span class="eyebrow">Instructional Design Portfolio</span>
    <h1>Design, development, and innovation.</h1>
    <p>A curated collection of instructional design artifacts, eLearning modules, multimedia projects, and doctoral course reflections demonstrating applied mastery across the instructional design cycle.</p>
  </section>

  <section class="section-alt" id="rise-360-tutorial">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Featured Project</span>
        <h2>Articulate Rise 360 interactive tutorial.</h2>
        <p>Two-Dimensional Geometrical Shapes is a fully interactive, self-paced eLearning module using Rise 360 with branching menus, audio narration, embedded videos, and responsive design aligned with WCAG accessibility guidelines.</p>
      </div>
      <a href="{escape(PORTFOLIO_FEATURED['links'][0]['url'])}" class="featured-preview-card fade"{link_attrs(PORTFOLIO_FEATURED['links'][0]['url'])}>
        <div class="fpc-header">
          <span class="feh-badge">Articulate Rise 360</span>
          <span class="feh-badge feh-badge-alt">Click to Launch</span>
        </div>
        <div class="fpc-thumb">
          <img src="https://portfolios.davidawoyemi.net/wp-content/uploads/2025/05/Rise-360-AIL-605-1024x391.png" alt="Rise 360 tutorial preview">
          <div class="fpc-overlay">
            <div class="fpc-play">▶</div>
            <div class="fpc-play-text">Launch Interactive Module</div>
          </div>
        </div>
        <div class="fpc-footer">
          <div class="fpc-title">Interactive Tutorial: Two-Dimensional Geometrical Shapes</div>
          <div class="fpc-sub">AIL-605 · Interactive Multimedia Processes · Opens in new tab</div>
        </div>
      </a>
      <div class="hero-actions" style="margin-top: 1.2rem;">{featured_links}</div>
      {render_tag_group(PORTFOLIO_FEATURED['tags'], 'portfolio-skill-tags')}
    </div>
  </section>

  <section class="section" id="storyline-360-projects">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Storyline 360 Projects</span>
        <h2>Scenario-based eLearning: branching, simulation, and exploration.</h2>
        <p>Four interactive modules that put learners in realistic decisions, with consequences, coaching, graded knowledge checks, and completion certificates. Launch any module to try it, or download its design document and SCORM 1.2 package.</p>
        <p class="muted" style="font-size:0.92rem;">{escape(ELEARNING_DISCLOSURE)}</p>
      </div>
      <div class="learn-grid elearning-grid">
        {render_elearning_cards("", "")}
      </div>
      {render_tag_group(["Storyline 360 storyboarding", "Branching scenarios", "Software simulation", "Variables and conditional triggers", "Graded assessment", "SCORM 1.2", "Action mapping"], 'portfolio-skill-tags')}
    </div>
  </section>

  <section class="section" id="canvas-course-prototype">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Featured Project</span>
        <h2>Canvas Course Prototype: The Principles of Instructional Design.</h2>
        <p>Designed a full prototype online course in the Canvas LMS with clear learning outcomes, modular content, varied assessments, and multimedia — paired with a narrated walkthrough explaining the design rationale. Applied ADDIE, UDL, backward design, and multimedia learning principles, with deliberate attention to learner decision points.</p>
      </div>
      <a href="https://portfolios.davidawoyemi.net/ail-604/" class="featured-preview-card fade" target="_blank" rel="noreferrer">
        <div class="fpc-header">
          <span class="feh-badge">Canvas LMS</span>
          <span class="feh-badge feh-badge-alt">View Reflection</span>
        </div>
        <div class="fpc-thumb fpc-thumb-canvas">
          <img src="assets/images/courses/AIL-604-canvas.png" alt="Canvas course page for ID 553: Introduction to the Principles of Instructional Design">
        </div>
        <div class="fpc-footer">
          <div class="fpc-title">ID 553: Introduction to the Principles of Instructional Design</div>
          <div class="fpc-sub">AIL-604 · Distance Learning Technologies · Opens in new tab</div>
        </div>
      </a>
      <div class="hero-actions" style="margin-top: 1.2rem;">
        <a class="button" href="https://drive.google.com/file/d/1ONmk6bU7Pws5tdXsuwHx244y9V1aQLId/view?usp=sharing" target="_blank" rel="noreferrer">View Artifact</a>
        <a class="button-secondary" href="https://portfolios.davidawoyemi.net/ail-604/" target="_blank" rel="noreferrer">Read Reflection</a>
      </div>
      <div class="portfolio-skill-tags"><span>Canvas LMS</span><span>ADDIE</span><span>Universal Design for Learning</span><span>Backward Design</span><span>Multimedia Learning</span></div>
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Faculty Training Prototype</span>
        <h2>Activating Annotation in Blackboard — faculty PD prototype.</h2>
        <p>A documentation and training prototype I designed and delivered for a higher-education faculty development program (July 2024). The deck walks faculty from set-up through pedagogy: enabling the Hypothesis tool inside Blackboard, configuring grading and group readings, and applying social-annotation strategies to course readings, syllabi, and lecture slides. The methodology behind the documentation follows ADDIE.</p>
      </div>
      <div class="cit-training-grid fade">
        <figure class="cit-training-tile cit-training-tile--hero">
          <img src="assets/images/cit-training/cit-slide-01.png" alt="Creating Effective Instructional Technology Documentation and Training, July 2024, David Awoyemi" loading="lazy" decoding="async">
          <figcaption>Creating Effective Instructional Technology Documentation and Training.</figcaption>
        </figure>
        <figure class="cit-training-tile">
          <img src="assets/images/cit-training/cit-slide-05.png" alt="ADDIE diagram: Analysis, Design, Develop, Implement, Evaluation cycle annotated with documentation tasks" loading="lazy" decoding="async">
          <figcaption>ADDIE methodology guiding the documentation cycle.</figcaption>
        </figure>
        <figure class="cit-training-tile">
          <img src="assets/images/cit-training/cit-slide-07.png" alt="Getting Started with Hypothesis — Hypothesis in Teaching and Learning" loading="lazy" decoding="async">
          <figcaption>Getting started with Hypothesis in teaching and learning.</figcaption>
        </figure>
        <figure class="cit-training-tile">
          <img src="assets/images/cit-training/cit-slide-15.png" alt="Demo screenshot: Blackboard Groups with Hypothesis showing annotation sidebar on a New York Times Magazine reading" loading="lazy" decoding="async">
          <figcaption>Demo — Blackboard Groups with Hypothesis on a shared course reading.</figcaption>
        </figure>
      </div>
      <div class="portfolio-skill-tags" style="margin-top: 1.4rem;"><span>Faculty Development</span><span>Blackboard Learn</span><span>Hypothesis Annotation</span><span>ADDIE</span><span>Instructional Documentation</span></div>
    </div>
  </section>

  <section class="section">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">AI-IVR Design and Development Project</span>
        <h2>AI-immersive virtual reality intervention for civil engineering education.</h2>
        <p>Design and Development Research applying systematic instructional design methodology to an immersive VR-based safety training intervention with two learning phases and AI-driven adaptive feedback.</p>
      </div>
      <article class="ivr-feature-card fade">
        <div class="ivr-media-grid">
          <figure class="ivr-media ivr-media-main">
            <img src="assets/images/research-case1-1.jpeg" alt="VR construction safety training environment">
            <figcaption>SOS Construction scene</figcaption>
          </figure>
          <figure class="ivr-media">
            <img src="assets/images/research-case1-2.jpeg" alt="VR night scaffold hazard markers">
            <figcaption>Unstable scaffold</figcaption>
          </figure>
          <figure class="ivr-media">
            <img src="assets/images/research-case1-3.jpeg" alt="AI avatar inside VR training environment">
            <figcaption>AI avatar feedback</figcaption>
          </figure>
        </div>
        <div class="ivr-copy">
          <h3>Designing and developing an immersive virtual reality intervention for civil engineering education.</h3>
          <p>Phase 1 guides learners through hazard-identification scenarios. Phase 2 introduces an AI avatar that delivers diagnostic and corrective feedback. The work is grounded in experiential and situated learning theory and has already supported research dissemination across major venues.</p>
          <div class="ivr-metrics">
            <div><strong>Phase 1</strong><span>Hazard navigation across multiple scenarios</span></div>
            <div><strong>Phase 2</strong><span>AI avatar feedback and mastery-gated support</span></div>
          </div>
          {render_tag_group(["IVR and XR Design", "AI Avatar", "OSHA Training", "AERA 2026"], 'portfolio-skill-tags')}
          <div class="hero-actions">
            <a class="button" href="research.html">View Full Research</a>
          </div>
        </div>
      </article>
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Curriculum Design and STEM Education</span>
        <h2>Code, Sensors, and Me — summer camp curriculum.</h2>
        <p>A 16-activity STEM curriculum for upper-elementary learners integrating physiological computing, visual coding, and culturally responsive STEM pedagogy, alongside a two-day teacher professional development sequence.</p>
      </div>
      {curriculum_radios}
      <div class="tab-bar">{curriculum_labels}</div>
      <div class="tab-panels">
        {curriculum_panels}
      </div>
    </div>
  </section>

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Professional Development and Training Documentation</span>
      <h2>Workshop design, onboarding, and facilitation artifacts.</h2>
      <p>Training materials developed through SME collaboration, faculty development work, and eLearning design practice.</p>
    </div>
    <div class="portfolio-gallery-grid">
      {render_media_cards(PORTFOLIO_TRAINING_MEDIA)}
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Arts-Integrated GenAI Literacy PD Series</span>
        <h2>Music and theatre branches of the professional development program.</h2>
        <p>These videos sit inside the Arts-Integrated GenAI Literacy Development Program — a Blackboard-delivered course for pre-service teachers. Each branch (Music or Theater) carries four hands-on lessons in which participants build prompt-engineering, AI-feedback evaluation, and AI-ethics literacy by creating songs, soundtracks, animated performances, and dramatic storytelling with tools like SUNO AI, Boomy, Animake, Invideo AI, and Soundtrap.</p>
      </div>
      {video_radios}
      <div class="tab-bar">{video_labels}</div>
      <div class="tab-panels">
        {video_panels}
      </div>
    </div>
  </section>

  <section class="section" id="learning-studio">
    <div class="section-heading">
      <span class="eyebrow">Edukenda Learning Studio</span>
      <h2>Complete online courses on Edukenda, my own learning management system.</h2>
      <p>I design, build, and teach full online courses on a self-hosted Moodle platform. Each course is published in full so you can open every lesson, watch the videos, and try the knowledge checks. Enrolment and graded work run on the live platform. The studio also offers the four interactive modules from <a href="#storyline-360-projects">Storyline 360 Projects</a> as SCORM 1.2 packages.</p>
    </div>
    <div class="grid-3 learn-grid">
      {render_learning_studio_cards(load_learning_studio(), LEARN_URL)}
      <article class="card learn-card fade">
        {learn_cover_html(LEARN_PLATFORM_COVER, "")}
        <span class="eyebrow">The platform</span>
        <h3>Edukenda: authoring pipeline and self-hosted LMS.</h3>
        <p>Courses are written as structured source files, exported as IMS Common Cartridge packages that import into Moodle, Canvas, or Blackboard, and deployed to Moodle with one script. Lesson videos carry captions and transcripts, and every assignment has an analytic rubric.</p>
        <div class="portfolio-links">
          <a class="button" href="{LEARN_URL}">Browse all courses</a>
          <a class="button-secondary" href="https://github.com/KindDave/david-awoyemi-academic-site/tree/main/lms" target="_blank" rel="noopener">Source on GitHub</a>
        </div>
      </article>
    </div>
  </section>

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Doctoral Coursework Portfolio</span>
      <h2>Course artifacts and reflections.</h2>
      <p>Select a course to explore artifacts, reflections, and key learnings from the doctoral program in instructional technology.</p>
    </div>
    <div class="course-tabs">{course_tabs}</div>
    {"".join(course_panels)}
  </section>

  <section class="section">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Selected Course Deliverables</span>
        <h2>Artifacts from the doctoral program with their own live destinations.</h2>
        <p>These are stand-alone outputs from individual courses — each opens to its own site, document, or slide deck so you can examine the artifact directly.</p>
      </div>
      <div class="course-deliverable-grid">
        {course_deliverables}
      </div>
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner">
      <div class="section-heading">
        <span class="eyebrow">Additional Resources</span>
        <h2>More of my work.</h2>
        <p>Teaching, design, and doctoral portfolios that extend the work shown here.</p>
      </div>
      <div class="resource-link-grid">
        {more_links}
      </div>
    </div>
  </section>
</main>
"""
    return render_page(
        f"ID Portfolio | {person['name']}",
        f"Instructional design portfolio and learning artifacts for {person['name']}.",
        "portfolio",
        body,
        data,
    )


def render_contact(data: dict[str, Any]) -> str:
    person = data["person"]
    positions = "".join(f'<span class="position-pill">{escape(item)}</span>' for item in CONTACT_POSITIONS)
    contact_profiles = "\n".join(
        f"""
        <a class="profile-link-card fade" href="{escape(item['url'])}"{link_attrs(item["url"])}>
          <span class="card-kicker">Online Profile</span>
          <h3>{escape(item['label'])}</h3>
          <p>{escape(item['desc'])}</p>
          <span class="profile-link-arrow">Open resource</span>
        </a>
        """.rstrip()
        for item in CONTACT_PROFILES
    )
    body = f"""
<main id="main-content" class="main-wrap">
  <section class="page-hero">
    <span class="eyebrow">Contact and CV</span>
    <h1>Let's connect.</h1>
    <p>I am actively open to faculty, postdoctoral, research, and senior instructional design opportunities, as well as collaborations around AI, XR, and learning design.</p>
  </section>

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Open to These Positions</span>
      <h2>Current opportunities and collaboration interests.</h2>
      <p>The roles I am currently pursuing.</p>
    </div>
    <div class="position-pills">
      {positions}
    </div>
  </section>

  <section class="section-alt">
    <div class="section-inner contact-grid-pro">
      <div>
        <div class="section-heading">
          <span class="eyebrow">Get In Touch</span>
          <h2>Professional contact details and quick links.</h2>
          <p>I usually respond to professional inquiries within two business days. For academic roles, including the institution or search name in the subject line helps me respond faster.</p>
        </div>
        <div class="contact-detail-list">
          <article class="contact-detail-card fade">
            <h3>Email</h3>
            <p><a href="mailto:{escape(person['email'])}">{escape(person['email'])}</a></p>
          </article>
          <article class="contact-detail-card fade">
            <h3>Office and Department</h3>
            <p>324 Autherine Lucy Hall · Box 870302<br>Tuscaloosa, AL 35487<br>ELPTS Department · University of Alabama</p>
          </article>
          <article class="contact-detail-card fade">
            <h3>Research Lab</h3>
            <p><a href="https://sites.ua.edu/adielab/people/" target="_blank" rel="noreferrer">ADIE Lab — University of Alabama</a></p>
          </article>
        </div>
      </div>
      <div>
        <div class="contact-form-card fade">
          <span class="eyebrow">Contact Form</span>
          <h2>Draft an email in one step.</h2>
          <p>Fill in the form and your email app opens with the message ready to send.</p>
          <form class="contact-form" data-mailto-form data-mailto-target="{escape(person['email'])}">
            <div class="form-row">
              <label>
                First name
                <input type="text" name="first_name" required>
              </label>
              <label>
                Last name
                <input type="text" name="last_name" required>
              </label>
            </div>
            <label>
              Email address
              <input type="email" name="reply_email" required>
            </label>
            <label>
              Institution or organization
              <input type="text" name="organization">
            </label>
            <label>
              Inquiry type
              <select name="inquiry_type">
                <option value="">Select inquiry type</option>
                <option>Faculty Position</option>
                <option>Instructional Design Position</option>
                <option>Research Collaboration</option>
                <option>Speaking or Guest Lecture</option>
                <option>Mentorship</option>
                <option>Other</option>
              </select>
            </label>
            <label>
              Subject
              <input type="text" name="subject" placeholder="Assistant Professor Position — Department of Educational Technology">
            </label>
            <label>
              Message
              <textarea name="message" rows="6" required placeholder="Please share details about your opportunity, institution, or inquiry."></textarea>
            </label>
            <button class="button" type="submit">Open email draft</button>
          </form>
        </div>
      </div>
    </div>
  </section>

  <section class="section">
    <div class="section-heading">
      <span class="eyebrow">Online Profiles</span>
      <h2>Scholarly and professional web presence.</h2>
      <p>Publication records, professional profile, lab affiliation, teaching materials, and design portfolios.</p>
    </div>
    <div class="profile-links-grid">
      {contact_profiles}
    </div>
  </section>
</main>
"""
    return render_page(
        f"Contact | {person['name']}",
        f"Contact page for {person['name']} with professional details and opportunity interests.",
        "contact",
        body,
        data,
    )


def _strip_em_dashes(text: str) -> str:
    """Replace em dashes with commas for consistent punctuation across the site.

    Applied as the final pass on rendered HTML and JSON output so any em dash
    coming from the CV docx or hardcoded source strings is normalized in one
    place. The parser at split_inline_title_org() still sees raw em dashes in
    docx content because it runs before this normalization step.
    """
    return text.replace(" — ", ", ").replace("—", ",")


def write_outputs(data: dict[str, Any]) -> None:
    pages = {
        "index.html": _strip_em_dashes(render_home(data)),
        "about.html": _strip_em_dashes(render_about(data)),
        "academic.html": _strip_em_dashes(render_academic(data)),
        "research.html": _strip_em_dashes(render_research(data)),
        "teaching.html": _strip_em_dashes(render_teaching(data)),
        "portfolio.html": _strip_em_dashes(render_portfolio(data)),
        "contact.html": _strip_em_dashes(render_contact(data)),
    }

    json_payload = _strip_em_dashes(json.dumps(data, indent=2, ensure_ascii=False))
    OUTPUT_JSON.write_text(json_payload, encoding="utf-8")
    ROOT_STYLES.write_text("/* Compatibility wrapper: shared styles now live in shared.css. */\n@import url('./shared.css');\n", encoding="utf-8")

    for filename, content in pages.items():
        (ROOT / filename).write_text(content, encoding="utf-8")

    DIST_DIR.mkdir(exist_ok=True)

    for base in (ROOT, DIST_DIR):
        (base / "play").mkdir(exist_ok=True)
        for tool in AI_TOOLS:
            (base / "play" / f"{tool['slug']}.html").write_text(render_tool_app(tool), encoding="utf-8")

    for filename, content in pages.items():
        (DIST_DIR / filename).write_text(content, encoding="utf-8")

    (DIST_DIR / OUTPUT_JSON.name).write_text(json_payload, encoding="utf-8")
    shutil.copy2(ROOT_SHARED_CSS, DIST_DIR / ROOT_SHARED_CSS.name)
    shutil.copy2(ROOT_SHARED_JS, DIST_DIR / ROOT_SHARED_JS.name)
    (DIST_DIR / ROOT_STYLES.name).write_text(ROOT_STYLES.read_text(encoding="utf-8"), encoding="utf-8")
    if ASSET_DIR.exists():
        shutil.copytree(ASSET_DIR, DIST_ASSET_DIR, dirs_exist_ok=True)
    shutil.copy2(SOURCE_DOCX, DIST_DIR / SOURCE_DOCX.name)
    if ELEARNING_DIR.exists():
        shutil.copytree(ELEARNING_DIR, DIST_DIR / "elearning", dirs_exist_ok=True)
    write_learn_outputs(data)
    NOJEKYLL.write_text("", encoding="utf-8")


def main() -> None:
    data = build_site_data()
    write_outputs(data)
    print(f"Built multi-page website from {SOURCE_DOCX.name} into root HTML files and dist/.")


if __name__ == "__main__":
    main()
