<#
.SYNOPSIS
  One-time setup of the free neural narration voice (Kokoro) used by scripts/narrate_elearning.py.

.DESCRIPTION
    powershell -File scripts/narration/setup_voice.ps1

  Creates a private Python environment in %LOCALAPPDATA%\narration-tts (outside OneDrive, so
  nothing large is synced), installs the kokoro-onnx package from PyPI, and downloads the
  Kokoro v1.0 model and voice pack from the kokoro-onnx GitHub release (about 340 MB).

  Kokoro-82M is released under the Apache 2.0 license and runs entirely on this computer:
  no account, no API key, and no text is sent anywhere.

  Without this setup the narration script falls back to the built-in Windows voices.
#>
[CmdletBinding()]
param(
  [string]$TtsHome = (Join-Path $env:LOCALAPPDATA "narration-tts")
)
$ErrorActionPreference = "Stop"
$release = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
$files = @("voices-v1.0.bin", "kokoro-v1.0.onnx")

New-Item -ItemType Directory -Force (Join-Path $TtsHome "models") | Out-Null
$python = Join-Path $TtsHome "venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
  Write-Host "creating Python environment in $TtsHome\venv"
  & python -m venv (Join-Path $TtsHome "venv")
  if ($LASTEXITCODE -ne 0) { throw "could not create the Python environment (Python 3.10 to 3.13 is required)" }
}
Write-Host "installing kokoro-onnx"
& $python -m pip install --quiet --disable-pip-version-check kokoro-onnx
if ($LASTEXITCODE -ne 0) { throw "pip install kokoro-onnx failed" }

foreach ($name in $files) {
  $target = Join-Path $TtsHome "models\$name"
  if ((Test-Path $target) -and ((Get-Item $target).Length -gt 1MB)) { Write-Host "$name already present"; continue }
  Write-Host "downloading $name"
  & curl.exe -L --fail --retry 3 -sS -o "$target.part" "$release/$name"
  if ($LASTEXITCODE -ne 0) { throw "download failed: $name" }
  Move-Item -Force "$target.part" $target
}
Write-Host "ready. Run: python scripts/narrate_elearning.py --force"
