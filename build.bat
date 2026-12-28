@echo off
rem Builds dist\TraniTasks.exe. Needs 64-bit Python 3.9 to 3.15 and internet.
rem Use "build.bat nopause" to skip the final key press.
setlocal
cd /d "%~dp0"
set "ARG=%~1"
set "LOG=%~dp0build.log"
type nul > "%LOG%"

if not exist "TraniTasks.spec" goto missing
if not exist "main.py" goto missing

set "PY="
call :check py -3.12
call :check py -3.13
call :check py -3.14
call :check py -3.15
call :check py -3.11
call :check py -3.10
call :check py -3.9
call :check py -3
call :check python
call :check python3
if not defined PY goto nopython

for /f "delims=" %%v in ('%PY% --version') do echo Using %%v
echo [1/4] Preparing the environment...
%PY% -m venv --clear .venv >> "%LOG%" 2>&1
if not "%errorlevel%"=="0" goto failed
set "VPY=.venv\Scripts\python.exe"

echo [2/4] Installing dependencies (may take a few minutes)...
"%VPY%" -m pip install -r requirements.txt >> "%LOG%" 2>&1
if not "%errorlevel%"=="0" goto failed

echo [3/4] Testing...
"%VPY%" -X utf8 -m unittest -v tests.test_app >> "%LOG%" 2>&1
if not "%errorlevel%"=="0" goto failed

echo [4/4] Building the .exe (close the app if it is running)...
"%VPY%" -m PyInstaller --noconfirm --clean TraniTasks.spec >> "%LOG%" 2>&1
if not "%errorlevel%"=="0" goto failed

if not exist "dist\TraniTasks.exe" goto failed

echo.
echo Done: dist\TraniTasks.exe
call :dopause
exit /b 0

:check
if defined PY exit /b 0
%* -c "import sys,struct,sysconfig; sys.exit(0 if (3,9) <= sys.version_info[:2] <= (3,15) and struct.calcsize('P') == 8 and not sysconfig.get_config_var('Py_GIL_DISABLED') else 1)" >nul 2>&1
if not errorlevel 1 set "PY=%*"
exit /b 0

:missing
echo ERROR: project files not found.
echo Extract the WHOLE .zip to a folder before running build.bat.
call :dopause
exit /b 1

:nopython
echo ERROR: no 64-bit Python 3.9 to 3.15 found.
echo Install it from python.org and check "Add python.exe to PATH".
call :dopause
exit /b 1

:failed
echo.
echo ERROR in the step above. End of the log:
echo ----------------------------------------
powershell -NoProfile -Command "Get-Content -LiteralPath $env:LOG -Tail 25"
echo ----------------------------------------
echo Full log in build.log
call :dopause
exit /b 1

:dopause
if /i not "%ARG%"=="nopause" pause
exit /b 0
