@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
echo === folder-to-markdown debug ===
if exist "runtime\python.exe" (
  call _runtime_env.bat
  echo 使用 runtime\ 裡的可攜式 Python
  "%RT%\python.exe" -E -s -c "import sys; print('Python', sys.version)"
  "%RT%\python.exe" -E -s -c "from PySide6 import QtWidgets; print('PySide6 OK')"
  "%RT%\python.exe" -E -s app.py
  goto end
)
where python >nul 2>nul
if not errorlevel 1 (
  python -c "import sys; print('Python', sys.version); print(sys.executable)"
  python -c "import PySide6; print('PySide6', PySide6.__version__)"
  python app.py
  goto end
)
echo 找不到 Python。
:end
echo.
pause
exit /b 0
