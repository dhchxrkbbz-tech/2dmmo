@echo off
setlocal
if not defined GODOT set "GODOT=%LOCALAPPDATA%\Microsoft\WinGet\Packages\GodotEngine.GodotEngine_Microsoft.Winget.Source_8wekyb3d8bbwe\Godot_v4.7.2-stable_win64.exe"
if not exist "%GODOT%" (
  echo Godot not found: "%GODOT%"
  echo Install: winget install --id GodotEngine.GodotEngine -e   or set GODOT to godot.exe
  exit /b 1
)
"%GODOT%" --path "%~dp0client" %*
