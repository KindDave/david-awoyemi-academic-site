# CV Automation

This project turns `David_CV.docx` into a static academic website.

## Source of truth

The Word document is the content source. The build script reads the `.docx` directly and regenerates:

- `index.html`
- `site-data.json`
- `dist/` for GitHub Pages deployment

## Local rebuild

From this folder, run:

```powershell
python scripts/build_site.py
```

Then open `index.html` locally to review the regenerated site.

### Previewing locally

Page links use clean addresses (`/about`, `/portfolio`) that GitHub Pages
resolves to the `.html` files. Python's built-in server does not, so preview
with the bundled server instead:

```bash
python scripts/serve.py
```

It serves the project at http://127.0.0.1:8766/ and resolves `/portfolio` to
`portfolio.html` the same way the live site does.

## GitHub workflow

1. Create a new GitHub repository.
2. Initialize or connect this folder to that repository.
3. Push the `main` branch.
4. GitHub Actions will run `.github/workflows/deploy.yml`.
5. GitHub Pages will publish the contents of `dist/`.

## Publishing an updated CV (one click)

Double-click `Publish CV to website.bat` in the project folder. It finds the
newest `David_CV.docx` under your job-materials folder, shows which sections
and homepage metrics would change, asks for confirmation, then copies the CV
into the repository, rebuilds the pages, commits, and pushes. GitHub Actions
deploys the site about a minute later.

- To publish a specific file instead, drop the `.docx` onto the `.bat` file.
- The job-materials folder is set in `scripts/sync_cv.config.json` (kept out
  of git). Set `"strip_phone": true` there to remove the phone number from the
  published copy only.
- From a terminal: `python scripts/sync_cv.py --dry-run` previews without
  changing anything; `--yes` skips the prompt; `--no-push` commits locally.

## eLearning modules: narration and Moodle

The four interactive modules in `elearning/` are OpenStory exports. Two scripts finish them.

**Narration and sound.** `python scripts/narrate_elearning.py` reads `scripts/narration/plan.json`
(narration text from the Narration rows of the storyboards in `elearning/docs`, sound cues from
their Audio lines) and attaches narration with captions, feedback sounds, and the ambient jobsite
sound with its mute toggle to both the web version and the SCORM package of every module. Run it
again after every fresh export from OpenStory, because an export does not carry any of this.

The voice is Kokoro, a free neural voice model (Apache 2.0) that runs on this computer. Set it up
once with `powershell -File scripts/narration/setup_voice.ps1` (about 340 MB, stored outside
OneDrive). Without it the script falls back to the built-in Windows voices. Voices and reading
speed are set in the plan. To use a recorded voice, replace the matching file in
`scripts/narration/audio/<module>/<clip>.mp3` and run the script again without `--force`.

**Moodle.** `powershell -File lms/scripts/start_moodle.ps1` starts Docker Desktop and the
Moodle stack at http://localhost:8080 (it also clears the stale Docker socket files that
block startup after an unclean shutdown). `powershell -File lms/scripts/deploy_scorm.ps1`
then adds the SCORM packages to the course "Interactive eLearning Modules" (ELEARN). Run it
again after changing a package: activities are updated in place and attempts are kept.

## Course card covers

The Edukenda course cards use drawn covers made by `scripts/make_course_covers.py`. To use
your own images instead, save them in `Website Images/Course Covers` (the read-me in that
folder explains the file names) and run `python scripts/use_course_covers.py`. Add
`--publish` to put them online, or `--reset` to return to the drawn covers.

## Suggested update loop

1. Edit `David_CV.docx`.
2. Run `python scripts/build_site.py`.
3. Review `index.html`.
4. Commit the changes.
5. Push to GitHub.
6. Let GitHub Pages redeploy the site.

## LMS and online courses

The `lms/` folder holds a self-hosted Moodle deployment (Docker) and an
authoring pipeline that builds importable course packages from Markdown and
JSON sources. Two complete courses are included. Start with
[lms/README.md](lms/README.md); design and setup guides are in `lms/docs/`.

```powershell
python lms/scripts/build_cartridge.py
```
