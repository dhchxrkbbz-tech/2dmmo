@echo off
rem Copies the shared game data (server-owned) the client uses into the client project so res://data works at runtime.
for %%f in (abilities balance classes mobs items loot sets npcs quests recipes dungeons bosses tips) do copy /y "%~dp0..\shared\data\%%f.json" "%~dp0data\%%f.json" >nul
xcopy /y /s /i /q "%~dp0..\shared\data\regions" "%~dp0data\regions"
rem Generated terrain maps (shared/world/<map>) used by regions with a "terrain" field.
for %%m in (sample) do (
  if not exist "%~dp0data\world\%%m" mkdir "%~dp0data\world\%%m"
  for %%f in (meta.json height.png slope.png water.png water.json splat.png splat2.png grass.png objects.json features.json) do copy /y "%~dp0..\shared\world\%%m\%%f" "%~dp0data\world\%%m\%%f" >nul
)
