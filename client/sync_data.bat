@echo off
rem Copies the shared game data (server-owned) the client uses into the client project so res://data works at runtime.
for %%f in (abilities balance classes mobs items loot sets npcs quests recipes dungeons bosses tips) do copy /y "%~dp0..\shared\data\%%f.json" "%~dp0data\%%f.json" >nul
xcopy /y /s /i /q "%~dp0..\shared\data\regions" "%~dp0data\regions"
rem Generated terrain maps (shared/world/<map>) used by regions with a "terrain" field.
rem Binary rasters (*.r16, *.r8) are what the client reads; the PNG rasters are only copied for sample (tests, fallback).
for %%m in (sample haelion forest_isle) do (
  if not exist "%~dp0data\world\%%m" mkdir "%~dp0data\world\%%m"
  if exist "%~dp0..\shared\world\%%m\decks.json" copy /y "%~dp0..\shared\world\%%m\decks.json" "%~dp0data\world\%%m\decks.json" >nul
  for %%f in (meta.json water.json splat.png splat2.png objects.json objects_chunks.json features.json height.r16 water.r16 slope.r8 grass.r8) do copy /y "%~dp0..\shared\world\%%m\%%f" "%~dp0data\world\%%m\%%f" >nul
)
rem Top-down map images (W-008): world map for both maps, minimap detail image for haelion; keep the .import settings (VRAM compressed, mipmaps).
copy /y "%~dp0..\shared\world\sample\map_2048.png" "%~dp0data\world\sample\map_2048.png" >nul
copy /y "%~dp0..\shared\world\haelion\map_2048.png" "%~dp0data\world\haelion\map_2048.png" >nul
copy /y "%~dp0..\shared\world\haelion\map_4096.webp" "%~dp0data\world\haelion\map_4096.webp" >nul
for %%f in (height.png slope.png water.png grass.png) do copy /y "%~dp0..\shared\world\sample\%%f" "%~dp0data\world\sample\%%f" >nul
copy /y "%~dp0..\shared\world\forest_isle\map_2048.png" "%~dp0data\world\forest_isle\map_2048.png" >nul
