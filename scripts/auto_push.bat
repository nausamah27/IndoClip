@echo off
set SCRIPT_DIR=%~dp0
set PYTHON_EXE=python

echo [%date% %time%] Menjalankan Auto Push IndoClip ke GitHub...
%PYTHON_EXE% "%SCRIPT_DIR%auto_push.py"
echo [%date% %time%] Selesai.
