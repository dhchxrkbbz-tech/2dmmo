@echo off
rem Usage: start_haelion.bat [ws://host:port]  (else HAELION_URL, else ws://127.0.0.1:7777)
if not "%~1"=="" set "HAELION_URL=%~1"
if "%HAELION_URL%"=="" set "HAELION_URL=ws://127.0.0.1:7777"
start "" "%~dp0Haelion.exe"
