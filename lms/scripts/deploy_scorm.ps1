<#
.SYNOPSIS
  Add the interactive eLearning modules (SCORM 1.2 packages in elearning/scorm) to the running
  Moodle container as one course with one SCORM activity per module.

.DESCRIPTION
  Run from anywhere after `docker compose up -d` in lms/docker has started Moodle.

    powershell -File lms/scripts/deploy_scorm.ps1

  The module list (titles, summaries, package names) comes from ELEARNING_MODULES in
  scripts/build_site.py, so the website and Moodle stay in step. Safe to run again: an
  activity that already exists gets its package replaced in place, and learner attempts
  and grades are kept. Re-run it after scripts/narrate_elearning.py or a fresh export.
#>
[CmdletBinding()]
param(
  [string]$Container = "docker-moodle-1"
)
$ErrorActionPreference = "Stop"
$env:PATH += ";C:\Program Files\Docker\Docker\resources\bin"
$lms = Resolve-Path (Join-Path $PSScriptRoot "..")
$repo = Resolve-Path (Join-Path $lms "..")
$php = "/opt/bitnami/php/bin/php"

# Module metadata from the site generator (one source of truth).
$json = & python -c "import sys, json; sys.path.insert(0, r'$repo\scripts'); import build_site; print(json.dumps(build_site.ELEARNING_MODULES))"
if ($LASTEXITCODE -ne 0) { throw "could not read ELEARNING_MODULES from scripts/build_site.py" }
$modules = $json | ConvertFrom-Json

$packages = @()
foreach ($m in $modules) {
  $zip = Join-Path $repo "elearning\scorm\$($m.scorm)"
  if (-not (Test-Path $zip)) { throw "package not found: $zip" }
  $facts = ($m.facts | ForEach-Object { "<li>$([System.Net.WebUtility]::HtmlEncode($_))</li>" }) -join ""
  $intro = "<p>$([System.Net.WebUtility]::HtmlEncode($m.summary))</p>" +
           "<p><strong>Course:</strong> $([System.Net.WebUtility]::HtmlEncode($m.course))<br>" +
           "<strong>For:</strong> $([System.Net.WebUtility]::HtmlEncode($m.audience)). " +
           "<strong>Time:</strong> $([System.Net.WebUtility]::HtmlEncode($m.time)).</p><ul>$facts</ul>"
  $packages += @{ file = "/tmp/lms/scorm/$($m.scorm)"; name = $m.title; intro = $intro }
}

$spec = @{
  fullname    = "Interactive eLearning Modules"
  shortname   = "ELEARN"
  category    = "Instructional Design"
  sectionname = "Scenario-based modules"
  enrolkey    = "elearn-2026"
  passmark    = 80
  summary     = "<p>Four short, self-paced modules with branching decisions, simulations, graded knowledge checks, and completion certificates. Each module tracks its score and completion in the gradebook.</p>"
  packages    = $packages
}
$specPath = Join-Path $env:TEMP "elearn.spec.json"
[System.IO.File]::WriteAllText($specPath, ($spec | ConvertTo-Json -Depth 6), (New-Object System.Text.UTF8Encoding($false)))

Write-Host "== preparing container"
docker exec $Container bash -c "mkdir -p /tmp/lms/scorm && chown -R daemon:daemon /tmp/lms" | Out-Null
docker cp (Join-Path $lms "scripts\moodle_admin.php") "${Container}:/tmp/lms/moodle_admin.php"
docker cp $specPath "${Container}:/tmp/lms/elearn.spec.json"
foreach ($m in $modules) {
  docker cp (Join-Path $repo "elearning\scorm\$($m.scorm)") "${Container}:/tmp/lms/scorm/$($m.scorm)"
}
docker exec $Container bash -c "chown -R daemon:daemon /tmp/lms" | Out-Null

Write-Host "== adding SCORM activities"
& docker exec -u daemon $Container $php "/tmp/lms/moodle_admin.php" "scorm" "--spec=/tmp/lms/elearn.spec.json" 2>&1 | Write-Host
if ($LASTEXITCODE -ne 0) { throw "moodle_admin.php scorm failed" }

Write-Host "== done. Open http://localhost:8080/course/view.php?name=ELEARN (admin credentials are in lms/docker/.env)."
