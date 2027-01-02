@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
echo EigenStrings 0.2.8 - Checking Windows Python...
if not exist "launch.py" goto missing
if not exist "assets\piano.bank" goto missing
set "runner="
if exist ".venv\Scripts\python.exe" call :check ".venv\Scripts\python.exe"
for %%V in (3.12 3.11 3.13 3.14) do if not defined runner call :check py -%%V
for %%V in (312 311 313 314) do if not defined runner if exist "%LocalAppData%\Programs\Python\Python%%V\python.exe" call :check "%LocalAppData%\Programs\Python\Python%%V\python.exe"
for %%V in (312 311 313 314) do if not defined runner if exist "%ProgramFiles%\Python%%V\python.exe" call :check "%ProgramFiles%\Python%%V\python.exe"
if not defined runner call :check python
if not defined runner goto needpython
%runner% -u "launch.py" %*
if not "%errorlevel%"=="0" goto failed
exit /b 0

:check
%* -c "import sys,struct; sys.exit(0 if struct.calcsize('P')==8 and (3,11)<=sys.version_info[:2]<=(3,14) else 1)" >nul 2>&1
if "%errorlevel%"=="0" set runner=%*
exit /b 0

:needpython
echo Windows could not find a supported 64-bit Python 3.11, 3.12, 3.13 or 3.14.
echo Install Python 3.12 x64 for Windows and include the py launcher.
echo https://www.python.org/downloads/release/python-31210/
echo You can keep other installations. Then open this file again.
pause
exit /b 1

:missing
echo Please extract the entire ZIP into a folder first, then open Start_EigenStrings.bat.
pause
exit /b 1

:failed
echo Launch stopped. Check the message above or EigenStrings-startup.log in this folder.
pause
exit /b 1
