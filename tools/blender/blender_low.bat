@echo off
rem Low-CPU Blender for shared laptops: below-normal priority, 4 threads.
rem Use with build.py: set BLENDER=<path to this file> and BLENDER_THREADS=4
start "" /belownormal /b /wait "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe" -t 4 %*
exit /b %ERRORLEVEL%
