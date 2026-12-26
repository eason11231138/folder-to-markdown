@echo off
rem Helper for the other .bat files (do not double-click).
rem CALL it after "cd /d" to the program folder.
rem Sets RT = full path of runtime\ and RT_OK = 1 when runtime\python.exe and pythonw.exe exist.
set "RT=%CD%\runtime"
set "RT_OK=0"
if exist "%RT%\python.exe" if exist "%RT%\pythonw.exe" set "RT_OK=1"
rem Clear variables that could point Python or Qt at another installation (Anaconda, venv, etc.).
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONSTARTUP="
set "PYTHONUSERBASE="
set "PYTHONEXECUTABLE="
set "CONDA_PREFIX="
set "CONDA_DEFAULT_ENV="
set "CONDA_SHLVL="
set "CONDA_EXE="
set "CONDA_PYTHON_EXE="
set "VIRTUAL_ENV="
set "QT_PLUGIN_PATH="
set "QT_QPA_PLATFORM_PLUGIN_PATH="
set "QT_QPA_PLATFORM="
set "QML2_IMPORT_PATH="
set "QML_IMPORT_PATH="
set "QT_API="
set "PYTHONNOUSERSITE=1"
if "%RT_OK%"=="1" set "QT_PLUGIN_PATH=%RT%\Lib\site-packages\PySide6\plugins"
if "%RT_OK%"=="1" set "PATH=%RT%;%RT%\DLLs;%RT%\Lib\site-packages\PySide6;%RT%\Lib\site-packages\shiboken6;%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\Wbem;%SystemRoot%\System32\WindowsPowerShell\v1.0"
exit /b 0
