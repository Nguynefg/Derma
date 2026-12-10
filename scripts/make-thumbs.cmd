@echo off
rem Tạo ảnh nhỏ 640px cho thẻ bài viết (xem scripts\content\make_thumbs.py).
chcp 65001 >nul
setlocal
cd /d "%~dp0.."
set "PYTHONIOENCODING=utf-8"
set "PY=.venv-research\Scripts\python.exe"
if not exist "%PY%" set "PY=py"
"%PY%" scripts\content\make_thumbs.py
pause
