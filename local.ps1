param([string[]]$Projects = @('R04','R05','R12','R27','R73'),[switch]$Check)
$ErrorActionPreference = 'Stop'
$runner = Join-Path $PSScriptRoot 'run.py'
if ($Check) {
    python -I -B -X utf8 $runner @Projects --check
} else {
    $base = Join-Path $HOME 'Documents\Codex\2026-12-12'
    $lean19 = Join-Path $base 'github-4\work\lean-4.19.0-windows\bin\lean.exe'
    $lean36 = Join-Path $base 'github-5\work\lean-4.36.0-windows\bin\lean.exe'
    $packages = Join-Path $base 'github-2\work\lean\.lake\packages'
    python -I -B -X utf8 $runner @Projects --lean19 $lean19 --lean36 $lean36 --packages $packages
}
if ($LASTEXITCODE -ne 0) { throw 'Evidence check failed. See the output and new run directory.' }
