@echo off
rem V-009 approval demo. Needs a server with HAELION_DEV_CHEATS=1 (dev_goto to the sample region).
rem Usage: start_demo.bat [ws://host:port]
if not "%~1"=="" set "HAELION_URL=%~1"
set "HAELION_DEMO=1"
call "%~dp0start_client.bat" -- --demo
