@echo off
rem Low-CPU Blender for shared laptops: below-normal priority, 4 threads. Use: set BLENDER=%~dp0blender_low.bat ^& set BLENDER_THREADS=4
start "" /belownormal /b /wait "C:\Program Files\Blender Foundation\Blender 4.5lender.exe" -t 4 %*
exit /b %ERRORLEVEL%
