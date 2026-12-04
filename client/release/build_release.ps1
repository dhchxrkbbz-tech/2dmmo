# Builds dist/haelion-client-<version>-win64.zip (import, export, launcher, zip). Run from anywhere.
$ErrorActionPreference = "Stop"
$root = Resolve-Path "$PSScriptRoot\..\.."
$godot = if ($env:GODOT) { $env:GODOT } else { "Godot_v4.7.2-stable_win64_console.exe" }
$version = (Select-String -Path "$root\client\project.godot" -Pattern '^config/version="(.+)"').Matches[0].Groups[1].Value
$dist = Join-Path $root "dist"
$stage = Join-Path $dist "stage"
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $stage | Out-Null
& $godot --headless --path "$root\client" --import
& $godot --headless --path "$root\client" --export-release "Windows Desktop" "$stage\Haelion.exe"
if (-not (Test-Path "$stage\Haelion.exe")) { throw "export failed" }
Copy-Item "$PSScriptRoot\start_haelion.bat" $stage
$zip = Join-Path $dist "haelion-client-$version-win64.zip"
Remove-Item $zip -Force -ErrorAction SilentlyContinue
Compress-Archive -Path "$stage\*" -DestinationPath $zip
Remove-Item $stage -Recurse -Force
Write-Host "Built $zip"
