@echo off
rem Copies the shared game data (server-owned) into the client project so res://data works at runtime.
xcopy /y /s /i /q "%~dp0..\shared\data" "%~dp0data"
