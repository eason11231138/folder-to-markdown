@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if exist "runtime\python.exe" (
  echo.
  echo 已找到 runtime\ 裡的可攜式 Python，改用它安裝 PySide6。
  "runtime\python.exe" -m pip install -r requirements.txt
  goto done
)
where python >nul 2>nul
if not errorlevel 1 (
  python -m pip install -r requirements.txt
  goto done
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m pip install -r requirements.txt
  goto done
)
echo.
echo 找不到 Python。請先到 https://www.python.org/downloads/ 安裝 Python 3.9 以上版本，
echo 安裝時請勾選「Add python.exe to PATH」，再重新雙擊這個檔案。
echo.
pause
exit /b 1

:done
echo.
if errorlevel 1 (
  echo 安裝未完成，請查看上方訊息。
) else (
  echo 安裝完成。請雙擊「啟動資料夾結構工具.bat」開啟程式。
)
echo.
pause
exit /b %ERRORLEVEL%
