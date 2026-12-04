@echo off
rem Copies the shared game data (server-owned) the client uses into the client project so res://data works at runtime.
for %%f in (abilities balance classes mobs items loot sets npcs quests recipes dungeons bosses tips) do copy /y "%~dp0..\shared\data\%%f.json" "%~dp0data\%%f.json" >nul
xcopy /y /s /i /q "%~dp0..\shared\data\regions" "%~dp0data\regions"
