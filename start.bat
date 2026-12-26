@echo off
setlocal
cd /d "%~dp0"
rem folder-to-markdown launcher.
rem 1) If a portable Python exists in runtime\, use it (isolated, same approach as the video library tool).
rem 2) Otherwise use the Python installed on this computer (pythonw / py -3w).
if not exist "runtime\pythonw.exe" goto system
call _runtime_env.bat
if not "%RT_OK%"=="1" goto system
start "" "%RT%\pythonw.exe" -E -s app.py %*
exit /b 0

:system
where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw app.py %*
  exit /b 0
)
where py >nul 2>nul
if not errorlevel 1 (
  start "" py -3w app.py %*
  exit /b 0
)
chcp 65001 >nul
echo.
echo 找不到可用的 Python。請先安裝 Python 3.9 以上版本，再雙擊「install.bat」，
echo 或把可攜式 Python 放到這個資料夾的 runtime\ 裡。
echo 若仍無法啟動，請雙擊「debug.bat」查看錯誤訊息。
echo.
pause
exit /b 1
