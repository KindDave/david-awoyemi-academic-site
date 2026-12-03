<#
.SYNOPSIS
  Start Docker Desktop and the Moodle stack, clearing stale Docker socket files first.

.DESCRIPTION
    powershell -File lms/scripts/start_moodle.ps1

  If Windows shuts down (or Docker Desktop is killed) while Docker is running, Docker leaves
  socket files behind in %LOCALAPPDATA%\Docker\run and %LOCALAPPDATA%\docker-secrets-engine.
  On this PC those leftovers cannot be renamed or deleted, and Docker Desktop then stops at
  startup with "rename ...sock ...sock.stale: The file cannot be accessed by the system."
  Renaming the whole folder out of the way works, so this script does that before it
  launches Docker Desktop. It never touches Docker's images, containers, or volumes.

  When Docker is already running, the script only brings the Moodle stack up.
  Never choose "Reset to factory defaults" in a Docker error dialog: that deletes the
  Moodle database and course files.
#>
[CmdletBinding()]
param(
  [int]$TimeoutSeconds = 420
)
$ErrorActionPreference = "Stop"
$env:PATH += ";C:\Program Files\Docker\Docker\resources\bin"
$compose = Resolve-Path (Join-Path $PSScriptRoot "..\docker")
$desktop = "C:\Program Files\Docker\Docker\Docker Desktop.exe"

function Test-Engine { & docker info *> $null; return $LASTEXITCODE -eq 0 }
function Get-DockerProcesses { @(Get-Process | Where-Object { $_.ProcessName -match "^(Docker Desktop|com\.docker)" }) }

if (-not (Test-Engine)) {
  # A half-started Docker Desktop holds the sockets open; stop it before clearing them.
  Get-DockerProcesses | ForEach-Object { try { Stop-Process -Id $_.Id -Force -ErrorAction Stop } catch {} }
  Start-Sleep -Seconds 3
  foreach ($folder in @((Join-Path $env:LOCALAPPDATA "Docker\run"), (Join-Path $env:LOCALAPPDATA "docker-secrets-engine"))) {
    if (-not (Test-Path -LiteralPath $folder)) { continue }
    $left = @(Get-ChildItem -LiteralPath $folder -Force -ErrorAction SilentlyContinue)
    if ($left.Count -eq 0) { continue }
    $aside = "{0}.stale-{1}" -f (Split-Path $folder -Leaf), (Get-Date -Format "yyyyMMdd-HHmmss")
    Rename-Item -LiteralPath $folder -NewName $aside
    Write-Host "moved stale socket folder aside: $aside"
  }
  if (-not (Test-Path $desktop)) { throw "Docker Desktop not found at $desktop" }
  Write-Host "starting Docker Desktop ..."
  Start-Process -FilePath $desktop
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while (-not (Test-Engine)) {
    if ((Get-Date) -gt $deadline) { throw "Docker engine did not start within $TimeoutSeconds seconds. Check the Docker Desktop window for an error." }
    Start-Sleep -Seconds 5
  }
}
Write-Host "Docker engine is running"

Push-Location $compose
try { & docker compose up -d 2>&1 | ForEach-Object { "$_" } | Where-Object { $_ -match "Started|Running|Error" } | Write-Host }
finally { Pop-Location }

$deadline = (Get-Date).AddSeconds($TimeoutSeconds)
while ($true) {
  try { if ((Invoke-WebRequest -Uri "http://localhost:8080/login/index.php" -UseBasicParsing -TimeoutSec 5).StatusCode -eq 200) { break } } catch {}
  if ((Get-Date) -gt $deadline) { throw "Moodle did not answer on http://localhost:8080 within $TimeoutSeconds seconds. Run: docker compose logs moodle" }
  Start-Sleep -Seconds 5
}
Write-Host "Moodle is ready: http://localhost:8080"
